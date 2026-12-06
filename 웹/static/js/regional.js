/* 지역 의료·돌봄 비교. 전국 자료는 평가항목을 바꿀 때 읽고, 시도별 분류는 화면에서 한다. */
'use strict';

function regionalDistrictCard(row, item) {
  const name = regionLabel(row.시도명, row.시군구명);
  const district = new URLSearchParams({ sido: row.시도코드, sggu: row.시군구코드 });
  const care = el('a', { cls: 'btn', href: COPY.DISCHARGE_PATH + '&' + district, text: '돌봄 찾기' });
  care.setAttribute('aria-label', name + ' 퇴원 후 돌봄 찾기');
  const distance = row.거리_km == null ? row.거리안내 : fmt(row.거리_km, 1, ' km');
  const supply = row.고령천명당정원 == null ? row.정원안내 : fmt(row.고령천명당정원, 1, '명');
  const hospital = row.가까운병원키 ? hospitalNameLink(row.가까운병원키, row.가까운병원명) : null;
  const location = hospital ? regionLabel(row.병원시도명, row.병원시군구명) : '';
  const capacity = row.입소정원 == null ? '' : '입소 정원 ' + fmt(row.입소정원, 0, '명');
  const population = row.고령인구수 == null ? '' : '고령 인구 ' + fmt(row.고령인구수, 0, '명');
  const supplyDetail = [capacity, population].filter(Boolean).join(' · ');
  return el('li', { cls: 'card regional-row' },
    el('div', { cls: 'regional-row-head' }, el('h3', { text: name }), care),
    el('dl', { cls: 'regional-metrics' },
      el('div', {}, el('dt', { text: '가장 가까운 1등급 병원' }),
        el('dd', { cls: 'regional-value', text: distance }),
        hospital ? el('dd', {}, hospital) : null,
        location ? el('dd', { cls: 'note', text: location }) : null),
      el('div', {}, el('dt', { text: '고령 인구 1천 명당 요양원 정원' }),
        el('dd', { cls: 'regional-value', text: supply }),
        supplyDetail ? el('dd', { cls: 'note', text: supplyDetail }) : null)),
    item === '01' ? strokeResources(row.시군구코드) : null);
}

function strokeResources(district) {
  const out = el('div', { live: 'polite' });
  const panel = el('details', { cls: 'method-note' }, el('summary', { text: '관내 병원의 뇌졸중 참고 자원' }), out);
  let loading = false;
  let rendered = false;
  panel.addEventListener('toggle', async () => {
    if (!panel.open || loading || rendered) return;
    loading = true;
    setMsg(out, T.loading, 'loading');
    try {
      const body = await getJson('/api/sggu/' + encodeURIComponent(district) + '/stroke-resources');
      const institutions = body.병원;
      setMsg(out, '');
      out.replaceChildren(
        el('p', { cls: 'note', text: institutions.length ? '상급종합·종합병원·병원 ' + body.병원수 + '곳 중 이름순 ' + institutions.length + '곳' : '이 지역에 공개된 병원급 기관이 없습니다.' }),
        ...(institutions.length ? [resourceSource()] : []),
        ...institutions.map(hospital => el('div', { cls: 'facility-block' },
          el('h4', {}, hospitalNameLink(hospital.병원키, hospital.병원명)),
          el('p', { cls: 'note', text: '공식 평가 · ' + (gradeText(hospital) || '자료 미확인') }),
          el('dl', { cls: 'facts' }, ...hospital.자원.map(row =>
            pairRow(row.이름 + (row.종류 === '전문의' ? ' 전문의' : '') + ' · ' + row.근거, resourceCell(row)))))));
      rendered = true;
    } catch (error) {
      setMsg(out, messageOf(error), 'warn');
    } finally {
      loading = false;
    }
  });
  return panel;
}

