/* 병원 상세 화면. common.js의 함수를 쓴다. */
'use strict';

function listOrNone(listEl, rows, toText) {
  clear(listEl);
  if (!rows.length) {
    listEl.append(el('li', { text: T.noData }));
    return;
  }
  for (const r of rows) {
    const pair = toText(r);
    listEl.append(kvItem(pair[0], pair[1]));
  }
}

const DETAIL_TABS = ['grades', 'analysis', 'facility'];

function selectTab(name, focus) {
  for (const n of DETAIL_TABS) {
    const tab = $('tab-' + n);
    tab.setAttribute('aria-selected', String(n === name));
    tab.setAttribute('tabindex', n === name ? '0' : '-1');
    show($('panel-' + n), n === name);
  }
  if (focus) $('tab-' + name).focus();
}

// 좌우 화살표, Home, End로 탭을 옮긴다.
function wireTabs() {
  DETAIL_TABS.forEach((name, i) => {
    const tab = $('tab-' + name);
    tab.addEventListener('click', () => selectTab(name));
    tab.addEventListener('keydown', (e) => {
      const n = DETAIL_TABS.length;
      const next = { ArrowLeft: (i + n - 1) % n, ArrowRight: (i + 1) % n, Home: 0, End: n - 1 }[e.key];
      if (next === undefined) return;
      e.preventDefault();
      selectTab(DETAIL_TABS[next], true);
    });
  });
}

// 직전 검색의 결과로 돌아간다. 위치 검색은 좌표를 남기지 않으므로 장소 고르기와 안내를 보인다.
function backHref(last) {
  if (!last.item) return '/찾기';
  const params = new URLSearchParams(last.sido && last.sggu
    ? { item: last.item, sido: last.sido, sggu: last.sggu }
    : { item: last.item, origin: 'loc' });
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

function initDetail() {
  const key = $('detail').dataset.key;
  const status = $('status');
  const last = lastSearch();
  $('back-link').setAttribute('href', backHref(last));
  wireTabs();

  getJson('/api/hospitals/' + encodeURIComponent(key))
    .then((d) => {
      show(status, false);
      renderDetail(d);
    })
    .catch((e) => setMsg(status, messageOf(e), 'warn'));

  function renderDetail(d) {
    const base = d.기본;
    $('h-name').textContent = base.병원명;
    $('h-sub').textContent = base.종별명 + ' · ' + base.시도명 + ' ' + base.시군구명;
    $('h-addr').textContent = '주소: ' + base.주소;
    $('h-tel').textContent = '전화번호: ' + (base.전화번호 || T.none);
    $('h-counts').textContent =
      '총의사수 ' + fmt(base.총의사수, 0) + ' · 의과전문의수 ' + fmt(base.의과전문의수, 0) + ' · 총병상수 ' + fmt(base.총병상수, 0);
    document.title = base.병원명 + ' · 병원평가';
    const tel = telHref(base.전화번호);
    $('h-actions').append(...[
      tel ? el('a', { cls: 'btn', href: tel, text: '전화' }) : null,
      mapLink(base.주소),
    ].filter(Boolean));
    show($('head'), true);
    wireFavorite();
    show($('tablist'), true);
    selectTab(window.location && window.location.hash === '#model' ? 'analysis' : 'grades');

    show($('grades'), true);
    const grades = d.평가 || [];
    show($('grades-empty'), grades.length === 0);
    clear($('grade-list'));
    for (const [name, rows] of groupItems(grades)) {
      $('grade-list').append(el('div', { cls: 'item-group' }, el('h3', { text: name }),
        el('ul', { cls: 'rows' }, ...rows.map((r) => kvItem(r.항목명, gradeText(r))))));
    }
    showSearched(String(last.item || ''), grades);

    const q = d.품질;
    if (q) {
      show($('model'), true);
      renderScore(d, q);
      wireExplain($('explain-btn'), $('explain-out'), '/api/explain/hospital', { '병원키': key }, 'hospital');
    } else {
      show($('noscore'), true); // NO_SCORE
    }

    show($('more'), true);
    listOrNone($('dept-list'), d.진료과목 || [], (r) => [r.과목명, String(r.전문의수)]);
    listOrNone($('equip-list'), d.장비 || [], (r) => [r.장비명, String(r.대수)]);
    listOrNone($('nurse-list'), d.간호등급 || [], (r) => [r.유형명, String(r.등급)]);
  }

  function renderScore(d, q) {
    const m = $('metrics');
    clear(m);
    m.append(
      pairRow('축소점수', fmt(q.축소점수)),
      pairRow('원점수', fmt(q.원점수)),
      pairRow('평가항목수(신뢰도)', fmt(q.평가항목수, 0)),
      pairRow('숨은 우수 병원', q.숨은우수여부 ? '예' : '아니오'),
      pairRow('규모예측점수', fmt(q.규모예측점수)),
      pairRow('잔차(축소점수 - 규모예측)', fmt(q.잔차))
    );
    $('metrics-note').textContent = '축소점수는 평가항목 수가 적은 병원의 점수를 평균 쪽으로 당긴 값입니다. 단위가 없는 참고 지표입니다.';
    const contrib = d.기여항목 || [];
    show($('contrib'), contrib.length > 0);
    if (contrib.length) {
      $('contrib-title').textContent = '점수를 움직인 항목((등급 - 항목평균) x 요인가중치, 양수는 점수를 올린 항목)';
      clear($('contrib-list'));
      for (const r of contrib) {
        const text = '등급 ' + Math.trunc(Number(r.등급)) + ' · 항목평균 ' + Number(r.항목평균).toFixed(2) + ' · 기여 ' + Number(r.기여).toFixed(3);
        $('contrib-list').append(kvItem(r.항목명, text));
      }
    }
  }

  function wireFavorite() {
    const btn = $('fav-btn');
    const msg = $('fav-msg');
    const state = readFav();
    if (!state.ok) setMsg(msg, T.noStorage, 'warn');
    const label = () => {
      btn.textContent = favHas(readFav(), 'hospital', key) ? T.favRemove : T.favAdd;
    };
    label();
    btn.addEventListener('click', () => {
      if (toggleFav('hospital', key, null, msg) !== null) label();
    });
  }
}

initDetail();
