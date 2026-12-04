/* 병원 찾기 화면. common.js의 함수를 쓴다. */
'use strict';

function initFind() {
  const itemSel = $('item');
  const radiusSel = $('radius');
  const locBtn = $('locate');
  const scopeSel = $('grade-scope');
  const sortBtns = { distance: $('sort-distance'), grade: $('sort-grade') };
  const filters = $('find-filters').dataset;
  let sort = filters.sort === 'grade' ? 'grade' : 'distance';
  let results = [];
  let mode = null; // 'loc' 또는 'sggu'. 위치 좌표는 기억하지 않는다
  let seq = 0;

  const region = makeRegion(() => search('sggu'));

  scopeSel.value = scopeSel.dataset.scope === 'all' ? 'all' : 'top';
  const initialRadius = Number(filters.radius);
  if (Number.isFinite(initialRadius) && initialRadius > 0) {
    if (!Array.from(radiusSel.children).some(option => option.value === String(initialRadius))) {
      const option = el('option', { text: initialRadius + 'km' });
      option.value = String(initialRadius);
      radiusSel.append(option);
    }
    radiusSel.value = String(initialRadius);
  }

  getJson('/api/items')
    .then(async (rows) => {
      if (!rows.length) {
        setMsg($('results-msg'), T.noItem, 'empty');
        return;
      }
      setItems(itemSel, rows);
      if (rows.some(r => String(r.항목코드) === itemSel.dataset.item)) {
        itemSel.value = itemSel.dataset.item;
      } else if (filters.sido || filters.origin === 'loc' || filters.sort) {
        const option = el('option', { text: '평가항목을 고르세요' });
        option.value = '';
        itemSel.prepend(option);
        itemSel.value = '';
      }
      showAsthmaNote();
      if (!seq && filters.sido && await region.choose(filters.sido, filters.sggu || '') && filters.sggu && itemSel.value && !seq) {
        search('sggu');
      }
      if (filters.origin === 'loc' && !seq) {
        setMsg($('results-msg'), '내 위치로 찾기를 눌러 거리를 확인하세요. 지역을 직접 고를 수도 있습니다.');
      }
    })
    .catch((e) => setMsg($('results-msg'), messageOf(e), 'warn'));

  function showAsthmaNote() {
    show($('asthma-note'), itemSel.value === '16');
  }

  function renderRows(rows, kind, item) {
    const list = $('list');
    clear(list);
    show($('results-note'), false);
    show($('score-note'), false);
    show($('sort-controls'), rows.length > 0);
    for (const [key, button] of Object.entries(sortBtns)) button.setAttribute('aria-pressed', String(key === sort));
    if (!rows.length) {
      const message = scopeSel.value === 'all' ? '이 조건에 맞는 공개 평가 결과가 없습니다.' : COPY.NO_RESULT;
      setMsg($('results-msg'), message, 'empty');
      return;
    }
    const category = scopeSel.value === 'all' ? '공개 평가 병원' : (item === '16' ? '천식 평가 기준에 맞는 병원' : '1등급 병원');
    const basis = sort === 'grade' ? '같은 후보를 공식 평가순으로 표시합니다. 같은 결과는 거리순입니다.' : '거리순으로 표시합니다.';
    setMsg($('results-msg'), category + ' ' + rows.length + '곳(최대 20곳). ' + basis);
    const itemName = Array.from(itemSel.children).find(option => option.value === item)?.textContent || '선택한 항목';
    for (const r of orderedCandidates(rows, sort)) {
      const facts = [];
      if (r.필요과목_전체 > 0) facts.push(pairRow('필요 전문의', r.필요과목_충족 + '/' + r.필요과목_전체));
      if (r.필요장비_전체 > 0) facts.push(pairRow('필요 장비', r.필요장비_충족 + '/' + r.필요장비_전체));
      if (r.축소점수 != null) facts.push(pairRow('품질 점수', fmt(r.축소점수)));
      list.append(
        el(
          'li',
          { cls: 'card listing' },
          el('div', { cls: 'row' },
            el('a', { cls: 'name', href: hospitalHref(r.병원키), text: r.병원명 }),
            el('span', { cls: 'badge', text: fmt(r.거리_km, 1, 'km') })),
          el('div', { cls: 'listing-classification' },
            el('span', { cls: 'sub', text: r.종별명 }),
            el('span', { cls: 'grade-chip', text: '공식 평가 ' + (gradeText(r) || (item === '16' ? '양호' : '1등급')) })),
          el('p', { cls: 'match-reason', text: itemName + ' 공개 평가 · 기준 위치에서 ' + fmt(r.거리_km, 1, 'km') }),
          el('p', { cls: 'addr', text: r.주소 }),
          facts.length ? el('dl', { cls: 'facts' }, ...facts) : null,
          r.숨은우수여부 ? hiddenReason(r) : null,
          candidateFavorite(r)
        )
      );
    }
    const base = kind === 'loc' ? '거리는 내 위치에서 잰 직선거리입니다.' : '거리는 고른 시군구의 대표 위치에서 잰 직선거리이고, 이웃 시군구의 병원도 들어 있을 수 있습니다.';
    const hasCriteria = rows.some(r => r.필요과목_전체 > 0 || r.필요장비_전체 > 0);
    const criteriaNote = hasCriteria
      ? ' 필요 전문의·장비는 이 프로젝트에 비교 기준이 있는 경우 갖춘 수/전체로 표시합니다.'
      : ' 이 평가항목은 프로젝트에 전문의·장비 비교 기준이 등록되어 있지 않습니다. 기관별 자료는 병원 상세에서 확인할 수 있습니다.';
    $('results-note').textContent = base + criteriaNote;
    show($('results-note'), true);
    show($('score-note'), true);
  }

  async function search(kind) {
    const mine = ++seq;
    const item = itemSel.value;
    const radius = radiusSel.value === '' ? null : Number(radiusSel.value);
    const scope = scopeSel.value;
    results = [];
    clear($('list'));
    setMsg($('loc-msg'), '');
    show($('results-note'), false);
    show($('score-note'), false);
    show($('sort-controls'), false);
    mode = kind;
    if (!item) {
      setMsg($('results-msg'), '질환·평가항목을 먼저 고르세요.');
      return;
    }
    setMsg($('results-msg'), T.loading, 'loading');
    try {
      let rows;
      if (kind === 'loc') {
        let pos;
        locBtn.disabled = true;
        setMsg($('loc-msg'), T.geoWait, 'loading');
        try {
          pos = await getPosition();
        } catch (err) {
          if (mine === seq) {
            mode = null;
            setMsg($('loc-msg'), geoMessage(err));
            setMsg($('results-msg'), '');
          }
          return;
        } finally {
          locBtn.disabled = false;
        }
        if (mine !== seq) return;
        setMsg($('loc-msg'), '');
        rows = await postJson('/api/near', { '항목코드': item, lat: pos.lat, lon: pos.lon, '반경_km': radius, '범위': scope }, headers => {
          const distance = Number(headers.get('X-Nearest-Hospital-Km'));
          if (mine === seq && distance >= 50) {
            setMsg($('loc-msg'), fill(COPY.LOCATION_FAR, { '거리': distance.toFixed(1) }), 'warn');
          }
        });
      } else {
        const code = $('sggu').value;
        if (!code) {
          setMsg($('results-msg'), T.pickSggu);
          return;
        }
        rows = await getJson(candidatePath(code, item, scope, radius));
      }
      if (mine !== seq) return;
      results = rows;
      rememberSearch(item, kind === 'sggu' ? $('sido').value : '', kind === 'sggu' ? $('sggu').value : '');
      renderRows(rows, kind, item);
    } catch (e) {
      if (mine === seq) setMsg($('results-msg'), messageOf(e), 'warn');
    }
  }

  locBtn.addEventListener('click', () => search('loc'));
  const again = () => {
    showAsthmaNote();
    if (mode) search(mode);
    else if ($('sggu').value) search('sggu');
  };
  itemSel.addEventListener('change', again);
  radiusSel.addEventListener('change', again);
  scopeSel.addEventListener('change', again);
  for (const [key, button] of Object.entries(sortBtns)) {
    button.addEventListener('click', () => {
      sort = key;
      if (results.length) renderRows(results, mode, itemSel.value);
    });
  }
}

initFind();
