// page: find
// 검색 반경을 바꾸면 내 위치 POST와 행정구역 GET 양쪽에 같은 반경을 보낸다
var __routes = (path) => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (path === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (path === '/api/sido/25/sggu') return [200, [{ 시군구코드: '250001', 시군구명: '동구' }]];
  return [200, []];
};
//--run
async function run() {
  const select = $('radius');
  for (const value of ['', '1', '10', '50', '100']) {
    const option = document.createElement('option');
    option.value = value;
    select.append(option);
  }
  await __ticks();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await $('locate').click();
  select.value = '10';
  await select.change(); await __ticks();
  const positions = __log.filter(e => e.path === '/api/near');
  eq(positions[0].method, 'POST', 'coordinates only in body');
  eq(JSON.parse(positions[0].body).반경_km, null, 'default all');
  eq(JSON.parse(positions[1].body).반경_km, 10, '10km in POST');
  await $('condition').click();
  await $('chips').find(n => n.dataset.code === '12')[0].click();
  await $('pick-region').click();
  $('sido').value = '25';
  await $('sido').change(); await __ticks();
  $('sggu').value = '250001';
  await $('sggu').change(); await __ticks();
  assert(__log.some(e => e.method === 'GET' && e.path.endsWith('/hospitals?item=12&scope=top&radius=10')), '10km in GET');
  select.value = '';
  await select.change(); await __ticks();
  assert(__log.at(-1).path.endsWith('/hospitals?item=12&scope=top'), 'all omits radius');
  assertNoCoordsLeak();
}
