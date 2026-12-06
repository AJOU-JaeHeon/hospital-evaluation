// page: hidden
var releaseNational;
var hospital = { 병원키: 'P', 병원명: 'P', 시도명: '부산', 시군구명: '중구', 종별명: '종합병원', 결과구분: '등급', 등급: 1 };
var evidence = { 평가항목: { 항목명: '위암' }, 공식상위수: 1, 규모예측수: 0, 숨은후보: [], 공식평가대안: [hospital] };
var __routes = async (path) => {
  if (path === '/api/hidden-hospitals') return [200, []];
  if (path === '/api/sido') return [200, [{ 시도코드: '210000', 시도명: '부산' }]];
  if (path === '/api/items') return [200, [{ 항목코드: '13', 항목명: '위암' }]];
  if (path === '/api/hidden-hospitals?item=13') {
    await new Promise(resolve => { releaseNational = resolve; });
    return [200, { ...evidence, 공식상위수: 90 }];
  }
  if (path === '/api/hidden-hospitals?item=13&sido=210000') return [200, evidence];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  assert($('hidden-coverage').hidden && $('hidden-alternatives').hidden, 'baseline keeps the original list');
  $('hidden-item').value = '13';
  const national = $('hidden-item').change();
  await __ticks();
  $('hidden-sido').value = '부산';
  await $('hidden-sido').change();
  releaseNational();
  await national;

  eq($('hidden-coverage-title').textContent, '부산 · 위암', 'regions without model candidates remain selectable');
  assert($('hidden-counts').textContent.includes('공식 1등급1곳'), 'last selection wins');
  assert($('hidden-status').textContent.includes('숨은 우수 후보가 없습니다'), 'zero model candidates are distinguished');
  eq($('hidden-list').children.length, 0, 'no model candidates introduced');
  assert(!$('hidden-alternatives').hidden, 'official result is available');
  assert($('hidden-alternatives-list').textContent.includes('위암 1등급'), 'official grade belongs to the selected item');
  assert(!$('hidden-alternatives-list').find(n => n.className === 'hidden-reason').length, 'does not label ordinary alternatives with the model');
  eq($('hidden-find-link').attrs.href, '/찾기?item=13&sido=210000', 'continues with the selected region and item');

  $('hidden-item').value = '';
  await $('hidden-item').change();
  assert($('hidden-coverage').hidden && $('hidden-alternatives').hidden, 'clears assessment details when returning to the baseline');
}
