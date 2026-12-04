// page: detail
// 상세 화면은 공식 평가, 진료·시설, 분석, 방문 정보를 한 문서에 둔다.
var __SEARCH_INIT = { item: '12', sido: '25', sggu: '250001' };
var __MAPLIBRE = true;
var DETAIL = {
  기본: { 병원키: 'A', 병원명: '병원A', 종별명: '종합병원', 시도명: '대전', 시군구명: '동구', 주소: '대전 동구 가길 1 & #2?', 전화번호: '(042) 123-4567', 개설일: '1994-04-25', 총의사수: 10, 의과전문의수: 5, 총병상수: 0, 위도: 36.5, 경도: 127.5 },
  평가: [{ 항목코드: '01', 항목명: '급성기뇌졸중', 결과구분: '등급제외', 등급: null }, { 항목코드: '12', 항목명: '대장암', 결과구분: '등급', 등급: 1 }, { 항목코드: '24', 항목명: '기타항목', 결과구분: '양호', 등급: null }],
  진료과목: Array.from({ length: 8 }, (_, i) => ({ 과목명: '진료과' + i, 전문의수: i })),
  장비: [{ 장비명: 'CT', 대수: 2 }], 간호등급: [{ 유형명: '일반', 등급: 'A' }], 품질: null, 기여항목: []
};
var __routes = path => path.startsWith('/api/hospitals/') ? [200, DETAIL] : [404, {}];
//--run
async function run() {
  await __ticks();
  assert(!$('head').hidden && !$('profile-body').hidden, 'whole profile shown');
  eq($('h-name').textContent, '병원A', 'name');
  eq($('h-sub').textContent, '종합병원 · 대전 동구', 'sub');
  eq($('h-eval').textContent, '대장암 공식 평가: 1등급', 'searched item line');
  eq($('h-top-label').textContent, '1등급 항목 1개', 'no favorable or excluded results counted as grade 1');
  const links = $('h-actions').find(n => n.tag === 'a');
  eq(links.map(a => a.attrs.href).join(' '), 'tel:042-123-4567 https://map.kakao.com/link/search/' + encodeURIComponent(DETAIL.기본.주소), 'tel and directions');
  eq($('h-addr').textContent, DETAIL.기본.주소, 'address');
  assert($('visit-facts').textContent.includes('1994년 4월 25일'), 'opening date');
  eq($('h-beds').textContent, '0개', 'published zero preserved');
  eq($('h-depts').textContent, '8개', 'published departments');
  eq($('grade-list').find(n => n.tag === 'h3').map(n => n.textContent).join(','), '암,심뇌혈관,그 밖', 'group order');
  const tables = $('grade-list').find(n => n.tag === 'table');
  assert(tables.every(table => table.className === 'tbl data grade-table'), 'official grades use KRDS tables');
  const results = $('grade-list').find(n => n.tag === 'tbody').flatMap(body => body.children);
  eq(results.map(row => row.textContent).join(','), '대장암1등급,급성기뇌졸중등급제외,기타항목양호', 'grades');
  assert(results.every(row => row.children[0].attrs.scope === 'row'), 'item names identify their table rows');
  eq($('dept-list').children.length, 6, 'six departments in preview');
  eq($('dept-rest').textContent, '진료과66명진료과77명', 'full list preserved');
  assert(!$('dept-more').hidden && $('equip-more').hidden, 'expand only long lists');
  eq($('equip-list').textContent + $('nurse-list').textContent, 'CT2대일반A등급', 'facility');
  eq(__map.pins.length, 1, 'one marker for this hospital');
  eq(__map.pins[0].element.attrs.title, '병원A', 'named marker');
  eq(__map.instances[0].center[1], DETAIL.기본.위도, 'centered on the hospital');
  eq(__map.instances[0].zoom, 15, 'street-level single-place zoom');
  eq(__map.dots, 0, 'no user location');
  __map.instances.at(-1).fire('error');
  await __ticks();
  eq($('map-open').children[0].attrs.href, links[1].attrs.href, 'direct map fallback keeps public hospital address');
  assert($('profile-map').hidden && !$('map-fallback').hidden && !$('profile-body').hidden, 'map failure keeps details');
}
