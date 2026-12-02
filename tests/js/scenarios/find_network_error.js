// page: find
// 서버가 꺼졌을 때(fetch가 던짐)
var __routes = (p) => { throw new Error('offline'); };
//--run
async function run() {
  await __ticks();
  assert(__nodes['results-msg'].textContent.length > 0, 'message shown');
  assert(__nodes['results-msg'].className.indexOf('warn') >= 0, 'warn');
}