async function initRegionalCare() {
  const filters = $('regional-filters').dataset;
  const region = $('regional-sido');
  const item = $('regional-item');
  const status = $('regional-status');
  const summary = $('regional-summary');
  const list = $('regional-list');
  const more = $('regional-more');
  const groupButtons = new Map(['all', 'near-low', 'near-high', 'far-low', 'far-high', 'unknown']
    .map(key => [key, $('regional-' + key)]));
  const pageSize = 20;
  let limit = pageSize;
  let latest = 0;
  let data = null;
  let group = 'all';
  let areas;
  let assessments;
  try {
    [areas, assessments] = await Promise.all([getJson('/api/sido'), getJson('/api/items')]);
  } catch (error) {
    setMsg(status, messageOf(error), 'warn');
    return;
  }
  const eligible = assessments.filter(row => filters.items.split(',').includes(row.항목코드));
  setOptions(region, areas.map(row => [row.시도코드, row.시도명]), '전국');
  setOptions(item, eligible.map(row => [row.항목코드, row.항목명]), '평가항목을 고르세요');
  if (!eligible.length) {
    setMsg(status, '공개 등급을 확인할 수 있는 급성기 평가항목이 없습니다.', 'empty');
    return;
  }
  region.value = areas.some(row => row.시도코드 === filters.sido) ? filters.sido : '';
  item.value = eligible.some(row => row.항목코드 === filters.item) ? filters.item : eligible[0].항목코드;
  region.disabled = item.disabled = false;
  const flowPanel = $('outpatient-flow');
  let flow = null;
  let flowLoading = false;

  function renderOutpatient() {
    if (!flow) return;
    const name = areas.find(row => row.시도코드 === region.value)?.시도명 || '서울 외 전국';
    const rows = flow.지역[name] || [];
    $('outpatient-scope').textContent = name + ' 거주 · 상급종합병원 이용 건수';
    $('outpatient-rows').replaceChildren(...rows.map(row => {
      const year = el('th', { text: row.연도 + '년' });
      year.setAttribute('scope', 'row');
      return el('tr', {}, year,
        el('td', { text: fmt(row.서울, 0) }),
        el('td', { text: fmt(row.전국, 0) + (row.비공개행 ? '*' : '') }),
        el('td', { text: row.전국 ? fmt(row.서울 * 100 / row.전국, 1, '%') : T.dash }));
    }));
    const suppressed = rows.filter(row => row.비공개행).map(row => row.연도 + '년 ' + row.비공개행 + '개 행');
    setMsg($('outpatient-status'), !rows.length ? '이 지역의 집계를 확인할 수 없습니다.'
      : suppressed.length ? '* 비공개 작은 건수 제외 · ' + suppressed.join(', ') : '');
    show($('outpatient-table'), rows.length > 0);
    $('outpatient-source').setAttribute('href', flow.출처);
    show($('outpatient-source'), true);
  }

  flowPanel.addEventListener('toggle', async () => {
    if (!flowPanel.open || flow || flowLoading) return;
    flowLoading = true;
    setMsg($('outpatient-status'), T.loading, 'loading');
    try {
      flow = await getJson('/api/outpatient-flow');
      renderOutpatient();
    } catch (error) {
      setMsg($('outpatient-status'), messageOf(error), 'warn');
    } finally {
      flowLoading = false;
    }
  });

  function setBenchmark(key, benchmark, unit) {
    $('regional-' + key + '-basis').textContent = benchmark.값 == null ? '기준 자료 미확인' : fmt(benchmark.값, 1, unit);
    $('regional-' + key + '-sample').textContent = benchmark.시군구수 ? '전국 ' + fmt(benchmark.시군구수, 0, '곳') + '의 중앙값' : '';
  }

  function renderRegionalCare() {
    if (!data) return;
    const areasInScope = region.value ? data.지역.filter(row => row.시도코드 === region.value) : data.지역;
    const counts = new Map([['all', areasInScope.length]]);
    for (const row of areasInScope) counts.set(row.비교구간, (counts.get(row.비교구간) || 0) + 1);
    for (const [key, control] of groupButtons) {
      const count = counts.get(key) || 0;
      const total = fmt(count, 0, '곳');
      const label = control.dataset.label;
      control.textContent = key === 'all' || key === 'unknown' ? label + ' ' + total : total;
      if (label) control.setAttribute('aria-label', label + ' ' + total);
      control.setAttribute('aria-pressed', String(key === group));
      control.disabled = key !== 'all' && count === 0;
    }
    const area = areas.find(row => row.시도코드 === region.value)?.시도명 || '전국';
    const assessment = eligible.find(row => row.항목코드 === item.value).항목명;
    $('regional-title').textContent = area + ' · ' + assessment;
    setBenchmark('distance', data.거리기준, ' km');
    setBenchmark('capacity', data.정원기준, '명');
    show(summary, true);
    renderCoverage(areasInScope);

    const rows = group === 'all' ? areasInScope : areasInScope.filter(row => row.비교구간 === group);
    const displayed = rows.slice(0, limit);
    list.replaceChildren(...displayed.map(row => regionalDistrictCard(row, item.value)));
    show(more, rows.length > displayed.length);
    setMsg(status, rows.length ? '시군구 ' + fmt(rows.length, 0, '곳') + ' 중 ' + fmt(displayed.length, 0, '곳') + ' 표시'
      : '이 조건에 해당하는 시군구가 없습니다.', rows.length ? '' : 'empty');
  }

  function renderCoverage(rows) {
    const radius = Number($('coverage-radius').value) || 30;
    const measured = rows.filter(row => row.거리_km != null);
    const covered = measured.filter(row => row.거리_km <= radius);
    const known = measured.filter(row => row.고령인구수 != null);
    const age65 = list => list.reduce((total, row) => total + row.고령인구수, 0);
    const inside = age65(known.filter(row => row.거리_km <= radius));
    const text = measured.length ? '거리 확인 ' + measured.length + '곳 중 ' + covered.length + '곳이 ' + radius + 'km 이내입니다.'
      : '거리를 확인한 시군구가 없습니다.';
    $('coverage-result').textContent = text +
      (known.length ? ' 거리·인구 확인 지역의 고령 인구 ' + fmt(age65(known), 0, '명') + ' 중 ' + fmt(inside, 0, '명') + '이 해당 지역에 거주합니다.' : '');
  }

  async function loadRegionalCare() {
    const revision = ++latest;
    data = null;
    group = 'all';
    limit = pageSize;
    show(summary, false);
    show(more, false);
    clear(list);
    if (!item.value) {
      setMsg(status, '급성기 평가항목을 고르세요.');
      return;
    }
    setMsg(status, T.loading, 'loading');
    try {
      const body = await getJson('/api/regional-care?item=' + encodeURIComponent(item.value));
      if (revision !== latest) return;
      data = body;
      renderRegionalCare();
    } catch (error) {
      if (revision === latest) setMsg(status, messageOf(error), 'warn');
    }
  }

  for (const [key, button] of groupButtons) button.addEventListener('click', () => {
    group = key;
    limit = pageSize;
    renderRegionalCare();
  });
  more.addEventListener('click', () => {
    limit += pageSize;
    renderRegionalCare();
  });
  region.addEventListener('change', () => {
    group = 'all';
    limit = pageSize;
    renderRegionalCare();
    renderOutpatient();
  });
  item.addEventListener('change', loadRegionalCare);
  $('coverage-radius').addEventListener('change', () => {
    if (data) renderCoverage(region.value ? data.지역.filter(row => row.시도코드 === region.value) : data.지역);
  });
  loadRegionalCare();
}

initRegionalCare();
