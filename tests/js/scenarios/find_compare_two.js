// page: find
var ROWS = ['A', 'B', 'C'].map((k, i) => ({ 병원키: k, 병원명: '병원' + k, 주소: '주소', 거리_km: i + 1, 결과구분: '등급', 등급: 1 }));
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/sido/25/sggu') return [200, [{ 시군구코드: '250001', 시군구명: '동구' }]];
  if (p.startsWith('/api/sggu/250001/hospitals')) return [200, ROWS];
  if (p === '/api/near') return [200, ROWS];
  if (p.startsWith('/api/hospitals/')) {
    const key = p.slice('/api/hospitals/'.length);
    return [200, { 기본: { 병원키: key, 병원명: '병원' + key, 종별명: '종합병원', 주소: '주소' + key }, 평가: [{ 항목코드: '12', 결과구분: '등급', 등급: key === 'A' ? 1 : 2 }] }];
  }
  return [404, {}];
};
const pick = (code) => $('chips').find((n) => n.tag === 'button' && n.dataset.code === code)[0];
const links = () => $('list').find((n) => n.tag === 'a');
//--run
async function run() {
  await __ticks();
  await pick('12').click(); await $('locate').click(); await __ticks();
  const buttons = () => $('list').find((n) => n.className === 'btn compare-toggle');
  await buttons()[0].click();
  assert($('compare-bar').hidden, 'one is not enough');
  await buttons()[1].click();
  assert(!$('compare-bar').hidden, 'bar');
  assert(buttons()[2].disabled, 'third blocked');
  await $('sort-grade').click();
  eq(buttons()[0].attrs['aria-pressed'], 'true', 'kept across sort');
  await $('compare-open').click(); await __ticks();
  const table = $('compare-result').find((n) => n.tag === 'table')[0];
  assert(table.textContent.includes('대장암 공식 평가1등급2등급'), 'grades');
  assert(table.textContent.includes('직선거리1.0km2.0km'), 'distances');
  assert(!('hospital-favorites-v1' in __store), 'favorites untouched');
  assert(!JSON.stringify(__store).includes('병원'), 'selection not stored');
  await buttons()[0].click();
  assert($('compare-bar').hidden && $('compare-result').children.length === 0, 'cleared');
}
