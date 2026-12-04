// page: detail
// 항목 이름을 못 받으면 평가 한 줄만 빠지고 화면은 남는다
var __SEARCH_INIT = { item: '18', sido: '25', sggu: '250001' };
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '병원', 종별명: '의원', 시도명: '서울', 시군구명: '종로구', 주소: 'x', 전화번호: null },
    평가: [], 진료과목: [], 장비: [], 간호등급: [], 품질: null, 기여항목: [] }];
  return [503, { message: 'x' }];
};
//--run
async function run() {
  await __ticks();
  assert(__log.some((e) => e.path === '/api/items'), 'items asked');
  assert($('h-eval').hidden, 'line hidden');
  assert(!$('head').hidden && !$('profile-body').hidden && !$('grades-empty').hidden, 'page and empty assessment stay');
  eq($('status').className.indexOf('warn'), -1, 'no page error');
}
