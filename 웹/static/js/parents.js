/* 부모님 모실 곳 화면. common.js의 함수를 쓴다. */
'use strict';

function initParents() {
  let seq = 0;
  let data = null; // 마지막으로 받은 시군구 자료
  const locBtn = $('locate');
  let locationRevision = 0;

  const region = makeRegion((code) => {
    // 사용자가 직접 다른 시군구를 골랐다. 위치 기준 안내는 거둔다
    ++locationRevision;
    locBtn.disabled = false;
    setMsg($('loc-msg'), '');
    show($('basis'), false);
    show($('far'), false);
    loadSggu(code);
  });

  function applyView() {
    const view = document.querySelector('input[name="view"]:checked').value;
    const on = data !== null;
    show($('homes-sec'), on && view !== 'hospitals');
    show($('hosp-sec'), on && view !== 'homes');
    show($('grade-diff'), on);
  }
  for (const radio of document.querySelectorAll('input[name="view"]')) radio.addEventListener('change', applyView);

  locBtn.addEventListener('click', async () => {
    const mine = ++locationRevision;
    locBtn.disabled = true;
    setMsg($('loc-msg'), T.geoWait, 'loading');
    let pos;
    try {
      pos = await getPosition();
    } catch (err) {
      if (mine !== locationRevision) return;
      setMsg($('loc-msg'), geoMessage(err));
      locBtn.disabled = false;
      return;
    }
    if (mine !== locationRevision) return;
    try {
      const found = await postJson('/api/near-sggu', { lat: pos.lat, lon: pos.lon });
      if (mine !== locationRevision) return;
      setMsg($('loc-msg'), '');
      const selected = await region.choose(found.시도코드, found.시군구코드);
      if (mine !== locationRevision) return;
      if (!selected) {
        setMsg($('loc-msg'), T.regionFail + ' 아래에서 지역을 직접 골라 주세요.', 'warn');
        return;
      }
      $('basis').textContent = fill(COPY.LOCATION_BASIS, { '이름': found.시도명 + ' ' + found.시군구명 });
      show($('basis'), true);
      const far = Number(found.거리_km) >= 50;
      if (far) $('far').textContent = fill(COPY.LOCATION_FAR, { '거리': Number(found.거리_km).toFixed(1) });
      show($('far'), far);
      loadSggu(found.시군구코드);
    } catch (e) {
      if (mine === locationRevision) setMsg($('loc-msg'), messageOf(e) + ' 아래에서 지역을 직접 골라 주세요.', 'warn');
    } finally {
      if (mine === locationRevision) locBtn.disabled = false;
    }
  });

  async function loadSggu(code) {
    const mine = ++seq;
    data = null;
    applyView();
    show($('view'), false);
    show($('supply-sec'), false);
    setMsg($('status'), code ? T.loading : '', code ? 'loading' : '');
    if (!code) return;
    try {
      const body = await getJson('/api/sggu/' + encodeURIComponent(code) + '/ltc');
      if (mine !== seq) return;
      data = body;
      setMsg($('status'), '');
      renderHomes(body);
      renderHospitals(body);
      renderSupply(body);
      show($('view'), true);
      applyView();
    } catch (e) {
      if (mine === seq) setMsg($('status'), messageOf(e), 'warn');
    }
  }

  function number(v, nd) {
    return v === null || v === undefined ? T.dash : Number(v).toLocaleString('ko-KR', { minimumFractionDigits: nd, maximumFractionDigits: nd });
  }

  function remark(r) {
    if (r.등급 === null || r.등급 === undefined) return COPY.NO_RECORD;
    const parts = [];
    if (r.이전주기) parts.push(COPY.OLD_CYCLE);
    if (r.수시연도 !== null && r.수시연도 !== undefined) {
      parts.push('수시평가 ' + r.수시연도 + ' ' + r.수시등급 + ' (' + COPY.SISI_NOTE + ')');
    }
    return parts.join(' / ');
  }

  function homeCard(r) {
    const outBox = el('div', { cls: 'explain', live: 'polite' });
    const aiBtn = el('button', { cls: 'btn', type: 'button', text: T.aiButton });
    const favBtn = el('button', { cls: 'btn', type: 'button' });
    const favMsg = el('p', { cls: 'msg' });
    aiBtn.setAttribute('aria-label', T.aiButton + ': ' + r.기관명);
    const refresh = () => {
      const label = favHas(readFav(), 'ltc', r.기관코드) ? T.favRemove : T.favAdd;
      favBtn.textContent = label;
      favBtn.setAttribute('aria-label', label + ': ' + r.기관명);
    };
    refresh();
    favBtn.addEventListener('click', () => {
      // 요양원은 이름을 돌려주는 경로가 없어 이름도 이 브라우저에만 함께 저장한다
      if (toggleFav('ltc', r.기관코드, { code: r.기관코드, name: r.기관명 }, favMsg) !== null) refresh();
    });
    wireExplain(aiBtn, outBox, '/api/explain/ltc', { '기관코드': r.기관코드 }, 'ltc');

    const noteText = remark(r);
    return el(
      'li',
      { cls: 'card listing' },
      el('div', { cls: 'row' },
        el('h3', { cls: 'name', text: r.기관명 }),
        el('span', { cls: 'badge', text: r.등급 || '평가 없음' })),
      el('p', { cls: 'addr', text: r.주소 }),
      noteText ? el('p', { cls: 'note', text: noteText }) : null,
      el('dl', { cls: 'facts' },
        pairRow('평가연도', r.평가연도 !== null && r.평가연도 !== undefined ? String(r.평가연도) : T.dash),
        pairRow('유형', r.유형명 || T.dash),
        pairRow('정원', Math.trunc(Number(r.입소정원)).toLocaleString('ko-KR') + '명'),
        pairRow('요양보호사 1명당 정원', number(r.요양보호사당정원, 1)),
        pairRow('간호인력 1명당 정원', number(r.간호인력당정원, 1)),
        pairRow('등급 이력', r.이력 || T.dash),
        pairRow('연속 A', r.연속A !== null && r.연속A !== undefined ? r.연속A + '회' : T.dash),
        pairRow('직전 대비', r.변화 || T.dash)),
      el('div', { cls: 'actions' }, aiBtn, favBtn),
      favMsg,
      outBox
    );
  }

  function renderHomes(body) {
    const homes = body.요양원 || [];
    $('homes-title').textContent = '요양원 (건보공단 장기요양기관 평가, A~E) ' + homes.length.toLocaleString('ko-KR') + '곳';
    const list = $('homes-list');
    clear(list);
    const info = $('homes-info');
    show(info, homes.length === 0);
    show($('homes-notes'), homes.length > 0);
    if (!homes.length) {
      info.textContent = body.안내 || COPY.NO_LTC;
      return;
    }
    for (const r of homes) list.append(homeCard(r));
  }

  function renderHospitals(body) {
    const hosp = body.요양병원 || [];
    $('hosp-title').textContent = '요양병원 (심평원 요양병원 적정성평가, 1~5등급) ' + hosp.length.toLocaleString('ko-KR') + '곳';
    const list = $('hosp-list');
    clear(list);
    show($('hosp-info'), hosp.length === 0);
    if (!hosp.length) {
      $('hosp-info').textContent = COPY.NO_GRADED_LTC_HOSPITAL;
      return;
    }
    for (const r of hosp) {
      list.append(
        el('li', { cls: 'card listing' },
          el('div', { cls: 'row' },
            el('a', { cls: 'name', href: hospitalHref(r.병원키), text: r.병원명 }),
            el('span', { cls: 'badge', text: Math.trunc(Number(r.등급)) + '등급' })),
          el('p', { cls: 'addr', text: r.주소 }),
          el('dl', { cls: 'facts' },
            pairRow('의사 수', r.의사수 !== null && r.의사수 !== undefined ? String(r.의사수) : T.dash),
            pairRow('병상 수', r.병상수 !== null && r.병상수 !== undefined ? String(r.병상수) : T.dash)))
      );
    }
  }

  function metric(label, value, sub) {
    return el('div', { cls: 'pair' }, el('dt', { text: label }), el('dd', { text: value }), sub ? el('dd', { cls: 'note', text: sub }) : null);
  }

  function renderSupply(body) {
    show($('supply-sec'), true);
    const sup = body.공급;
    const unknown = body.안내 === COPY.UNKNOWN_MATCH || body.안내 === COPY.UNKNOWN_CODE ? body.안내 : null;
    const info = $('supply-info');
    const grid = $('supply-grid');
    clear(grid);
    show(info, false);
    show($('supply-notes'), false);
    if (unknown) {
      info.textContent = unknown;
      show(info, true);
      return;
    }
    if (!sup || Number(sup.입소시설수) === 0) {
      info.textContent = COPY.NO_LTC_SUPPLY;
      show(info, true);
      return;
    }
    const med = body.공급중앙값 || {};
    const hasMed = med.값 !== null && med.값 !== undefined;
    const pct = (v) => (v === null || v === undefined ? T.dash : (Number(v) * 100).toFixed(1) + '%');
    let per1000 = T.dash;
    let sub = '고령 인구 자료가 없습니다';
    if (sup.고령천명당정원 !== null && sup.고령천명당정원 !== undefined) {
      per1000 = Number(sup.고령천명당정원).toFixed(1);
      sub = hasMed ? '전국 시군구 중앙값 ' + Number(med.값).toFixed(1) : '고령 인구 1천 명당 입소 정원';
    }
    grid.append(
      metric('고령천명당 정원', per1000, sub),
      metric('입소시설', Number(sup.입소시설수).toLocaleString('ko-KR') + '곳'),
      metric('입소 정원', Math.trunc(Number(sup.입소정원)).toLocaleString('ko-KR') + '명'),
      metric('A등급 정원', pct(sup.A정원비율), 'A등급 정원 비율(2025년 평가)'),
      metric('평가없음 정원', pct(sup.평가없음정원비율), '평가 기록이 없는 기관의 정원 비율')
    );
    show($('supply-notes'), true);
    show($('median-note'), hasMed);
    if (hasMed) $('median-note').textContent = fill(COPY.SUPPLY_MEDIAN_NOTE, { '개수': Number(med.시군구수).toLocaleString('ko-KR') });
    show($('unmatched-note'), Boolean(sup.대응누락));
  }
}

initParents();
