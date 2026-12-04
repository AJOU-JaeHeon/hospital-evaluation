// page: detail
// 머리(평가 한 줄, 전화, 길찾기, 관심)와 탭 세 개. 탭은 키보드로 고를 수 있고 공식 평가는 묶음 순이다
var __SEARCH_INIT = { item: '12', sido: '25', sggu: '250001' };
var DETAIL = { 기본: { 병원명: '병원A', 종별명: '종합병원', 시도명: '대전', 시군구명: '동구', 주소: '대전 동구 가길 1 & #2?', 전화번호: '(042) 123-4567', 총의사수: 10, 의과전문의수: 5, 총병상수: 300, 위도: 36.5, 경도: 127.5 },
  평가: [{ 항목코드: '01', 항목명: '급성기뇌졸중', 결과구분: '등급제외', 등급: null }, { 항목코드: '12', 항목명: '대장암', 결과구분: '등급', 등급: 1 }, { 항목코드: '24', 항목명: '기타항목', 결과구분: '양호', 등급: null }],
  진료과목: [{ 과목명: '내과', 전문의수: 3 }], 장비: [{ 장비명: 'CT', 대수: 2 }], 간호등급: [{ 유형명: '일반', 등급: 1 }], 품질: null, 기여항목: [] };
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }, { 항목코드: '18', 항목명: '폐렴' }]];
  if (p.startsWith('/api/hospitals/')) return [200, DETAIL];
  return [404, { detail: 'x' }];
};
//--run
const selected = () => ['grades', 'analysis', 'facility'].map((n) => $('tab-' + n).attrs['aria-selected'] + ':' + !$('panel-' + n).hidden).join(' ');
const key = async (name, k) => { for (const f of $('tab-' + name).listeners.keydown) f({ key: k, preventDefault() {} }); };
async function run() {
  await __ticks();
  assert(!$('tablist').hidden, 'tabs shown');
  eq(selected(), 'true:true false:false false:false', 'first tab');
  eq($('h-name').textContent, '병원A', 'name');
  eq($('h-sub').textContent, '종합병원 · 대전 동구', 'sub');
  eq($('h-eval').textContent, '대장암 공식 평가: 1등급', 'searched item line');
  const links = $('h-actions').find((n) => n.tag === 'a');
  eq(links.map((a) => a.attrs.href).join(' '), 'tel:042-123-4567 https://map.kakao.com/link/search/' + encodeURIComponent(DETAIL.기본.주소), 'tel and directions');
  const groups = $('grade-list').find((n) => n.tag === 'h3').map((n) => n.textContent);
  eq(JSON.stringify(groups), JSON.stringify(['암', '심뇌혈관', '그 밖']), 'group order');
  eq($('grade-list').find((n) => n.tag === 'li').map((n) => n.textContent).join(','), '대장암1등급,급성기뇌졸중등급제외,기타항목양호', 'grades');
  eq($('h-addr').textContent, '주소: ' + DETAIL.기본.주소, 'address');
  eq($('h-tel').textContent, '전화번호: (042) 123-4567', 'phone');
  eq($('h-counts').textContent, '총의사수 10 · 의과전문의수 5 · 총병상수 300', 'counts');
  eq($('dept-list').textContent + $('equip-list').textContent + $('nurse-list').textContent, '내과3CT2일반1', 'facility');
  await $('tab-analysis').click();
  eq(selected(), 'false:false true:true false:false', 'click');
  eq($('tab-analysis').attrs.tabindex + $('tab-grades').attrs.tabindex, '0-1', 'roving tabindex');
  await key('analysis', 'ArrowRight');
  eq(selected(), 'false:false false:false true:true', 'right');
  assert(document.activeElement === $('tab-facility'), 'focus follows');
  await key('facility', 'ArrowRight');
  eq(selected(), 'true:true false:false false:false', 'wraps');
  await key('grades', 'ArrowLeft');
  eq(selected(), 'false:false false:false true:true', 'left wraps');
  await key('facility', 'Home');
  eq(selected(), 'true:true false:false false:false', 'home');
  await key('grades', 'End');
  eq(selected(), 'false:false false:false true:true', 'end');
}
