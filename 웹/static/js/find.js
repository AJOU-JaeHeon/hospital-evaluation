/* 병원 찾기 화면. common.js의 함수를 쓴다.
   고르기(항목 → 장소)와 결과 두 상태다. 좌표와 비교할 병원 두 곳은 화면 메모리에만 둔다. */
'use strict';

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
  let selectedItems = [];
  let multiMode = false;
  let matchCriteria = [];
  let sort = filters.sort === 'grade' ? 'grade' : 'distance';
  let results = [];
  let searched = null; // 지금 결과를 만든 검색 조건(좌표 없음)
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
    if (mapFailed && mapRows.length) $('map-status').textContent = COPY.MAP_FAILED;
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
    $('map-status').textContent = (index + 1) + '. ' + mapRows[index].병원명 + ' 선택. 결과 카드에 보입니다.';
  }

  // 목록 보기에서는 지도를 그리지 않는다(타일 요청이 없다).
  function drawMap() {
    if (!mapFailed && view === 'map' && mapRows.some(hasPoint)) {
      if (!mapView) mapView = createMap($('find-map'), { onSelect: selectPin, onFail: failMap });
      if (!mapView) mapFailed = true;
    }
    if (!mapRows.some(r => r.병원키 === selected && hasPoint(r))) {
      // 평가순이어도 처음에는 가장 가까운 곳을 고른다. 지도 처음 범위 안에 있어야 한다.
      const first = mapRows.filter(hasPoint).sort((a, b) => (a.거리_km ?? Number.MAX_VALUE) - (b.거리_km ?? Number.MAX_VALUE))[0];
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
    return selectedItems.map(code => names.get(code)).join(' · ') || '선택한 항목';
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

  function updateItemSelection(codes) {
    seq++;
    selectedItems = codes;
    item = codes[0] || '';
    for (const chip of chips) chip.setAttribute('aria-pressed', String(codes.includes(chip.dataset.code)));
    show($('asthma-note'), codes.length === 1 && item === '16');
    setMsg($('item-msg'), '');
    setMsg($('loc-msg'), locNotice);
    $('match-selection').textContent = codes.length ? codes.length + '개 선택 · ' + itemName() : '선택한 항목 없음';
    $('match-next').disabled = codes.length < 2;
  }

  function setMultiMode(on) {
    multiMode = on;
    $('match-mode').setAttribute('aria-pressed', String(on));
    show($('match-help'), on);
    show($('match-controls'), on);
    updateItemSelection(on ? selectedItems : []);
  }

  function continueToPlace() {
    if (multiMode && selectedItems.length < 2) return;
    if (multiMode) view = 'list';
    showStep('place');
  }

  function itemChip(row) {
    const chip = el('button', { type: 'button', cls: 'btn item-chip', text: row.항목명, on: { click: () => {
      touched = true;
      const code = String(row.항목코드);
      if (!multiMode) {
        updateItemSelection([code]);
        continueToPlace();
      } else if (selectedItems.includes(code)) {
        updateItemSelection(selectedItems.filter(c => c !== code));
      } else if (selectedItems.length < 5) {
        updateItemSelection([...selectedItems, code]);
      } else {
        setMsg($('item-msg'), '평가항목은 최대 5개까지 고를 수 있어요.', 'warn');
      }
    } } });
    chip.dataset.code = String(row.항목코드);
    chip.setAttribute('aria-pressed', 'false');
    chips.push(chip);
    return chip;
  }

  function drawItems(rows) {
    for (const row of rows) names.set(String(row.항목코드), row.항목명);
    for (const row of featuredItems(rows)) $('chips').append(itemChip(row));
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
      show($('match-picker'), rows.length > 1);
      if (filters.origin === 'loc') locNotice = '내 위치로를 눌러 거리를 확인하세요. 지역을 직접 고를 수도 있습니다.';
      const restored = filters.items ? filters.items.split(',') : [filters.item];
      const known = (!filters.items || restored.length >= 2) && restored.length <= 5 &&
        new Set(restored).size === restored.length && restored.every(code => names.has(code));
      if (known) {
        setMultiMode(restored.length > 1);
        updateItemSelection(restored);
        continueToPlace();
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
    show($('grade-scope-field'), !multiMode);
  }

  function resetResults() {
    results = [];
    matchCriteria = [];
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
    show($('match-sources'), false);
    clear($('match-sources'));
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
    const name = names.get(code);
    const match = matchCriteria.length ? { criteria: matchCriteria, rows } : null;
    const basis = mode === 'loc' ? '내 위치에서 잰 직선거리입니다.' : '고른 시군구의 대표 위치에서 잰 직선거리입니다.';
    box.replaceChildren(el('p', { cls: 'msg loading', text: T.loading }));
    try {
      const details = await Promise.all(rows.map(r => getJson('/api/hospitals/' + encodeURIComponent(r.병원키))));
      if (mine !== compareRevision) return;
      const table = el('div');
      renderCompare(table, details,
        details.map(d => (d.평가 || []).find(row => row.항목코드 === code)),
        rows.map(r => r.거리_km ?? null), {
          itemName: match ? '' : name, itemCode: code, match, publicDistrict: mode === 'sggu' ? region.selected() : null,
        });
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
    const call = tel ? el('a', { cls: 'btn', href: tel, text: '전화' }) : null;
    if (call) call.setAttribute('aria-label', '전화: ' + r.병원명);
    const way = mapLink(r.주소, r.병원명);
    const favorite = candidateFavorite(r);
    favorite.className = 'actions candidate-actions result-actions';
    favorite.prepend(...[call, way, compareButton(r)].filter(Boolean));
    const isMatch = matchCriteria.length > 0;
    const label = isMatch ? r.충족수 + '/' + matchCriteria.length + '개 조건 충족'
      : '공식 평가 ' + (gradeText(r) || (item === '16' ? '양호' : '1등급'));
    const assessments = isMatch ? el('dl', { cls: 'facts match-evaluations' }, ...matchCriteria.map(criterion => {
      const result = r.평가[criterion.항목코드];
      const period = matchAssessmentPeriod(result);
      return el('div', { cls: 'pair' }, el('dt', { text: criterion.항목명 }),
        el('dd', {}, el('span', { text: matchAssessmentText(result) }),
          period ? el('small', { cls: 'match-period', text: period }) : null));
    })) : null;
    return el(
      'li',
      { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('span', { cls: 'result-number', text: number }),
        hospitalNameLink(r.병원키, r.병원명),
        el('span', { cls: 'badge', text: fmt(r.거리_km, 1, 'km') })),
      el('div', { cls: 'listing-classification' },
        el('span', { cls: 'sub', text: r.종별명 }),
        el('span', { cls: 'grade-chip', text: label }),
        isMatch && r.선택지역 ? el('span', { cls: 'sub', text: '선택한 시군구' }) : null),
      assessments,
      r.숨은우수여부 ? hiddenReason(r) : null,
      isMatch ? el('p', { cls: 'addr', text: r.주소 }) : el('details', { cls: 'more' },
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
    const isMatch = matchCriteria.length > 0;
    show($('sort-controls'), !isMatch && rows.length > 0);
    for (const [key, button] of Object.entries(sortBtns)) button.setAttribute('aria-pressed', String(key === sort));
    const ordered = isMatch ? rows : orderedCandidates(rows, sort);
    cards = [];
    if (isMatch) {
      $('match-sources').replaceChildren(...matchCriteria.map(item => el('li', {},
        hiraDisclosureLink(item.항목명 + ' 심평원 기준', item.출처),
        item.대상안내 ? el('span', { text: ' · ' + item.대상안내 }) : null)));
      $('results-note').textContent = '항목마다 평가 대상과 시기가 다릅니다. 모든 조건을 충족한 곳을 먼저 표시하고, 처음 고른 항목이 확인된 후보와 다른 후보도 함께 보여 줍니다. 실제 진료·협진 가능 여부는 병원에 확인하세요.';
      show($('match-sources'), true);
      show($('results-note'), true);
      show($('basis-box'), true);
    }
    if (!rows.length) {
      onResults(ordered, origin);
      const message = isMatch ? '이 검색 범위에 선택한 항목의 공개 평가가 확인된 병원이 없습니다. 반경이나 지역을 바꿔 보세요.'
        : scopeSel.value === 'all' ? '이 조건에 맞는 공개 평가 결과가 없습니다.' : COPY.NO_RESULT;
      setMsg($('results-msg'), message, 'empty');
      return;
    }
    const category = scopeSel.value === 'all' ? '공개 평가 병원' : (item === '16' ? '천식 평가 기준에 맞는 병원' : '1등급 병원');
    const basis = sort === 'grade' ? '같은 후보를 공식 평가순으로 표시합니다. 같은 결과는 거리순입니다.' : '거리순으로 표시합니다.';
    if (isMatch) {
      const full = rows.filter(row => row.충족수 === matchCriteria.length).length;
      const summary = full ? '모든 조건 충족 ' + full + '곳' : '모든 조건을 충족한 병원이 표시 범위에 없습니다';
      const other = rows.length - full;
      setMsg($('results-msg'), summary + (other ? ' · 일부 충족 또는 확인 필요 ' + other + '곳' : '') + ' (최대 20곳).');
    } else {
      setMsg($('results-msg'), category + ' ' + rows.length + '곳(최대 20곳). ' + basis);
    }
    cards = ordered.map((row, i) => ({ row, node: card(row, i + 1) }));
    list.append(...cards.map(c => c.node));
    onResults(ordered, origin); // 카드를 그린 뒤에 지도가 보일 카드를 정한다
    paintCompare(); // 정렬만 바꿀 때는 고른 두 곳과 비교 표를 그대로 둔다
    const base = kind === 'loc' ? '거리는 내 위치에서 잰 직선거리입니다.' : '거리는 고른 시군구의 대표 위치에서 잰 직선거리이며, 고른 시군구 밖 병원도 들어 있을 수 있습니다.';
    if (isMatch) {
      $('results-note').textContent += ' ' + base;
      return;
    }
    const hasCriteria = rows.some(r => r.필요과목_전체 > 0 || r.필요장비_전체 > 0);
    const criteriaNote = hasCriteria
      ? ' 필요 전문의·장비는 이 프로젝트에 비교 기준이 있는 경우 갖춘 수/전체로 표시합니다.'
      : ' 이 평가항목은 프로젝트에 전문의·장비 비교 기준이 등록되어 있지 않습니다. 기관별 자료는 병원 상세에서 확인할 수 있습니다.';
    $('results-note').textContent = base + criteriaNote;
    show($('results-note'), true);
    show($('score-note'), true);
    show($('basis-box'), true);
  }

  // 상세에서 뒤로 올 때 같은 결과가 나오게 남긴다.
  function remember() {
    rememberSearch(searched.code, searched.sido, searched.sggu, {
      scope: searched.scope, radius: searched.radius, sort,
      ...(searched.codes.length > 1 ? { items: searched.codes } : {}),
    });
  }

  // 위치를 못 쓰면 장소 고르기로 돌아가 지역 고르기를 편다.
  async function search(kind) {
    const mine = ++seq;
    const code = item;
    const codes = selectedItems;
    const requestMatches = codes.length > 1 ? { '항목코드': codes } : null;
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
      let data;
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
            setMsg($('loc-msg'), geoMessage(err), 'warn');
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
        data = requestMatches ? await postJson('/api/hospital-matches', { ...requestMatches, lat: pos.lat, lon: pos.lon, '반경_km': radius })
          : await postJson('/api/near', { '항목코드': code, lat: pos.lat, lon: pos.lon, '반경_km': radius, '범위': scope }, headers => {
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
        data = requestMatches ? await postJson('/api/hospital-matches', { ...requestMatches, '시군구코드': $('sggu').value, '반경_km': radius })
          : await getJson(candidatePath($('sggu').value, code, scope, radius));
      }
      if (mine !== seq) return;
      matchCriteria = requestMatches ? data.평가항목 : [];
      results = requestMatches ? data.후보 : data;
      searched = { code, codes, sido: kind === 'sggu' ? $('sido').value : '', sggu: kind === 'sggu' ? $('sggu').value : '',
        scope, radius: radius === null ? '' : String(radius) };
      remember();
      renderRows(results, kind);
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
  $('match-mode').addEventListener('click', () => setMultiMode(!multiMode));
  $('match-next').addEventListener('click', () => { touched = true; continueToPlace(); });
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
      if (results.length) {
        remember();
        renderRows(results, mode);
      }
    });
  }
}

initFind();
