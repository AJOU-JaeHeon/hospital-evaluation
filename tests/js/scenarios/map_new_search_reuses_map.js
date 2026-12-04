// page: find
var __MAPLIBRE = true;
var ROWS = ['A', 'B', 'C'].map((k, i) => ({ 병원키: k, 병원명: '병원' + k + '<img src=x>', 주소: '주소', 전화번호: '042-123-4567', 위도: 36.5 + i / 100, 경도: 127.5, 거리_km: i + 1, 결과구분: '등급', 등급: 1 }));
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/sido') return [200, [{ 시도코드: '25', 시도명: '대전' }]];
  if (p === '/api/near') return [200, ROWS];
  return [404, {}];
};
const pick = (code) => $('chips').find((n) => n.tag === 'button' && n.dataset.code === code)[0];
async function toResults() { await __ticks(); await pick('12').click(); await $('locate').click(); await __ticks(); }
const shown = () => $('list').children.map((c) => (c.hidden ? '-' : '+')).join('');
//--run
var release = null;
const base = __routes;
__routes = (p) => {
  if (p !== '/api/near' || release) return base(p);
  return new Promise((resolve) => { release = () => resolve([200, ROWS]); });
};
async function run() {
  await __ticks(); await pick('12').click();
  $('locate').click(); await __ticks();
  await $('condition').click(); await pick('12').click();
  ROWS = ROWS.slice(0, 2);
  const old = release;
  await $('locate').click(); await __ticks();
  eq(__map.pins.length, 2, 'new pins');
  ROWS = ROWS.concat(ROWS);
  old(); await __ticks();
  eq(__map.pins.length, 2, 'late answer is not drawn');
  await $('condition').click(); await pick('12').click();
  ROWS = ROWS.slice(0, 1);
  await $('locate').click(); await __ticks();
  eq(__map.maps, 1, 'map reused');
  eq(__map.pins.length, 1, 'old pins removed');
}
