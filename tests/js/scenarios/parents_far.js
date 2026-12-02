// page: parents
// 위치 → 시군구, 50km 이상이면 경고. 요양원·요양병원이 따로 보이고 AI 503 안내가 보인다
var __FAR = 61.234;
var __routes = (p) => {
  if (p === '/api/sido') return [200, [{ 시도코드: '26', 시도명: '울산' }]];
  if (p.startsWith('/api/sido/')) return [200, [{ 시군구코드: '260001', 시군구명: '동구' }]];
  if (p === '/api/near-sggu') return [200, { 시군구코드: '260001', 시도코드: '26', 시도명: '울산', 시군구명: '동구', 거리_km: __FAR }];
  if (p === '/api/sggu/260001/ltc') return [200, { 요양원: [{ 기관코드: 'L1', 기관명: '<햇살>&요양원', 주소: 'a', 설립주체: 'x', 유형명: '노인요양시설', 입소정원: 30, 요양보호사당정원: 2.5, 간호인력당정원: null, 평가연도: 2025, 등급: 'A', 총점: 90, 이전주기: true, 수시연도: 2024, 수시등급: 'B', 이력: 'A,B', 연속A: 2, 변화: '유지' }],
    요양병원: [{ 병원키: 'H', 병원명: '요양병원', 주소: 'z', 등급: 2, 의사수: 3, 병상수: null }],
    공급: { 입소시설수: 1, 입소정원: 30, 고령천명당정원: 12.34, A정원비율: 1, 평가없음정원비율: 0, 대응누락: true }, 공급중앙값: { 값: 9.5, 시군구수: 1234 }, 안내: null }];
  if (p === '/api/explain/ltc') return [503, { 안내: 'LLM을 지금 쓸 수 없습니다' }];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  await __ticks();
  await __nodes.locate.click(); await __ticks(80);
  eq(__nodes.basis.textContent, __COPY.LOCATION_BASIS.replace('{이름}', '울산 동구'), 'basis text');
  assert(!__nodes.far.hidden, 'far warning at 61.2 km');
  eq(__nodes.far.textContent, __COPY.LOCATION_FAR.replace('{거리}', '61.2'), 'far text');
  assert(__nodes['homes-title'].textContent.indexOf('요양원') === 0 && __nodes['hosp-title'].textContent.indexOf('요양병원') === 0, 'two separate lists');
  const homeBtns = __nodes['homes-list'].find((n) => n.tag === 'button');
  eq(homeBtns.length, 2, 'AI and favorite buttons');
  assert(homeBtns[0].attrs['aria-label'] !== homeBtns[1].attrs['aria-label'], 'distinct names');
  assert(homeBtns[0].attrs['aria-label'].indexOf('<햇살>&요양원') >= 0, 'name in label');
  await homeBtns[0].click(); await __ticks();
  assert(__nodes['homes-list'].textContent.indexOf('LLM을 지금 쓸 수 없습니다') >= 0, '503 안내');
  await homeBtns[1].click();
  eq(JSON.parse(__store['hospital-favorites-v1']).ltc[0].name, '<햇살>&요양원', 'facility name stored in browser');
  eq(__log.filter((e) => e.method === 'POST').map((e) => e.path).join(','), '/api/near-sggu,/api/explain/ltc', 'only these POSTs');
  assertNoCoordsLeak();
}
