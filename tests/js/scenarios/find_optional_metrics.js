// page: find
let rows = [];
var __routes = path => {
  if (path === '/api/items') return [200, [{ 항목코드: '10', 항목명: '요양병원' }]];
  if (path === '/api/sido') return [200, []];
  if (path === '/api/near') return [200, rows];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const base = { 병원키: 'K', 병원명: '시험 요양병원', 종별명: '요양병원', 주소: '시험 주소', 거리_km: 3.2 };
  rows = [{ ...base, 필요과목_전체: 0, 필요장비_전체: 0, 축소점수: null }];
  await $('all-items').find(n => n.tag === 'button' && n.dataset.code === '10')[0].click();
  await __nodes.locate.click();
  const list = __nodes.list;
  assert(list.textContent.includes('공식 평가 1등급'), 'actual evaluation is visible');
  eq(list.find(node => node.tag === 'dl').length, 0, 'no empty indicators');
  assert(__nodes['results-note'].textContent.includes('비교 기준이 등록되어 있지 않습니다'), 'reason visible once');
  assert(!__nodes['score-note'].hidden, 'score scope is visible');

  rows = [{ ...base, 필요과목_전체: 2, 필요과목_충족: 0, 필요장비_전체: 1, 필요장비_충족: 1, 축소점수: 0 }];
  await __nodes.locate.click();
  const facts = list.find(node => node.tag === 'dl')[0];
  assert(facts.textContent.includes('필요 전문의0/2'), 'actual zero is visible');
  assert(facts.textContent.includes('필요 장비1/1'), 'equipment matches are visible');
  assert(facts.textContent.includes('품질 점수0.00'), 'zero score is visible');
}
