// page: parents
// 시군구 직접 선택을 마친 뒤 앞선 위치 응답이 도착해도 지역이 뒤바뀌지 않는다.
var finishPosition;
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }, { 시도코드: '11', 시도명: '서울' }]];
  if (p === '/api/sido/26/sggu') return [200, [{ 시군구코드: '260', 시군구명: '동구' }]];
  if (p === '/api/near-sggu') return new Promise(resolve => { finishPosition = resolve; });
  if (p === '/api/sggu/260/ltc') return [200, { 요양원: [], 요양병원: [], 공급: {}, 공급중앙값: {} }];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const locating = __nodes.locate.click(); await __ticks();
  __nodes.sido.value = '26'; await __nodes.sido.change(); await __ticks();
  __nodes.sggu.value = '260'; await __nodes.sggu.change(); await __ticks();
  finishPosition([200, { 시도코드: '11', 시군구코드: '110', 거리_km: 55 }]); await locating;
  eq(__nodes.sido.value, '26', 'manual province kept');
  eq(__nodes.sggu.value, '260', 'manual district kept');
  assert(__nodes.far.hidden && __nodes.basis.hidden && !__nodes.view.hidden, 'manual result still visible');
  assert(!__log.some(e => e.path.includes('/110/')), 'no result request for stale district');
}
