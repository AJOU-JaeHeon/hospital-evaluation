// page: detail
// API가 근거에 없는 숫자로 설명을 거절하면 이유와 근거를 보여 주고 다시 요청할 수 있다
var __routes = (path) => {
  if (path.startsWith('/api/hospitals/')) return [200, {
    기본: { 병원명: '시험병원', 종별명: '종합병원', 주소: '시험 주소' },
    평가: [],
    품질: { 축소점수: 1.2, 원점수: 1.5, 평가항목수: 8 },
  }];
  if (path === '/api/explain/hospital') return [200, {
    ok: false, 이유: '근거에 없는 숫자', 걸린숫자: ['77'],
    문장: ['화면에 표시되면 안 되는 설명'],
    근거: { 병원명: '시험병원', 축소점수: 1.2 },
  }];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  await $('tab-analysis').click();
  const button = $('explain-btn');
  const box = $('explain-out');
  await button.click();
  eq(box.find(n => n.className === 'msg warn')[0].textContent, T.aiInvented, 'reason in warning');
  assert(box.textContent.includes('걸린 숫자: 77'), 'rejected number shown');
  assert(!box.textContent.includes('화면에 표시되면 안 되는 설명'), 'rejected explanation suppressed');
  assert(box.find(n => n.tag === 'details')[0].textContent.includes('축소점수'), 'evidence can be opened');
  assert(!button.disabled, 'button re-enabled');
  await button.click();
  eq(__log.filter(e => e.path === '/api/explain/hospital').length, 2, 'retry available after rejection');
}
