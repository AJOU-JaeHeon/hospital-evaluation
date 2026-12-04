// page: find
var __LEAFLET = true;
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
async function run() {
  await toResults();
  const pin = () => __map.pins[1];
  assert(typeof pin().options.icon.html !== 'string', 'pin is a node');
  assert(typeof pin().popup !== 'string' && pin().popup.textContent.includes('<img src=x>'), 'popup is text');
  eq(pin().element.attrs['aria-label'], '2. 병원B<img src=x>', 'accessible name');
  pin().fire('click');
  eq(shown(), '-+-', 'second card');
  eq(pin().element.attrs['aria-current'], 'true', 'pin marked');
  assert($('map-status').textContent.includes('병원B'), 'announced');
  __map.pins[2].fire('popupopen'); // Enter 키는 click 없이 풍선만 연다
  eq(shown(), '--+', 'keyboard');
  const compare = () => $('list').find((n) => n.className === 'btn compare-toggle');
  await compare()[2].click();
  pin().fire('click');
  eq(shown(), '-++', 'picked card stays visible');
  eq(__map.pins[2].element.attrs['data-compare'], 'true', 'picked pin marked');
  assert(__map.pins[2].element.attrs['aria-label'].includes('비교 선택됨'), 'picked pin named');
  await compare()[1].click();
  assert(!$('compare-bar').hidden, 'compare across pins');
  __map.pins[0].fire('click');
  eq(shown(), '+++', 'both picks and the selected one');
  await compare()[2].click();
  eq(shown(), '-++', 'unpicked card stays while focused');
  eq(__map.pins[2].element.attrs['data-compare'], 'false', 'unmarked');
  await compare()[2].click();
  pin().fire('click');
  await $('sort-grade').click();
  eq(shown(), '-++', 'selection and picks kept after sort');
  assert($('list').find((n) => n.tag === 'a' && n.textContent === '전화').length === 3, 'call kept');
  assertNoCoordsLeak();
}
