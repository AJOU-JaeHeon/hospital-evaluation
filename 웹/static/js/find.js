/* 병원 찾기 화면. common.js의 함수를 쓴다.
   고르기(항목 → 장소)와 결과 두 상태다. 좌표와 비교할 병원 두 곳은 화면 메모리에만 둔다. */
'use strict';

const FREQUENT_ITEMS = ['12', '13', '14', '15', '18', '01'];
// 묶음은 화면에서만 쓴다. 여기에 없는 항목코드는 모두 '그 밖'이다.
const ITEM_GROUPS = [
  ['암', ['12', '13', '14', '15']],
  ['심뇌혈관', ['01', '06']],
  ['호흡기', ['16', '17', '18']],
  ['수술·중환자', ['05', '19', '20', '21']],
];

function groupItems(rows) {
  const named = new Set(ITEM_GROUPS.flatMap(group => group[1]));
  return ITEM_GROUPS
    .map(([name, codes]) => [name, rows.filter(r => codes.includes(String(r.항목코드)))])
    .concat([['그 밖', rows.filter(r => !named.has(String(r.항목코드)))]])
    .filter(group => group[1].length);
}

// 전화번호의 첫 번호에서 숫자, +, -만 남긴다. 번호로 볼 수 없으면 null.
function telHref(phone) {
  // 앞의 설명 글자와 지역번호 괄호를 정리한 뒤, 내선·둘째 번호 앞에서 자른다.
  let first = String(phone || '').replace(/^[^0-9+(]+/, '').replace(/^\(([0-9]+)\)\s*/, '$1-')
    .split(/[,~\/;(가-힣a-zA-Z]/)[0].trim();
  const head = first.split(/\s+/)[0];
  if (head.replace(/[^0-9]/g, '').length >= 7) first = head;
  const safe = first.replace(/[^0-9+-]/g, '');
  const digits = safe.replace(/[^0-9]/g, '').length;
  return digits >= 7 && digits <= 15 ? 'tel:' + safe : null;
}

// 외부 지도에는 병원 주소만 넣는다. 좌표, 병원키, 검색 조건은 넣지 않는다.
function mapLink(address) {
  if (!address) return null;
  const link = el('a', { cls: 'btn', href: 'https://map.kakao.com/link/search/' + encodeURIComponent(address), text: '길찾기(카카오맵) ↗' });
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  return link;
}

function hasPoint(row) {
  return row.위도 != null && row.경도 != null && Number.isFinite(Number(row.위도)) && Number.isFinite(Number(row.경도));
}

const MAP_FAILED = '지도를 불러오지 못해 목록으로 보여 줍니다.';

// initFind가 window.renderMap(지도)을 두면 화면 순서대로의 결과와 기준 위치를 넘긴다.
function onResults(rows, origin) {
  if (typeof window.renderMap === 'function') window.renderMap(rows, origin);
}

function initFind() {
  const radiusSel = $('radius');
  const locBtn = $('locate');
  const scopeSel = $('grade-scope');
  const sortBtns = { distance: $('sort-distance'), grade: $('sort-grade') };
  const filters = $('find-filters').dataset;
  const names = new Map();
  const chips = [];
  let item = '';
  let sort = filters.sort === 'grade' ? 'grade' : 'distance';
  let results = [];
  let mode = null; // 'loc' 또는 'sggu'
  let origin = null; // 지도에 넘길 기준. 저장하거나 주소에 담지 않는다
  let seq = 0;
  let picked = []; // 비교할 병원키(최대 두 곳)
  let compareButtons = [];
  let compareRevision = 0;
  let step = 'item';
  let touched = false; // 사용자가 누르기 전(주소로 들어온 첫 화면)에는 초점을 옮기지 않는다
  let locNotice = '';
  let cards = []; // 화면 순서의 { row, node }
  let mapRows = [];
  let mapOrigin = null;
  let mapView = null;
  let mapFailed = typeof createMap !== 'function'; // map.js를 못 받아도 목록은 쓴다
  let view = 'map';
  let selected = null; // 지도에서 고른 병원키

  const viewBtns = { map: $('view-map'), list: $('view-list') };

  // 지도 보기에서는 고른 카드, 비교로 고른 카드, 핀이 없는 병원의 카드만 보인다. 카드 요소는 그대로라 단추의 상태가 남는다.
  function applyView() {
    const usable = !mapFailed && mapRows.some(hasPoint);
    const onMap = usable && view === 'map';
    show($('view-toggle'), usable);
    show($('map-area'), onMap);
    show($('map-missing'), onMap && !mapRows.every(hasPoint));
    show($('map-note'), mapFailed && mapRows.length > 0);
    for (const [key, button] of Object.entries(viewBtns)) button.setAttribute('aria-pressed', String(key === view));
    for (const { row, node } of cards) show(node, !onMap || row.병원키 === selected || picked.includes(row.병원키) || !hasPoint(row));
    if (mapView) mapView.mark(selected, picked);
    if (mapFailed && mapRows.length) $('map-status').textContent = MAP_FAILED;
  }

  function failMap() {
    mapFailed = true;
    if (mapView) mapView.destroy();
    mapView = null;
    applyView();
  }

  function selectPin(key) {
    const index = mapRows.findIndex(r => r.병원키 === key);
    if (index < 0 || !cards[index]) return;
    selected = key;
    applyView();
    $('map-status').textContent = (index + 1) + '. ' + mapRows[index].병원명 + ' 선택. 지도 아래에 보입니다.';
  }

  // 목록 보기에서는 지도를 그리지 않는다(타일 요청이 없다).
  function drawMap() {
    if (!mapFailed && view === 'map' && mapRows.some(hasPoint)) {
      if (!mapView) mapView = createMap($('find-map'), { onSelect: selectPin, onFail: failMap });
      if (!mapView) mapFailed = true;
    }
    if (!mapRows.some(r => r.병원키 === selected && hasPoint(r))) {
      const first = mapRows.find(hasPoint);
      selected = first ? first.병원키 : null;
    }
    applyView(); // 지도 상자가 보여야 크기를 잴 수 있다
    if (mapView && view === 'map' && mapRows.some(hasPoint)) {
      try {
        mapView.show(mapRows, mapOrigin, selected, picked);
      } catch (e) {
        failMap();
      }
    }
  }

  window.renderMap = (rows, from) => {
    mapRows = rows;
    mapOrigin = from;
    drawMap();
  };

  const region = makeRegion(code => {
    if (code) {
      touched = true;
      search('sggu');
      return;
    }
    seq++; // 시도를 바꾸면 앞서 보낸 검색의 답은 버린다
    mode = null;
    setMsg($('loc-msg'), '');
  });

  scopeSel.value = filters.scope === 'all' ? 'all' : 'top';
  const initialRadius = Number(filters.radius);
  if (Number.isFinite(initialRadius) && initialRadius > 0) {
    if (!Array.from(radiusSel.children).some(option => option.value === String(initialRadius))) {
      const option = el('option', { text: initialRadius + 'km' });
      option.value = String(initialRadius);
      radiusSel.append(option);
    }
    radiusSel.value = String(initialRadius);
  }

  function itemName() {
    return names.get(item) || '선택한 항목';
  }

  // next: 'item', 'place', 'results'. 단계가 바뀌면 숨은 단추에 있던 초점을 새 화면으로 옮긴다.
  function showStep(next) {
    const changed = next !== step;
    step = next;
    show($('choose'), step !== 'results');
    show($('step-item'), step === 'item');
    show($('step-place'), step === 'place');
    show($('results'), step === 'results');
    $('change-item').textContent = '‹ ' + itemName() + ' 다시 고르기';
    const target = $({ item: 'item-title', place: 'place-title', results: 'condition' }[step]);
    if (touched && changed && target.focus) target.focus();
  }

  function openRegion(on) {
    show($('region-box'), on);
    $('pick-region').setAttribute('aria-expanded', String(on));
  }

  function chooseItem(code) {
    seq++;
    item = code;
    for (const chip of chips) chip.setAttribute('aria-pressed', String(chip.dataset.code === code));
    show($('asthma-note'), item === '16');
    setMsg($('item-msg'), '');
    setMsg($('loc-msg'), locNotice);
  }

  function itemChip(row) {
    const chip = el('button', { type: 'button', cls: 'btn item-chip', text: row.항목명, on: { click: () => {
      touched = true;
      chooseItem(String(row.항목코드));
      showStep('place');
    } } });
    chip.dataset.code = String(row.항목코드);
    chip.setAttribute('aria-pressed', 'false');
    chips.push(chip);
    return chip;
  }

  function drawItems(rows) {
    for (const row of rows) names.set(String(row.항목코드), row.항목명);
    for (const code of FREQUENT_ITEMS) {
      const row = rows.find(r => String(r.항목코드) === code);
      if (row) $('chips').append(itemChip(row));
    }
    for (const [name, group] of groupItems(rows)) {
      $('all-items').append(el('div', { cls: 'item-group' }, el('h3', { text: name }),
        el('div', { cls: 'chip-row' }, ...group.map(itemChip))));
    }
  }

  setMsg($('item-msg'), T.loading, 'loading');
  getJson('/api/items')
    .then(async (rows) => {
      if (!rows.length) {
        setMsg($('item-msg'), T.noItem, 'empty');
        return;
      }
      setMsg($('item-msg'), '');
      drawItems(rows);
      if (filters.origin === 'loc') locNotice = '내 위치로를 눌러 거리를 확인하세요. 지역을 직접 고를 수도 있습니다.';
      const known = names.has(filters.item);
      if (known) {
        chooseItem(filters.item);
        showStep('place');
      } else if (filters.sido || filters.origin === 'loc' || filters.sort) {
        setMsg($('item-msg'), '평가항목을 고르세요');
      }
      if (!filters.sido) return;
      const mine = seq;
      const chosen = await region.choose(filters.sido, filters.sggu || '');
      if (mine !== seq) return;
      openRegion(true);
      if (chosen && filters.sggu && known) search('sggu');
    })
    .catch((e) => setMsg($('item-msg'), messageOf(e), 'warn'));

  function selectedText(select) {
    return Array.from(select.children).find(option => option.value === select.value)?.textContent || '';
  }

  function showCondition(kind) {
    const place = kind === 'loc' ? '내 위치' : regionLabel(selectedText($('sido')), selectedText($('sggu')));
    $('condition').textContent = '‹ ' + itemName() + ' · ' + place + ' ✎';
  }

  function resetResults() {
    results = [];
    picked = [];
    compareButtons = [];
    clear($('list'));
    cards = [];
    mapRows = [];
    mapOrigin = null;
    selected = null;
    $('map-status').textContent = '';
    applyView();
    show($('results-note'), false);
    show($('score-note'), false);
    show($('basis-box'), false);
    show($('sort-controls'), false);
    setMsg($('far-msg'), '');
    updateCompare();
  }

  function paintCompare() {
    for (const button of compareButtons) {
      const on = picked.includes(button.dataset.hospital);
      button.textContent = on ? '비교 선택됨' : '비교';
      button.setAttribute('aria-pressed', String(on));
      button.setAttribute('aria-label', on ? '비교 선택됨: ' + button.dataset.name + ' (누르면 빠집니다)' : '비교: ' + button.dataset.name);
      button.disabled = !on && picked.length === 2;
    }
  }

  // 고른 곳이 바뀌면 이미 그린 비교 표는 지운다.
  function updateCompare() {
    compareRevision++;
    clear($('compare-result'));
    show($('compare-bar'), picked.length === 2);
    paintCompare();
    applyView();
  }

  function compareButton(row) {
    const button = el('button', { type: 'button', cls: 'btn compare-toggle', on: { click: () => {
      if (picked.includes(row.병원키)) picked = picked.filter(key => key !== row.병원키);
      else if (picked.length < 2) picked.push(row.병원키);
      if (hasPoint(row)) selected = row.병원키; // 누른 카드는 계속 보인다
      updateCompare();
    } } });
    button.dataset.hospital = row.병원키;
    button.dataset.name = row.병원명;
    compareButtons.push(button);
    return button;
  }

  async function openCompare() {
    if (picked.length !== 2) return;
    const mine = ++compareRevision;
    const box = $('compare-result');
    const rows = picked.map(key => results.find(r => r.병원키 === key));
    const code = item;
    const name = itemName();
    const basis = mode === 'loc' ? '내 위치에서 잰 직선거리입니다.' : '고른 시군구의 대표 위치에서 잰 직선거리입니다.';
    box.replaceChildren(el('p', { cls: 'msg loading', text: T.loading }));
    try {
      const details = await Promise.all(rows.map(r => getJson('/api/hospitals/' + encodeURIComponent(r.병원키))));
      if (mine !== compareRevision) return;
      const table = el('div');
      renderCompare(table, details,
        details.map(d => (d.평가 || []).find(row => row.항목코드 === code)),
        rows.map(r => r.거리_km ?? null), name);
      box.replaceChildren(el('p', { cls: 'note', text: basis }), table);
      if (box.scrollIntoView) box.scrollIntoView({ block: 'nearest' });
    } catch (e) {
      if (mine === compareRevision) box.replaceChildren(el('p', { cls: 'msg warn', text: messageOf(e) }));
    }
  }

  function card(r, number) {
    const facts = [];
    if (r.필요과목_전체 > 0) facts.push(pairRow('필요 전문의', r.필요과목_충족 + '/' + r.필요과목_전체));
    if (r.필요장비_전체 > 0) facts.push(pairRow('필요 장비', r.필요장비_충족 + '/' + r.필요장비_전체));
    if (r.축소점수 != null) facts.push(pairRow('품질 점수', fmt(r.축소점수)));
    const tel = telHref(r.전화번호);
    const favorite = candidateFavorite(r);
    favorite.className = 'actions candidate-actions result-actions';
    favorite.prepend(...[
      tel ? el('a', { cls: 'btn', href: tel, text: '전화' }) : null,
      mapLink(r.주소),
      compareButton(r),
    ].filter(Boolean));
    return el(
      'li',
      { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('span', { cls: 'result-number', text: number }),
        el('a', { cls: 'name', href: hospitalHref(r.병원키), text: r.병원명 }),
        el('span', { cls: 'badge', text: fmt(r.거리_km, 1, 'km') })),
      el('div', { cls: 'listing-classification' },
        el('span', { cls: 'sub', text: r.종별명 }),
        el('span', { cls: 'grade-chip', text: '공식 평가 ' + (gradeText(r) || (item === '16' ? '양호' : '1등급')) })),
      r.숨은우수여부 ? hiddenReason(r) : null,
      el('details', { cls: 'more' },
        el('summary', { text: '더 보기' }),
        el('p', { cls: 'addr', text: r.주소 }),
        facts.length ? el('dl', { cls: 'facts' }, ...facts) : null),
      favorite
    );
  }

  function renderRows(rows, kind) {
    const list = $('list');
    clear(list);
    compareButtons = [];
    show($('results-note'), false);
    show($('score-note'), false);
    show($('basis-box'), false);
    show($('sort-controls'), rows.length > 0);
    for (const [key, button] of Object.entries(sortBtns)) button.setAttribute('aria-pressed', String(key === sort));
    const ordered = orderedCandidates(rows, sort);
    cards = [];
    if (!rows.length) {
      onResults(ordered, origin);
      const message = scopeSel.value === 'all' ? '이 조건에 맞는 공개 평가 결과가 없습니다.' : COPY.NO_RESULT;
      setMsg($('results-msg'), message, 'empty');
      return;
    }
    const category = scopeSel.value === 'all' ? '공개 평가 병원' : (item === '16' ? '천식 평가 기준에 맞는 병원' : '1등급 병원');
    const basis = sort === 'grade' ? '같은 후보를 공식 평가순으로 표시합니다. 같은 결과는 거리순입니다.' : '거리순으로 표시합니다.';
    setMsg($('results-msg'), category + ' ' + rows.length + '곳(최대 20곳). ' + basis);
    cards = ordered.map((row, i) => ({ row, node: card(row, i + 1) }));
    list.append(...cards.map(c => c.node));
    onResults(ordered, origin); // 카드를 그린 뒤에 지도가 보일 카드를 정한다
    paintCompare(); // 정렬만 바꿀 때는 고른 두 곳과 비교 표를 그대로 둔다
    const base = kind === 'loc' ? '거리는 내 위치에서 잰 직선거리입니다.' : '거리는 고른 시군구의 대표 위치에서 잰 직선거리이고, 이웃 시군구의 병원도 들어 있을 수 있습니다.';
    const hasCriteria = rows.some(r => r.필요과목_전체 > 0 || r.필요장비_전체 > 0);
    const criteriaNote = hasCriteria
      ? ' 필요 전문의·장비는 이 프로젝트에 비교 기준이 있는 경우 갖춘 수/전체로 표시합니다.'
      : ' 이 평가항목은 프로젝트에 전문의·장비 비교 기준이 등록되어 있지 않습니다. 기관별 자료는 병원 상세에서 확인할 수 있습니다.';
    $('results-note').textContent = base + criteriaNote;
    show($('results-note'), true);
    show($('score-note'), true);
    show($('basis-box'), true);
  }

  // 위치를 못 쓰면 장소 고르기로 돌아가 지역 고르기를 편다.
  async function search(kind) {
    const mine = ++seq;
    const code = item;
    const radius = radiusSel.value === '' ? null : Number(radiusSel.value);
    const scope = scopeSel.value;
    resetResults();
    setMsg($('results-msg'), '');
    setMsg($('loc-msg'), '');
    mode = kind;
    origin = null;
    locNotice = '';
    if (!code) {
      showStep('item');
      setMsg($('item-msg'), '질환·평가항목을 먼저 고르세요.');
      return;
    }
    if (kind === 'sggu' && !$('sggu').value) {
      mode = null;
      showStep('place');
      openRegion(true);
      setMsg($('loc-msg'), T.pickSggu);
      return;
    }
    try {
      let rows;
      if (kind === 'loc') {
        let pos;
        locBtn.disabled = true;
        setMsg($('loc-msg'), T.geoWait, 'loading');
        setMsg($('results-msg'), T.geoWait, 'loading');
        try {
          pos = await getPosition();
        } catch (err) {
          if (mine === seq) {
            mode = null;
            showStep('place');
            openRegion(true);
            setMsg($('loc-msg'), geoMessage(err));
            setMsg($('results-msg'), '');
          }
          return;
        } finally {
          locBtn.disabled = false;
        }
        if (mine !== seq) return;
        setMsg($('loc-msg'), '');
        showCondition(kind);
        showStep('results');
        setMsg($('results-msg'), T.loading, 'loading');
        origin = { kind, lat: pos.lat, lon: pos.lon };
        rows = await postJson('/api/near', { '항목코드': code, lat: pos.lat, lon: pos.lon, '반경_km': radius, '범위': scope }, headers => {
          const distance = Number(headers.get('X-Nearest-Hospital-Km'));
          if (mine === seq && distance >= 50) {
            setMsg($('far-msg'), fill(COPY.LOCATION_FAR, { '거리': distance.toFixed(1) }), 'warn');
          }
        });
      } else {
        origin = { kind };
        showCondition(kind);
        showStep('results');
        setMsg($('results-msg'), T.loading, 'loading');
        rows = await getJson(candidatePath($('sggu').value, code, scope, radius));
      }
      if (mine !== seq) return;
      results = rows;
      rememberSearch(code, kind === 'sggu' ? $('sido').value : '', kind === 'sggu' ? $('sggu').value : '');
      renderRows(rows, kind);
    } catch (e) {
      if (mine === seq) setMsg($('results-msg'), messageOf(e), 'warn');
    }
  }

  function backToItems() {
    touched = true;
    seq++;
    mode = null;
    origin = null;
    resetResults();
    setMsg($('loc-msg'), '');
    showStep('item');
  }

  locBtn.addEventListener('click', () => { touched = true; return search('loc'); });
  $('pick-region').addEventListener('click', () => openRegion(true));
  $('region-go').addEventListener('click', () => { touched = true; return search('sggu'); });
  $('condition').addEventListener('click', backToItems);
  $('change-item').addEventListener('click', backToItems);
  $('compare-open').addEventListener('click', openCompare);
  for (const [key, button] of Object.entries(viewBtns)) {
    button.addEventListener('click', () => {
      view = key;
      drawMap();
    });
  }
  const again = () => {
    if (mode) search(mode);
  };
  radiusSel.addEventListener('change', again);
  scopeSel.addEventListener('change', again);
  for (const [key, button] of Object.entries(sortBtns)) {
    button.addEventListener('click', () => {
      sort = key;
      if (results.length) renderRows(results, mode);
    });
  }
}

initFind();
