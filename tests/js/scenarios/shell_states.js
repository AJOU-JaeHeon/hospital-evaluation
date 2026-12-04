// page: detail
// 불러오는 중과 오류의 공통 모양. 설명이 오면 불러오는 중 모양이 남지 않는다
var __during = '';
var __routes = (p) => {
  if (p.startsWith('/api/hospitals/')) return [200, { 기본: { 병원명: '병원', 종별명: '의원', 시도명: '서울', 시군구명: '종로구', 주소: 'x' },
    평가: [], 진료과목: [], 장비: [], 간호등급: [], 품질: { 축소점수: 1, 원점수: 1, 평가항목수: 5 }, 기여항목: [] }];
  if (p === '/api/explain/hospital') {
    __during = __nodes['explain-out'].className;
    return [200, { ok: true, 문장: ['설명'], 근거: {} }];
  }
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await __nodes['explain-btn'].click();
  await __ticks();
  eq(__during, 'msg loading', 'loading look');
  eq(__nodes['explain-out'].textContent, '설명', 'answer');
  eq(__nodes['explain-out'].className, 'msg', 'loading look removed');
}
