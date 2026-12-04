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
// 늦게 온 위치·지역 응답은 버린다. 아래 단계 하나하나가 common.js를 뺀 경합 방어 한 줄씩을 지킨다
var held = {};
var hold = (name) => new Promise((resolve) => { held[name] = resolve; });
var NEAR, DISTRICTS_11, LTC = {};
var __routes = (p) => {
  if (p === '/api/sido/11/sggu') return DISTRICTS_11();
  if (base(p)) return base(p);
  if (p === '/api/near-sggu') return NEAR();
  const code = p.split('/')[3];
  return LTC[code] ? LTC[code]() : [200, body([home(code)])];
};
const found = [200, { 시도코드: '11', 시도명: '서울', 시군구코드: '110', 시군구명: '중구', 거리_km: 55 }];
const geo = {};
const holdGeo = () => { navigator.geolocation.getCurrentPosition = (ok, err) => { geo.ok = () => ok({ coords: { latitude: FAKE_LAT, longitude: FAKE_LON } }); geo.err = () => err({ code: 1 }); }; };
const nowGeo = () => { navigator.geolocation.getCurrentPosition = (ok) => ok({ coords: { latitude: FAKE_LAT, longitude: FAKE_LON } }); };
const quiet = (step) => {
  eq($('loc-msg').textContent, '', step + ': message');
  assert($('basis').hidden && $('far').hidden, step + ': notices');
  eq($('sggu').value, '260', step + ': district kept');
  eq(names(), '기관260', step + ': result kept');
};
//--run
async function run() {
  await __ticks();
  // 1. 늦은 위치 거부
  holdGeo();
  let locating = $('locate').click();
  assert($('locate').disabled, 'disabled while locating');
  await pickRegion();
  assert(!$('locate').disabled && $('loc-msg').textContent === '', 'manual pick releases the button');
  geo.err(); await locating; await __ticks();
  quiet('late denial');
  // 2. 늦은 위치 성공: 좌표를 보내지 않는다
  locating = $('locate').click();
  await pickRegion();
  geo.ok(); await locating; await __ticks();
  assert(!__log.some((e) => e.method === 'POST'), 'no post for stale position');
  quiet('late position');
  // 3. 늦은 near-sggu 성공
  nowGeo(); NEAR = () => hold('near');
  locating = $('locate').click(); await __ticks();
  await pickRegion();
  held.near(found); await locating; await __ticks();
  assert(!__log.some((e) => e.path === '/api/sido/11/sggu'), 'stale district not loaded');
  quiet('late near');
  // 4. 늦은 near-sggu 실패
  locating = $('locate').click(); await __ticks();
  await pickRegion();
  held.near([500, {}]); await locating; await __ticks();
  quiet('late near failure');
  // 5. 시군구 목록을 채우는 동안 직접 골랐다
  NEAR = () => found; DISTRICTS_11 = () => hold('districts');
  locating = $('locate').click(); await __ticks();
  await pickRegion();
  held.districts([200, [{ 시군구코드: '110', 시군구명: '중구' }]]); await locating; await __ticks();
  quiet('late district list');
  // 6. 앞선 요청이 끝나도 새 위치 요청의 버튼은 잠긴 채다
  NEAR = () => hold('near');
  locating = $('locate').click(); await __ticks();
  const first = held.near;
  await pickRegion();
  holdGeo();
  const second = $('locate').click();
  first(found); await locating; await __ticks();
  assert($('locate').disabled, 'newer request keeps the button locked');
  geo.err(); await second;
  assert(!$('locate').disabled && $('loc-msg').className === 'msg warn', 'location error is a warning');
  // 7. 늦은 시군구 자료(성공, 실패)
  for (const late of [[200, body([home('old')])], [503, { message: '늦은 실패' }]]) {
    LTC['261'] = () => hold('ltc');
    await pickRegion('261');
    await pickRegion('260');
    held.ltc(late); await __ticks();
    eq(names(), '기관260', 'late region response ignored');
    eq($('status').textContent, '', 'no late status');
  }
}
