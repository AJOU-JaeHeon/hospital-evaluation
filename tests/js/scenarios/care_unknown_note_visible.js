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
// 시군구를 확인하지 못한 안내는 두 보기 모두에서 접히지 않은 자리에 남는다
var NOTE;
var __routes = (p) => {
  if (base(p)) return base(p);
  const code = p === '/api/sggu/260/ltc' ? __COPY.UNKNOWN_MATCH : __COPY.UNKNOWN_CODE;
  return [200, body([], [], { 안내: code })];
};
//--run
async function run() {
  await __ticks();
  for (const [code, name] of [['260', 'UNKNOWN_MATCH'], ['261', 'UNKNOWN_CODE']]) {
    await pickRegion(code);
    eq($('homes-info').textContent, __COPY[name], name + ' in list');
    assert(!$('homes-sec').hidden && !$('homes-info').hidden, 'visible');
    assert($('care-filters').hidden, 'no filters without homes');
    await $('kind-hosp').click();
    eq($('supply-info').textContent, __COPY[name], name + ' stays');
    assert(!$('supply-sec').hidden && !$('supply-info').hidden && $('supply-box').hidden, 'outside the folded box');
    await $('kind-homes').click();
  }
}
