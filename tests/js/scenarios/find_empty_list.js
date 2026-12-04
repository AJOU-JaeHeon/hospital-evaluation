// page: find
// 1등급 병원이 없으면 기존 문구만 보인다
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }]];
  if (p.startsWith('/api/sido/')) return [200, [{ 시군구코드: '110', 시군구명: '종로구' }]];
  if (p.startsWith('/api/sggu/110/hospitals')) return [200, []];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  __nodes.sido._v = '11'; await __nodes.sido.change(); await __ticks();
  __nodes.sggu._v = '110'; await __nodes.sggu.change(); await __ticks();
  eq(__nodes['results-msg'].textContent, __COPY.NO_RESULT, 'NO_RESULT');
  eq(__nodes.list.children.length, 0, 'empty list');
  assert(__nodes['results-note'].hidden && __nodes['score-note'].hidden, 'notes hidden when empty');
  assert($('basis-box').hidden && !$('results').hidden, 'empty result view');
}
