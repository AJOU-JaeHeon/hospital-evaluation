// page: parents

var home = (i, extra) => Object.assign({ 기관코드: 'L' + i, 기관명: '기관' + i, 주소: '주소' + i, 유형명: '노인요양시설', 입소정원: 40, 요양보호사당정원: 2.5, 간호인력당정원: 20, 평가연도: 2025, 등급: 'A', 이전주기: false, 수시연도: null, 수시등급: null, 이력: 'A', 연속A: 1, 변화: '유지' }, extra || {});
var body = (homes, hosp, more) => Object.assign({ 요양원: homes, 요양병원: hosp || [], 공급: { 입소시설수: homes.length, 입소정원: 100, 고령천명당정원: 10, A정원비율: 0.5, 평가없음정원비율: 0, 대응누락: false }, 공급중앙값: { 값: 9, 시군구수: 3 }, 안내: null }, more || {});
var base = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }, { 시도코드: '11', 시도명: '서울' }]];
  if (p === '/api/sido/26/sggu') return [200, [{ 시군구코드: '260', 시군구명: '동구' }, { 시군구코드: '261', 시군구명: '남구' }]];
  return null;
};
var pickRegion = async (code) => {
  $('sido').value = '26'; await $('sido').change(); await __ticks();
  $('sggu').value = code || '260'; await $('sggu').change(); await __ticks();
};
var cards = () => $('homes-list').children;
var names = () => cards().map((c) => c.find((n) => n.tag === 'h3')[0].textContent).join(',');
var more = (c) => c.find((n) => n.tag === 'details')[0];
// 접힌 카드에서 보이는 글자
var closedText = (c) => c.children.filter((n) => n.tag !== 'details').map((n) => n.textContent).join(' ');
var compareBtns = () => $('homes-list').find((n) => n.tag === 'button' && n.className === 'btn compare-toggle');
// 요양원은 접힌 카드로 10곳씩 보이고, 이전 주기·수시평가 표시는 접어도 보인다
var HOMES = Array.from({ length: 23 }, (_, i) => home(i + 1));
HOMES[0] = home(1, { 이전주기: true, 수시연도: 2024, 수시등급: 'B' });
HOMES[1] = home(2, { 등급: null, 평가연도: null, 입소정원: null });
var __routes = (p) => base(p) || (p === '/api/sggu/260/ltc' || p === '/api/sggu/261/ltc' ? [200, body(HOMES)] : [404, {}]);
//--run
async function run() {
  await __ticks(); await pickRegion();
  eq(cards().length, 10, 'first page');
  assert(!$('homes-more').hidden, 'more shown');
  const first = closedText(cards()[0]);
  for (const text of ['기관1', 'A', '2025', '40명', __COPY.OLD_CYCLE, __COPY.SISI_NOTE]) assert(first.includes(text), 'closed has ' + text);
  assert(!first.includes('주소1') && !first.includes('노인요양시설'), 'rest is collapsed');
  for (const text of ['주소1', '노인요양시설', '요양보호사 1명당 정원', '2.5', '직전 대비', __COPY.GEMINI_EXPLAIN_NOTICE]) assert(more(cards()[0]).textContent.includes(text), 'open has ' + text);
  const none = closedText(cards()[1]);
  assert(none.includes('평가 없음') && none.includes('정원 —') && !none.includes('0명'), 'missing values');
  assert(more(cards()[1]).textContent.includes(__COPY.NO_RECORD), 'no record kept');
  const kept = cards()[0];
  await $('homes-more').click();
  eq(cards().length, 20, 'second page');
  assert(cards()[0] === kept, 'card kept');
  await $('homes-more').click();
  eq(cards().length, 23, 'last page');
  assert($('homes-more').hidden, 'no more');
  await pickRegion('261');
  eq(cards().length, 10, 'paging reset');
}
