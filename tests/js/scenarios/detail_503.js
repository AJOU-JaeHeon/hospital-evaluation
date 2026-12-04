// page: detail
// 설명 요청이 503이면 안내를 그대로 보이고 버튼이 다시 눌린다
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '<i>병원</i>', 종별명: '종합', 시도명: '서울', 시군구명: '종로구', 주소: 'x', 전화번호: null, 총의사수: 10, 의과전문의수: 5, 총병상수: 300 },
    평가: [], 진료과목: [], 장비: [], 간호등급: [], 품질: { 축소점수: 1.2, 원점수: 1.5, 평가항목수: 8, 숨은우수여부: false, 규모예측점수: 0.5, 잔차: 0.7 }, 기여항목: [] }];
  if (p === '/api/explain/hospital') return [503, { 안내: 'LLM을 지금 쓸 수 없습니다' }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  eq(__nodes['h-name'].textContent, '<i>병원</i>', 'name as text');
  assert(!__nodes['score-content'].hidden && __nodes.noscore.hidden, 'score sections');
  await __nodes['explain-btn'].click(); await __ticks();
  eq(__nodes['explain-out'].textContent, 'LLM을 지금 쓸 수 없습니다', '503 안내 shown');
  assert(!__nodes['explain-btn'].disabled, 're-enabled');
}
