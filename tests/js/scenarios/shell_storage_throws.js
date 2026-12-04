// page: find
// localStorage가 던져도 화면은 초기화되고 큰 글씨 단추는 켜고 꺼진다
var __STORAGE = 'throws';
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }]];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  const btn = __nodes['large-text'];
  const root = document.documentElement;
  eq(__nodes.chips.children.length, 1, 'items loaded');
  eq(__nodes.sido.children.length, 2, 'regions loaded');
  eq(btn.attrs['aria-pressed'], 'false', 'off at load');
  eq(root.dataset.large, undefined, 'no attribute at load');
  await btn.click();
  eq(root.dataset.large, '1', 'on');
  eq(btn.attrs['aria-pressed'], 'true', 'pressed');
  await btn.click();
  eq(root.dataset.large, undefined, 'off again');
  eq(btn.attrs['aria-pressed'], 'false', 'released');
  eq(Object.keys(__store).length, 0, 'nothing stored');
}
