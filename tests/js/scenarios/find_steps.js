// page: find
var ROWS = [{ 병원키: 'A', 병원명: '병원A', 종별명: '종합병원', 주소: '대전 동구 가길 1 & #2?', 전화번호: '042-123-4567', 위도: 36.5, 경도: 127.5, 결과구분: '등급', 등급: 1, 거리_km: 2.2 }];
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/sido/25/sggu') return [200, [{ 시군구코드: '250001', 시군구명: '동구' }]];
  if (p.startsWith('/api/sggu/250001/hospitals')) return [200, ROWS];
  if (p === '/api/near') return [200, ROWS];
  if (p.startsWith('/api/hospitals/')) {
    const key = p.slice('/api/hospitals/'.length);
    return [200, { 기본: { 병원키: key, 병원명: '병원' + key, 종별명: '종합병원', 주소: '주소' + key }, 평가: [{ 항목코드: '12', 결과구분: '등급', 등급: key === 'A' ? 1 : 2 }] }];
  }
  return [404, {}];
};
const pick = (code) => $('chips').find((n) => n.tag === 'button' && n.dataset.code === code)[0];
const links = () => $('list').find((n) => n.tag === 'a');
//--run
async function run() {
  await __ticks();
  assert(!$('choose').hidden && !$('step-item').hidden && $('step-place').hidden && $('results').hidden, 'starts at item step');
  await pick('12').click();
  assert($('step-item').hidden && !$('step-place').hidden && $('region-box').hidden, 'place step');
  await $('pick-region').click();
  assert(!$('region-box').hidden, 'region box');
  $('sido').value = '25'; await $('sido').change(); await __ticks();
  assert($('results').hidden, 'still choosing');
  $('sggu').value = '250001'; await $('sggu').change(); await __ticks();
  assert($('choose').hidden && !$('results').hidden, 'results view');
  eq($('condition').textContent, '‹ 대장암 · 대전 동구 ✎', 'one line condition');
  assert(__log.some((e) => e.path === '/api/sggu/250001/hospitals?item=12&scope=top'), 'scope sent');
  assert(!$('basis-box').hidden && $('list').children.length === 1, 'card and basis');
  assert($('list').textContent.includes('더 보기'), 'more');
  await $('condition').click();
  assert(!$('choose').hidden && !$('step-item').hidden && $('results').hidden, 'back to choosing');
  await pick('12').click();
  await $('region-go').click(); await __ticks();
  assert(!$('results').hidden, 'same region again');
  const seen = [];
  window.renderMap = (rows, origin) => seen.push([rows.length, origin.kind]);
  await $('sort-grade').click();
  eq(JSON.stringify(seen), '[[1,"sggu"]]', 'map hook');
}
