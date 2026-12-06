/* 요양원 찾기 화면(경로는 /부모님). common.js와 map.js의 함수를 쓴다. */
'use strict';

const PAGE_SIZE = 10;

function initParents() {
  const picker = $('picker');
  const discharge = picker.dataset.discharge === 'true';
  let seq = 0;
  let data = null; // 마지막으로 받은 시군구 자료
  let kind = discharge ? '' : 'homes';
  let onlyAB = false;
  let size = 'all';
  let limit = PAGE_SIZE;
  let homeCards = []; // { row, node, compare }. 카드 요소를 두어 펼침·설명이 남는다
  let picked = []; // 비교할 기관코드 두 곳까지. 화면 메모리에만 둔다
  let comparisonRevision = 0;
  let hospCards = []; // { row, node }
  let mapView = null;
  let mapDrawn = false;
  let hospView = discharge ? 'list' : 'map';
  let mapFailed = typeof createMap !== 'function';
  let selected = null;
  const kindBtns = discharge
    ? { homes: $('discharge-homes'), hosp: $('discharge-hosp'), home: $('discharge-home') }
    : { homes: $('kind-homes'), hosp: $('kind-hosp') };
  const sizeBtns = { all: $('size-all'), small: $('size-small'), mid: $('size-mid'), large: $('size-large') };
  const locBtn = $('locate');
  let locationRevision = 0;

  const region = makeRegion((code) => {
    // 사용자가 직접 다른 시군구를 골랐다. 위치 기준 안내는 거둔다
    ++locationRevision;
    if (locBtn) locBtn.disabled = false;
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
    picker.setAttribute('data-collapsed', String(collapsed));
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
    if (!discharge) show($('view'), on);
    show($('homes-sec'), on && kind === 'homes');
    show($('hosp-sec'), on && kind === 'hosp');
    show($('notes-box'), on);
    for (const [key, button] of Object.entries(kindBtns)) button.setAttribute('aria-pressed', String(key === kind));
    if (discharge) {
      for (const key of Object.keys(kindBtns)) show($('discharge-' + key + '-help'), key === kind);
      const code = region.selected()?.시군구코드;
      const province = $('sido').value;
      $('regional-care-link').setAttribute('href', COPY.REGIONAL_CARE_PATH + (province ? '?sido=' + encodeURIComponent(province) : ''));
      const office = $('discharge-office');
      const facilities = $('discharge-homes-local');
      show(office, kind === 'home' && code === office.dataset.district);
      show(facilities, kind === 'homes' && code === facilities.dataset.district);
      show($('supply-sec'), on && kind === 'homes');
    }
    if (on && kind === 'hosp') drawMap();
  }
  for (const [key, button] of Object.entries(kindBtns)) {
    button.addEventListener('click', () => {
      if (key === kind) return;
      kind = key;
      if (discharge && (!data || kind === 'home')) loadSggu(region.selected()?.시군구코드);
      else applyView();
    });
  }

  locBtn?.addEventListener('click', async () => {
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
    const search = code && kind && kind !== 'home';
    let status = search ? T.loading : '';
    if (discharge && !kind) status = COPY.DISCHARGE_INTRO;
    else if (discharge && !code) status = '돌봄을 받을 시도와 시군구를 고르세요.';
    setMsg($('status'), status, search ? 'loading' : '');
    if (discharge) {
      const office = $('discharge-national-office');
      clear(office);
      show(office, false);
      if (code && kind === 'home') {
        try {
          const contact = await getJson('/api/sggu/' + encodeURIComponent(code) + '/care-contact');
          if (mine === seq && contact.담당) {
            const { 관할, 부서, 전화 } = contact.담당;
            const source = el('a', { cls: 'btn', href: contact.출처, text: '보건복지부 연락망 ' + contact.기준 + ' ↗' });
            source.setAttribute('target', '_blank');
            source.setAttribute('rel', 'noopener noreferrer');
            office.replaceChildren(
              el('h4', { text: 관할 + ' 통합돌봄 문의' }),
              el('p', { text: 부서 }),
              el('div', { cls: 'actions' },
                el('a', { cls: 'btn', href: telHref(전화), text: 전화 }), source));
            show(office, true);
          }
        } catch (_error) {
          // 연락처를 가져오지 못해도 화면의 공식 전국 연락망 링크는 사용할 수 있다.
        }
        return;
      }
    }
    if (!search) return;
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
    const address = el('p', { cls: 'addr', text: r.주소 });
    const map = mapLink(r.주소, r.기관명);
    const node = el(
      'li',
      { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('h3', { cls: 'name', text: r.기관명 }),
        el('span', { cls: 'badge', text: r.등급 ? r.등급 + '등급' : '평가 없음' })),
      el('p', { cls: 'sub', text: '평가연도 ' + plain(r.평가연도) + ' · 정원 ' + capacity(r) }),
      ...flags(r).map((text) => el('p', { cls: 'note', text })),
      discharge ? address : null,
      discharge && map ? el('div', { cls: 'actions' }, map) : null,
      el('details', { cls: 'more' },
        summary,
        discharge ? null : address, discharge ? null : map,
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
    ++comparisonRevision;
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

  function careEvaluationLine(evaluation, area) {
    const score = evaluation?.영역.find(row => row.영역명 === area)?.점수;
    return score == null ? T.dash : number(score, 2) + '점';
  }

  function renderCareEvidence(host, rows, data) {
    const evidence = rows.map(row => data[row.기관코드]);
    const [left, right] = evidence.map(row => row.평가);
    const comparable = left && right && left.평가연도 === right.평가연도 && left.급여종류 === right.급여종류;
    const names = rows.map(row => el('span', { text: row.기관명 }));
    const areas = [...new Set([...(left?.영역 || []), ...(right?.영역 || [])].map(area => area.영역명))];
    const comparableAreas = comparable && areas.length && left.영역.length === areas.length && right.영역.length === areas.length;
    const lowest = evaluation => {
      const value = Math.min(...evaluation.영역.map(area => area.점수));
      return evaluation.영역.filter(area => area.점수 === value).map(area => area.영역명).join(', ') + ' ' + number(value, 2) + '점';
    };
    const benchmark = (row, key) => {
      const value = row.인력기준?.[key];
      return value?.기관수 ? number(value.중앙값, 1) + '명 (' + fmt(value.기관수, 0, '곳') + ')' : T.dash;
    };
    const staff = [
      ['동급 정원 구간', ...evidence.map(row => row.인력기준?.정원구간 || T.dash)],
      ['요양보호사 기준 중앙값', ...evidence.map(row => benchmark(row, '요양보호사당정원'))],
      ['간호인력 기준 중앙값', ...evidence.map(row => benchmark(row, '간호인력당정원'))],
    ];
    const cycle = evaluation => evaluation ? evaluation.평가연도 + '년 정기 · ' + evaluation.급여종류.replace(/^\d+\./, '') : T.dash;
    host.replaceChildren(
      el('h3', { text: '같은 유형·규모의 인력 기준' }),
      compareTable(names, staff, '요양기관 인력 비교군'),
      el('p', { cls: 'note', text: '2026년 6월 등록 자료에서 같은 시설 유형 조합·정원 구간의 기관을 전국 기준으로 비교합니다. 해당 인력 수와 정원을 확인한 기관 수를 괄호에 표시합니다.' }),
      el('h3', { text: '정기평가 영역별 점수' }),
      compareTable(rows.map(row => el('span', { text: row.기관명 })), [
        ['평가 기준', cycle(left), cycle(right)],
        ...(comparable ? areas.map(area => [area.replace(/\s*\(\d{4}\)$/, ''), careEvaluationLine(left, area), careEvaluationLine(right, area)]) : []),
        ...(comparableAreas ? [['가장 낮은 공개 영역', lowest(left), lowest(right)]] : []),
      ], '요양기관 정기평가 영역 비교'),
      el('p', { cls: 'note', text: comparableAreas ? '건보공단의 최신 정기평가에서 같은 연도와 급여종류로 확인된 점수입니다.'
        : '같은 정기평가 연도·급여종류에서 두 곳의 영역 자료가 확인되면 최저 영역을 함께 표시합니다.' }));
  }

  async function openCompare() {
    if (picked.length !== 2) return;
    const revision = ++comparisonRevision;
    const rows = pickedRows();
    const line = (label, value) => [label, ...rows.map(value)];
    const box = $('compare-result');
    const extra = el('div', { cls: 'discharge-guide', live: 'polite' },
      el('p', { cls: 'note', text: '영역 점수와 인력 기준을 불러오는 중입니다.' }));
    box.replaceChildren(
      compareTable(rows.map((r) => el('span', { text: r.기관명 })), [
        line('등급', gradeCell),
        line('평가연도', (r) => plain(r.평가연도)),
        line('등급 이력', (r) => plain(r.이력)),
        line('정원', capacity),
        line('요양보호사 1명당 정원', (r) => number(r.요양보호사당정원, 1)),
        line('간호인력 1명당 정원', (r) => number(r.간호인력당정원, 1)),
      ]),
      el('p', { cls: 'note', text: COPY.CYCLE_NOTE + '. ' + COPY.LTC_HISTORY_NOTE + ' ' + COPY.LTC_RATIO_NOTE }),
      extra);
    if (box.scrollIntoView) box.scrollIntoView({ block: 'nearest' });
    const params = new URLSearchParams({ first: picked[0], second: picked[1] });
    try {
      const evidence = await getJson('/api/ltc-comparison?' + params);
      if (revision === comparisonRevision) renderCareEvidence(extra, rows, evidence);
    } catch (error) {
      if (revision === comparisonRevision) setMsg(extra, messageOf(error), 'warn');
    }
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
        discharge ? pairRow('시군구 대표 지점 직선거리', r.거리_km == null ? T.noData : fmt(r.거리_km, 1, 'km')) : null,
        pairRow('의사 수', plain(r.의사수)),
        pairRow('병상 수', plain(r.병상수))),
      el('div', { cls: 'actions' }, call, way));
    return { row: r, node };
  }

  function renderHospitals(body) {
    let hosp = body.요양병원 || [];
    if (discharge) {
      const district = region.selected();
      const point = { lat: district?.대표위도, lon: district?.대표경도 };
      hosp = hosp.map(row => ({ ...row, 거리_km: straightDistance(point, row) }))
        .sort((a, b) => (a.거리_km ?? Infinity) - (b.거리_km ?? Infinity));
    }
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

  if (discharge && picker.dataset.sido && picker.dataset.sggu) {
    const mine = locationRevision;
    const { sido, sggu } = picker.dataset;
    region.choose(sido, sggu).then(found => {
      if (found && mine === locationRevision) loadSggu(sggu);
    });
  }
}

initParents();
