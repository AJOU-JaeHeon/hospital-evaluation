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
// 두 곳을 골라 이미 받은 값을 나란히 본다. 순위는 없고, 없는 값은 —, 평가 기준 표시는 남는다
var HOMES = [home(1, { 이전주기: true, 수시연도: 2024, 수시등급: 'B', 이력: 'A,B' }), home(2, { 등급: null, 평가연도: null, 입소정원: null, 요양보호사당정원: null, 간호인력당정원: null, 이력: null }), home(3, { 기관명: '<b>셋</b>' })];
var assessment = (score) => ({ 평가연도: 2025, 급여종류: '01.입소시설30인이상',
  영역: [{ 영역명: '기관운영(2025)', 점수: score }, { 영역명: '서비스결과(2025)', 점수: 96 }] });
var __routes = (p) => {
  if (p === '/api/sggu/260/ltc' || p === '/api/sggu/261/ltc') return [200, body(HOMES)];
  if (p === '/api/ltc-comparison?first=L1&second=L2') return [200, {
    L1: { 평가: assessment(86.5), 인력기준: { 정원구간: '30~99명', 요양보호사당정원: { 중앙값: 2.3, 기관수: 14 } } },
    L2: { 평가: null, 인력기준: null },
  }];
  if (p === '/api/ltc-comparison?first=L1&second=L3') return [200, {
    L1: { 평가: assessment(86.5), 인력기준: null },
    L3: { 평가: assessment(88.2), 인력기준: null },
  }];
  return base(p) || [404, {}];
};
const rows = () => $('compare-result').find((n) => n.tag === 'table')[0].find((n) => n.tag === 'tr').map((tr) => tr.children.map((c) => c.textContent));
//--run
async function run() {
  await __ticks(); await pickRegion();
  assert($('compare-bar').hidden, 'no bar');
  await compareBtns()[0].click();
  assert($('compare-bar').hidden, 'one is not enough');
  await compareBtns()[1].click();
  assert(!$('compare-bar').hidden, 'bar with two');
  assert($('compare-names').textContent.includes('기관1') && $('compare-names').textContent.includes('기관2'), 'names');
  assert(compareBtns()[2].disabled, 'max two');
  eq(compareBtns()[0].attrs['aria-pressed'], 'true', 'pressed');
  const requests = __log.length;
  await $('compare-open').click();
  eq(__log.length, requests + 1, 'only selected facilities requested');
  assert($('compare-result').textContent.includes('2.3명 (14곳)'), 'staffing benchmark and sample size');
  assert(!$('compare-result').textContent.includes('86.50점'), 'different or missing evaluations are not compared');
  const table = rows();
  eq(table.map((r) => r[0]).join('|'), '비교 항목|등급|평가연도|등급 이력|정원|요양보호사 1명당 정원|간호인력 1명당 정원', 'rows');
  eq(table[0].slice(1).join('|'), '기관1|기관2', 'pick order');
  assert(table[1][1].startsWith('A') && table[1][1].includes(__COPY.OLD_CYCLE) && table[1][1].includes(__COPY.SISI_NOTE), 'flags kept');
  eq(table.slice(1).map((r) => r[2]).join('|'), '—|—|—|—|—|—', 'missing');
  eq(table.slice(2).map((r) => r[1]).join('|'), '2025|A,B|40명|2.5|20.0', 'values');
  assert(!/순위|점수|더 좋|우수/.test($('compare-result').find((n) => n.tag === 'table')[0].textContent), 'no ranking');
  await compareBtns()[1].click();
  eq($('compare-result').children.length, 0, 'table cleared when picks change');
  await compareBtns()[2].click();
  await $('compare-open').click();
  eq(rows()[0][2], '<b>셋</b>', 'name is text');
  assert($('compare-result').textContent.includes('가장 낮은 공개 영역') && $('compare-result').textContent.includes('86.50점'), 'same year and benefit with lowest domain');
  await $('compare-clear').click();
  assert($('compare-bar').hidden && $('compare-result').children.length === 0 && !compareBtns()[2].disabled, 'cleared');
  await compareBtns()[0].click(); await compareBtns()[1].click(); await $('compare-open').click();
  await pickRegion('261');
  assert($('compare-bar').hidden && $('compare-result').children.length === 0, 'new region clears');
  eq(compareBtns()[0].attrs['aria-pressed'], 'false', 'picks gone');
  assert(!JSON.stringify(__store).includes('L1'), 'picks not stored');
}
