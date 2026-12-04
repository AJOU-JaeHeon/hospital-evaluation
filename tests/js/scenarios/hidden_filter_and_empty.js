// page: hidden
// 시도 필터, 개수 안내, 선정 이유, 전체가 빈 응답의 안내
var ROW = (key, sido) => ({ 병원키: key, 병원명: '병원' + key, 종별명: '종합병원', 시도명: sido, 시군구명: '중구',
  축소점수: 1, 규모예측점수: 0.5, 잔차: 0.5, 평가항목수: 5 });
var ROWS = [ROW('A', '서울'), ROW('B', '대전'), ROW('C', '대전')];
var __routes = (p) => p === '/api/hidden-hospitals' ? [200, ROWS] : [404, {}];
//--run
async function run() {
  await __ticks();
  const cards = () => $('hidden-list').children.length;
  eq(cards(), 3, 'all');
  eq($('hidden-status').textContent, '규모 대비 평가가 좋은 병원 3곳', 'count');
  eq($('hidden-list').find((n) => n.className === 'hidden-reason').length, 3, 'reasons');
  $('hidden-sido').value = '대전';
  await $('hidden-sido').change();
  eq(cards(), 2, 'filtered');
  eq($('hidden-status').textContent, '규모 대비 평가가 좋은 병원 2곳', 'filtered count');
  assert(!$('hidden-list').textContent.includes('병원A'), 'other region gone');
  ROWS = [];
  initHidden();
  await __ticks();
  eq(cards(), 0, 'empty list');
  eq($('hidden-status').textContent, '표시할 병원이 없습니다.', 'notice without impossible advice');
  eq($('hidden-status').className, 'msg empty', 'common empty look');
}
