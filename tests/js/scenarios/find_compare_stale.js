// page: find
// 조건을 다시 고른 뒤 늦게 온 비교 응답(성공, 실패)은 버린다
var held = {};
var hold = (name) => new Promise((resolve) => { held[name] = resolve; });
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/sido/25/sggu') return [200, [{ 시군구코드: '250001', 시군구명: '동구' }]];
  if (p.startsWith('/api/sggu/250001/hospitals')) return [200, ROWS];
  if (p === '/api/near') return NEAR();
  if (p.startsWith('/api/hospitals/')) return hold(p.slice('/api/hospitals/'.length));
  return [404, {}];
};
var ROWS = ['A', 'B'].map((k) => ({ 병원키: k, 병원명: '병원' + k, 주소: '주소', 거리_km: 1, 결과구분: '양호' }));
var NEAR = () => [200, ROWS];
const pick = () => $('chips').find((n) => n.tag === 'button')[0].click();
const region = async () => {
  $('sido').value = '25'; await $('sido').change(); await __ticks();
  $('sggu').value = '250001'; await $('sggu').change(); await __ticks();
};
//--run
async function run() {
  await __ticks();
  await pick();
  const open = async () => {
    await region();
    const buttons = $('list').find((n) => n.className === 'btn compare-toggle');
    eq(buttons[0].attrs['aria-label'], '비교: 병원A', 'name before');
    await buttons[0].click(); await buttons[1].click();
    eq(buttons[0].attrs['aria-label'], '비교 선택됨: 병원A (누르면 빠집니다)', 'name after');
    const opening = $('compare-open').click(); await __ticks();
    await $('condition').click();
    return opening;
  };
  let opening = open(); await __ticks(200);
  for (const key of ['A', 'B']) held[key]([200, { 기본: { 병원키: key, 병원명: key }, 평가: [] }]);
  await opening; await __ticks();
  eq($('compare-result').children.length, 0, 'late success ignored');
  await pick();
  opening = open(); await __ticks(200);
  for (const key of ['A', 'B']) held[key]([500, {}]);
  await opening; await __ticks();
  eq($('compare-result').children.length, 0, 'late failure ignored');
}
