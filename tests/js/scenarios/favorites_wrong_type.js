// page: favorites
// 저장된 JSON의 모양이 틀려도(문자열, 잘못된 원소) 걸러 내고 화면이 뜬다
var __STORE_INIT = JSON.stringify({ hospitals: 'A', ltc: [1, { code: 5, name: 'x' }, { code: 'L1', name: '<요양원>' }] });
var __routes = (p) => [404, { detail: 'x' }];
//--run
async function run() {
  await __ticks();
  assert(!__nodes['fav-hospitals-empty'].hidden, 'hospital list empty (string is not a list)');
  eq(__nodes['fav-ltc'].children.length, 1, 'only the valid facility kept');
  eq(__nodes['fav-ltc'].children[0].textContent.indexOf('<요양원>') >= 0, true, 'name as text');
  eq(__log.length, 0, 'no requests for facility names');
}
