// page: regional
var __DATASETS = {
  'regional-filters': { items: '01,18,19', item: '01', sido: '250000' },
  'regional-unknown': { label: '자료 미확인' },
};
var district = (code, name, group, supply) => ({
  시도명: code.startsWith('25') ? '대전' : '인천', 시도코드: code.slice(0, 2) + '0000',
  시군구코드: code, 시군구명: name, 비교구간: group, 거리_km: 3,
  가까운병원키: 'A', 가까운병원명: '병원 A', 병원시도명: '대전', 병원시군구명: '서구',
  고령천명당정원: supply, 고령인구수: 40000, 입소정원: supply == null ? null : supply * 40,
  정원안내: supply == null ? '이 시도에 시군구를 확인하지 못한 요양원이 있음' : null,
});
var byItem = (code, dist) => ({
  항목코드: code, 거리기준: { 값: dist, 시군구수: 4 }, 정원기준: { 값: 20, 시군구수: 3 },
  지역: [district('250004', '동구', 'near-high', 30), district('250005', '중구', 'far-low', 0),
    district('230001', '중구', 'unknown', null)],
});
var delayed;
var __routes = path => {
  if (path === '/api/sido') return [200, [{ 시도코드: '250000', 시도명: '대전' }, { 시도코드: '230000', 시도명: '인천' }]];
  if (path === '/api/items') return [200, [{ 항목코드: '01', 항목명: '급성기뇌졸중' },
    { 항목코드: '18', 항목명: '폐렴' }, { 항목코드: '19', 항목명: '중환자실' }, { 항목코드: '10', 항목명: '요양병원' }]];
  if (path.endsWith('?item=01')) return [200, byItem('01', 5)];
  if (path.endsWith('?item=18')) return new Promise(resolve => { delayed = resolve; });
  if (path.endsWith('?item=19')) return [200, byItem('19', 7)];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const list = $('regional-list');
  const queryCount = () => __log.filter(e => e.path.startsWith('/api/regional-care')).length;
  assert(!$('regional-summary').hidden, 'comparison loaded');
  eq($('regional-title').textContent, '대전 · 급성기뇌졸중', 'initial scope');
  eq($('regional-item').children.length, 4, 'only three acute evaluations plus the placeholder');
  eq($('regional-near-high').textContent, '1곳', 'matrix count');
  eq($('regional-far-low').textContent, '1곳', 'zero capacity stays in the matrix');
  await $('regional-far-low').click();
  eq(list.children.length, 1, 'matrix cell filters region list');
  assert(list.textContent.includes('0.0명') && list.textContent.includes('입소 정원 0명'), 'zero is a measured count');
  eq(list.find(n => n.attrs.href?.includes('care=discharge'))[0].attrs.href,
    '/부모님?care=discharge&sido=250000&sggu=250005', 'region retained in the care link');
  $('regional-sido').value = '230000'; await $('regional-sido').change();
  eq(list.children.length, 1, 'new scope resets the previous filter');
  eq(queryCount(), 1, 'province filters existing national results');
  eq($('regional-unknown').textContent, '자료 미확인 1곳', 'unconfirmed supply is separate');
  assert(list.textContent.includes('시군구를 확인하지 못한') && !list.textContent.includes('입소 정원 0명'), 'unconfirmed capacity has no fake zero');
  $('regional-item').value = '18'; const wait = $('regional-item').change(); await __ticks();
  assert($('regional-summary').hidden && !list.children.length, 'previous item is cleared while loading');
  $('regional-item').value = '19'; await $('regional-item').change(); await __ticks();
  delayed([503, { message: 'late response' }]); await wait; await __ticks();
  eq($('regional-title').textContent, '인천 · 중환자실', 'late API error does not replace the latest selection');
  eq($('regional-distance-basis').textContent, '7.0 km', 'selected evaluation has its own benchmark');
}
