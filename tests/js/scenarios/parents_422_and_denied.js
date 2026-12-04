// page: parents
// 위치 요청이 422면 errors를 읽어 보이고, 위치를 거부하면 고르기로 넘어간다
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }]];
  if (p === '/api/near-sggu') return [422, { ok: false, message: '요청 값이 올바르지 않습니다', errors: [{ loc: ['body', 'lon'], message: 'x' }] }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await __nodes.locate.click(); await __ticks(40);
  assert(__nodes['loc-msg'].textContent.indexOf('body.lon') > 0, 'errors loc shown');
  assert(__nodes['loc-msg'].textContent.indexOf('지역을 직접 골라') > 0, 'asks to choose a region');
  assert(!__nodes.sido.hidden, 'selectors visible');
  assertNoCoordsLeak();
}
