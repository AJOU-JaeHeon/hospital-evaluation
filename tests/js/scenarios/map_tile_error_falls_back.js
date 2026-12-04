// page: find
var __MAPLIBRE = true;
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
  const map = __map.instances[0];
  eq(map.styleURL, 'https://tiles.openfreemap.org/styles/positron', 'public style without a key');
  eq(map.options.transformRequest(map.styleURL).referrerPolicy, 'strict-origin', 'only site origin is sent');
  eq(map.options.attributionControl.compact, false, 'attribution stays readable');
  const transformed = map.transformStyle(null, { layers: [
    { id: 'label', type: 'symbol', layout: { 'text-field': ['case', ['has', 'name:nonlatin'], 'test'] } },
  ] });
  eq(transformed.layers[0].layout['text-field'][1][1], 'name:ko', 'Korean name first');
  eq(__map.dots, 1, 'my position');
  await $('view-list').click();
  eq(shown(), '+++', 'list view');
  assert($('map-area').hidden, 'map hidden');
  await $('view-map').click();
  eq(shown(), '+--', 'map again');
  __map.instances.at(-1).fire('error'); __map.instances.at(-1).fire('error'); await __ticks();
  eq(__map.removed, 1, 'destroyed once');
  assert($('map-area').hidden && $('view-toggle').hidden && !$('map-note').hidden, 'list fallback');
  eq(shown(), '+++', 'all cards');
  assert($('map-status').textContent.includes('지도를 불러오지 못해'), 'fallback announced');
  await $('sort-grade').click();
  eq(__map.maps, 1, 'not recreated');
  eq(shown(), '+++', 'stays list');
  assertNoCoordsLeak();
}
