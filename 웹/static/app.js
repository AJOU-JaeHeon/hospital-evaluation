/* 병원평가 웹앱 화면. 서버가 준 값은 textContent와 createElement로만 그린다.
   관심 목록은 브라우저 저장소에만 두고 서버로 보내지 않는다. 좌표는 요청 본문에만 싣는다. */
'use strict';

/* ===== 1. 안내 문구와 고정 글자 ===== */
// 안내 문구는 서버가 앱/문구.py에서 만들어 페이지에 실어 준다. 여기에 다시 적지 않는다.
let COPY = {};
try {
  COPY = JSON.parse(document.getElementById('copy').textContent);
} catch (e) {
  COPY = {};
}

// 문구.py에 없는 화면 고정 글자(버튼 이름, 짧은 상태 문장)
const T = {
  loading: '불러오는 중입니다',
  network: '서버에 연결하지 못했습니다. 잠시 뒤 다시 시도해 주세요.',
  server: '서버에서 문제가 생겼습니다. 잠시 뒤 다시 시도해 주세요.',
  invalid: '요청 값이 올바르지 않습니다',
  notFound: '찾지 못했습니다',
  geoDenied: '위치를 쓰지 않도록 되어 있어 지역 고르기로 넘어갑니다. 아래에서 지역을 직접 골라 주세요.',
  geoTimeout: '위치를 확인하는 데 시간이 걸려 지역 고르기로 넘어갑니다. 아래에서 지역을 직접 골라 주세요.',
  geoUnsupported: '이 브라우저에서는 위치를 쓸 수 없어 지역 고르기로 넘어갑니다. 아래에서 지역을 직접 골라 주세요.',
  geoWait: '위치를 확인하는 중입니다',
  pickSido: '시도를 고르세요',
  pickSggu: '시군구를 고르세요',
  noSggu: '이 시도에는 고를 수 있는 시군구가 없습니다',
  regionFail: '지역 목록을 불러오지 못했습니다',
  noItem: '고를 수 있는 평가항목이 없습니다',
  noStorage: '이 브라우저에서는 관심 목록을 저장하거나 읽을 수 없습니다. 다른 기능은 그대로 쓸 수 있습니다.',
  aiButton: 'AI 설명 보기',
  aiWait: '설명을 만드는 중입니다',
  aiInvented: '설명을 만들지 못했습니다(근거에 없는 숫자)',
  aiEvidence: '이 설명의 숫자는 모두 아래 값에서 나왔습니다',
  favAdd: '관심 목록에 담기',
  favRemove: '관심 목록에서 빼기',
  favAdded: '관심 목록에 담았습니다',
  favRemoved: '관심 목록에서 뺐습니다',
  none: '없음',
  dash: '—',
  noData: '자료 없음',
};

/* ===== 2. 작은 도우미 ===== */
function $(id) {
  return document.getElementById(id);
}

// 요소를 만든다. 글자는 textContent로만 넣는다.
function el(tag, opts, ...kids) {
  const node = document.createElement(tag);
  const o = opts || {};
  if (o.cls) node.className = o.cls;
  if (o.text !== undefined && o.text !== null) node.textContent = String(o.text);
  if (o.href) node.setAttribute('href', o.href);
  if (o.type) node.setAttribute('type', o.type);
  if (o.live) node.setAttribute('aria-live', o.live);
  if (o.on) {
    for (const name of Object.keys(o.on)) node.addEventListener(name, o.on[name]);
  }
  for (const kid of kids) {
    if (kid) node.append(kid);
  }
  return node;
}

function clear(node) {
  node.replaceChildren();
}

function setItems(select, rows) {
  clear(select);
  for (const row of rows) {
    const option = el('option', { text: row.항목명 });
    option.value = row.항목코드;
    select.append(option);
  }
}

function show(node, on) {
  node.hidden = !on;
}

// "{이름}" 같은 자리를 값으로 바꾼다.
function fill(template, values) {
  let out = String(template);
  for (const name of Object.keys(values)) out = out.split('{' + name + '}').join(String(values[name]));
  return out;
}

function fmt(v, nd, unit) {
  if (v === null || v === undefined) return T.none;
  const digits = nd === undefined ? 2 : nd;
  return Number(v).toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) + (unit || '');
}

function gradeText(row) {
  if (row.결과구분 === '등급' && row.등급 !== null && row.등급 !== undefined) return Math.trunc(Number(row.등급)) + '등급';
  return row.결과구분;
}

function setMsg(node, text, kind) {
  node.textContent = text || '';
  node.className = 'msg' + (kind ? ' ' + kind : '');
}

function pairRow(label, value) {
  return el('div', { cls: 'pair' }, el('dt', { text: label }), el('dd', { text: value }));
}

// 목록(li)에 넣는 이름-값 한 줄
function kvItem(label, value) {
  return el('li', { cls: 'kv' }, el('span', { cls: 'k', text: label }), el('span', { cls: 'v', text: value }));
}

function hospitalHref(key) {
  return '/병원/' + encodeURIComponent(key);
}

function regionLabel(sido = '', sggu = '') {
  return sido && sggu.startsWith(sido) ? sggu : [sido, sggu].filter(Boolean).join(' ');
}

