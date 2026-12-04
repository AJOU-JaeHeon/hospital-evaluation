// page: find
// 위치 기능이 없는 브라우저
var __GEO = 'none';
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }]];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await __nodes.locate.click(); await __ticks();
  assert(__nodes['loc-msg'].textContent.length > 0, 'message');
  eq(__nodes['loc-msg'].className, 'msg warn', 'same warning style as other location failures');
  assert(!__nodes.locate.disabled, 'button usable again');
  assert(!$('region-box').hidden, 'falls back to region picker');
}
