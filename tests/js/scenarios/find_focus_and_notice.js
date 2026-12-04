// page: find
// 단계가 바뀌면 초점을 옮긴다
var held = {};
var hold = (name) => new Promise((resolve) => { held[name] = resolve; });
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/sido/25/sggu') return [200, [{ 시군구코드: '250001', 시군구명: '동구' }]];
  if (p.startsWith('/api/sggu/250001/hospitals')) return [200, ROWS];
  if (p === '/api/near') return NEAR();
  if (p.startsWith('/api/hospitals/')) return hold(p.slice('/api/hospitals/'.length));
  return [404, {}];
};
var ROWS = ['A', 'B'].map((k) => ({ 병원키: k, 병원명: '병원' + k, 주소: '주소', 거리_km: 1, 결과구분: '양호' }));
var NEAR = () => [200, ROWS];
const pick = () => $('chips').find((n) => n.tag === 'button')[0].click();
const region = async () => {
  $('sido').value = '25'; await $('sido').change(); await __ticks();
  $('sggu').value = '250001'; await $('sggu').change(); await __ticks();
};
//--run
async function run() {
  await __ticks();
  await pick();
  eq(document.activeElement, $('place-title'), 'place heading');
  await region();
  eq(document.activeElement, $('condition'), 'condition line');
  document.activeElement = null;
  await $('sort-grade').click(); await $('radius').change(); await __ticks();
  eq(document.activeElement, null, 'filters keep focus');
  await $('condition').click();
  eq(document.activeElement, $('item-title'), 'item heading');
}