function hiddenReason(row) {
  return el('details', { cls: 'hidden-reason' },
    el('summary', { text: '규모 대비 평가가 좋은 병원 · 선정 이유' }),
    el('p', { text: '여러 공개 평가를 종합한 점수가 이 병원 규모에서 예측한 수준보다 높았습니다.' }),
    el('dl', { cls: 'facts' },
      pairRow('평가 종합 점수', fmt(row.축소점수)),
      pairRow('규모로 예측한 점수', fmt(row.규모예측점수)),
      pairRow('두 점수의 차이', fmt(row.잔차)),
      pairRow('반영한 평가항목', fmt(row.평가항목수, 0, '개'))),
    el('a', { href: hospitalHref(row.병원키) + '#model', text: '병원 상세에서 분석 근거 보기' }));
}

function officialRank(row) {
  if (row.결과구분 === '양호') return 1;
  return row.결과구분 === '등급' && row.등급 != null ? Number(row.등급) : Infinity;
}

function orderedCandidates(rows, sort) {
  return sort === 'grade'
    ? [...rows].sort((a, b) => officialRank(a) - officialRank(b) || a.거리_km - b.거리_km)
    : rows;
}

function candidatePath(district, item, scope, radius) {
  const params = new URLSearchParams({ item, scope });
  if (radius !== null) params.set('radius', String(radius));
  return '/api/sggu/' + encodeURIComponent(district) + '/hospitals?' + params;
}

const SEARCH_CONTEXT = 'hospital-search-context-v1';

function rememberSearch(item, sido, sggu) {
  try {
    // 검색에 쓴 평가항목과 공개 행정구역 코드만 이 탭에 남긴다.
    window.sessionStorage.setItem(SEARCH_CONTEXT, JSON.stringify({ item, sido, sggu }));
  } catch (_error) {
    // 저장소를 쓸 수 없어도 검색과 비교는 가능하다.
  }
}

function lastSearch() {
  try {
    return JSON.parse(window.sessionStorage.getItem(SEARCH_CONTEXT)) || {};
  } catch (_error) {
    return {};
  }
}

/* ===== 3. 서버에 묻기 ===== */
class ApiError extends Error {}

// 오류 본문에서 짧은 한국어 문장을 고른다. 422는 errors와 message를 읽는다.
function errorMessage(status, data) {
  const body = data && typeof data === 'object' ? data : {};
  if (status === 422) {
    const where = Array.isArray(body.errors)
      ? body.errors.map((e) => (Array.isArray(e.loc) ? e.loc.join('.') : '')).filter(Boolean).join(', ')
      : '';
    const head = typeof body.message === 'string' ? body.message : T.invalid;
    return where ? head + ' (' + where + ')' : head;
  }
  if (status === 503) {
    if (typeof body['안내'] === 'string') return body['안내'];
    if (typeof body.message === 'string') return body.message;
    return T.server;
  }
  if (status === 404) return typeof body.detail === 'string' ? body.detail : T.notFound;
  if (typeof body.message === 'string') return body.message;
  return T.server + ' (' + status + ')';
}

async function request(path, options, onHeaders) {
  let res;
  try {
    res = await fetch(path, options);
  } catch (e) {
    throw new ApiError(T.network);
  }
  let data = null;
  try {
    data = await res.json();
  } catch (e) {
    data = null;
  }
  if (!res.ok) throw new ApiError(errorMessage(res.status, data));
  if (onHeaders) onHeaders(res.headers);
  return data;
}

function getJson(path) {
  return request(path);
}

// 본문은 JSON.stringify로만 만든다. 좌표도 이 본문 안에서만 간다.
function postJson(path, body, onHeaders) {
  return request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }, onHeaders);
}

function messageOf(e) {
  return e instanceof ApiError ? e.message : T.server;
}

/* ===== 4. 관심 목록(브라우저 저장소만) ===== */
const FAV_STORE = 'hospital-favorites-v1';

function cleanFav(raw) {
  const out = { hospitals: [], ltc: [] };
  if (!raw || typeof raw !== 'object') return out;
  if (Array.isArray(raw.hospitals)) {
    out.hospitals = raw.hospitals.filter((k) => typeof k === 'string' && k.length > 0 && k.length <= 100);
  }
  if (Array.isArray(raw.ltc)) {
    out.ltc = raw.ltc.filter((x) => x && typeof x.code === 'string' && typeof x.name === 'string' && x.code.length > 0);
  }
  return out;
}

// 읽지 못하면 ok가 false다. 화면은 저장 없이도 그대로 돈다.
function readFav() {
  try {
    const raw = window.localStorage.getItem(FAV_STORE);
    const fav = cleanFav(raw ? JSON.parse(raw) : null);
    fav.ok = true;
    return fav;
  } catch (e) {
    return { ok: false, hospitals: [], ltc: [] };
  }
}

function favHas(fav, kind, id) {
  return kind === 'ltc' ? fav.ltc.some((x) => x.code === id) : fav.hospitals.includes(id);
}

// 담기/빼기 한 번. 저장소를 못 쓰면 msg에 알리고 null, 되면 true(담음) 또는 false(뺌)를 돌려준다.
function toggleFav(kind, id, entry, msg) {
  const cur = readFav();
  if (!cur.ok) {
    setMsg(msg, T.noStorage, 'warn');
    return null;
  }
  const has = favHas(cur, kind, id);
  if (kind === 'ltc') {
    cur.ltc = has ? cur.ltc.filter((x) => x.code !== id) : cur.ltc.concat([entry]);
  } else {
    cur.hospitals = has ? cur.hospitals.filter((k) => k !== id) : cur.hospitals.concat([id]);
  }
  if (!writeFav(cur)) {
    setMsg(msg, T.noStorage, 'warn');
    return null;
  }
  setMsg(msg, has ? T.favRemoved : T.favAdded);
  return !has;
}

