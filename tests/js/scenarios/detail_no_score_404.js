// page: detail
// 점수가 없는 병원은 NO_SCORE와 버튼 없음, 없는 병원은 404 문구
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '병원', 종별명: '의원', 시도명: '서울', 시군구명: '종로구', 주소: 'x', 전화번호: '02', 총의사수: null, 의과전문의수: null, 총병상수: null },
    평가: [{ 항목명: '급성', 결과구분: '등급제외', 등급: null }], 진료과목: [], 장비: [], 간호등급: [], 품질: null, 기여항목: [] }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  assert(__nodes.model.hidden, 'model hidden');
  assert(!__nodes.noscore.hidden, 'NO_SCORE section shown');
  assert(__nodes.noscore.hidden === false && !__nodes['explain-btn'].listeners.click, 'explain not wired without score');
  eq(__nodes['grade-list'].find((n) => n.tag === 'li')[0].textContent, '급성등급제외', 'grade text falls back to 결과구분');
}
