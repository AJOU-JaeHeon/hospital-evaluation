/* 병원별 독립 상세 화면. 공개 DB의 한 기관 정보만 표시한다. */
'use strict';

const PROFILE_SECTIONS = ['grades', 'facility', 'model', 'visit'];

function recordNumber(value, unit) {
  return value == null ? T.noData : fmt(value, 0, unit);
}

// 긴 목록도 마지막 항목까지 확인할 수 있게 첫 여섯 항목 뒤를 접는다.
function renderFacilityRows(prefix, rows, label, toPair, fold) {
  const entries = rows.map(row => kvItem(...toPair(row)));
  const list = $(prefix + '-list');
  if (!entries.length) {
    list.replaceChildren(el('li', { cls: 'detail-empty', text: '공개된 ' + label + ' 자료가 없습니다.' }));
    return;
  }
  if (fold && entries.length > 6) {
    list.replaceChildren(...entries.slice(0, 6));
    $(prefix + '-rest').replaceChildren(...entries.slice(6));
    $(prefix + '-summary').textContent = label + ' ' + (entries.length - 6) + '개 더 보기';
    show($(prefix + '-more'), true);
  } else {
    list.replaceChildren(...entries);
  }
}

// 직전 검색의 결과로 돌아간다. 위치 검색은 좌표를 남기지 않으므로 장소 고르기와 안내를 보인다.
function backHref(last) {
  if (!last.item) return '/찾기';
  const params = new URLSearchParams(last.sido && last.sggu
    ? { item: last.item, sido: last.sido, sggu: last.sggu }
    : { item: last.item, origin: 'loc' });
  if (Array.isArray(last.items) && last.items.length > 1) params.set('items', last.items.join(','));
  // 기본값이 아닌 범위·반경·정렬만 주소에 담는다.
  if (last.scope === 'all') params.set('scope', 'all');
  if (last.radius) params.set('radius', last.radius);
  if (last.sort === 'grade') params.set('sort', 'grade');
  return '/찾기?' + params;
}

// 찾던 항목의 평가 한 줄. 그 항목의 공개 결과가 없으면 평가 없음으로 표시한다.
async function showSearched(item, grades) {
  if (!item) return;
  const line = (name, text) => {
    $('h-eval').textContent = name + ' 공식 평가: ' + text;
    show($('h-eval'), true);
  };
  const row = grades.find((r) => String(r.항목코드) === item);
  if (row) {
    line(row.항목명, gradeText(row));
    return;
  }
  try {
    const found = (await getJson('/api/items')).find((r) => String(r.항목코드) === item);
    if (found) line(found.항목명, '평가 없음');
  } catch (_error) {
    // 항목 이름을 못 받으면 이 줄만 빠진다
  }
}

function configureBackLink(last) {
  const link = $('back-link');
  link.setAttribute('href', backHref(last));
  if (!document.referrer) return true;
  const previous = new URL(document.referrer);
  if (previous.origin !== window.location.origin) return false;
  const destinations = { '/관심': '관심 목록', '/부모님': '요양원 찾기', '/우수병원': '숨은 우수병원', '/추천': '맞춤 병원 추천',
    [COPY.REGIONAL_CARE_PATH]: COPY.REGIONAL_CARE_TITLE, '/': '홈' };
  const path = Object.keys(destinations).find(key => encodeURI(key) === previous.pathname);
  if (!path) return previous.pathname === encodeURI('/찾기');
  show($('trail-home'), path !== '/');
  const fromDischarge = path === '/부모님' && previous.searchParams.get('care') === 'discharge';
  link.textContent = fromDischarge ? COPY.DISCHARGE_TITLE : destinations[path];
  link.setAttribute('href', fromDischarge ? COPY.DISCHARGE_PATH : path);
  if (window.history.length > 1) {
    link.addEventListener('click', event => {
      if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      window.history.back();
    });
  }
  return path === '/';
}