function writeFav(fav) {
  try {
    window.localStorage.setItem(FAV_STORE, JSON.stringify({ hospitals: fav.hospitals, ltc: fav.ltc }));
    return true;
  } catch (e) {
    return false;
  }
}

function candidateFavorite(row) {
  const status = el('p', { cls: 'msg', live: 'polite' });
  const button = el('button', { type: 'button', cls: 'btn candidate-favorite' });
  button.dataset.hospital = row.병원키;
  button.dataset.name = row.병원명;
  const refresh = (target, saved) => {
    target.textContent = saved ? T.favRemove : T.favAdd;
    target.setAttribute('aria-label', target.textContent + ': ' + target.dataset.name);
  };
  refresh(button, favHas(readFav(), 'hospital', row.병원키));
  button.addEventListener('click', () => {
    const saved = toggleFav('hospital', row.병원키, null, status);
    if (saved === null) return;
    refresh(button, saved);
    for (const other of document.querySelectorAll('.candidate-favorite')) {
      if (other !== button && other.dataset.hospital === row.병원키) refresh(other, saved);
    }
  });
  return el('div', { cls: 'actions candidate-actions' }, button, status);
}

/* ===== 5. 위치 ===== */
// 좌표는 이 함수의 결과로만 돌려주고 어디에도 두지 않는다.
function getPosition() {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator) || !window.isSecureContext) {
      reject(new Error('unsupported'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
      (err) => reject(err),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 0 }
    );
  });
}

function geoMessage(err) {
  if (err && err.code === 1) return T.geoDenied;
  if (err && err.code === 3) return T.geoTimeout;
  return T.geoUnsupported;
}

/* ===== 6. 시도·시군구 고르기 ===== */
function setOptions(select, pairs, placeholder) {
  clear(select);
  select.append(el('option', { text: placeholder }));
  select.firstChild.value = '';
  for (const pair of pairs) {
    const opt = el('option', { text: pair[1] });
    opt.value = pair[0];
    select.append(opt);
  }
}

// 시도를 바꾸거나 시군구 선택을 해제하면 빈 코드로 기존 결과를 지운다.
function makeRegion(onPick) {
  const sido = $('sido');
  const sggu = $('sggu');
  let revision = 0;
  let districts = [];

  async function loadSggu(sidoCode) {
    const mine = ++revision;
    districts = [];
    setOptions(sggu, [], sidoCode ? T.loading : T.pickSido);
    if (!sidoCode) {
      return true;
    }
    try {
      const rows = await getJson('/api/sido/' + encodeURIComponent(sidoCode) + '/sggu');
      if (mine !== revision) return false;
      districts = rows;
      setOptions(sggu, rows.map((r) => [r.시군구코드, r.시군구명]), rows.length ? T.pickSggu : T.noSggu);
      return true;
    } catch (e) {
      if (mine === revision) setOptions(sggu, [], T.regionFail);
      return false;
    }
  }

  const ready = (async () => {
    try {
      const rows = await getJson('/api/sido');
      setOptions(sido, rows.map((r) => [r.시도코드, r.시도명]), T.pickSido);
    } catch (e) {
      setOptions(sido, [], T.regionFail);
    }
  })();

  sido.addEventListener('change', () => {
    loadSggu(sido.value);
    onPick('');
  });
  sggu.addEventListener('change', () => {
    onPick(sggu.value);
  });

  return {
    ready,
    selected: () => districts.find(row => row.시군구코드 === sggu.value),
    // 위치로 찾은 시군구를 두 칸에 채운다. 목록 불러오기는 부른 쪽이 한다.
    async choose(sidoCode, sgguCode) {
      const before = revision;
      await ready;
      if (before !== revision) return false;
      sido.value = sidoCode;
      if (sido.value !== sidoCode) return false;
      if (!(await loadSggu(sidoCode))) return false;
      sggu.value = sgguCode;
      return sggu.value === sgguCode;
    },
  };
}

/* ===== 7. AI 설명 그리기 ===== */
function evidenceRows(evidence, kind) {
  const rows = [];
  const skip = kind === 'hospital' ? ['등급', '올린항목', '내린항목'] : ['시군구'];
  for (const k of Object.keys(evidence)) {
    if (!skip.includes(k)) rows.push([k, evidence[k]]);
  }
  if (kind === 'hospital') {
    const grades = evidence.등급 || {};
    for (const k of Object.keys(grades)) rows.push(['등급: ' + k, grades[k]]);
    for (const c of evidence.올린항목 || []) rows.push(['올린항목: ' + c.항목명, c.기여]);
    for (const c of evidence.내린항목 || []) rows.push(['내린항목: ' + c.항목명, c.기여]);
  } else {
    const region = evidence.시군구 || {};
    for (const k of Object.keys(region)) rows.push(['시군구: ' + k, region[k]]);
  }
  return rows;
}

function showValue(v) {
  return v === null || v === undefined ? T.none : String(v);
}

