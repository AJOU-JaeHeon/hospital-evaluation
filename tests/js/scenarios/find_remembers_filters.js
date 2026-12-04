// page: find
// 직전 검색에는 범위·반경·정렬도 남기고 좌표는 남기지 않는다. 정렬만 바꿔도 다시 남긴다
var ROWS = [{ 병원키: 'A', 병원명: '병원A', 종별명: '종합병원', 주소: 'x', 결과구분: '등급', 등급: 1, 거리_km: 2.2 }];
var __routes = (p) => {
  if (p === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (p === '/api/near') return [200, ROWS];
  return [200, []];
};
//--run
const saved = () => JSON.parse(__session['hospital-search-context-v1']);
async function run() {
  // 주소의 값은 화면이 뜰 때 읽으므로 여기서는 화면의 칸을 직접 바꾼다
  Object.assign($('find-filters').dataset, { item: '12' });
  await __ticks(100);
  const ten = document.createElement('option');
  ten.value = '10';
  $('radius').append(ten);
  $('radius').value = '10';
  $('grade-scope').value = 'all';
  await $('locate').click(); await __ticks(100);
  eq(saved().sort, 'distance', 'default sort');
  await $('sort-grade').click();
  eq(JSON.stringify(saved()), JSON.stringify({ item: '12', sido: '', sggu: '', scope: 'all', radius: '10', sort: 'grade' }), 'saved');
  await $('sort-distance').click();
  eq(saved().sort, 'distance', 'sort saved again');
  eq(saved().scope, 'all', 'scope kept');
  assertNoCoordsLeak();
}
