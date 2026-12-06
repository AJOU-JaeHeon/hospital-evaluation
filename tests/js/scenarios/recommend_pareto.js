// page: recommend
var __DATASETS = { 'rec-root': { item: '12', sido: '360000', sggu: '360300', preset: 'balanced' } };
const payload = {
  항목코드: '12', 항목명: '대장암', 기준위치: '전남 목포시', 비교기준: '서울 빅5',
  가장가까운빅5_km: 304.6, 전체후보수: 84, 파레토수: 2,
  가중치: { 임상: 0.435, 인력: 0.095, 시설: 0.229, 거리: 0.241 },
  빅5기준값: { 기준명: '서울 빅5', 기준역량_평균: 98.4, 관련전문의_중앙값: 89, 핵심장비_중앙값: 26, 수술안전_평균: 90.1, 간호점수_평균: 88.0, 필요과목_전체: 4 },
  모델근거: {
    질환군: '계획 수술·암·입원', 반감거리_km: 80.0, 감쇠지수_p: 1.5, 안전사전평균: 60.3, 축소상수_k: 1.0, 간호중립평균: 50.7, 모수크기: 133,
    세부CRITIC가중치: { 선택질환: 0.325, 수술안전: 0.126, 필수과목: 0.093, 관련전문의: 0.090, 핵심장비: 0.064, 간호등급: 0.302 },
    상위객관가중치: { 임상: 0.374, 인력: 0.123, 시설: 0.295, 거리: 0.208 },
    주관가중치: { 임상: 0.300, 인력: 0.200, 시설: 0.200, 거리: 0.300 },
    결합가중치: { 임상: 0.435, 인력: 0.095, 시설: 0.229, 거리: 0.241 },
  },
  추천목록: [
    {
      순위: 1, 병원키: 'H1', 병원명: '조선대학교병원', 종별명: '상급종합', 시도명: '광주', 시군구명: '동구',
      주소: '광주 동구', 위도: 35.14, 경도: 126.93, 결과구분: '등급', 등급: 1, 빅5여부: false,
      거리_km: 60.4, 절약거리_km: 244.2, 임상점수: 97.2, 인력점수: 92.1, 시설점수: 88.4, 거리접근성: 63.7,
      종합역량: 94.7, 빅5유사도: 88.5, TOPSIS: 84.9, 이상해거리_d_plus: 0.0912, 반이상해거리_d_minus: 0.5123,
      파레토최적: true, 가장닮은빅5: '서울대학교병원',
      세부역량: { 선택질환: 100.0, 수술안전: 90.1, 안전보유수: 3, 필요과목_충족: 4, 필요과목_전체: 4, 관련전문의수: 32, 핵심장비대수: 9, 간호등급: 'A', 간호상태: 'A등급', 간호점수: 88.0, 거리접근성: 63.7 },
    },
    {
      순위: 2, 병원키: 'H2', 병원명: '전남대학교병원', 종별명: '상급종합', 시도명: '광주', 시군구명: '동구',
      주소: '광주 동구', 위도: 35.14, 경도: 126.92, 결과구분: '등급', 등급: 1, 빅5여부: false,
      거리_km: 60.3, 절약거리_km: 244.3, 임상점수: 95.8, 인력점수: 94.0, 시설점수: 86.2, 거리접근성: 63.8,
      종합역량: 94.1, 빅5유사도: 90.2, TOPSIS: 84.3, 이상해거리_d_plus: 0.0951, 반이상해거리_d_minus: 0.5099,
      파레토최적: true, 가장닮은빅5: '삼성서울병원',
      세부역량: { 선택질환: 100.0, 수술안전: 85.4, 안전보유수: 3, 필요과목_충족: 4, 필요과목_전체: 4, 관련전문의수: 45, 핵심장비대수: 12, 간호등급: 'A', 간호상태: 'A등급', 간호점수: 88.0, 거리접근성: 63.8 },
    },
  ],
  산점도: [
    { 병원키: 'H1', 병원명: '조선대학교병원', 시도명: '광주', 거리_km: 60.4, 종합역량: 94.7, 빅5유사도: 88.5, TOPSIS: 84.9, 순위: 1, 파레토최적: true, 빅5여부: false, 등급: 1, 결과구분: '등급' },
    { 병원키: 'H2', 병원명: '전남대학교병원', 시도명: '광주', 거리_km: 60.3, 종합역량: 94.1, 빅5유사도: 90.2, TOPSIS: 84.3, 순위: 2, 파레토최적: true, 빅5여부: false, 등급: 1, 결과구분: '등급' },
    { 병원키: 'B1', 병원명: '삼성서울병원', 시도명: '서울', 거리_km: 304.6, 종합역량: 98.8, 빅5유사도: 98.9, TOPSIS: 74.1, 순위: 3, 파레토최적: true, 빅5여부: true, 등급: 1, 결과구분: '등급' },
  ],
  민감도: {
    기준1위: '조선대학교병원', 시나리오수: 9, 유지횟수: 9, 안정성_비율: 100.0,
    프리셋결과: [
      { 프리셋: 'balanced', 이름: '균형 추천', 병원키: 'H1', 병원명: '조선대학교병원', TOPSIS: 84.9 },
      { 프리셋: 'clinical', 이름: '임상·안전 우선', 병원키: 'H1', 병원명: '조선대학교병원', TOPSIS: 89.2 },
    ],
  },
  사각지대안내: null,
};
const blindspotPayload = Object.assign({}, payload, {
  사각지대안내: {
    생활권기준_km: 15.0, 최단일등급_km: 60.3, 최단일등급_병원명: '전남대학교병원',
    가까운대안: { 병원키: 'L1', 병원명: '남악온누리내과의원', 시도명: '전남', 시군구명: '무안군', 등급: 2, 거리_km: 5.2 },
    안내문구: '생활권 기준(15km) 안에 1등급 병원이 없어 가장 가까운 1등급인 전남대학교병원(60.3km)을 포함해 비교했습니다.',
  },
});
var __routes = (path, opts) => {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (path === '/api/sido') return [200, [{ 시도코드: '360000', 시도명: '전남' }]];
  if (path === '/api/sido/360000/sggu') return [200, [{ 시군구코드: '360300', 시군구명: '목포시' }]];
  if (path === '/api/recommend' && opts.method === 'POST') {
    const req = JSON.parse(opts.body || '{}');
    if (req.빅5제외 === false && req.범위 === 'top') return [200, blindspotPayload];
    return [200, payload];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  assert(!$('rec-summary-card').hidden, 'summary visible');
  assert($('rec-headline').textContent.includes('조선대학교병원'), 'headline has top1');
  assert($('rec-headline').textContent.includes('244.2km'), 'headline shows distance saving');
  assert($('rec-rationale-meta').textContent.includes('80km'), 'rationale shows disease half-distance');
  assert($('rec-rationale-meta').textContent.includes('p=1.5'), 'rationale shows decay exponent');
  assert($('rec-blindspot').hidden, 'blindspot notice hidden when null');
  assert($('rec-rationale-table').textContent.includes('43.5%'), 'rationale shows combined CRITIC weight');
  assert(!$('rec-pareto-card').hidden && $('rec-chart').find(n => n.tag === 'svg').length === 1, 'svg pareto rendered');
  assert($('rec-chart').find(n => n.tag === 'line' && n.attrs.class === 'pareto-ref-line').length === 1, 'big5 reference line rendered');
  assert($('rec-chart').textContent.includes('서울 빅5 평균 98.4점'), 'big5 reference label shown');
  eq($('rec-list').children.length, 2, 'two cards rendered');
  assert($('rec-list').textContent.includes('d+=0.0912'), 'card exposes absolute ideal decomposition');
  assert(!$('rec-sensitivity-card').hidden && $('rec-sens-summary').textContent.includes('100.0%'), 'sensitivity shown');

  const before = __log.filter(r => r.path === '/api/recommend').length;
  await $('rec-with-big5').click(); await __ticks();
  const after = __log.filter(r => r.path === '/api/recommend');
  eq(after.length, before + 1, 'toggle triggers recommend');
  const sent = JSON.parse(after[after.length - 1].body);
  eq(sent.빅5제외, false, 'exclude big5 updated');
  assert(sent.가중치 && '인력' in sent.가중치 && '시설' in sent.가중치, 'sends 4 independent pillar weights');
  assert(!$('rec-blindspot').hidden, 'blindspot notice shown when returned');
  assert($('rec-blindspot-text').textContent.includes('15km'), 'blindspot notice text rendered');

  await $('rec-switch-all').click(); await __ticks();
  const afterAll = __log.filter(r => r.path === '/api/recommend');
  const sentAll = JSON.parse(afterAll[afterAll.length - 1].body);
  eq(sentAll.범위, 'all', 'switch-all button switches scope to all');
  assert($('rec-blindspot').hidden, 'blindspot notice hidden again after switching to all');
}
