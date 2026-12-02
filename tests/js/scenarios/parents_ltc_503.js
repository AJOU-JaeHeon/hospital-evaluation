// page: parents
// DB가 막혀 503(message)이면 화면에 그 문장이 보인다
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }]];
  if (p.startsWith('/api/sido/')) return [200, [{ 시군구코드: '260001', 시군구명: '동구' }]];
  return [503, { ok: false, message: '데이터베이스에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.' }];
};
//--run
async function run() {
  await __ticks();
  __nodes.sido._v = '26'; await __nodes.sido.change(); await __ticks();
  __nodes.sggu._v = '260001'; await __nodes.sggu.change(); await __ticks();
  eq(__nodes.status.textContent, '데이터베이스에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.', 'message');
  assert(__nodes['homes-sec'].hidden && __nodes['supply-sec'].hidden, 'no data sections');
}
