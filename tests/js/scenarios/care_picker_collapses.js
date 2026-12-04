// page: parents
// 결과가 오면 고르는 칸이 조건 한 줄로 접힌다. 누르면 다시 열리고, 실패하면 열린 채다. 요양병원 지도는 5곳만 담는다
var __MAPLIBRE = true;
var HOSP = [1, 2, 3, 4, 5, 6, 7].map((i) => ({ 병원키: 'H' + i, 병원명: '요양병원' + i, 주소: '주소', 등급: 1, 위도: 36 + i / 10, 경도: 127.5, 전화번호: null }));
var FAIL = false;
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }]];
  if (p === '/api/sido/26/sggu') return [200, [{ 시군구코드: '260', 시군구명: '동구' }]];
  if (p === '/api/near-sggu') return [200, { 시군구코드: '260', 시도코드: '26', 시도명: '울산', 시군구명: '동구', 거리_km: 55 }];
  if (p === '/api/sggu/260/ltc') return FAIL ? [503, { message: '실패' }] : [200, { 요양원: [], 요양병원: HOSP, 공급: null, 공급중앙값: null, 안내: null }];
  return [404, {}];
};
const collapsed = () => $('pick-box').hidden && !$('condition').hidden && $('picker').attrs['data-collapsed'] === 'true';
//--run
async function run() {
  await __ticks();
  await $('locate').click(); await __ticks(80);
  assert(collapsed(), 'collapsed after location');
  eq($('condition').textContent, '‹ 울산 동구 ✎', 'condition line');
  assert(!$('basis').hidden && !$('far').hidden, 'notices stay');
  await $('kind-hosp').click(); await __ticks();
  eq(__map.pins.length, 7, 'all pins');
  eq(__map.frame.points.length, 5, 'five framed');
  await $('condition').click();
  assert(!$('pick-box').hidden, 'tap opens');
  eq($('condition').attrs['aria-expanded'], 'true', 'expanded state');
  await $('condition').click();
  assert(collapsed(), 'tap closes');
  await $('condition').click();
  await $('sido').change(); await __ticks();
  assert(!$('pick-box').hidden && $('condition').hidden, 'open while no result');
  FAIL = true;
  $('sggu').value = '260'; await $('sggu').change(); await __ticks();
  assert(!$('pick-box').hidden && $('condition').hidden, 'open after failure');
  assertNoCoordsLeak();
}
