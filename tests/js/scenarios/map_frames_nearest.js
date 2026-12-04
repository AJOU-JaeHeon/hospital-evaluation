// page: find
// 처음 지도 범위는 내 위치와 가까운 5곳이다. 먼 핀은 남고, 고른 먼 곳은 범위에 들어온다
var __MAPLIBRE = true;
var row = (i) => ({ 병원키: 'K' + i, 병원명: '병원' + i, 주소: '주소', 전화번호: null, 위도: 36 + i / 10, 경도: 127.5, 거리_km: i * 10, 결과구분: '등급', 등급: i === 8 ? 1 : 2 });
var ROWS = [1, 2, 3, 4, 5, 6, 7, 8].map(row);
var NEXT = ROWS;
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/near') return [200, NEXT];
  return [404, {}];
};
const pick = (code) => $('chips').find((n) => n.tag === 'button' && n.dataset.code === code)[0];
const lats = () => __map.frame.points.map((p) => p[1]).sort((a, b) => a - b).join();
const want = (...ids) => [...ids.map((i) => 36 + i / 10), FAKE_LAT].sort((a, b) => a - b).join();
//--run
async function run() {
  await __ticks(); await pick('12').click(); await $('locate').click(); await __ticks();
  eq(__map.pins.length, 8, 'every pin stays');
  eq(lats(), want(1, 2, 3, 4, 5), 'origin and nearest five');
  assert(__map.frame.options.maxZoom <= 16, 'max zoom for one or identical points');
  await $('sort-grade').click();
  eq(lats(), want(1, 2, 3, 4, 5), 'grade order still frames the nearest');
  eq(__map.pins.find((p) => p.element.attrs['aria-current'] === 'true').element.attrs.title.slice(-3), '병원1', 'nearest stays selected');
  await __map.pins.find((p) => p.element.attrs.title.endsWith('병원7')).element.click();
  await $('view-list').click(); await $('view-map').click();
  eq(lats(), want(1, 2, 3, 4, 5, 7), 'selected far one is shown');
  NEXT = [row(2)];
  await $('locate').click(); await __ticks();
  eq(lats(), want(2), 'single result');
  assertNoCoordsLeak();
}
