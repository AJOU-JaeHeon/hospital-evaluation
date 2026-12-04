// page: find
// 위치를 거부하면 오류 없이 시도·시군구 고르기로 넘어간다
var __GEO = 'denied';
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }]];
  if (p.startsWith('/api/sido/')) return [200, [{ 시군구코드: '110', 시군구명: '종로구' }]];
  if (p.startsWith('/api/sggu/110/hospitals')) return [200, [{ 병원키: 'K', 병원명: '<b>가&나</b>', 종별명: '종합', 주소: 'a"b', 거리_km: 3.456, 필요과목_충족: 1, 필요과목_전체: 2, 필요장비_충족: 0, 필요장비_전체: 0, 축소점수: null }]];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await __nodes.locate.click(); await __ticks();
  const msg = __nodes['loc-msg'];
  assert(msg.textContent.length > 0, 'fallback message shown');
  eq(msg.className, 'msg warn', 'same warning style as care and favorites');
  eq(__nodes.list.children.length, 0, 'no results');
  assert(!$('region-box').hidden && $('results').hidden, 'falls back to region picker');
  assert(!__log.some((e) => e.method === 'POST'), 'no POST without a position');
  assert(!__nodes.sido.hidden && !__nodes.sggu.hidden, 'selectors stay available');
  __nodes.sido._v = '11'; await __nodes.sido.change(); await __ticks();
  __nodes.sggu._v = '110'; await __nodes.sggu.change(); await __ticks();
  eq(__nodes.list.children.length, 1, 'selector search works after denial');
  const name = __nodes.list.find((n) => n.className === 'name')[0];
  eq(name.textContent, '<b>가&나</b>', 'markup shown as text');
  assert(__nodes['results-note'].textContent.indexOf('고른 시군구에 있') < 0, 'does not claim hospitals are in the chosen sggu');
}
