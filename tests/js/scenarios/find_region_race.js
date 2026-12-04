// page: find
// 시도 변경과 위치 권한 응답의 순서를 뒤집어도 마지막 선택으로 검색한다.
var finishFirst;
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '급성' }, { 항목코드: '13', 항목명: '다른 항목' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }, { 시도코드: '26', 시도명: '울산' }]];
  if (p === '/api/sido/11/sggu') return new Promise(resolve => { finishFirst = resolve; });
  if (p === '/api/sido/26/sggu') return [200, [{ 시군구코드: '260', 시군구명: '동구' }]];
  if (p.startsWith('/api/sggu/260/hospitals')) return [200, []];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  let deny;
  navigator.geolocation.getCurrentPosition = (ok, err) => { deny = err; };
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  const locating = __nodes.locate.click();
  __nodes.sido.value = '11'; await __nodes.sido.change();
  __nodes.sido.value = '26'; await __nodes.sido.change(); await __ticks();
  finishFirst([200, [{ 시군구코드: '110', 시군구명: '종로구' }]]); await __ticks();
  assert(__nodes.sggu.children.some(o => o.value === '260'), 'slow old response ignored');
  __nodes.sggu.value = '260'; await __nodes.sggu.change(); await __ticks();
  deny({code: 1}); await locating;
  await $('condition').click();
  await $('chips').find(n => n.dataset.code === '13')[0].click();
  await $('region-go').click(); await __ticks();
  assert(__log.some(e => e.path === '/api/sggu/260/hospitals?item=13&scope=top'), 'new item used after late denial');
}