// 응답이 ok이면 문장, 아니면 걸린 숫자나 이유를 보인다. 화면 3·8과 같은 순서다.
function renderExplain(box, r, kind) {
  clear(box);
  if (r.ok) {
    for (const s of r.문장 || []) box.append(el('p', { text: s }));
    if (kind === 'ltc') box.append(el('p', { cls: 'note', text: COPY.GRADE_DIFF_NOTE }));
  } else if (Array.isArray(r.걸린숫자) && r.걸린숫자.length) {
    box.append(el('p', { cls: 'msg warn', text: T.aiInvented }));
    box.append(el('p', { text: '걸린 숫자: ' + r.걸린숫자.join(', ') }));
  } else {
    box.append(el('p', { cls: 'msg warn', text: r.이유 || T.server }));
  }
  const evidence = r.근거 && typeof r.근거 === 'object' ? r.근거 : {};
  if (Object.keys(evidence).length) {
    const list = el('dl', { cls: 'rows' });
    for (const row of evidenceRows(evidence, kind)) list.append(pairRow(row[0], showValue(row[1])));
    box.append(el('details', { cls: 'evidence' }, el('summary', { text: T.aiEvidence }), list));
  }
}

// 버튼 하나가 설명 한 건을 맡는다. 성공한 설명은 다시 부르지 않는다.
function wireExplain(button, box, path, body, kind) {
  let done = false;
  button.addEventListener('click', async () => {
    if (done) return;
    button.disabled = true;
    setMsg(box, T.aiWait);
    try {
      const r = await postJson(path, body);
      clear(box);
      renderExplain(box, r, kind);
      done = r.ok === true;
    } catch (e) {
      setMsg(box, messageOf(e), 'warn');
    }
    button.disabled = false;
  });
}

