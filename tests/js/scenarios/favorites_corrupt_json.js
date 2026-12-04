// page: favorites
// 저장된 값이 깨진 JSON이어도 화면이 뜨고 빈 목록을 보인다
var __STORE_INIT = '{not json';
var __routes = (p) => [404, { detail: 'x' }];
//--run
async function run() {
  await __ticks();
  assert(__nodes['fav-msg'].textContent.length > 0, 'message');
  assert(!__nodes['fav-hospitals-empty'].hidden && !__nodes['fav-ltc-empty'].hidden, 'empty notes shown');
  eq(__log.length, 0, 'no requests');
}
