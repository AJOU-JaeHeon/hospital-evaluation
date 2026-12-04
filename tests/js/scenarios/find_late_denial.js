// page: find
// 지역으로 결과를 본 뒤 늦게 온 위치 거부는 화면을 바꾸지 않는다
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
  let deny;
  navigator.geolocation.getCurrentPosition = (ok, err) => { deny = err; };
  const locating = $('locate').click();
  await region();
  deny({ code: 1 }); await locating; await __ticks();
  assert(!$('results').hidden && $('choose').hidden, 'results stay');
  eq($('loc-msg').textContent, '', 'no late fallback message');
  eq($('list').children.length, 2, 'list stays');
}
