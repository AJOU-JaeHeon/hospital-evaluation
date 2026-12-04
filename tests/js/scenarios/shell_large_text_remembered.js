// page: hidden
// 저장한 큰 글씨 설정을 읽어 켜고, 끄면 다시 저장한다
var __LARGE_INIT = '1';
var __routes = (p) => (p === '/api/hidden-hospitals' ? [200, []] : [404, { detail: 'x' }]);
//--run
async function run() {
  await __ticks();
  const btn = __nodes['large-text'];
  eq(document.documentElement.dataset.large, '1', 'restored');
  eq(btn.attrs['aria-pressed'], 'true', 'pressed');
  eq(__nodes['hidden-status'].className, 'msg empty', 'empty state look');
  await btn.click();
  eq(__store['큰글씨'], '0', 'saved off');
  await btn.click();
  eq(__store['큰글씨'], '1', 'saved on');
}
