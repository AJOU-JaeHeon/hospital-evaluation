// page: home
var askCount = 0;
var officialPanel = {
  평가주기: 2, 평가차수: 1, 진료시작일: '2022-07-01', 진료종료일: '2023-06-30', 차수결과: '등급', 차수등급: 1,
  지표: [
    { 지표코드: 'LIC2207', 지표명: '국소 림프절 절제 및 검사율', 공시비율: 100, 전체병원기준비율: 96.1 },
    { 지표코드: 'LIC3302', 지표명: '수술 후 30일 재입원율', 공시비율: 0, 기관기준유형: '예측재입원율95상한', 예측재입원율상한: 4.38 },
  ],
};
var candidates = ['A', 'B', 'C'].map((key, i) => ({ 병원명: key, 병원키: key, 결과구분: '등급', 등급: 1, 거리_km: i + 1 }));
var __routes = path => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }, { 항목코드: '13', 항목명: '위암' }]];
  if (path === '/api/sido') return [200, []];
  if (path === '/api/ask') {
    askCount++;
    if (askCount === 1) return [200, { ok: true, 검색조건: {
      item: '12', itemName: '대장암', sido: '110000', sidoName: '서울', sggu: '110001', sgguName: '종로구',
      origin: 'region', scope: 'all', sort: 'distance', radius: null,
    } }];
    return [200, { ok: true, rows: [candidates[0], candidates[0]], 공시항목: '12', 잘림: false }];
  }
  if (path.startsWith('/api/sggu/')) return [200, candidates];
  if (path === '/api/hospitals/A') return [200, { 기본: { 병원키: 'A', 병원명: 'A' }, 대장암공시: officialPanel }];
  if (path === '/api/hospitals/B') return [200, { 기본: { 병원키: 'B', 병원명: 'B' } }];
  if (path === '/api/hospitals/C') return [200, { 기본: { 병원키: 'C', 병원명: '다른 병원명' }, 대장암공시: officialPanel }];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  const ask = async (question) => {
    $('ask-input').value = question;
    for (const submit of $('ask-form').listeners.submit) await submit({ preventDefault() {} });
    await __ticks();
    return $('ask-log').children.at(-1);
  };
  const open = async (node) => {
    node.open = true;
    await node.listeners.toggle[0]();
  };
  const panels = (node) => node.find(n => n.className === 'ask-disclosure');
  const list = await ask('종로 근처 대장암 병원');
  const [a, b, c] = panels(list);
  assert(a && b && c && !a.open, 'candidate evidence loads only after opening');
  eq(__log.filter(r => r.path.startsWith('/api/hospitals/')).length, 0, 'no detail lookup for folded previews');
  await open(a);
  assert(a.textContent.includes('2022-07-01 ~ 2023-06-30'), 'uses the official period');
  assert(a.textContent.includes('0.00%') && a.textContent.includes('4.38%'), 'observed zero and prediction bound stay distinct');
  assert(a.find(n => n.attrs.href === '/병원/A#colorectal-disclosure').length, 'opens the same evidence in detail');
  await open(a);
  eq(__log.filter(r => r.path === '/api/hospitals/A').length, 1, 'already loaded facts are reused');
  await open(b);
  assert(b.textContent.includes('세부 공시를 확인하지 못했습니다') && !b.textContent.includes('%'), 'missing evidence is not zero');
  await open(c);
  assert(c.textContent.includes('일치하는 기관') && !c.textContent.includes('4.38%'), 'mismatched identity hides evidence');

  const item = list.find(n => n.tag === 'select')[0];
  item.value = '13';
  await item.change();
  eq(panels(list).length, 0, 'other diseases do not show colorectal facts');
  const named = await ask('A 병원 대장암 재입원율');
  const direct = panels(named);
  eq(direct.length, 1, 'duplicate candidate is only shown once');
  assert(direct[0].open, 'the named hospital opens its evidence immediately');
  await open(direct[0]);
  assert(direct[0].textContent.includes('0.00%'), 'both answer paths use the same official table');
}
