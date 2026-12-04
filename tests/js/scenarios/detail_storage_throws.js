// page: detail
// localStorage가 던져도 화면은 뜨고, 담기를 누르면 짧은 안내만 보인다
var __STORAGE = 'throws';
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '병원', 종별명: '의원', 시도명: '서울', 시군구명: '종로구', 주소: 'x', 전화번호: '02', 총의사수: 1, 의과전문의수: 1, 총병상수: 1 },
    평가: [], 진료과목: [], 장비: [], 간호등급: [], 품질: null, 기여항목: [] }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  eq(__nodes['h-name'].textContent, '병원', 'page rendered');
  assert(__nodes['fav-msg'].textContent.length > 0, 'storage message at load');
  await __nodes['fav-btn'].click();
  assert(__nodes['fav-msg'].className.indexOf('warn') >= 0, 'message after click');
  eq(Object.keys(__store).length, 0, 'nothing stored');
}
