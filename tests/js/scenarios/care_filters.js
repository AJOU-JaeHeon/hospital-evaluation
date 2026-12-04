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
// A·B등급만, 정원 세 구간. 정원이 없는 곳은 구간에서 빠지고 개수를 알린다
var HOMES = [home(1, { 입소정원: 29 }), home(2, { 등급: 'B', 입소정원: 30 }), home(3, { 등급: 'C', 입소정원: 99 }), home(4, { 입소정원: 100 }), home(5, { 입소정원: null }), home(6, { 등급: null, 입소정원: null })];
var __routes = (p) => base(p) || (p === '/api/sggu/260/ltc' ? [200, body(HOMES)] : [404, {}]);
//--run
async function run() {
  await __ticks(); await pickRegion();
  eq(names(), '기관1,기관2,기관3,기관4,기관5,기관6', 'all');
  assert($('size-note').hidden, 'no note without size filter');
  await $('size-small').click();
  eq(names(), '기관1', 'under 30');
  eq($('size-small').attrs['aria-pressed'], 'true', 'pressed');
  eq($('size-all').attrs['aria-pressed'], 'false', 'others not');
  assert(!$('size-note').hidden && $('size-note').textContent.includes('2곳'), 'missing capacity counted');
  await $('size-mid').click(); eq(names(), '기관2,기관3', '30 to 99');
  await $('size-large').click(); eq(names(), '기관4', '100 or more');
  await $('only-ab').click();
  eq(names(), '기관4', 'both filters');
  assert($('size-note').textContent.includes('1곳'), 'count within grade filter');
  await $('size-all').click();
  eq(names(), '기관1,기관2,기관4,기관5', 'A and B');
  assert($('size-note').hidden, 'note gone');
  eq($('only-ab').attrs['aria-pressed'], 'true', 'pressed');
  await $('size-mid').click(); await $('only-ab').click(); await $('only-ab').click();
  eq(names(), '기관2', 'mid and AB');
  assert($('homes-title').textContent.includes('6곳'), 'title keeps total');
  HOMES.splice(1, 1);
  await pickRegion();
  eq(cards().length, 0, 'nothing matches');
  assert($('homes-count').textContent.includes('필터'), 'tells what to do');
}
