// page: find
// AI 링크가 내 위치 검색인데 항목이 없으면, 항목을 고른 뒤에도 위치 안내가 남는다
var __routes = (p) => p === '/api/items' ? [200, [{ 항목코드: '12', 항목명: '대장암' }]] : [200, []];
//--run
async function run() {
  $('find-filters').dataset.origin = 'loc';
  await __ticks();
  await $('chips').find((n) => n.tag === 'button')[0].click();
  assert($('loc-msg').textContent.includes('내 위치로를 눌러'), 'notice on place step');
}
