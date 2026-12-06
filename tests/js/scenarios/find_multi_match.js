// page: find
var MATCH_CRITERIA = [{항목코드: '15', 항목명: '폐암'}, {항목코드: '24', 항목명: '고혈압·당뇨병'}];
var MATCH_ROWS = ['A', 'B'].map((key, i) => ({
  병원키: key, 병원명: key, 종별명: '종합병원', 거리_km: i + 1, 충족수: 1,
  평가: {
    '15': {상태: '조건 충족', 결과구분: '등급', 등급: 1, 평가기간: null},
    '24': {상태: '평가 대상 다름', 결과구분: null, 등급: null, 평가기간: null},
  },
}));
var __routes = (path) => {
  if (path === '/api/items') return [200, MATCH_CRITERIA];
  if (path === '/api/health') return [200, {ok: true}];
  if (path === '/api/hospital-matches') return [200, {평가항목: MATCH_CRITERIA, 후보: MATCH_ROWS}];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.split('/').pop();
    return [200, {기본: {병원키: key, 병원명: key, 위도: 37.5, 경도: 127.01}, 평가: []}];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  assert(!$('match-picker').hidden && $('match-controls').hidden, 'choice starts in single-item mode');
  await $('match-mode').click();
  assert($('match-next').disabled, 'two items are required');
  const chooseItem = code => document.getElementById('all-items').find(n => n.dataset.code === code)[0].click();
  await chooseItem('15');
  assert($('match-next').disabled && $('step-place').hidden, 'first item stays in picker');
  await chooseItem('24');
  assert(!$('match-next').disabled, 'second item enables location');
  await $('match-next').click();
  await $('locate').click();
  await __ticks();
  const request = __log.find(row => row.path === '/api/hospital-matches');
  const sent = JSON.parse(request.body);
  eq(sent.항목코드.join(','), '15,24', 'selected criteria are sent together');
  assert(request.method === 'POST' && sent.lat === FAKE_LAT && sent.lon === FAKE_LON, 'location goes in body');
  assert($('grade-scope-field').hidden && !$('results').hidden, 'correct search controls');
  assert($('results-msg').textContent.includes('모든 조건을 충족한 병원이'), 'partial matches are explained');
  assert($('list').textContent.includes('평가 대상 다름'), 'official scope is preserved on cards');
  const buttons = $('list').find(n => n.className === 'btn compare-toggle');
  await buttons[0].click(); await buttons[1].click(); await $('compare-open').click();
  assert($('compare-result').textContent.includes('고혈압·당뇨병평가 대상 다름평가 대상 다름'), 'selected criteria are compared');
  const directions = $('compare-result').find(node => node.attrs.href?.startsWith('https://map.kakao.com/link/to/'));
  eq(directions.length, 2, 'one directions link for each hospital');
  eq(directions[0].attrs.href, 'https://map.kakao.com/link/to/A,37.5,127.01', 'only hospital destination in directions link');
  const context = JSON.parse(__session['hospital-search-context-v1']);
  eq(context.items.join(','), '15,24', 'criteria retained for return');
  assert(!('lat' in context) && !('lon' in context), 'coordinates are not stored');
  assertNoCoordsLeak();
}
