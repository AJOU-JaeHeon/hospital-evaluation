/* 요양원 찾기 화면(경로는 /부모님). common.js와 map.js의 함수를 쓴다. */
'use strict';

const PAGE_SIZE = 10;

function initParents() {
  let seq = 0;
  let data = null; // 마지막으로 받은 시군구 자료
  let kind = 'homes'; // 보기: 'homes'(요양원) 또는 'hosp'(요양병원). 두 평가는 섞지 않는다
  let onlyAB = false;
  let size = 'all';
  let limit = PAGE_SIZE;
  let homeCards = []; // { row, node, compare }. 카드 요소를 두어 펼침·설명이 남는다
  let picked = []; // 비교할 기관코드 두 곳까지. 화면 메모리에만 둔다
  let hospCards = []; // { row, node }
  let mapView = null;
  let mapDrawn = false;
  let hospView = 'map';
  let mapFailed = typeof createMap !== 'function';
  let selected = null;
  const kindBtns = { homes: $('kind-homes'), hosp: $('kind-hosp') };
  const sizeBtns = { all: $('size-all'), small: $('size-small'), mid: $('size-mid'), large: $('size-large') };
  const locBtn = $('locate');
  let locationRevision = 0;

  const region = makeRegion((code) => {
    // 사용자가 직접 다른 시군구를 골랐다. 위치 기준 안내는 거둔다
    ++locationRevision;
    locBtn.disabled = false;
    setMsg($('loc-msg'), '');
    show($('basis'), false);
    show($('far'), false);
    loadSggu(code);
  });

  // 결과가 있으면 고르는 칸을 조건 한 줄로 접는다. 위치 기준·거리 안내는 접는 칸 밖에 있다.
  const condition = $('condition');
  function setPicker(collapsed, hasLine) {
    show(condition, hasLine);
    show($('pick-box'), !collapsed);
    condition.setAttribute('aria-expanded', String(!collapsed));
    $('picker').setAttribute('data-collapsed', String(collapsed));
  }
  condition.addEventListener('click', () => {
    const open = $('pick-box').hidden;
    setPicker(!open, true);
    if (open && $('sido').focus) $('sido').focus();
  });
  function selectedText(select) {
    return Array.from(select.children).find((option) => option.value === select.value)?.textContent || '';
  }
  function collapsePicker() {
    condition.textContent = '‹ ' + regionLabel(selectedText($('sido')), selectedText($('sggu'))) + ' ✎';
    setPicker(true, true);
    if (condition.focus) condition.focus();
  }

  function applyView() {
    const on = data !== null;
    show($('view'), on);
    show($('homes-sec'), on && kind === 'homes');
    show($('hosp-sec'), on && kind === 'hosp');
    show($('notes-box'), on);
    for (const [key, button] of Object.entries(kindBtns)) button.setAttribute('aria-pressed', String(key === kind));
    if (on && kind === 'hosp') drawMap();
  }
  for (const [key, button] of Object.entries(kindBtns)) {
    button.addEventListener('click', () => {
      kind = key;
      applyView();
    });
  }

  locBtn.addEventListener('click', async () => {
    const mine = ++locationRevision;
    locBtn.disabled = true;
    setMsg($('loc-msg'), T.geoWait, 'loading');
    let pos;
    try {
      pos = await getPosition();
    } catch (err) {
      if (mine !== locationRevision) return;
      setMsg($('loc-msg'), geoMessage(err), 'warn');
      locBtn.disabled = false;
      return;
    }
    if (mine !== locationRevision) return;
    try {
      const found = await postJson('/api/near-sggu', { lat: pos.lat, lon: pos.lon });
      if (mine !== locationRevision) return;
      setMsg($('loc-msg'), '');
      const selected = await region.choose(found.시도코드, found.시군구코드);
      if (mine !== locationRevision) return;
      if (!selected) {
        setMsg($('loc-msg'), T.regionFail + ' 아래에서 지역을 직접 골라 주세요.', 'warn');
        return;
      }
      $('basis').textContent = fill(COPY.LOCATION_BASIS, { '이름': found.시도명 + ' ' + found.시군구명 });
      show($('basis'), true);
      const far = Number(found.거리_km) >= 50;
      if (far) $('far').textContent = fill(COPY.LOCATION_FAR, { '거리': Number(found.거리_km).toFixed(1) });
      show($('far'), far);
      loadSggu(found.시군구코드);
    } catch (e) {
      if (mine === locationRevision) setMsg($('loc-msg'), messageOf(e) + ' 아래에서 지역을 직접 골라 주세요.', 'warn');
    } finally {
      if (mine === locationRevision) locBtn.disabled = false;
    }
  });

  async function loadSggu(code) {
    const mine = ++seq;
    data = null;
    picked = [];
    limit = PAGE_SIZE;
    updateCompare();
    applyView();
    setPicker(false, false);
    show($('supply-sec'), false);
    setMsg($('status'), code ? T.loading : '', code ? 'loading' : '');
    if (!code) return;
    try {
      const body = await getJson('/api/sggu/' + encodeURIComponent(code) + '/ltc');
      if (mine !== seq) return;
      data = body;
      setMsg($('status'), '');
      renderHomes(body);
      renderHospitals(body);
      renderSupply(body);
      collapsePicker(); // 지도를 그리기 전에 접어야 크기가 맞다
      applyView();
    } catch (e) {
      if (mine === seq) setMsg($('status'), messageOf(e), 'warn');
    }
  }

  function number(v, nd) {
    return v === null || v === undefined ? T.dash : Number(v).toLocaleString('ko-KR', { minimumFractionDigits: nd, maximumFractionDigits: nd });
  }

  function flags(r) {
    if (r.등급 === null || r.등급 === undefined) return [];
    const parts = [];
    if (r.이전주기) parts.push(COPY.OLD_CYCLE);
    if (r.수시연도 !== null && r.수시연도 !== undefined) {
      parts.push('수시평가 ' + r.수시연도 + ' ' + r.수시등급 + ' (' + COPY.SISI_NOTE + ')');
    }
    return parts;
  }

  function plain(v) {
    return v === null || v === undefined || v === '' ? T.dash : String(v);
  }

  function capacity(r) {
    return r.입소정원 === null || r.입소정원 === undefined ? T.dash : Math.trunc(Number(r.입소정원)).toLocaleString('ko-KR') + '명';
  }

  function homeCard(r) {
    const outBox = el('div', { cls: 'explain', live: 'polite' });
    const aiBtn = el('button', { cls: 'btn', type: 'button', text: T.aiButton });
    const favBtn = el('button', { cls: 'btn', type: 'button' });
    const favMsg = el('p', { cls: 'msg' });
    aiBtn.setAttribute('aria-label', T.aiButton + ': ' + r.기관명);
    const refresh = () => {
      const label = favHas(readFav(), 'ltc', r.기관코드) ? T.favRemove : T.favAdd;
      favBtn.textContent = label;
      favBtn.setAttribute('aria-label', label + ': ' + r.기관명);
    };
    refresh();
    favBtn.addEventListener('click', () => {
      // 요양원은 이름을 돌려주는 경로가 없어 이름도 이 브라우저에만 함께 저장한다
      if (toggleFav('ltc', r.기관코드, { code: r.기관코드, name: r.기관명 }, favMsg) !== null) refresh();
    });
    wireExplain(aiBtn, outBox, '/api/explain/ltc', { '기관코드': r.기관코드 }, 'ltc');
    const compare = el('button', { cls: 'btn compare-toggle', type: 'button', on: { click: () => {
      if (picked.includes(r.기관코드)) picked = picked.filter((code) => code !== r.기관코드);
      else if (picked.length < 2) picked.push(r.기관코드);
      updateCompare();
    } } });

    const summary = el('summary', { text: '자세히 보기' });
    summary.setAttribute('aria-label', '자세히 보기: ' + r.기관명);
    const node = el(
      'li',
      { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('h3', { cls: 'name', text: r.기관명 }),
        el('span', { cls: 'badge', text: r.등급 ? r.등급 + '등급' : '평가 없음' })),
      el('p', { cls: 'sub', text: '평가연도 ' + plain(r.평가연도) + ' · 정원 ' + capacity(r) }),
      ...flags(r).map((text) => el('p', { cls: 'note', text })),
      el('details', { cls: 'more' },
        summary,
        el('p', { cls: 'addr', text: r.주소 }), mapLink(r.주소, r.기관명),
        r.등급 === null || r.등급 === undefined ? el('p', { cls: 'note', text: COPY.NO_RECORD }) : null,
        el('dl', { cls: 'facts' },
          pairRow('유형', r.유형명 || T.dash),
          pairRow('요양보호사 1명당 정원', number(r.요양보호사당정원, 1)),
          pairRow('간호인력 1명당 정원', number(r.간호인력당정원, 1)),
          pairRow('등급 이력', r.이력 || T.dash),
          pairRow('연속 A', r.연속A !== null && r.연속A !== undefined ? r.연속A + '회' : T.dash),
          pairRow('직전 대비', r.변화 || T.dash)),
        el('div', { cls: 'actions' }, aiBtn, favBtn, compare),
        favMsg,
        el('p', { cls: 'note', text: COPY.GEMINI_EXPLAIN_NOTICE }),
        outBox)
    );
    return { row: r, node, compare };
  }

  // 정원이 없는 곳은 어느 구간에도 넣지 않는다
  function inSize(r) {
    if (size === 'all') return true;
    if (r.입소정원 === null || r.입소정원 === undefined) return false;
    const n = Number(r.입소정원);
    return size === 'small' ? n < 30 : size === 'mid' ? n >= 30 && n < 100 : n >= 100;
  }

  function drawHomes() {
    const graded = homeCards.filter(({ row }) => !onlyAB || row.등급 === 'A' || row.등급 === 'B');
    const matched = graded.filter(({ row }) => inSize(row));
    const shown = matched.slice(0, limit);
    $('homes-list').replaceChildren(...shown.map((c) => c.node));
    show($('homes-more'), matched.length > shown.length);
    const unknown = size === 'all' ? 0 : graded.filter(({ row }) => row.입소정원 === null || row.입소정원 === undefined).length;
    show($('size-note'), unknown > 0);
    $('size-note').textContent = unknown ? '정원 정보가 없는 ' + unknown + '곳은 정원 구간에 넣지 않았습니다.' : '';
    if (!homeCards.length) setMsg($('homes-count'), '');
    else if (!matched.length) setMsg($('homes-count'), '고른 조건에 맞는 요양원이 없습니다. 필터를 바꿔 보세요.', 'empty');
    else setMsg($('homes-count'), '조건에 맞는 ' + matched.length + '곳 중 ' + shown.length + '곳을 보입니다.');
    $('only-ab').setAttribute('aria-pressed', String(onlyAB));
    for (const [key, button] of Object.entries(sizeBtns)) button.setAttribute('aria-pressed', String(key === size));
  }

  function refilter() {
    limit = PAGE_SIZE;
    drawHomes();
  }
  $('only-ab').addEventListener('click', () => {
    onlyAB = !onlyAB;
    refilter();
  });
  for (const [key, button] of Object.entries(sizeBtns)) {
    button.addEventListener('click', () => {
      size = key;
      refilter();
    });
  }
  $('homes-more').addEventListener('click', () => {
    limit += PAGE_SIZE;
    drawHomes();
  });

  function pickedRows() {
    return picked.map((code) => homeCards.find((c) => c.row.기관코드 === code).row);
  }

  // 고른 곳이 바뀌면 이미 그린 비교 표는 지운다
  function updateCompare() {
    clear($('compare-result'));
    show($('compare-bar'), picked.length === 2);
    $('compare-names').textContent = picked.length === 2 ? pickedRows().map((r) => r.기관명).join(', ') + ' 두 곳을 골랐습니다' : '';
    for (const { row, compare } of homeCards) {
      const on = picked.includes(row.기관코드);
      compare.textContent = on ? '비교 선택됨' : '비교';
      compare.setAttribute('aria-pressed', String(on));
      compare.setAttribute('aria-label', on ? '비교 선택됨: ' + row.기관명 + ' (누르면 빠집니다)' : '비교: ' + row.기관명);
      compare.disabled = !on && picked.length === 2;
    }
  }

  function gradeCell(r) {
    return el('div', {}, el('span', { text: plain(r.등급) }), ...flags(r).map((text) => el('p', { cls: 'note', text: ' ' + text })));
  }

  // 이미 받은 값만 고른 순서대로 나란히 둔다. 순위를 매기지 않는다
  function openCompare() {
    if (picked.length !== 2) return;
    const rows = pickedRows();
    const line = (label, value) => [label, ...rows.map(value)];
    const box = $('compare-result');
    box.replaceChildren(
      compareTable(rows.map((r) => el('span', { text: r.기관명 })), [
        line('등급', gradeCell),
        line('평가연도', (r) => plain(r.평가연도)),
        line('등급 이력', (r) => plain(r.이력)),
        line('정원', capacity),
        line('요양보호사 1명당 정원', (r) => number(r.요양보호사당정원, 1)),
        line('간호인력 1명당 정원', (r) => number(r.간호인력당정원, 1)),
      ]),
      el('p', { cls: 'note', text: COPY.CYCLE_NOTE + '. ' + COPY.LTC_HISTORY_NOTE + ' ' + COPY.LTC_RATIO_NOTE }));
    if (box.scrollIntoView) box.scrollIntoView({ block: 'nearest' });
  }
  $('compare-open').addEventListener('click', openCompare);
  $('compare-clear').addEventListener('click', () => {
    picked = [];
    updateCompare();
  });

  function renderHomes(body) {
    const homes = body.요양원 || [];
    $('homes-title').textContent = '요양원 (건보공단 장기요양기관 평가, A~E) ' + homes.length.toLocaleString('ko-KR') + '곳';
    const info = $('homes-info');
    show(info, homes.length === 0);
    show($('homes-notes'), homes.length > 0);
    show($('care-filters'), homes.length > 0);
    info.textContent = homes.length ? '' : body.안내 || COPY.NO_LTC;
    homeCards = homes.map(homeCard);
    drawHomes();
    updateCompare();
  }

  function markHospital(key) {
    selected = key;
    for (const { row, node } of hospCards) node.setAttribute('aria-current', String(row.병원키 === key));
    if (mapView) mapView.mark(key, []);
  }

  function selectPin(key) {
    const index = hospCards.findIndex((c) => c.row.병원키 === key);
    if (index < 0) return;
    markHospital(key);
    const { row, node } = hospCards[index];
    if (node.scrollIntoView) node.scrollIntoView({ block: 'nearest' });
    $('map-status').textContent = (index + 1) + '. ' + row.병원명 + ' 선택. 지도 아래 목록에 표시했습니다.';
  }

  function failMap() {
    mapFailed = true;
    if (mapView) mapView.destroy();
    mapView = null;
    drawMap();
  }

  const hospViewBtns = { map: $('hosp-view-map'), list: $('hosp-view-list') };
  for (const [key, button] of Object.entries(hospViewBtns)) {
    button.addEventListener('click', () => {
      if (key === hospView) return;
      hospView = key;
      if (key === 'map') mapDrawn = false;
      drawMap();
    });
  }

  // 병원 카드 목록은 두 보기에서 모두 남기고, 지도 보기에서만 타일을 요청한다.
  function drawMap() {
    const rows = hospCards.map((c) => c.row);
    const points = rows.some(hasPoint);
    if (hospView === 'map' && !mapFailed && points && !mapView) {
      mapView = createMap($('hosp-map'), { onSelect: selectPin, onFail: failMap });
      if (!mapView) mapFailed = true;
    }
    const usable = !mapFailed && points;
    const onMap = usable && hospView === 'map';
    show($('hosp-view-toggle'), usable);
    show($('hosp-map-area'), onMap);
    show($('map-missing'), onMap && !rows.every(hasPoint));
    for (const [key, button] of Object.entries(hospViewBtns)) button.setAttribute('aria-pressed', String(key === (onMap ? 'map' : 'list')));
    show($('map-note'), mapFailed && rows.length > 0);
    if (mapFailed && rows.length) $('map-status').textContent = COPY.MAP_FAILED;
    if (!onMap || mapDrawn) return;
    try {
      mapView.show(rows, null, selected, []); // 지도 상자가 보인 뒤라 크기를 잴 수 있다
      mapDrawn = true;
    } catch (e) {
      failMap();
    }
  }

  function hospitalCard(r, i) {
    const tel = telHref(r.전화번호);
    const call = tel ? el('a', { cls: 'btn', href: tel, text: '전화' }) : null;
    if (call) call.setAttribute('aria-label', '전화: ' + r.병원명);
    const way = mapLink(r.주소, r.병원명);
    const node = el('li', { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('span', { cls: 'result-number', text: i + 1 }),
        hospitalNameLink(r.병원키, r.병원명),
        el('span', { cls: 'badge', text: Math.trunc(Number(r.등급)) + '등급' })),
      el('p', { cls: 'addr', text: r.주소 }),
      el('dl', { cls: 'facts' },
        pairRow('의사 수', plain(r.의사수)),
        pairRow('병상 수', plain(r.병상수))),
      el('div', { cls: 'actions' }, call, way));
    return { row: r, node };
  }

  function renderHospitals(body) {
    const hosp = body.요양병원 || [];
    $('hosp-title').textContent = '요양병원 (심평원 요양병원 적정성평가, 1~5등급) ' + hosp.length.toLocaleString('ko-KR') + '곳';
    show($('hosp-info'), hosp.length === 0);
    $('hosp-info').textContent = hosp.length ? '' : COPY.NO_GRADED_LTC_HOSPITAL;
    hospCards = hosp.map(hospitalCard);
    $('hosp-list').replaceChildren(...hospCards.map((c) => c.node));
    mapDrawn = false;
    $('map-status').textContent = '';
    const first = hosp.find(hasPoint);
    markHospital(first ? first.병원키 : null);
  }

  function metric(label, value, sub) {
    return el('div', { cls: 'pair' }, el('dt', { text: label }), el('dd', { text: value }), sub ? el('dd', { cls: 'note', text: sub }) : null);
  }

  function renderSupply(body) {
    show($('supply-sec'), true);
    const sup = body.공급;
    const unknown = body.안내 === COPY.UNKNOWN_MATCH || body.안내 === COPY.UNKNOWN_CODE ? body.안내 : null;
    const info = $('supply-info');
    const grid = $('supply-grid');
    clear(grid);
    show(info, false);
    show($('supply-notes'), false);
    show($('supply-box'), false);
    if (unknown) {
      info.textContent = unknown;
      show(info, true);
      return;
    }
    if (!sup || Number(sup.입소시설수) === 0) {
      info.textContent = COPY.NO_LTC_SUPPLY;
      show(info, true);
      return;
    }
    show($('supply-box'), true);
    const med = body.공급중앙값 || {};
    const hasMed = med.값 !== null && med.값 !== undefined;
    const pct = (v) => (v === null || v === undefined ? T.dash : (Number(v) * 100).toFixed(1) + '%');
    let per1000 = T.dash;
    let sub = '고령 인구 자료가 없습니다';
    if (sup.고령천명당정원 !== null && sup.고령천명당정원 !== undefined) {
      per1000 = Number(sup.고령천명당정원).toFixed(1);
      sub = hasMed ? '전국 시군구 중앙값 ' + Number(med.값).toFixed(1) : '고령 인구 1천 명당 입소 정원';
    }
    grid.append(
      metric('고령천명당 정원', per1000, sub),
      metric('입소시설', Number(sup.입소시설수).toLocaleString('ko-KR') + '곳'),
      metric('입소 정원', Math.trunc(Number(sup.입소정원)).toLocaleString('ko-KR') + '명'),
      metric('A등급 정원', pct(sup.A정원비율), 'A등급 정원 비율(2025년 평가)'),
      metric('평가없음 정원', pct(sup.평가없음정원비율), '평가 기록이 없는 기관의 정원 비율')
    );
    show($('supply-notes'), true);
    show($('median-note'), hasMed);
    if (hasMed) $('median-note').textContent = fill(COPY.SUPPLY_MEDIAN_NOTE, { '개수': Number(med.시군구수).toLocaleString('ko-KR') });
    show($('unmatched-note'), Boolean(sup.대응누락));
  }
}

initParents();
