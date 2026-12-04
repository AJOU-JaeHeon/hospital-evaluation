// page: find
var ROWS = [{ 병원키: 'A', 병원명: '병원A', 주소: '주소', 거리_km: 1, 결과구분: '양호' },
  { 병원키: 'B', 병원명: '병원B', 주소: '주소', 전화번호: '', 거리_km: 2, 결과구분: '양호' },
  { 병원키: 'C', 병원명: '병원C', 주소: '주소', 전화번호: '02-123-4567?body=x, 02-999-9999', 거리_km: 3, 결과구분: '양호' }];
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
  await pick('12').click(); await $('locate').click(); await __ticks();
  eq($('list').children.length, 3, 'cards stay');
  const tel = links().filter((a) => (a.attrs.href || '').startsWith('tel:'));
  eq(tel.length, 1, 'only with a number');
  eq(tel[0].attrs.href, 'tel:02-123-4567', 'safe characters only');
  eq(tel[0].attrs['aria-label'], '전화: 병원C', 'accessible name includes the hospital');
  for (const [raw, want] of [['02-123-4567(내선 100)', 'tel:02-123-4567'], ['02-123-4567 내선100', 'tel:02-123-4567'],
    ['02-123-4567내선100', 'tel:02-123-4567'], ['1588-1234 1588-5678', 'tel:1588-1234'], ['(02)123-4567', 'tel:02-123-4567'],
    ['02 123 4567', 'tel:021234567'], ['대표 02-123-4567', 'tel:02-123-4567'], ['문의', null]]) {
    eq(telHref(raw), want, raw);
  }
}
