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

function initDetail() {
  const key = $('detail').dataset.key;
  const status = $('status');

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
    show($('head'), true);
    wireFavorite();

    show($('grades'), true);
    const grades = d.평가 || [];
    show($('grades-empty'), grades.length === 0);
    clear($('grade-list'));
    for (const r of grades) $('grade-list').append(kvItem(r.항목명, gradeText(r)));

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
      btn.textContent = favHas(readFav(), 'hospitals', key) ? T.favRemove : T.favAdd;
    };
    label();
    btn.addEventListener('click', () => {
      if (toggleFav('hospitals', key, null, msg) !== null) label();
    });
  }
}

initDetail();
