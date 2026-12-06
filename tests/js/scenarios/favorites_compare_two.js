// page: favorites
// 담은 병원 두 곳의 항목·거리·종별·주소를 비교한다. 위치도 비교할 때만 쓴다
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B', 'C'], ltc: [] });
var __SEARCH_INIT = { item: '12', sido: '11', sggu: '110001' };
var __routes = (path) => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (path === '/api/sido') return [200, [{ 시도코드: '11', 시도명: '서울' }]];
  if (path === '/api/sido/11/sggu') return [200, [
    { 시군구코드: '110001', 시군구명: '종로구', 시도명: '서울', 대표위도: 37.5, 대표경도: 127.0 },
  ]];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.slice('/api/hospitals/'.length);
    return [200, {
      기본: { 병원키: key, 병원명: '시험병원' + key, 종별명: '종합병원', 주소: '시험주소' + key,
        위도: key === 'A' ? 37.5 : 37.51, 경도: 127.0 },
      평가: [{ 항목코드: '12', 결과구분: '등급', 등급: key === 'A' ? 1 : 2 }],
    }];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const [first, second, third] = $('fav-hospitals').find(n => n.tag === 'input');
  assert($('compare-result').hidden, 'starts hidden');
  first.checked = true;
  await first.change();
  assert($('compare-result').hidden, 'one is not enough');
  second.checked = true;
  await second.change();
  const result = $('compare-result');
  assert(!result.hidden && third.disabled && !$('compare-jump').hidden, 'two only');
  const table = result.find(n => n.tag === 'table')[0];
  eq(table.find(n => n.tag === 'tr').map(row => row.textContent).join('|'),
    '비교 항목시험병원A시험병원B|대장암 공식 평가1등급2등급|평가 기간기간 미확인기간 미확인|직선거리0.0km1.1km|병원 종류종합병원종합병원|주소시험주소A시험주소B|길찾기카카오맵 길찾기 ↗카카오맵 길찾기 ↗',
    'rows with the previous district and item');
  assert($('compare-basis').textContent.includes('종로구 대표 위치'), 'district basis');
  const requests = __log.length;
  const directions = () => result.find(n => n.attrs.href?.startsWith('https://map.kakao.com/link/to/')).map(n => n.attrs.href).join('|');
  const publicDestinations = directions();
  assert(publicDestinations.includes(',37.5,127'), 'uses the hospital destination');
  await $('compare-locate').click();
  eq($('compare-basis').textContent, '내 위치에서 잰 직선거리입니다.', 'current-position basis');
  eq(__log.length, requests, 'position calculated in browser');
  eq(directions(), publicDestinations, 'adding my position leaves directions destinations unchanged');
  eq(__store['hospital-favorites-v1'], __STORE_INIT, 'comparison does not change saved hospitals');
  eq(__session['hospital-search-context-v1'], JSON.stringify(__SEARCH_INIT), 'location is not stored');
  first.checked = false;
  await first.change();
  assert(result.hidden && !third.disabled, 'comparison resets on deselection');
}
