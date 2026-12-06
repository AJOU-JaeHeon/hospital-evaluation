/* 서울 대신 여기 · 다차원 역량 · 빅5 Hospital Twin · 파레토/TOPSIS 의사결정 화면. */
'use strict';

const SVG_NS = 'http://www.w3.org/2000/svg';

function svgEl(tag, attrs, text) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v));
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function recReadWeights() {
  const raw = {
    임상: Number($('w-clin').value) || 0.3,
    인력: Number($('w-staff').value) || 0.2,
    시설: Number($('w-infra').value) || 0.2,
    거리: Number($('w-dist').value) || 0.3,
  };
  const sum = raw.임상 + raw.인력 + raw.시설 + raw.거리 || 1;
  return {
    raw,
    pct: {
      임상: Math.round((raw.임상 / sum) * 100),
      인력: Math.round((raw.인력 / sum) * 100),
      시설: Math.round((raw.시설 / sum) * 100),
      거리: Math.round((raw.거리 / sum) * 100),
    },
  };
}

function recUpdateWeightText() {
  const { pct } = recReadWeights();
  $('rec-weight-summary').textContent =
    '사용자 선호 비중: 임상·안전 ' + pct.임상 + '% · 전문 인력 ' + pct.인력 + '% · 시설·간호 ' + pct.시설 + '% · 거리 접근성 ' + pct.거리 + '%';
}

function recRenderRationale(model) {
  const meta = $('rec-rationale-meta');
  const box = $('rec-rationale-table');
  const sub = $('rec-subcritic-line');
  if (!model || !meta || !box || !sub) return;
  const pText = model.감쇠지수_p != null ? ', p=' + fmt(model.감쇠지수_p, 1) : '';
  meta.textContent =
    '질환군: ' + model.질환군 + ' (비선형 반감거리 d0=' + fmt(model.반감거리_km, 0, 'km') + pText + ') · '
    + 'CRITIC 산출 풀 ' + model.모수크기 + '곳 · 안전 베이즈 사전평균 ' + fmt(model.안전사전평균, 1, '점')
    + ' (k=' + model.축소상수_k + ')';

  const axes = [
    ['임상·안전', '임상'],
    ['전문 인력', '인력'],
    ['시설·간호', '시설'],
    ['거리 접근성', '거리'],
  ];
  const rows = axes.map(([label, key]) => [
    label,
    fmt((model.상위객관가중치?.[key] || 0) * 100, 1, '%'),
    fmt((model.주관가중치?.[key] || 0) * 100, 1, '%'),
    fmt((model.결합가중치?.[key] || 0) * 100, 1, '%'),
  ]);
  box.replaceChildren(compareTable(
    [el('span', { text: 'CRITIC 객관' }), el('span', { text: '사용자 주관' }), el('span', { text: '최종 결합' })],
    rows,
    'CRITIC 객관 가중치와 사용자 주관 가중치 결합표',
  ));

  const sc = model.세부CRITIC가중치 || {};
  const parts = Object.entries(sc).map(([k, v]) => k + ' ' + fmt(Number(v) * 100, 1, '%'));
  sub.textContent = '6개 세부 역량 CRITIC 비중(종합 역량 산출): ' + parts.join(' · ');
}

