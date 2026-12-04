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
// 요양병원은 목록과 지도. 전화와 길찾기(주소만)가 있고, 요양원과 섞이지 않는다
var __MAPLIBRE = true;
var HOSP = [{ 병원키: 'H1', 병원명: '요양병원1', 주소: '대전 동구 1&2', 등급: 1, 의사수: 3, 병상수: null, 위도: 36.5, 경도: 127.5, 전화번호: '042-123-4567' },
  { 병원키: 'H2', 병원명: '요양병원2', 주소: '주소2', 등급: 2, 의사수: null, 병상수: 5, 위도: null, 경도: null, 전화번호: null }];
var __routes = (p) => base(p) || (p === '/api/sggu/260/ltc' ? [200, body([home(1)], HOSP)] : p === '/api/sggu/261/ltc' ? [200, body([home(1)], [])] : [404, {}]);
//--run
async function run() {
  await __ticks(); await pickRegion();
  assert(!$('homes-sec').hidden && $('hosp-sec').hidden, 'homes first');
  eq(__map.maps, 0, 'no map until hospitals are shown');
  const homeLink = $('homes-list').find(a => a.tag === 'a' && a.textContent.includes('카카오맵'))[0];
  assert(homeLink.attrs.href.endsWith(encodeURIComponent('주소1')), 'nursing home address opens without SDK');
  await $('kind-hosp').click(); await __ticks();
  assert($('homes-sec').hidden && !$('hosp-sec').hidden, 'never mixed');
  assert(!$('hosp-map-area').hidden, 'map shown');
  eq(__map.pins.length, 1, 'only rows with coords');
  assert(!$('hosp-view-toggle').hidden, 'can switch view');
  const list = $('hosp-list');
  eq(list.children.length, 2, 'both in list');
  const links = list.find((n) => n.tag === 'a');
  eq(links.filter((a) => a.textContent === '전화').map((a) => a.attrs.href).join(), 'tel:042-123-4567', 'call');
  eq(links.filter((a) => a.textContent.startsWith('카카오맵')).map((a) => a.attrs.href)[0], 'https://map.kakao.com/link/search/' + encodeURIComponent('대전 동구 1&2'), 'address only');
  await __map.pins[0].element.click();
  eq(list.children[0].attrs['aria-current'], 'true', 'card marked');
  eq(list.children[1].attrs['aria-current'], 'false', 'other not');
  assert($('map-status').textContent.includes('요양병원1'), 'announced');
  await $('hosp-view-list').click();
  assert($('hosp-map-area').hidden && list.children.length === 2, 'list only keeps cards including missing coordinates');
  eq($('hosp-view-list').attrs['aria-pressed'], 'true', 'list active');
  await $('hosp-view-map').click();
  assert(!$('hosp-map-area').hidden, 'map can reopen');
  eq($('hosp-view-map').attrs['aria-pressed'], 'true', 'map active');
  __map.instances.at(-1).fire('error'); await __ticks();
  assert($('hosp-map-area').hidden && !$('map-note').hidden && list.children.length === 2, 'falls back to list');
  assert($('hosp-view-toggle').hidden, 'no broken map option');
  await pickRegion('261');
  assert($('hosp-map-area').hidden && $('map-note').hidden, 'nothing to map');
  eq($('hosp-info').textContent, __COPY.NO_GRADED_LTC_HOSPITAL, 'empty');
}
