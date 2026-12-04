// page: find
// 위치 검색이 422로 돌아오면 errors의 위치와 message를 보인다. 좌표는 본문에만 있다
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }]];
  if (p === '/api/sido') return [200, []];
  if (p === '/api/near') return [422, { ok: false, message: '요청 값이 올바르지 않습니다', errors: [{ loc: ['body', 'lat'], message: '값이 올바르지 않습니다' }] }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await __nodes.locate.click(); await __ticks();
  const msg = __nodes['results-msg'];
  assert(msg.textContent.indexOf('요청 값이 올바르지 않습니다') === 0, 'message from body');
  assert(msg.textContent.indexOf('body.lat') > 0, 'errors loc used');
  assert(msg.className.indexOf('warn') >= 0, 'warning style');
  const post = __log.filter((e) => e.method === 'POST');
  eq(post.length, 1, 'one POST');
  eq(JSON.parse(post[0].body).lat, FAKE_LAT, 'coordinates are in the JSON body');
  assertNoCoordsLeak();
}