function recRenderParetoChart(data) {
  const wrap = $('rec-chart');
  const info = $('rec-point-info');
  clear(wrap);
  const points = data.산점도 || [];
  if (!points.length) {
    info.textContent = '';
    return;
  }

  const W = 680;
  const H = 320;
  const pad = { l: 58, r: 28, t: 26, b: 44 };
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;

  const yOf = p => Number(p.종합역량 != null ? p.종합역량 : p.빅5유사도) || 0;
  const refCap = data.빅5기준값?.기준역량_평균 != null ? Number(data.빅5기준값.기준역량_평균) : null;
  const yVals = points.map(yOf);
  if (refCap != null) yVals.push(refCap);

  const maxD = Math.max(10, ...points.map(p => Number(p.거리_km) || 0)) * 1.06;
  const minS = Math.max(0, Math.min(...yVals) - 6);
  const maxS = Math.min(100, Math.max(...yVals) + 4);
  const spanS = Math.max(5, maxS - minS);

  const sx = d => pad.l + (Math.max(0, d) / maxD) * innerW;
  const sy = s => pad.t + (1 - (s - minS) / spanS) * innerH;

  const svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': '직선거리와 질환 종합 역량 파레토 산점도' });
  svg.setAttribute('class', 'pareto-svg');

  // 격자선 & 눈금
  for (let i = 0; i <= 4; i++) {
    const yVal = minS + (spanS * i) / 4;
    const y = sy(yVal);
    svg.append(svgEl('line', { x1: pad.l, y1: y, x2: W - pad.r, y2: y, class: 'pareto-grid' }));
    svg.append(svgEl('text', { x: pad.l - 8, y: y + 4, 'text-anchor': 'end', class: 'pareto-axis-text' }, Math.round(yVal) + '점'));

    const xVal = (maxD * i) / 4;
    const x = sx(xVal);
    svg.append(svgEl('line', { x1: x, y1: pad.t, x2: x, y2: H - pad.b, class: 'pareto-grid' }));
    svg.append(svgEl('text', { x, y: H - pad.b + 18, 'text-anchor': 'middle', class: 'pareto-axis-text' }, Math.round(xVal) + 'km'));
  }

  // 축 제목
  svg.append(svgEl('text', { x: pad.l + innerW / 2, y: H - 6, 'text-anchor': 'middle', class: 'pareto-label' }, '직선거리 (km, 가까울수록 왼쪽)'));
  svg.append(svgEl('text', { x: 14, y: pad.t + innerH / 2, 'text-anchor': 'middle', transform: 'rotate(-90 14 ' + (pad.t + innerH / 2) + ')', class: 'pareto-label' }, '질환 종합 역량 (점)'));

  // 서울 빅5 평균 기준선(가로 점선)
  if (refCap != null) {
    const refY = sy(refCap);
    svg.append(svgEl('line', { x1: pad.l, y1: refY, x2: W - pad.r, y2: refY, class: 'pareto-ref-line' }));
    const labelY = refY < pad.t + 16 ? refY + 14 : refY - 6;
    svg.append(svgEl('text', {
      x: W - pad.r - 4,
      y: labelY,
      'text-anchor': 'end',
      class: 'pareto-ref-label',
    }, data.비교기준 + ' 평균 ' + fmt(refCap, 1, '점')));
  }

  // 파레토 프론티어 경계선
  const front = points.filter(p => p.파레토최적).sort((a, b) => a.거리_km - b.거리_km);
  if (front.length >= 2) {
    const pathD = front.map((p, idx) => (idx === 0 ? 'M' : 'L') + sx(p.거리_km).toFixed(1) + ',' + sy(yOf(p)).toFixed(1)).join(' ');
    svg.append(svgEl('path', { d: pathD, fill: 'none', class: 'pareto-line' }));
  }

  const describe = p => {
    const tag = p.빅5여부 ? ' [서울 빅5]' : p.파레토최적 ? ' [파레토 최적]' : '';
    info.textContent = p.순위 + '위 · ' + p.병원명 + tag + ' — 거리 ' + fmt(p.거리_km, 1, 'km')
      + ' · 종합 역량 ' + fmt(yOf(p), 1, '점')
      + ' · ' + data.비교기준 + ' 유사도 ' + fmt(p.빅5유사도, 1, '%') + ' · TOPSIS ' + fmt(p.TOPSIS, 1, '점');
  };

  // 일반 점 → 파레토 점 → 1위 순으로 겹침 방지
  const ordered = [
    ...points.filter(p => !p.파레토최적 && !p.빅5여부 && p.순위 !== 1),
    ...points.filter(p => p.파레토최적 && !p.빅5여부 && p.순위 !== 1),
    ...points.filter(p => p.빅5여부),
    ...points.filter(p => p.순위 === 1),
  ];

  for (const p of ordered) {
    const cx = sx(p.거리_km);
    const cy = sy(yOf(p));
    let marker;
    if (p.빅5여부) {
      const s = 6;
      marker = svgEl('polygon', {
        points: cx + ',' + (cy - s) + ' ' + (cx + s) + ',' + cy + ' ' + cx + ',' + (cy + s) + ' ' + (cx - s) + ',' + cy,
        class: 'pareto-dot big5',
        tabindex: '0',
      });
    } else {
      const cls = p.순위 === 1 ? 'pareto-dot top1' : p.파레토최적 ? 'pareto-dot front' : 'pareto-dot normal';
      marker = svgEl('circle', { cx, cy, r: p.순위 === 1 ? 7 : p.파레토최적 ? 5.5 : 3.5, class: cls, tabindex: '0' });
    }
    marker.addEventListener('click', () => describe(p));
    marker.addEventListener('focus', () => describe(p));
    svg.append(marker);

    if (p.순위 === 1 || (p.파레토최적 && front.length <= 7)) {
      const label = p.병원명.length > 10 ? p.병원명.slice(0, 10) + '…' : p.병원명;
      svg.append(svgEl('text', {
        x: Math.min(W - pad.r - 4, cx + 8),
        y: Math.max(pad.t + 12, cy - 6),
        class: p.순위 === 1 ? 'pareto-tag top1' : 'pareto-tag',
      }, label));
    }
  }

  const legendItems = [
    el('span', { cls: 'legend-item' }, el('i', { cls: 'swatch top1' }), 'TOPSIS 1위'),
    el('span', { cls: 'legend-item' }, el('i', { cls: 'swatch front' }), '파레토 최적 대안'),
    el('span', { cls: 'legend-item' }, el('i', { cls: 'swatch big5' }), '서울 빅5'),
    el('span', { cls: 'legend-item' }, el('i', { cls: 'swatch normal' }), '기타 후보'),
  ];
  if (refCap != null) {
    legendItems.push(el('span', { cls: 'legend-item' }, el('i', { cls: 'swatch ref-line' }), data.비교기준 + ' 평균 기준선'));
  }
  const legend = el('div', { cls: 'pareto-legend' }, ...legendItems);
  wrap.append(svg, legend);
  if (data.추천목록?.length) describe(data.추천목록[0]);
}

