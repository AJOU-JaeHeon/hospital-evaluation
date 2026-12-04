// page: detail
// 뒤로 가는 주소에 직전 검색의 범위·반경·정렬을 담는다
var __SEARCH_INIT = { item: '12', sido: '', sggu: '', scope: 'all', radius: '10', sort: 'grade' };
var __routes = () => [404, { detail: 'x' }];
//--run
async function run() {
  await __ticks();
  eq($('back-link').attrs.href, '/찾기?item=12&origin=loc&scope=all&radius=10&sort=grade', 'back');
  assertNoCoordsLeak();
}