/* ===== 8. 병원 찾기 화면 ===== */
function initFind() {
  const itemSel = $('item');
  const radiusSel = $('radius');
  const locBtn = $('locate');
  const scopeSel = $('grade-scope');
  const sortBtns = { distance: $('sort-distance'), grade: $('sort-grade') };
  const filters = $('find-filters').dataset;
  let sort = filters.sort === 'grade' ? 'grade' : 'distance';
  let results = [];
  let mode = null; // 'loc' 또는 'sggu'. 위치 좌표는 기억하지 않는다
  let seq = 0;

  const region = makeRegion(() => search('sggu'));

  scopeSel.value = scopeSel.dataset.scope === 'all' ? 'all' : 'top';
  const initialRadius = Number(filters.radius);
  if (Number.isFinite(initialRadius) && initialRadius > 0) {
    if (!Array.from(radiusSel.children).some(option => option.value === String(initialRadius))) {
      const option = el('option', { text: initialRadius + 'km' });
      option.value = String(initialRadius);
      radiusSel.append(option);
    }
    radiusSel.value = String(initialRadius);
  }

  getJson('/api/items')
    .then(async (rows) => {
      if (!rows.length) {
        setMsg($('results-msg'), T.noItem);
        return;
      }
      setItems(itemSel, rows);
      if (rows.some(r => String(r.항목코드) === itemSel.dataset.item)) {
        itemSel.value = itemSel.dataset.item;
      } else if (filters.sido || filters.origin === 'loc' || filters.sort) {
        const option = el('option', { text: '평가항목을 고르세요' });
        option.value = '';
        itemSel.prepend(option);
        itemSel.value = '';
      }
      showAsthmaNote();
      if (!seq && filters.sido && await region.choose(filters.sido, filters.sggu || '') && filters.sggu && itemSel.value && !seq) {
        search('sggu');
      }
      if (filters.origin === 'loc' && !seq) {
        setMsg($('results-msg'), '내 위치로 찾기를 눌러 거리를 확인하세요. 지역을 직접 고를 수도 있습니다.');
      }
    })
    .catch((e) => setMsg($('results-msg'), messageOf(e), 'warn'));

  function showAsthmaNote() {
    show($('asthma-note'), itemSel.value === '16');
  }

  function renderRows(rows, kind, item) {
    const list = $('list');
    clear(list);
    show($('results-note'), false);
    show($('score-note'), false);
    show($('sort-controls'), rows.length > 0);
    for (const [key, button] of Object.entries(sortBtns)) button.setAttribute('aria-pressed', String(key === sort));
    if (!rows.length) {
      const message = scopeSel.value === 'all' ? '이 조건에 맞는 공개 평가 결과가 없습니다.' : COPY.NO_RESULT;
      setMsg($('results-msg'), message);
      return;
    }
    const category = scopeSel.value === 'all' ? '공개 평가 병원' : (item === '16' ? '천식 평가 기준에 맞는 병원' : '1등급 병원');
    const basis = sort === 'grade' ? '같은 후보를 공식 평가순으로 표시합니다. 같은 결과는 거리순입니다.' : '거리순으로 표시합니다.';
    setMsg($('results-msg'), category + ' ' + rows.length + '곳(최대 20곳). ' + basis);
    const itemName = Array.from(itemSel.children).find(option => option.value === item)?.textContent || '선택한 항목';
    for (const r of orderedCandidates(rows, sort)) {
      const facts = [];
      if (r.필요과목_전체 > 0) facts.push(pairRow('필요 전문의', r.필요과목_충족 + '/' + r.필요과목_전체));
      if (r.필요장비_전체 > 0) facts.push(pairRow('필요 장비', r.필요장비_충족 + '/' + r.필요장비_전체));
      if (r.축소점수 != null) facts.push(pairRow('품질 점수', fmt(r.축소점수)));
      list.append(
        el(
          'li',
          { cls: 'card listing' },
          el('div', { cls: 'row' },
            el('a', { cls: 'name', href: hospitalHref(r.병원키), text: r.병원명 }),
            el('span', { cls: 'badge', text: fmt(r.거리_km, 1, 'km') })),
          el('div', { cls: 'listing-classification' },
            el('span', { cls: 'sub', text: r.종별명 }),
            el('span', { cls: 'grade-chip', text: '공식 평가 ' + (gradeText(r) || (item === '16' ? '양호' : '1등급')) })),
          el('p', { cls: 'match-reason', text: itemName + ' 공개 평가 · 기준 위치에서 ' + fmt(r.거리_km, 1, 'km') }),
          el('p', { cls: 'addr', text: r.주소 }),
          facts.length ? el('dl', { cls: 'facts' }, ...facts) : null,
          r.숨은우수여부 ? hiddenReason(r) : null,
          candidateFavorite(r)
        )
      );
    }
    const base = kind === 'loc' ? '거리는 내 위치에서 잰 직선거리입니다.' : '거리는 고른 시군구의 대표 위치에서 잰 직선거리이고, 이웃 시군구의 병원도 들어 있을 수 있습니다.';
    const hasCriteria = rows.some(r => r.필요과목_전체 > 0 || r.필요장비_전체 > 0);
    const criteriaNote = hasCriteria
      ? ' 필요 전문의·장비는 이 프로젝트에 비교 기준이 있는 경우 갖춘 수/전체로 표시합니다.'
      : ' 이 평가항목은 프로젝트에 전문의·장비 비교 기준이 등록되어 있지 않습니다. 기관별 자료는 병원 상세에서 확인할 수 있습니다.';
    $('results-note').textContent = base + criteriaNote;
    show($('results-note'), true);
    show($('score-note'), true);
  }

  async function search(kind) {
    const mine = ++seq;
    const item = itemSel.value;
    const radius = radiusSel.value === '' ? null : Number(radiusSel.value);
    const scope = scopeSel.value;
    results = [];
    clear($('list'));
    setMsg($('loc-msg'), '');
    show($('results-note'), false);
    show($('score-note'), false);
    show($('sort-controls'), false);
    mode = kind;
    if (!item) {
      setMsg($('results-msg'), '질환·평가항목을 먼저 고르세요.');
      return;
    }
    setMsg($('results-msg'), T.loading);
    try {
      let rows;
      if (kind === 'loc') {
        let pos;
        locBtn.disabled = true;
        setMsg($('loc-msg'), T.geoWait);
        try {
          pos = await getPosition();
        } catch (err) {
          if (mine === seq) {
            mode = null;
            setMsg($('loc-msg'), geoMessage(err));
            setMsg($('results-msg'), '');
          }
          return;
        } finally {
          locBtn.disabled = false;
        }
        if (mine !== seq) return;
        setMsg($('loc-msg'), '');
        rows = await postJson('/api/near', { '항목코드': item, lat: pos.lat, lon: pos.lon, '반경_km': radius, '범위': scope }, headers => {
          const distance = Number(headers.get('X-Nearest-Hospital-Km'));
          if (mine === seq && distance >= 50) {
            setMsg($('loc-msg'), fill(COPY.LOCATION_FAR, { '거리': distance.toFixed(1) }), 'warn');
          }
        });
      } else {
        const code = $('sggu').value;
        if (!code) {
          setMsg($('results-msg'), T.pickSggu);
          return;
        }
        rows = await getJson(candidatePath(code, item, scope, radius));
      }
      if (mine !== seq) return;
      results = rows;
      rememberSearch(item, kind === 'sggu' ? $('sido').value : '', kind === 'sggu' ? $('sggu').value : '');
      renderRows(rows, kind, item);
    } catch (e) {
      if (mine === seq) setMsg($('results-msg'), messageOf(e), 'warn');
    }
  }

  locBtn.addEventListener('click', () => search('loc'));
  const again = () => {
    showAsthmaNote();
    if (mode) search(mode);
    else if ($('sggu').value) search('sggu');
  };
  itemSel.addEventListener('change', again);
  radiusSel.addEventListener('change', again);
  scopeSel.addEventListener('change', again);
  for (const [key, button] of Object.entries(sortBtns)) {
    button.addEventListener('click', () => {
      sort = key;
      if (results.length) renderRows(results, mode, itemSel.value);
    });
  }
}

function initHidden() {
  const select = $('hidden-sido');
  const status = $('hidden-status');
  const list = $('hidden-list');
  getJson('/api/hidden-hospitals').then(rows => {
    const regions = [...new Set(rows.map(row => row.시도명))].sort((a, b) => a.localeCompare(b, 'ko'));
    setOptions(select, regions.map(name => [name, name]), '전국');
    function render() {
      const filtered = select.value ? rows.filter(row => row.시도명 === select.value) : rows;
      setMsg(status, filtered.length ? '규모 대비 평가가 좋은 병원 ' + filtered.length + '곳' : '표시할 병원이 없습니다.');
      list.replaceChildren(...filtered.map(row => el('li', { cls: 'card listing' },
        el('a', { cls: 'name', href: hospitalHref(row.병원키), text: row.병원명 }),
        el('p', { cls: 'sub', text: row.종별명 + ' · ' + regionLabel(row.시도명, row.시군구명) }),
        hiddenReason(row), candidateFavorite(row))));
    }
    select.addEventListener('change', render);
    render();
  }).catch(error => setMsg(status, messageOf(error), 'warn'));
}