function recMetricBar(label, value, unit) {
  const fill = el('span', { cls: 'rec-bar-fill' });
  fill.style.width = Math.max(0, Math.min(100, Number(value) || 0)) + '%';
  return el('div', { cls: 'rec-bar-row' },
    el('span', { cls: 'rec-bar-label', text: label }),
    el('div', { cls: 'rec-bar-track' }, fill),
    el('span', { cls: 'rec-bar-val', text: fmt(value, 1, unit || '') }));
}

function recRenderCard(row, benchmark, refLabel) {
  const badges = [
    el('span', { cls: 'badge rec-rank-badge', text: row.순위 + '위 · TOPSIS ' + fmt(row.TOPSIS, 1) }),
    el('span', { cls: 'badge cap-badge', text: '종합 역량 ' + fmt(row.종합역량, 1, '점') }),
    el('span', { cls: 'badge', text: gradeText(row) }),
  ];
  if (row.파레토최적) badges.push(el('span', { cls: 'badge pareto-badge', text: '파레토 최적' }));
  if (row.빅5여부) badges.push(el('span', { cls: 'badge big5-badge', text: '서울 빅5' }));

  const savingText = row.절약거리_km != null && row.절약거리_km >= 30
    ? ' · 서울 빅5 대비 ' + fmt(row.절약거리_km, 1, 'km') + ' 절약'
    : row.절약거리_km != null && row.절약거리_km > 0
      ? ' · 가까운 빅5보다 ' + fmt(row.절약거리_km, 1, 'km') + ' 가까움'
      : '';
  const meta = (row.종별명 || '') + ' · ' + regionLabel(row.시도명, row.시군구명)
    + ' · 직선거리 ' + fmt(row.거리_km, 1, 'km') + savingText;

  const d = row.세부역량 || {};
  const b = benchmark || {};
  const compRows = [
    ['질환 종합 역량 (CRITIC)', fmt(row.종합역량, 1, '점'), b.기준역량_평균 != null ? '평균 ' + fmt(b.기준역량_평균, 1, '점') : T.dash],
    ['선택 질환 (정규화 Ridit)', fmt(d.선택질환, 1, '점 (' + gradeText(row) + ')'), '100.0점 (1등급)'],
    ['수술·중환자 안전(베이즈 축소)', fmt(d.수술안전, 1, '점') + ' (' + (d.안전보유수 || 0) + '/3 보유)', b.수술안전_평균 != null ? fmt(b.수술안전_평균, 1, '점') : T.dash],
    ['필수 과목 충족', d.필요과목_전체 ? d.필요과목_충족 + '/' + d.필요과목_전체 + '과' : d.필요과목_충족 + '개 개설', b.필요과목_전체 ? b.필요과목_전체 + '/' + b.필요과목_전체 + '과' : '상위 기준'],
    ['관련 전문의 수', fmt(d.관련전문의수, 0, '명'), b.관련전문의_중앙값 != null ? '중앙 ' + fmt(b.관련전문의_중앙값, 0, '명') : T.dash],
    ['핵심 장비(CT·MRI·PET 등)', fmt(d.핵심장비대수, 0, '대'), b.핵심장비_중앙값 != null ? '중앙 ' + fmt(b.핵심장비_중앙값, 0, '대') : T.dash],
    ['입원 간호등급 (Ridit)', (d.간호상태 || (d.간호등급 ? d.간호등급 + '등급' : '미신고')) + (d.간호점수 != null ? ' · ' + fmt(d.간호점수, 1, '점') : ''), b.간호점수_평균 != null ? '평균 ' + fmt(b.간호점수_평균, 1, '점') : '최상위 기준'],
  ];

  const twinLine = row.가장닮은빅5
    ? el('p', { cls: 'note', text: '가장 유사한 빅5 병원: ' + row.가장닮은빅5 + ' (CRITIC 가중 6차원 유사도 ' + fmt(row.빅5유사도, 1, '%') + ')' })
    : el('p', { cls: 'note', text: refLabel + ' 대비 CRITIC 가중 6차원 유사도 ' + fmt(row.빅5유사도, 1, '%') });

  const topsisLine = row.이상해거리_d_plus != null && row.반이상해거리_d_minus != null
    ? el('p', { cls: 'note', text: '절대 이상해 분해: 이상해 거리 d+=' + fmt(row.이상해거리_d_plus, 4) + ' · 반이상해 거리 d-=' + fmt(row.반이상해거리_d_minus, 4) + ' → TOPSIS C*=' + fmt(row.TOPSIS, 1, '점') })
    : null;

  const details = el('details', { cls: 'profile-more' },
    el('summary', { text: refLabel + ' 대비 6차원 역량 · TOPSIS 분해표' }),
    twinLine,
    topsisLine,
    compareTable([el('span', { text: '이 병원' }), el('span', { text: refLabel + ' 기준' })], compRows, row.병원명 + ' 역량 비교'));

  const actions = el('div', { cls: 'actions' },
    el('a', { cls: 'btn primary', href: hospitalHref(row.병원키), text: '병원 상세 보기' }),
    hospitalDirectionsLink(row));

  return el('li', { cls: 'card rec-card' + (row.순위 === 1 ? ' is-top1' : '') },
    el('div', { cls: 'rec-card-head' }, el('div', { cls: 'rec-badges' }, ...badges)),
    hospitalNameLink(row.병원키, row.병원명),
    el('p', { cls: 'note', text: meta }),
    el('div', { cls: 'rec-bars' },
      recMetricBar('임상·안전 역량', row.임상점수, '점'),
      recMetricBar('전문 인력 역량', row.인력점수, '점'),
      recMetricBar('시설·간호 인프라', row.시설점수, '점'),
      recMetricBar('거리 접근성', row.거리접근성, '점')),
    details,
    actions);
}

