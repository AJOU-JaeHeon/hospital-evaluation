// page: find
// 위치 검색 결과가 비어도 전체 병원 중 최단 거리로 안내한다.
var nearest = 50;
var rows = [];
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }]];
  if (p === '/api/sido') return [200, []];
  if (p === '/api/near') return [200, rows, nearest === null ? {} : { 'X-Nearest-Hospital-Km': String(nearest) }];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await __nodes.locate.click();
  eq(__nodes['far-msg'].textContent, __COPY.LOCATION_FAR.replace('{거리}', '50.0'), 'threshold included');
  eq(__nodes['results-msg'].textContent, __COPY.NO_RESULT, 'empty result preserved');

  rows = [{ 병원키: 'A', 병원명: '시험 병원', 거리_km: 60 }];
  nearest = 49.99;
  await __nodes.locate.click();
  eq(__nodes['far-msg'].textContent, '', 'nearest hospital can be closer than qualifying hospital');

  nearest = null;
  rows[0].거리_km = 10;
  await __nodes.locate.click();
  eq(__nodes.list.children.length, 1, 'no header needed for nearby results');
  eq(__nodes['far-msg'].textContent, '', 'old message cleared');
  eq(__log.filter(e => e.method === 'POST').map(e => e.path).join(','), '/api/near,/api/near,/api/near', 'one coordinate request per click');
  assertNoCoordsLeak();
}