/* ===== 9. 병원 상세 화면 ===== */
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

/* ===== 10. 부모님 모실 곳 화면 ===== */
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
    setMsg($('loc-msg'), T.geoWait);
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
    setMsg($('status'), code ? T.loading : '');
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

/* ===== 11. 관심 화면 ===== */
function initFavorites() {
  const msg = $('fav-msg');
  const fav = readFav();
  if (!fav.ok) setMsg(msg, T.noStorage, 'warn');

  function removeButton(onRemove, label) {
    const b = el('button', { cls: 'btn', type: 'button', text: T.favRemove, on: { click: onRemove } });
    b.setAttribute('aria-label', T.favRemove + ': ' + label);
    return b;
  }

  function save(next) {
    if (!writeFav(next)) setMsg(msg, T.noStorage, 'warn');
  }

  function toggleEmpty(listEl, emptyEl) {
    show(emptyEl, listEl.children.length === 0);
  }

  const hospList = $('fav-hospitals');
  const ltcList = $('fav-ltc');
  const compare = initCompare(new Set(fav.hospitals).size >= 2);

  for (const key of new Set(fav.hospitals)) {
    const nameBox = el('span', { cls: 'name', text: T.loading });
    const item = el('li', { cls: 'card' });
    const remove = removeButton(() => {
      const cur = readFav();
      cur.hospitals = cur.hospitals.filter((k) => k !== key);
      if (!cur.ok || !writeFav(cur)) {
        setMsg(msg, T.noStorage, 'warn');
        return;
      }
      item.remove();
      compare.remove(key, hospList.children.length);
      toggleEmpty(hospList, $('fav-hospitals-empty'));
    }, '병원');
    item.append(el('div', { cls: 'row' }, nameBox), remove);
    hospList.append(item);
    getJson('/api/hospitals/' + encodeURIComponent(key))
      .then((d) => {
        const link = el('a', { cls: 'name', href: hospitalHref(key), text: d.기본.병원명 });
        nameBox.replaceWith(link);
        remove.setAttribute('aria-label', T.favRemove + ': ' + d.기본.병원명);
        link.after(el('p', { cls: 'sub', text: d.기본.종별명 + ' · ' + d.기본.시도명 + ' ' + d.기본.시군구명 }));
        if (item.parentNode === hospList) compare.add(key, d, item);
      })
      .catch((e) => {
        nameBox.textContent = messageOf(e);
      });
  }
  toggleEmpty(hospList, $('fav-hospitals-empty'));

  for (const x of fav.ltc) {
    const item = el('li', { cls: 'card' });
    const remove = removeButton(() => {
      const cur = readFav();
      cur.ltc = cur.ltc.filter((y) => y.code !== x.code);
      save(cur);
      item.remove();
      toggleEmpty(ltcList, $('fav-ltc-empty'));
    }, x.name);
    item.append(el('div', { cls: 'row' }, el('span', { cls: 'name', text: x.name })), remove);
    ltcList.append(item);
  }
  toggleEmpty(ltcList, $('fav-ltc-empty'));
}

function straightDistance(point, hospital) {
  if ([point.lat, point.lon, hospital.위도, hospital.경도].some(value => value == null || !Number.isFinite(Number(value)))) {
    return null;
  }
  const rad = value => Number(value) * Math.PI / 180;
  const start = rad(point.lat);
  const end = rad(hospital.위도);
  const a = Math.sin((end - start) / 2) ** 2
    + Math.cos(start) * Math.cos(end) * Math.sin(rad(hospital.경도 - point.lon) / 2) ** 2;
  return 6371.0088 * 2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}

function compareSummary(details, assessments, distances, itemName) {
  const names = details.map(d => d.기본.병원명);
  const grades = assessments.map(row => row && gradeText(row));
  const facts = [];
  if (itemName && grades.every(Boolean)) {
    facts.push(grades[0] === grades[1]
      ? '두 병원 모두 ' + itemName + ' 공식 평가 결과가 ' + grades[0] + '입니다.'
      : itemName + ' 공식 평가 결과는 ' + names[0] + ' ' + grades[0] + ', ' + names[1] + ' ' + grades[1] + '입니다.');
  }
  if (distances.every(km => km !== null)) {
    const rounded = distances.map(km => Number(km.toFixed(1)));
    facts.push(rounded[0] === rounded[1] ? '표시 단위에서 두 병원의 직선거리가 같습니다.'
      : '선택한 위치에서는 ' + names[rounded[0] < rounded[1] ? 0 : 1] + '이(가) 더 가깝습니다.');
  }
  return facts.join(' ') || '확인할 수 있는 항목을 아래 표에 표시했습니다.';
}

