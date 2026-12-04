// page: detail
// 직전 검색이 없으면 평가 한 줄은 숨고 뒤로는 /찾기다
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '병원', 종별명: '의원', 시도명: '서울', 시군구명: '종로구', 주소: 'x', 전화번호: null },
    평가: [{ 항목코드: '12', 항목명: '대장암', 결과구분: '등급', 등급: 1 }], 진료과목: [], 장비: [], 간호등급: [], 품질: null, 기여항목: [] }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  eq($('back-link').attrs.href, '/찾기', 'back');
  assert($('h-eval').hidden, 'no eval line');
  assert(!__log.some((e) => e.path === '/api/items'), 'items not asked');
}
