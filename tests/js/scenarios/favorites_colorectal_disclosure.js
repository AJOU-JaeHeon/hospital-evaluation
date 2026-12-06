// page: favorites
// 공개된 0%와 기관 단위 상세 미제공을 구분하고, 서로 다른 자료판은 같은 표에 넣지 않는다.
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B'], ltc: [] });
var __SEARCH_INIT = { item: '12' };
var panels = {
  A: { 차수결과: '등급', 차수등급: 1 },
  B: { 차수결과: null, 기존결과: '등급제외' },
};
var __routes = path => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }, { 항목코드: '13', 항목명: '위암' }]];
  if (path === '/api/sido') return [200, []];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.split('/').pop();
    const panel = Object.assign(panels[key], {
      공시차수코드: 'HIRA-17-2-1', 자료판번호: 1, 평가주기: 2, 평가차수: 1,
      진료시작일: '2022-07-01', 진료종료일: '2023-06-30',
      지표: [
        { 지표코드: 'LIC2207', 지표명: '림프절 검사율', 전체병원기준비율: 96.1, 공시비율: key === 'A' ? 100 : null },
        { 지표코드: 'LIC3302', 지표명: '30일 재입원율', 기관기준유형: '예측재입원율95상한',
          공시비율: key === 'A' ? 0 : null, 예측재입원율상한: key === 'A' ? 4.38 : null },
      ],
    });
    return [200, { 기본: { 병원키: key, 병원명: key }, 대장암공시: panel }];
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
  const block = result.find(n => n.className === 'colorectal-disclosure')[0];
  const rows = block.find(n => n.tag === 'tbody')[0].children;
  assert(rows[0].children[2].textContent.includes('등급제외'), 'excluded status');
  eq(rows[1].children[0].textContent, '림프절 검사율전체병원 기준 96.1%', 'national reference');
  eq(rows[2].children[1].textContent, '0.00%', 'disclosed zero');
  eq(rows[2].children[2].textContent, '—', 'unavailable rate');
  eq(rows[3].children[1].textContent, '4.38%', 'distinct prediction bound');
  $('compare-item').value = '13';
  await $('compare-item').change();
  assert(!result.find(n => n.className === 'colorectal-disclosure').length, 'belongs to colorectal assessment');
  panels.B.자료판번호 = 2;
  $('compare-item').value = '12';
  await $('compare-item').change();
  const incompatible = result.find(n => n.className === 'colorectal-disclosure')[0];
  assert(!incompatible.find(n => n.tag === 'table').length, 'only commit one vintage into the comparison table');
}
