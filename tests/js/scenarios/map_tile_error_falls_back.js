// page: find
var __LEAFLET = true;
var ROWS = ['A', 'B', 'C'].map((k, i) => ({ 병원키: k, 병원명: '병원' + k + '<img src=x>', 주소: '주소', 전화번호: '042-123-4567', 위도: 36.5 + i / 100, 경도: 127.5, 거리_km: i + 1, 결과구분: '등급', 등급: 1 }));
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/near') return [200, ROWS];
  return [404, {}];
};
const pick = (code) => $('chips').find((n) => n.tag === 'button' && n.dataset.code === code)[0];
async function toResults() { await __ticks(); await pick('12').click(); await $('locate').click(); await __ticks(); }
const shown = () => $('list').children.map((c) => (c.hidden ? '-' : '+')).join('');
//--run
async function run() {
  await toResults();
  assert(!$('map-area').hidden && !$('view-toggle').hidden, 'map is default');
  eq(shown(), '+--', 'selected card only');
  const tile = __map.tiles[0];
  eq(tile.url, 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', 'tile url');
  eq(tile.options.attribution, undefined, 'no HTML attribution string');
  const credit = $('find-map').find((n) => n.tag === 'a')[0];
  eq(credit.textContent, '© OpenStreetMap', 'attribution');
  eq(credit.attrs.href, 'https://www.openstreetmap.org/copyright', 'copyright link');
  eq(credit.attrs.target, '_blank', 'new window');
  eq(credit.attrs.rel, 'noopener noreferrer', 'rel');
  eq(tile.options.referrerPolicy, 'strict-origin-when-cross-origin', 'no page query in referrer');
  eq(__map.dots, 1, 'my position');
  await $('view-list').click();
  eq(shown(), '+++', 'list view');
  assert($('map-area').hidden, 'map hidden');
  await $('view-map').click();
  eq(shown(), '+--', 'map again');
  tile.fire('tileerror'); tile.fire('tileerror'); await __ticks();
  eq(__map.removed, 1, 'destroyed once');
  assert($('map-area').hidden && $('view-toggle').hidden && !$('map-note').hidden, 'list fallback');
  eq(shown(), '+++', 'all cards');
  assert($('map-status').textContent.includes('지도를 불러오지 못해'), 'fallback announced');
  await $('sort-grade').click();
  eq(__map.maps, 1, 'not recreated');
  eq(shown(), '+++', 'stays list');
  assertNoCoordsLeak();
}
