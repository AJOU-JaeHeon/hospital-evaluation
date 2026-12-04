// page: detail
// 직전 위치 검색은 좌표 없이 복원한다. #model은 자료를 받은 다음 분석 절로 이동한다.
var __SEARCH_INIT = { item: '12', sido: '', sggu: '' };
var __HASH = '#model';
var DETAIL = { 기본: { 병원명: '병원A', 종별명: '종합병원', 시도명: '대전', 시군구명: '동구', 주소: '대전 동구 가길 1 & #2?', 전화번호: '(042) 123-4567', 총의사수: 10, 의과전문의수: 5, 총병상수: 300, 위도: 36.5, 경도: 127.5 },
  평가: [{ 항목코드: '01', 항목명: '급성기뇌졸중', 결과구분: '등급제외', 등급: null }, { 항목코드: '12', 항목명: '대장암', 결과구분: '등급', 등급: 1 }, { 항목코드: '24', 항목명: '기타항목', 결과구분: '양호', 등급: null }],
  진료과목: [{ 과목명: '내과', 전문의수: 3 }], 장비: [{ 장비명: 'CT', 대수: 2 }], 간호등급: [{ 유형명: '일반', 등급: 1 }], 품질: null, 기여항목: [] };
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }, { 항목코드: '18', 항목명: '폐렴' }]];
  if (p.startsWith('/api/hospitals/')) return [200, DETAIL];
  return [404, { detail: 'x' }];
};
//--run
async function run() {
  let reached = false;
  $('model').scrollIntoView = () => { reached = true; };
  await __ticks();
  eq($('back-link').attrs.href, '/찾기?item=12&origin=loc', 'back to location step');
  assert(reached && !$('profile-body').hidden, 'fragment scrolls after loading');
  assert(!$('noscore').hidden, 'no score text in analysis');
  assertNoCoordsLeak();
}
