/* 우수병원 화면. common.js의 함수를 쓴다. */
'use strict';

function hiddenCard(row, assessment, modelCandidate) {
  const region = regionLabel(row.시도명 || '', row.시군구명 || '') || '지역 미확인';
  return el('li', { cls: 'card listing' },
    el('div', { cls: 'row' }, hospitalNameLink(row.병원키, row.병원명)),
    el('div', { cls: 'listing-classification' },
      el('span', { cls: 'sub', text: row.종별명 + ' · ' + region }),
      assessment ? el('span', { cls: 'grade-chip', text: assessment + ' ' + gradeText(row) }) : null),
    modelCandidate ? hiddenReason(row) : null, candidateFavorite(row));
}

async function initHidden() {
  const region = $('hidden-sido');
  const item = $('hidden-item');
  const status = $('hidden-status');
  const list = $('hidden-list');
  const coverage = $('hidden-coverage');
  const alternatives = $('hidden-alternatives');
  let revision = 0;

  const [baseline, regionResult, items] = await Promise.allSettled([
    getJson('/api/hidden-hospitals'), getJson('/api/sido'), getJson('/api/items'),
  ]);
  const candidates = baseline.value || [];
  const regions = regionResult.value || [...new Set(candidates.map(row => row.시도명))]
    .sort((a, b) => a.localeCompare(b, 'ko')).map(name => ({ 시도명: name }));
  const byRegion = new Map(regions.map(row => [row.시도명, row.시도코드]));
  setOptions(region, regions.map(row => [row.시도명, row.시도명]), '전국');
  setOptions(item, (items.value || []).map(row => [row.항목코드, row.항목명]), '규모 기준만 보기');
  const initial = $('hidden-filters').dataset;
  region.value = regions.find(row => row.시도코드 && row.시도코드 === initial.sido)?.시도명 || '';
  item.value = initial.item || '';
  region.disabled = !regions.length;
  item.disabled = items.status === 'rejected' || !items.value.length;

  async function render() {
    const latest = ++revision;
    const itemCode = item.value;
    const regionName = region.value;
    const sido = byRegion.get(regionName);
    show(coverage, false);
    show(alternatives, false);

    if (!itemCode) {
      if (baseline.status === 'rejected') {
        clear(list);
        setMsg(status, messageOf(baseline.reason), 'warn');
        return;
      }
      const filtered = regionName ? candidates.filter(row => row.시도명 === regionName) : candidates;
      setMsg(status, filtered.length ? '규모 대비 평가가 좋은 병원 ' + filtered.length + '곳' : '표시할 병원이 없습니다.',
        filtered.length ? '' : 'empty');
      list.replaceChildren(...filtered.map(row => hiddenCard(row, null, true)));
      return;
    }

    clear(list);
    if (regionName && !sido) {
      setMsg(status, '시도 목록을 불러오지 못했습니다. 전국에서 찾아보거나 페이지를 새로고침해 주세요.', 'warn');
      return;
    }
    setMsg(status, T.loading, 'loading');
    const params = new URLSearchParams({ item: itemCode });
    if (sido) params.set('sido', sido);
    try {
      const data = await getJson('/api/hidden-hospitals' + '?' + params);
      if (latest !== revision) return;
      const assessment = data.평가항목;
      const benefit = itemCode === '16' ? '1등급·양호' : '1등급';
      const hidden = data.숨은후보;
      $('hidden-coverage-title').textContent = (regionName || '전국') + ' · ' + assessment.항목명;
      $('hidden-counts').replaceChildren(
        pairRow('공식 ' + benefit, fmt(data.공식상위수, 0, '곳')),
        pairRow('이 중 규모 예측 있음', fmt(data.규모예측수, 0, '곳')),
        pairRow('이 중 숨은 우수 후보', fmt(hidden.length, 0, '곳')));
      const source = $('hidden-evidence-source');
      source.replaceChildren(el('p', { cls: 'note',
        text: '공식 등급은 심평원 수집판 기준입니다. 기관별 평가 기간은 이 목록에서 확인할 수 없습니다.' }));
      if (assessment.대상안내) source.append(el('p', { cls: 'note', text: assessment.대상안내 }));
      const guide = hiraDisclosureLink('심평원 평가 안내', assessment.출처);
      if (guide) source.append(guide);
      show(coverage, true);

      setMsg(status, hidden.length ? '조건에 맞는 숨은 우수 후보 ' + hidden.length + '곳'
        : '선택한 지역과 평가항목에 해당하는 숨은 우수 후보가 없습니다.', hidden.length ? '' : 'empty');
      list.replaceChildren(...hidden.map(row => hiddenCard(row, assessment.항목명, true)));
      const other = data.공식평가대안;
      if (other.length) {
        const count = data.공식상위수 - hidden.length;
        $('hidden-alternatives-count').textContent = '공식 ' + benefit + ' ' + fmt(count, 0, '곳') + ' 중 이름순 ' + other.length + '곳';
        $('hidden-alternatives-list').replaceChildren(...other.map(row => hiddenCard(row, assessment.항목명, false)));
        $('hidden-find-link').setAttribute('href', '/찾기?' + params);
        show(alternatives, true);
      }
    } catch (error) {
      if (latest === revision) setMsg(status, messageOf(error), 'warn');
    }
  }

  region.addEventListener('change', render);
  item.addEventListener('change', render);
  render();
}

initHidden();