function initCompare(enabled) {
  const panel = $('compare-panel');
  const status = $('compare-status');
  const filters = $('compare-filters');
  const item = $('compare-item');
  const result = $('compare-result');
  const locate = $('compare-locate');
  const locStatus = $('compare-location-status');
  const entries = new Map();
  const selected = new Set();
  const previous = lastSearch();
  let gpsDistances = null;
  let revision = 0;
  let region;

  show(panel, enabled);
  if (enabled) {
    region = makeRegion(() => {
      clearLocation();
      render();
    });
    getJson('/api/items').then(rows => {
      setOptions(item, rows.map(row => [row.항목코드, row.항목명]), '평가항목을 고르세요');
      if (rows.some(row => row.항목코드 === previous.item)) item.value = previous.item;
      render();
    }).catch(error => setMsg(status, messageOf(error), 'warn'));
    if (previous.sido && previous.sggu) region.choose(previous.sido, previous.sggu).then(render);
  }

  function clearLocation() {
    revision++;
    gpsDistances = null;
    setMsg(locStatus, '');
  }

  function render() {
    const ready = selected.size === 2;
    setMsg(status, ready ? '선택한 병원 두 곳을 비교합니다.' : '아래에서 비교할 병원 두 곳을 선택하세요. (' + selected.size + '/2)');
    show(filters, ready);
    show(result, ready);
    show($('compare-jump'), ready);
    for (const [key, entry] of entries) entry.checkbox.disabled = !enabled || (ready && !selected.has(key));
    if (!ready) return;

    const details = [...selected].map(key => entries.get(key).data);
    const itemName = item.value ? Array.from(item.children).find(option => option.value === item.value)?.textContent : '';
    const assessments = details.map(data => (data.평가 || []).find(row => row.항목코드 === item.value));
    const district = region.selected();
    const distances = gpsDistances || details.map(data => district
      ? straightDistance({ lat: district.대표위도, lon: district.대표경도 }, data.기본) : null);
    $('compare-basis').textContent = gpsDistances ? '내 위치에서 잰 직선거리입니다.'
      : district ? regionLabel(district.시도명, district.시군구명) + ' 대표 위치에서 잰 직선거리입니다.'
        : '거리 비교는 시군구를 고르거나 내 위치에서 거리 비교를 누르면 표시됩니다.';
    const rows = [
      [itemName ? itemName + ' 공식 평가' : '공식 평가', ...assessments.map(row => itemName ? ((row && gradeText(row)) || T.noData) : '항목 선택 필요')],
      ['직선거리', ...distances.map(km => km === null ? (district || gpsDistances ? T.noData : '기준 위치 선택 필요') : fmt(km, 1, 'km'))],
      ['병원 종류', ...details.map(d => d.기본.종별명 || T.noData)],
      ['주소', ...details.map(d => d.기본.주소 || T.noData)],
    ];
    const head = el('tr', {}, el('th', { text: '비교 항목' }),
      ...details.map(d => el('th', {}, el('a', { href: hospitalHref(d.기본.병원키), text: d.기본.병원명 }))));
    for (const th of head.children) th.setAttribute('scope', 'col');
    const body = el('tbody', {}, ...rows.map(([label, ...values]) => {
      const heading = el('th', { text: label });
      heading.setAttribute('scope', 'row');
      return el('tr', {}, heading, ...values.map(text => el('td', { text })));
    }));
    result.replaceChildren(el('p', { cls: 'info compare-summary', text: compareSummary(details, assessments, distances, itemName) }),
      el('table', { cls: 'compare-table' }, el('thead', {}, head), body));
  }

  item.addEventListener('change', render);
  locate.addEventListener('click', async () => {
    if (selected.size !== 2) return;
    const mine = ++revision;
    locate.disabled = true;
    setMsg(locStatus, T.geoWait);
    try {
      const point = await getPosition();
      if (mine !== revision) return;
      gpsDistances = [...selected].map(key => straightDistance(point, entries.get(key).data.기본));
      setMsg(locStatus, '');
      render();
    } catch (error) {
      if (mine === revision) setMsg(locStatus, geoMessage(error), 'warn');
    } finally {
      locate.disabled = false;
    }
  });

  return {
    add(key, data, card) {
      if (!enabled) return;
      const checkbox = el('input', { type: 'checkbox' });
      checkbox.setAttribute('aria-label', data.기본.병원명 + ' 비교에 추가');
      checkbox.addEventListener('change', () => {
        if (checkbox.checked && selected.size < 2) selected.add(key);
        else selected.delete(key);
        clearLocation();
        render();
      });
      entries.set(key, { data, checkbox });
      card.append(el('label', { cls: 'compare-pick' }, checkbox, '비교하기'));
      render();
    },
    remove(key, remaining) {
      entries.delete(key);
      selected.delete(key);
      enabled = remaining >= 2;
      show(panel, enabled);
      clearLocation();
      render();
    },
  };
}

/* ===== 12. 시작 ===== */
function initHome() {
  const select = $('home-item');
  const items = getJson('/api/items').then(rows => {
    if (rows.length) setItems(select, rows);
    else setMsg($('home-search-msg'), T.noItem);
    return rows;
  }).catch(error => {
    setMsg($('home-search-msg'), messageOf(error), 'warn');
    return [];
  });
  initAsk(items);
}

function appendAskMessage(log, kind, ...content) {
  log.append(el('li', { cls: 'ask-message ' + kind }, ...content));
  show(log, true);
  log.scrollTop = log.scrollHeight;
}

function askResult(rows, truncated) {
  if (!rows.length) return [el('p', { text: '조건에 맞는 결과가 없습니다.' })];
  const columns = Object.keys(rows[0]);
  const heading = el('tr', {}, ...columns.map(column => el('th', { text: column })));
  for (const cell of heading.children) cell.setAttribute('scope', 'col');
  const body = el('tbody');
  for (const row of rows) {
    body.append(el('tr', {}, ...columns.map(column => el('td', { text: showValue(row[column]) }))));
  }
  const table = el('table', { cls: 'ask-results' }, el('thead', {}, heading), body);
  const scroll = el('div', { cls: 'ask-table-scroll' }, table);
  scroll.setAttribute('tabindex', '0');
  scroll.setAttribute('role', 'region');
  scroll.setAttribute('aria-label', '검색 결과 표');
  const count = truncated ? '조회 결과 중 처음 ' + rows.length + '건' : '공개 평가 DB 결과 ' + rows.length + '건';
  return [el('p', { cls: 'ask-result-count', text: count }), scroll];
}