function wireProfileNavigation() {
  const sections = PROFILE_SECTIONS.map(id => $(id));
  const links = PROFILE_SECTIONS.map(id => $('nav-' + id));
  // 상세 안에서 여러 절을 읽어도 브라우저의 뒤로 가기는 직전 목록으로 간다.
  for (const link of document.querySelectorAll('#section-nav a, #h-top-grade')) {
    link.addEventListener('click', event => {
      if (event.button || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      event.preventDefault();
      const section = $(link.hash.slice(1));
      window.history.replaceState(window.history.state, '', link.hash);
      section.focus({ preventScroll: true });
      section.scrollIntoView({ block: 'start' });
    });
  }
  const target = window.location.hash.slice(1);
  if (PROFILE_SECTIONS.includes(target)) {
    const section = $(target);
    if (!section.hidden && section.scrollIntoView) section.scrollIntoView({ block: 'start' });
  }
  if (!window.requestAnimationFrame) return;

  let pending = false;
  function update() {
    pending = false;
    const threshold = parseFloat(getComputedStyle(sections[0]).scrollMarginTop) + 2;
    let current = 0;
    sections.forEach((section, i) => {
      if (section.getBoundingClientRect().top <= threshold) current = i;
    });
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2) current = sections.length - 1;
    links.forEach((link, i) => {
      if (i === current) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  function schedule() {
    if (!pending) {
      pending = true;
      window.requestAnimationFrame(update);
    }
  }
  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  schedule();
}

function renderLocation(base) {
  const box = $('profile-map');
  const note = $('map-fallback');
  let view;
  function unavailable() {
    if (view) view.destroy();
    show(box, false);
    $('map-address').textContent = base.주소 || '공개된 병원 주소가 없습니다.';
    const link = mapLink(base.주소, base.병원명);
    $('map-open').replaceChildren(...(link ? [link] : []));
    show(note, true);
  }
  if (!hasPoint(base) || typeof createMap !== 'function') {
    unavailable();
    return;
  }
  show(box, true);
  try {
    view = createMap(box, { singlePlace: true, onSelect() {}, onFail: unavailable });
    if (view) view.show([base], null, base.병원키, []);
    else unavailable();
  } catch (_error) {
    unavailable();
  }
}

function initDetail() {
  const key = $('detail').dataset.key;
  const status = $('status');
  const last = lastSearch();
  const fromSearch = configureBackLink(last);
  getJson('/api/hospitals/' + encodeURIComponent(key))
    .then(d => {
      renderDetail(d);
      show(status, false);
      wireProfileNavigation();
    })
    .catch(error => setMsg(status, messageOf(error), 'warn'));

  function renderDetail(d) {
    const base = d.기본;
    const depts = d.진료과목 || [];
    const region = regionLabel(base.시도명, base.시군구명);
    $('h-name').textContent = base.병원명;
    document.title = base.병원명 + ' · 병원평가';
    const type = base.종별명 === '상급종합' ? '상급종합병원' : base.종별명;
    $('h-sub').textContent = [type, region].filter(Boolean).join(' · ');
    $('h-addr').textContent = base.주소 || '';
    show($('h-address-line'), Boolean(base.주소));
    $('h-depts').textContent = depts.length ? recordNumber(depts.length, '개') : T.noData;
    $('h-doctors').textContent = recordNumber(base.총의사수, '명');
    $('h-beds').textContent = recordNumber(base.총병상수, '개');
    const tel = telHref(base.전화번호);
    const phone = tel ? el('a', { cls: 'btn primary', href: tel, text: '전화하기' }) : null;
    const route = mapLink(base.주소, base.병원명);
    $('h-actions').append(...[phone, route].filter(Boolean));
    wireFavorite();
    const opening = base.개설일;
    const date = opening ? opening.replace(/^(\d{4})-0?(\d{1,2})-0?(\d{1,2})$/, '$1년 $2월 $3일') : T.noData;
    $('visit-facts').replaceChildren(
      pairRow('주소', base.주소 || T.noData), pairRow('대표전화', base.전화번호 || T.noData),
      pairRow('개설일', date), pairRow('의료기관 종별', type || T.noData)
    );
    show($('visit-note'), Boolean(tel));
    $('discharge-support').replaceChildren(renderDischargeSupport());
    const resource = renderResourceReference([d]);
    if (resource) {
      $('resource-reference').replaceChildren(resource);
      show($('resource-reference'), true);
    }

    const grades = d.평가 || [];
    const top = grades.filter(row => row.결과구분 === '등급' && Number(row.등급) === 1).length;
    if (top) {
      $('h-top-label').textContent = '1등급 항목 ' + top + '개';
      show($('h-top-grade'), true);
    }
    show($('grades-empty'), !grades.length);
    $('grade-count').textContent = recordNumber(grades.length, '개 항목');
    show($('grade-count'), grades.length > 0);
    for (const [name, rows] of groupItems(grades)) {
      const results = rows.map(row => {
        const item = el('th', { text: row.항목명 });
        item.setAttribute('scope', 'row');
        return el('tr', { cls: officialRank(row) === 1 ? 'grade-high' : '' },
          item, el('td', { text: gradeText(row) || T.noData }));
      });
      const columns = ['평가항목', '공식 결과'].map(label => {
        const cell = el('th', { text: label });
        cell.setAttribute('scope', 'col');
        return cell;
      });
      const table = el('table', { cls: 'tbl data grade-table' },
        el('thead', {}, el('tr', {}, ...columns)), el('tbody', {}, ...results));
      table.setAttribute('aria-label', name + ' 공식 평가');
      $('grade-list').append(el('div', { cls: 'item-group krds-table-wrap' }, el('h3', { text: name }), table));
    }
    if (fromSearch) showSearched(String(last.item || ''), grades);

    if (base.의과전문의수 != null) $('specialist-count').textContent = '의과 전문의 ' + recordNumber(base.의과전문의수, '명');
    renderFacilityRows('dept', depts, '진료과목', row => [row.과목명, recordNumber(row.전문의수, '명')], true);
    renderFacilityRows('equip', d.장비 || [], '장비', row => [row.장비명, recordNumber(row.대수, '대')], true);
    renderFacilityRows('nurse', d.간호등급 || [], '간호등급', row => [row.유형명, row.등급 == null ? T.noData : row.등급 + '등급'], false);
    renderDomainProfile(d.영역역량 || []);
    show($('score-content'), Boolean(d.품질));
    show($('noscore'), !d.품질);
    if (d.품질) {
      renderScore(d, d.품질);
      wireExplain($('explain-btn'), $('explain-out'), '/api/explain/hospital', { '병원키': key }, 'hospital');
    }
    show($('head'), true);
    show($('profile-body'), true);
    renderLocation(base);
  }

  function renderDomainProfile(domains) {
    const valid = domains.filter(row => row.평가보유수 > 0);
    if (!valid.length) return;
    $('domain-list').replaceChildren(...domains.map(row => {
      const score = row.점수 == null ? '평가 없음' : fmt(row.점수, 1, '점');
      const meta = row.평가보유수 > 0
        ? '보유 ' + row.평가보유수 + '/' + row.전체항목수 + ' · 1등급 ' + row.일등급수 + '개'
        : '공개 평가 없음';
      const fill = el('span', { cls: 'domain-bar-fill' });
      fill.style.width = row.점수 == null ? '0%' : Math.max(0, Math.min(100, Number(row.점수))) + '%';
      return el('li', { cls: 'domain-bar-item' },
        el('div', { cls: 'domain-bar-head' }, el('strong', { text: row.영역 }), el('span', { text: score })),
        el('div', { cls: 'domain-bar-track' }, fill),
        el('p', { cls: 'note', text: meta }));
    }));
    show($('domain-profile'), true);
  }

  function renderScore(d, q) {
    show($('hidden-hospital'), Boolean(q.숨은우수여부));
    $('metrics').replaceChildren(
      pairRow('평가 종합 점수', fmt(q.축소점수)), pairRow('규모로 예측한 점수', fmt(q.규모예측점수)),
      pairRow('두 점수의 차이', fmt(q.잔차)), pairRow('반영한 평가항목', recordNumber(q.평가항목수, '개')),
      pairRow('보정 전 점수', fmt(q.원점수)), pairRow('숨은 우수병원 선정', q.숨은우수여부 ? '선정' : '해당 없음')
    );
    $('metrics-note').textContent = '평가 종합 점수는 평가항목이 적을 때 전체 평균 쪽으로 조정한 값입니다.';
    const contrib = d.기여항목 || [];
    show($('contrib'), contrib.length > 0);
    for (const row of contrib) {
      const text = '등급 ' + Math.trunc(Number(row.등급)) + ' · 항목평균 ' + fmt(row.항목평균) + ' · 기여 ' + fmt(row.기여, 3);
      $('contrib-list').append(kvItem(row.항목명, text));
    }
  }

  function wireFavorite() {
    const btn = $('fav-btn');
    const msg = $('fav-msg');
    const state = readFav();
    if (!state.ok) setMsg(msg, T.noStorage, 'warn');
    const label = () => {
      const saved = favHas(readFav(), 'hospital', key);
      btn.textContent = saved ? T.favRemove : T.favAdd;
      btn.setAttribute('aria-pressed', String(saved));
    };
    label();
    btn.addEventListener('click', () => {
      if (toggleFav('hospital', key, null, msg) !== null) label();
    });
  }
}

initDetail();
