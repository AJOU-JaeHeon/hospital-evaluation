// page: parents
var __DATASETS = {
  picker: { discharge: 'true', sido: '250000', sggu: '250004' },
  'discharge-office': { district: '250004' },
  'discharge-homes-local': { district: '250004' },
};
var release;
var postpone = true;
var ltc = {
  요양원: [{ 기관코드: 'L1', 기관명: '시설 A', 등급: 'A', 입소정원: 40, 주소: '시설 소재지' }],
  요양병원: [
    { 병원키: 'B', 병원명: '병원 B', 등급: 2, 위도: null, 경도: null },
    { 병원키: 'A', 병원명: '병원 A', 등급: 1, 위도: 36, 경도: 127, 전화번호: '042-555-0123' },
  ],
};
var __routes = path => {
  if (path === '/api/sido') return [200, [{ 시도코드: '250000', 시도명: '대전' }]];
  if (path === '/api/sido/250000/sggu') return [200, [
    { 시군구코드: '250004', 시군구명: '동구', 대표위도: 36.01, 대표경도: 127.01 },
    { 시군구코드: '250005', 시군구명: '중구' },
  ]];
  if (path === '/api/sggu/250004/ltc' && postpone) return new Promise(resolve => { release = resolve; });
  if (path === '/api/sggu/250004/ltc') return [200, ltc];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const requests = () => __log.filter(e => e.path.endsWith('/ltc')).length;
  eq($('sido').value, '250000', 'public province restored');
  eq($('sggu').value, '250004', 'public district restored');
  eq($('regional-care-link').attrs.href, '/지역돌봄?sido=250000', 'link back to the same province');
  eq(requests(), 0, 'district alone does not search');

  await $('discharge-home').click();
  assert(!$('discharge-home-help').hidden && !$('discharge-office').hidden, 'pilot address desk');
  eq(requests(), 0, 'home care needs no facility query');

  await $('discharge-homes').click();
  eq(requests(), 1, 'facility query after choosing a type');
  await $('discharge-home').click();
  release([200, ltc]); await __ticks();
  assert($('homes-sec').hidden && $('hosp-sec').hidden && $('supply-sec').hidden, 'stale facility query after switching');
  assert(!$('discharge-office').hidden, 'stale response leaves home care visible');

  postpone = false;
  await $('discharge-homes').click(); await __ticks();
  assert(!$('homes-sec').hidden && !$('discharge-homes-local').hidden && $('discharge-office').hidden, 'nursing homes and their official contact list');
  assert($('homes-list').textContent.includes('정원 40명'), 'registered capacity');
  assert($('homes-list').find(n => n.attrs.href?.startsWith('https://map.kakao.com/')).length === 1, 'public address map');
  await $('discharge-hosp').click();
  eq(requests(), 2, 'same district results are reused');
  assert($('homes-sec').hidden && $('supply-sec').hidden && !$('hosp-sec').hidden, 'nursing hospitals only');
  assert($('hosp-map-area').hidden, 'map loads on request');
  const hospitalCards = $('hosp-list').children;
  assert(hospitalCards[0].textContent.includes('병원 A') && hospitalCards[0].textContent.includes('km'), 'closest hospital first');
  assert(hospitalCards[0].find(n => n.attrs.href === 'tel:042-555-0123').length === 1, 'hospital phone');
  assert(hospitalCards[1].textContent.includes(T.noData), 'missing distance stays unknown');

  await $('discharge-home').click();
  $('sggu').value = '250005'; await $('sggu').change(); await __ticks();
  assert(!$('discharge-home-help').hidden && $('discharge-office').hidden, 'other district keeps national resources');
  eq(requests(), 2, 'no request for different district in home care');
  assert(__log.every(e => e.method === 'GET'), 'no geolocation or external data send');
}
