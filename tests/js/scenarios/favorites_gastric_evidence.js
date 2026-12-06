// page: favorites
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B'], ltc: [] });
var __SEARCH_INIT = { item: '13' };
var national = {
  평가주기: 2, 평가차수: 1, 진료시작일: '2022-07-01', 진료종료일: '2023-06-30',
  지표: [
    { 지표명: '내시경 절제술 치료 내용 기록 충실률', 전국공시비율: 98.4, 평가기관수: 141, 대상건수: 4033 },
    { 지표명: '불완전 내시경 절제술 후 추가 위절제술 실시율', 전국공시비율: 95.0, 평가기관수: 86, 대상건수: 498 },
  ],
};
var research = {
  시험: { 등록번호: 'NCT01456598', 시험명: 'KLASS-02', 등록기관명: 'Ajou University Hospital' },
  병원소속확인논문수: 1, 출판시작연도: 2019, 출판종료연도: 2022, 확인일: '2026-12-06',
  논문: [{ PMID: '30829698', 연도: 2019, 결과범위: '수술 후 단기 결과', 기관소속: '아주대학교병원',
    연결출처URL: 'https://klass.or.kr/trial/sub02.html' }],
};
var __routes = path => {
  if (path === '/api/items') return [200, [{ 항목코드: '13', 항목명: '위암' }, { 항목코드: '15', 항목명: '폐암' }]];
  if (path === '/api/sido') return [200, []];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.split('/').pop();
    const data = { 기본: { 병원키: key, 병원명: key }, 평가: [{ 항목코드: '13', 결과구분: '등급', 등급: 1 }] };
    data.위암근거 = key === 'A' ? { 전국: national, 연구: research } : { 전국: national };
    return [200, data];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  for (const input of $('fav-hospitals').find(n => n.tag === 'input')) {
    input.checked = true;
    await input.change();
  }
  const result = $('compare-result');
  const section = () => result.find(n => n.className === 'gastric-evidence')[0];
  const block = section();
  assert(block.textContent.includes('병원별 세부 비율은 현재 미확인'), 'separates national and hospital values');
  eq(block.find(n => n.tag === 'table').length, 1, 'one national table for both candidates');
  assert(block.find(n => n.tag === 'tr')[0].textContent.includes('전국 비율'), 'explicit national scope');
  assert(block.textContent.includes('98.4%') && block.textContent.includes('4,033건'), 'public values from the report');
  assert(block.textContent.includes('등록 시험 1건 · 병원 소속 확인 논문 1편'), 'trial and paper counts are separate');
  assert(block.find(n => n.attrs.href === 'https://clinicaltrials.gov/study/NCT01456598').length, 'official trial record');
  assert(block.find(n => n.attrs.href === 'https://pubmed.ncbi.nlm.nih.gov/30829698/').length, 'official paper record');
  $('compare-item').value = '15';
  await $('compare-item').change();
  assert(!section(), 'gastric evidence only belongs to gastric cancer');
}
