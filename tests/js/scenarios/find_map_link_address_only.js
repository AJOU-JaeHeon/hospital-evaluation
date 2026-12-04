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
  await pick('12').click(); await $('locate').click(); await __ticks();
  const a = links().find((n) => (n.attrs.href || '').includes('map.kakao.com'));
  eq(a.attrs.href, 'https://map.kakao.com/link/search/' + encodeURIComponent(ROWS[0].주소), 'address only');
  eq(a.attrs.target, '_blank', 'new window');
  eq(a.attrs.rel, 'noopener noreferrer', 'rel');
  eq(a.textContent, '카카오맵에서 보기 ↗', 'visible external indicator');
  eq(a.attrs['aria-label'], '병원A 카카오맵에서 보기 (새 창)', 'accessible name includes the hospital');
  const favorite = $('list').find(n => n.tag === 'button' && n.className.includes('candidate-favorite'))[0];
  eq(favorite.attrs['aria-label'], T.favAdd + ': 병원A', 'favorite on result card');
  await favorite.click();
  eq(JSON.parse(__store['hospital-favorites-v1']).hospitals.join(','), 'A', 'favorite saved in this browser');
  await favorite.click();
  eq(JSON.parse(__store['hospital-favorites-v1']).hospitals.length, 0, 'favorite removed');
  eq($('condition').textContent, '‹ 대장암 · 내 위치 ✎', 'location condition');
  assertNoCoordsLeak();
}
