// page: favorites
// 이름은 GET으로만 채우고, 지우면 저장소만 바뀐다
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'ZZ'], ltc: [] });
var __routes = (p) => {
  if (p === '/api/hospitals/A') return [200, { 기본: { 병원명: '가병원', 종별명: '종합', 시도명: '서울', 시군구명: '종로구' } }];
  return [404, { detail: '병원을 찾지 못했습니다' }];
};
//--run
async function run() {
  await __ticks();
  const links = __nodes['fav-hospitals'].find((n) => n.tag === 'a');
  eq(links[0].textContent, '가병원', 'name filled');
  assert(__nodes['fav-hospitals'].textContent.indexOf('병원을 찾지 못했습니다') >= 0, '404 shown');
  assert(__log.every((e) => e.method === 'GET'), 'GET only');
  const rm = __nodes['fav-hospitals'].find((n) => n.tag === 'button')[0];
  assert(rm.attrs['aria-label'].indexOf('가병원') >= 0, 'distinct accessible name');
  await rm.click();
  eq(JSON.parse(__store['hospital-favorites-v1']).hospitals.join(','), 'ZZ', 'removed from storage');
  assert(__log.every((e) => e.method === 'GET'), 'still GET only');
}
