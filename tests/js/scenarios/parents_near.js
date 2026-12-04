// page: parents
// 50km 미만이면 경고가 없다. 요양원이 없으면 안내 문구가 보인다
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }]];
  if (p.startsWith('/api/sido/')) return [200, [{ 시군구코드: '260001', 시군구명: '동구' }]];
  if (p === '/api/near-sggu') return [200, { 시군구코드: '260001', 시도코드: '26', 시도명: '울산', 시군구명: '동구', 거리_km: 49.9 }];
  if (p === '/api/sggu/260001/ltc') return [200, { 요양원: [], 요양병원: [], 공급: { 입소시설수: 0, 입소정원: 0, 고령천명당정원: null, A정원비율: null, 평가없음정원비율: null, 대응누락: false, 행정코드없음: false }, 공급중앙값: { 값: null, 시군구수: 0 }, 안내: __COPY.NO_LTC }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await __nodes.locate.click(); await __ticks(80);
  assert(__nodes.far.hidden, 'no far warning under 50 km');
  assert(!__nodes.basis.hidden, 'basis shown');
  eq(__nodes['homes-info'].textContent, __COPY.NO_LTC, 'NO_LTC');
  eq(__nodes['hosp-info'].textContent, __COPY.NO_GRADED_LTC_HOSPITAL, 'no graded hospitals');
  eq(__nodes['supply-info'].textContent, __COPY.NO_LTC_SUPPLY, 'no supply');
  assert(__nodes['homes-notes'].hidden, 'notes hidden when no homes');
}
