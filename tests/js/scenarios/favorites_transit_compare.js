// page: favorites
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B', 'C'], ltc: [] });
const checkedLeg = (seconds, fare) => ({상태: '조회 완료', 시간_초: seconds, 요금_원: fare, 환승: 1});
var __routes = path => {
  if (path === '/api/items' || path === '/api/sido') return [200, []];
  if (path === '/api/transit/status') return [200, {설정됨: true}];
  if (path === '/api/transit/origins') return [200, {출발지: [{이름: '서울역', 주소: '서울 중구', lat: 37.5547, lon: 126.9707}]}];
  if (path === '/api/transit/compare') return [200, {조회시각: '2026-12-05T12:05:00+00:00', 경로: [
    {병원키: 'B', 가는길: checkedLeg(1500, null), 오는길: checkedLeg(2400, 2100)},
    {병원키: 'A', 가는길: checkedLeg(600, 1700), 오는길: checkedLeg(900, 2300)},
  ]}];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.split('/').pop();
    return [200, {기본: {병원키: key, 병원명: '시험병원' + key, 위도: 37.5, 경도: 127.0}, 평가: []}];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const choices = $('fav-hospitals').find(node => node.tag === 'input');
  for (const node of choices.slice(0, 2)) { node.checked = true; await node.change(); }
  const root = $('compare-result');
  const panel = root.find(node => node.className === 'transit-panel')[0];
  assert(panel && !__log.some(req => req.path.startsWith('/api/transit/')), 'no transit request before opening');
  panel.open = true; await panel.listeners.toggle[0]();
  const field = (id) => panel.find(node => node.attrs.id === id)[0];
  const button = (text) => panel.find(node => node.tag === 'button' && node.textContent === text)[0];
  field('transit-keyword').value = '서울역';
  await button('출발지 찾기').click();
  field('transit-origin').value = '0'; await field('transit-origin').change();
  await button('선택한 출발지로 비교').click();
  const requests = __log.filter(req => req.path === '/api/transit/compare');
  eq(requests.length, 1, 'only the selected pair is sent');
  const sent = JSON.parse(requests[0].body);
  eq(sent.병원키.join(','), 'A,B', 'the third saved hospital is left out');
  assert(sent.lat === 37.5547 && sent.lon === 126.9707, 'public origin selected');
  const result = panel.find(node => node.className === 'transit-results')[0];
  assert(result.textContent.includes('1회 왕복 시간25분1시간 5분'), 'both directions are summed');
  assert(result.textContent.includes('1회 왕복 교통비4,000원별도 확인'), 'missing fare does not become zero');
  assert(!result.textContent.includes('교통비가'), 'no fare difference for incomplete quote');
  const visits = field('transit-visits');
  visits.value = '2'; visits.listeners.input[0]();
  assert(result.textContent.includes('2회 누적 시간50분2시간 10분'), 'visit count changes totals');
  assert(result.textContent.includes('2회 누적 교통비8,000원별도 확인'), 'visit count changes known amount only');
  eq(__log.filter(req => req.path === '/api/transit/compare').length, 1, 'recalculates without a request');
  eq(__store['hospital-favorites-v1'], __STORE_INIT, 'saved list unchanged');
  assert(!JSON.stringify(__session).includes('37.5547') && !JSON.stringify(__session).includes('서울역'), 'origin stays in memory');
}
