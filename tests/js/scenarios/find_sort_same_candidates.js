// page: find
async function __routes(path) {
  if (path === '/api/items') return [200, [{ 항목코드: '13', 항목명: '위암' }]];
  if (path === '/api/sido') return [200, [{ 시도코드: '23', 시도명: '대구' }]];
  if (path === '/api/sido/23/sggu') return [200, [{ 시군구코드: '230003', 시군구명: '북구' }]];
  if (path === '/api/sggu/230003/hospitals?item=13&scope=all') {
    return [200, [
      { 병원키: 'A', 병원명: 'A', 결과구분: '등급', 등급: 3, 거리_km: 2 },
      { 병원키: 'B', 병원명: 'B', 결과구분: '등급', 등급: 1, 거리_km: 3,
        숨은우수여부: true, 축소점수: 1.2, 규모예측점수: 0.4, 잔차: 0.8, 평가항목수: 7 },
    ]];
  }
  return [404, {}];
}
//--run
async function run() {
  await __ticks();
  $('grade-scope').value = 'all';
  await $('chips').find(n => n.dataset.code === '13')[0].click();
  $('sido').value = '23';
  await $('sido').change();
  await __ticks();
  $('sggu').value = '230003';
  await $('sggu').change();
  await __ticks();
  const cards = $('list');
  assert(cards.children[0].textContent.includes('공식 평가 3등급'), 'nearest is first');
  const calls = __log.length;
  await $('sort-grade').click();
  assert(cards.children[0].textContent.includes('공식 평가 1등급'), 'highest grade is first');
  assert(cards.children[0].textContent.includes('선정 이유'), 'hidden evidence is shown');
  eq($('sort-grade').attrs['aria-pressed'], 'true', 'sort state');
  await $('sort-distance').click();
  assert(cards.children[0].textContent.includes('공식 평가 3등급'), 'distance order restored');
  eq(__log.length, calls, 'sorting does not request new candidates');
}