function recRenderSensitivity(sens) {
  if (!sens || !sens.시나리오수) {
    show($('rec-sensitivity-card'), false);
    return;
  }
  const stab = sens.안정성_비율 >= 80 ? '매우 안정적인 추천입니다.'
    : sens.안정성_비율 >= 60 ? '가중치 변화에 대체로 안정적입니다.'
      : '인근 병원 간 경합이 치열해 가중치에 따라 1위가 달라집니다.';
  $('rec-sens-summary').textContent =
    '현재 가중치를 ±20%씩 조정한 ' + sens.시나리오수 + '개 시나리오 중 ' + sens.유지횟수 + '회('
    + fmt(sens.안정성_비율, 1, '%') + ')에서 ‘' + sens.기준1위 + '’이(가) 1위를 유지했습니다. ' + stab;

  const rows = (sens.프리셋결과 || []).map(p => [p.이름, p.병원명, fmt(p.TOPSIS, 1, '점')]);
  $('rec-sens-table').replaceChildren(
    compareTable([el('span', { text: '1위 병원' }), el('span', { text: 'TOPSIS 점수' })], rows, '가중치 프리셋별 1위 비교'));
  show($('rec-sensitivity-card'), true);
}

function initRecommend() {
  const root = $('rec-root');
  if (!root) return;

  const itemSelect = $('rec-item');
  const status = $('rec-status');
  const locMsg = $('rec-loc-msg');
  let excludeBig5 = true;
  let scope = 'top';
  let activePoint = null;
  let seq = 0;

  const region = makeRegion(code => {
    if (code) {
      activePoint = null;
      setMsg(locMsg, '');
      runRecommend();
    }
  });

  function updateToggles() {
    $('rec-non-big5').setAttribute('aria-pressed', String(excludeBig5));
    $('rec-with-big5').setAttribute('aria-pressed', String(!excludeBig5));
    $('rec-scope-top').setAttribute('aria-pressed', String(scope === 'top'));
    $('rec-scope-all').setAttribute('aria-pressed', String(scope === 'all'));
  }

  function applyPreset(button) {
    $('w-clin').value = button.dataset.wClin;
    $('w-staff').value = button.dataset.wStaff;
    $('w-infra').value = button.dataset.wInfra;
    $('w-dist').value = button.dataset.wDist;
    for (const btn of document.querySelectorAll('.rec-preset')) {
      btn.setAttribute('aria-pressed', String(btn === button));
    }
    recUpdateWeightText();
    runRecommend();
  }

  async function runRecommend() {
    const item = itemSelect.value;
    const sggu = activePoint ? null : $('sggu').value;
    if (!item || (!sggu && !activePoint)) return;

    const mine = ++seq;
    setMsg(status, '전국 DB에서 다차원 역량·파레토·TOPSIS를 계산하고 있습니다.', 'loading');
    const body = {
      항목코드: item,
      가중치: recReadWeights().raw,
      범위: scope,
      빅5제외: excludeBig5,
    };
    if (activePoint) {
      body.lat = activePoint.lat;
      body.lon = activePoint.lon;
    } else {
      body.시군구코드 = sggu;
    }

    try {
      const data = await postJson('/api/recommend', body);
      if (mine !== seq) return;
      if (!data.추천목록?.length) {
        setMsg(status, '선택한 조건에 해당하는 평가 병원이 없습니다. 등급 범위를 전체 등급으로 넓혀 보세요.', 'empty');
        show($('rec-summary-card'), false);
        show($('rec-pareto-card'), false);
        show($('rec-list-section'), false);
        show($('rec-sensitivity-card'), false);
        return;
      }
      setMsg(status, '');
      const top = data.추천목록[0];
      const compress = Math.round((1 - data.파레토수 / Math.max(1, data.전체후보수)) * 100);
      const refCap = data.빅5기준값?.기준역량_평균;
      const capDetail = '종합 역량 ' + fmt(top.종합역량, 1, '점') + ' (' + data.비교기준 + ' 유사도 ' + fmt(top.빅5유사도, 1, '%') + ')';
      const saveHeadline = top.절약거리_km != null && top.절약거리_km >= 30
        ? ' 서울 빅5 대비 편도 ' + fmt(top.절약거리_km, 1, 'km') + '를 아끼면서 ' + capDetail + '을 갖췄습니다.'
        : top.절약거리_km != null && top.절약거리_km > 0
          ? ' 가장 가까운 빅5보다 ' + fmt(top.절약거리_km, 1, 'km') + ' 가까운 거리에서 ' + capDetail + '을 보입니다.'
          : ' ' + capDetail + '을 보입니다.';

      $('rec-headline').textContent =
        data.기준위치 + ' · ' + data.항목명 + ' 기준 맞춤 1위는 ‘' + top.병원명 + '’(TOPSIS ' + fmt(top.TOPSIS, 1, '점') + ')입니다.' + saveHeadline;

      const blindBox = $('rec-blindspot');
      const blindText = $('rec-blindspot-text');
      if (blindBox && blindText) {
        if (data.사각지대안내?.안내문구) {
          blindText.textContent = data.사각지대안내.안내문구;
          show(blindBox, true);
        } else {
          blindText.textContent = '';
          show(blindBox, false);
        }
      }

      $('rec-kpis').replaceChildren(
        pairRow('전체 후보 → 파레토 최적', data.전체후보수 + '곳 → ' + data.파레토수 + '곳 (' + compress + '% 압축)'),
        pairRow('1위 종합 역량 / ' + data.비교기준, fmt(top.종합역량, 1, '점') + (refCap != null ? ' (기준 ' + fmt(refCap, 1, '점') + ')' : '')),
        pairRow('1위 ' + data.비교기준 + ' 유사도', fmt(top.빅5유사도, 1, '%') + (data.가장가까운빅5_km != null ? ' · 빅5 ' + fmt(data.가장가까운빅5_km, 1, 'km') : '')),
        pairRow('가중치 ±20% 안정성', data.민감도.유지횟수 + '/' + data.민감도.시나리오수 + ' (' + fmt(data.민감도.안정성_비율, 1, '%') + ')'));
      recRenderRationale(data.모델근거);
      show($('rec-summary-card'), true);

      $('rec-pareto-badge').textContent = '파레토 최적 ' + data.파레토수 + '곳';
      recRenderParetoChart(data);
      show($('rec-pareto-card'), true);

      $('rec-list-count').textContent = '전체 ' + data.전체후보수 + '곳 중 상위 ' + data.추천목록.length + '곳';
      $('rec-list').replaceChildren(...data.추천목록.map(row => recRenderCard(row, data.빅5기준값, data.비교기준)));
      show($('rec-list-section'), true);

      recRenderSensitivity(data.민감도);
    } catch (error) {
      if (mine === seq) setMsg(status, messageOf(error), 'warn');
    }
  }

  for (const btn of document.querySelectorAll('.rec-preset')) {
    btn.addEventListener('click', () => applyPreset(btn));
  }
  for (const id of ['w-clin', 'w-staff', 'w-infra', 'w-dist']) {
    $(id).addEventListener('change', () => {
      for (const btn of document.querySelectorAll('.rec-preset')) btn.setAttribute('aria-pressed', 'false');
      recUpdateWeightText();
      runRecommend();
    });
  }
  $('rec-non-big5').addEventListener('click', () => { excludeBig5 = true; updateToggles(); runRecommend(); });
  $('rec-with-big5').addEventListener('click', () => { excludeBig5 = false; updateToggles(); runRecommend(); });
  $('rec-scope-top').addEventListener('click', () => { scope = 'top'; updateToggles(); runRecommend(); });
  $('rec-scope-all').addEventListener('click', () => { scope = 'all'; updateToggles(); runRecommend(); });
  if ($('rec-switch-all')) {
    $('rec-switch-all').addEventListener('click', () => { scope = 'all'; updateToggles(); runRecommend(); });
  }
  itemSelect.addEventListener('change', runRecommend);

  $('rec-locate').addEventListener('click', async () => {
    setMsg(locMsg, T.geoWait, 'loading');
    try {
      activePoint = await getPosition();
      setMsg(locMsg, '현재 위치를 기준으로 분석했습니다.');
      runRecommend();
    } catch (err) {
      setMsg(locMsg, geoMessage(err), 'warn');
    }
  });

  for (const sample of document.querySelectorAll('.rec-sample')) {
    sample.addEventListener('click', async () => {
      activePoint = null;
      setMsg(locMsg, '');
      itemSelect.value = sample.dataset.item;
      await region.choose(sample.dataset.sido, sample.dataset.sggu);
      runRecommend();
    });
  }

  updateToggles();
  recUpdateWeightText();

  Promise.all([getJson('/api/items'), region.ready]).then(async ([items]) => {
    setOptions(itemSelect, (items || []).map(r => [r.항목코드, r.항목명]), '평가항목 선택');
    const initItem = root.dataset.item || '12';
    if (items?.some(r => String(r.항목코드) === initItem)) itemSelect.value = initItem;
    const initSido = root.dataset.sido || '360000';
    const initSggu = root.dataset.sggu || '360300';
    const presetBtn = document.querySelector('.rec-preset[data-preset="' + (root.dataset.preset || 'balanced') + '"]');
    if (presetBtn?.dataset?.wClin) {
      $('w-clin').value = presetBtn.dataset.wClin;
      $('w-staff').value = presetBtn.dataset.wStaff;
      $('w-infra').value = presetBtn.dataset.wInfra;
      $('w-dist').value = presetBtn.dataset.wDist;
      recUpdateWeightText();
    }
    if (await region.choose(initSido, initSggu)) runRecommend();
  }).catch(err => setMsg(status, messageOf(err), 'warn'));
}

initRecommend();
