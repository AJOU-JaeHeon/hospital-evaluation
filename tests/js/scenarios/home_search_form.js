// page: home
var __HOME_PREVIEW = { sggu: '360300', sido: '360000', item: '12', region: '전남 목포시' };
const recData = {
  전체후보수: 84, 파레토수: 6, 가장가까운빅5_km: 304.6,
  빅5기준값: { 기준역량_평균: 98.4 },
  추천목록: ['A', 'B', 'C', 'D'].map((key, index) => ({
    병원키: key, 병원명: key + '<시설>', 종합역량: 93 - index, 빅5유사도: 90 - index, 절약거리_km: 240 - index * 10, TOPSIS: 94 - index,
  })),
};
var __routes = (path, opts) => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (path === '/api/sido') return [200, [{ 시도코드: '250000', 시도명: '대전' }]];
  if (path === '/api/sido/250000/sggu') return [200, [{ 시군구코드: '250004', 시군구명: '대전동구' }]];
  if (path === '/api/recommend' && opts.method === 'POST') return [200, recData];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  assert($('sggu').disabled, 'choose province before district');
  eq($('home-preview-rows').children.length, 3, 'first three live results');
  assert(!$('home-preview-table').hidden && !$('home-preview-link').hidden, 'real response opens preview');
  assert($('home-preview-rows').textContent.includes('A<시설>93.0점90.0%'), 'capability, similarity and plain text');
  eq($('home-preview-rows').find(n => n.tag === 'a')[0].attrs.href, '/병원/A', 'links to actual record');
  eq($('home-item').value, '', 'preview does not select a location or assessment');
  function formBlocked() {
    let stopped = false;
    for (const fn of $('home-search-form').listeners.submit) fn({ preventDefault() { stopped = true; } });
    return stopped;
  }
  assert(formBlocked(), 'incomplete form cannot submit');
  $('sido').value = '250000';
  await $('sido').change(); await __ticks();
  assert(!$('sggu').disabled, 'district choices loaded');
  $('sggu').value = '250004'; await $('sggu').change();
  $('home-item').value = '12'; await $('home-item').change();
  assert(!formBlocked(), 'complete form can submit to finder');
  eq($('home-near-link').attrs.href, '/찾기?origin=loc&item=12', 'nearby shortcut keeps chosen assessment');
  assert(!__log.some(r => r.path === '/api/ask' || r.path === '/api/near'), 'home never calls Gemini or requests coordinates automatically');
}