function askSearchResult(search, items) {
  const summary = [
    search.origin === 'loc' ? '내 위치 기준' : regionLabel(search.sidoName, search.sgguName) || '지역 선택 필요',
    search.scope === 'all' ? '모든 공개 평가 결과' : '1등급 또는 천식 양호',
    search.sort === 'grade' ? '평가 우선' : '거리 우선',
    search.radius === null ? '반경 전체' : search.radius + 'km 이내',
  ];
  const select = el('select');
  setOptions(select, items.map(row => [row.항목코드, row.항목명]), '평가항목을 고르세요');
  if (!items.length && search.item) setOptions(select, [[search.item, search.itemName]], '평가항목을 고르세요');
  select.value = search.item;
  const preview = el('div', { cls: 'ask-preview' });
  const link = el('a', { cls: 'btn primary', text: '검색 조건 수정·결과 보기' });
  let revision = 0;

  async function renderPreview() {
    const mine = ++revision;
    const item = select.value;
    const query = new URLSearchParams({ item, sido: search.sido, sggu: search.sggu, scope: search.scope,
      sort: search.sort, radius: search.radius ?? '', origin: search.origin });
    link.setAttribute('href', '/찾기?' + query);
    clear(preview);
    if (!item || !search.sggu) {
      const message = !item ? '평가항목을 고르면 검색 조건에 반영돼요.'
        : search.origin === 'loc' ? '검색 화면에서 위치 사용을 선택하면 거리를 확인할 수 있어요.'
          : '검색 화면에서 시군구를 고르면 후보를 확인할 수 있어요.';
      preview.append(el('p', { cls: 'note', text: message }));
      return;
    }
    preview.append(el('p', { cls: 'note', text: T.loading }));
    try {
      const rows = await getJson(candidatePath(search.sggu, item, search.scope, search.radius));
      if (mine !== revision) return;
      rememberSearch(item, search.sido, search.sggu);
      const ordered = orderedCandidates(rows, search.sort);
      const list = el('ul', { cls: 'cards ask-candidates' });
      for (const row of ordered.slice(0, 3)) {
        list.append(el('li', { cls: 'ask-candidate' },
          el('a', { cls: 'name', href: hospitalHref(row.병원키), text: row.병원명 }),
          el('p', { cls: 'match-reason', text: '공식 평가 ' + gradeText(row) + ' · 직선거리 ' + fmt(row.거리_km, 1, 'km') }),
          row.숨은우수여부 ? hiddenReason(row) : null, candidateFavorite(row)));
      }
      preview.replaceChildren(el('p', { cls: 'note', text: rows.length
        ? '시군구 대표 위치 기준 · 후보 ' + rows.length + '곳 중 ' + Math.min(rows.length, 3) + '곳'
        : '이 조건에 맞는 병원이 없어요. 평가항목이나 지역을 바꿔 보세요.' }), list);
    } catch (error) {
      if (mine === revision) preview.replaceChildren(el('p', { cls: 'warn', text: messageOf(error) }));
    }
  }

  select.addEventListener('change', renderPreview);
  renderPreview();
  return [el('p', { cls: 'ask-result-count', text: 'AI가 읽은 검색 조건' }),
    el('ul', { cls: 'condition-list' }, ...summary.map(text => el('li', { text }))),
    el('label', {}, '질환·평가항목', select), preview, link];
}

function initAsk(items) {
  const form = $('ask-form');
  const input = $('ask-input');
  const submit = $('ask-submit');
  const status = $('ask-status');
  const log = $('ask-log');
  submit.disabled = false;
  for (const example of document.querySelectorAll('.ask-example')) {
    example.addEventListener('click', () => {
      input.value = example.textContent.trim();
      input.focus();
    });
  }
  input.addEventListener('keydown', event => {
    // Safari에서 한글 입력을 확정하는 Enter는 keyCode 229로 들어올 수 있다.
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      if (!submit.disabled) form.requestSubmit();
    }
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (submit.disabled || !question) return;
    submit.disabled = true;
    input.value = '';
    appendAskMessage(log, 'ask-user', el('p', { text: question }));
    setMsg(status, '공개 평가 DB를 조회하고 있습니다.');
    try {
      const result = await postJson('/api/ask', { '질문': question, '검색조건': true });
      if (!result.ok) throw new ApiError(result.안내);
      const content = result.검색조건 ? askSearchResult(result.검색조건, await items) : askResult(result.rows, result.잘림);
      appendAskMessage(log, 'ask-answer', ...content);
    } catch (error) {
      appendAskMessage(log, 'ask-error', el('p', { text: messageOf(error) }));
      if (!input.value) input.value = question;
    } finally {
      setMsg(status, '');
      submit.disabled = false;
    }
  });
}

const PAGES = { home: initHome, find: initFind, hidden: initHidden, detail: initDetail, parents: initParents, favorites: initFavorites };
const start = PAGES[document.body.dataset.page];
if (start) start();
