/* 병원평가 웹앱의 공통 부분. 화면마다 이 파일 다음에 화면 파일 하나를 읽는다.
   서버가 준 값은 textContent와 createElement로만 그린다.
   관심 목록은 브라우저 저장소에만 두고 서버로 보내지 않는다. 좌표는 요청 본문에만 싣는다. */
'use strict';

// 홈과 병원 찾기에 먼저 보여 주는 평가항목. 실제 목록에 있는 항목만 연결한다.
function featuredItems(rows) {
  const byCode = new Map(rows.map(row => [String(row.항목코드), row]));
  return ['12', '13', '14', '15', '18', '01'].map(code => byCode.get(code)).filter(Boolean);
}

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

// kind: 'loading'(불러오는 중), 'empty'(결과 없음), 'warn'(오류·주의). 없으면 보통 안내다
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

function hospitalNameLink(key, name) {
  const link = el('a', { cls: 'name', href: hospitalHref(key), text: name });
  link.setAttribute('data-caption', '상세 보기');
  link.setAttribute('aria-label', name + ' 상세 보기');
  return link;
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

// view는 { scope, radius, sort, items }다. 없어도 된다.
function rememberSearch(item, sido, sggu, view) {
  try {
    // 검색에 쓴 평가항목, 공개 행정구역 코드, 범위·반경·정렬만 이 탭에 남긴다. 좌표는 남기지 않는다.
    window.sessionStorage.setItem(SEARCH_CONTEXT, JSON.stringify({ item, sido, sggu, ...view }));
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

// 전화번호의 첫 번호에서 숫자, +, -만 남긴다. 번호로 볼 수 없으면 null.
function telHref(phone) {
  // 앞의 설명 글자와 지역번호 괄호를 정리한 뒤, 내선·둘째 번호 앞에서 자른다.
  let first = String(phone || '').replace(/^[^0-9+(]+/, '').replace(/^\(([0-9]+)\)\s*/, '$1-')
    .split(/[,~\/;(가-힣a-zA-Z]/)[0].trim();
  const head = first.split(/\s+/)[0];
  if (head.replace(/[^0-9]/g, '').length >= 7) first = head;
  const safe = first.replace(/[^0-9+-]/g, '');
  const digits = safe.replace(/[^0-9]/g, '').length;
  return digits >= 7 && digits <= 15 ? 'tel:' + safe : null;
}

// 외부 지도에는 병원 주소만 넣는다. 좌표, 병원키, 검색 조건은 넣지 않는다.
function mapLink(address, name) {
  if (!address?.trim()) return null;
  const link = el('a', { cls: 'btn', href: 'https://map.kakao.com/link/search/' + encodeURIComponent(address.trim()), text: '카카오맵에서 보기 ↗' });
  link.setAttribute('aria-label', (name ? name + ' ' : '') + '카카오맵에서 보기 (새 창)');
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  return link;
}

function hasPoint(row) {
  return row.위도 != null && row.경도 != null && Number.isFinite(Number(row.위도)) && Number.isFinite(Number(row.경도));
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

function hospitalDirectionsLink(hospital) {
  if (!hasPoint(hospital)) return mapLink(hospital.주소, hospital.병원명);
  // 목적지는 병원의 공개 정보다. 출발지는 사용자가 지도에서 고른다.
  const place = kakaoPlace(hospital.병원명, hospital);
  const link = el('a', { href: 'https://map.kakao.com/link/to/' + place, text: '카카오맵 길찾기 ↗' });
  link.setAttribute('aria-label', hospital.병원명 + ' 카카오맵 길찾기 (새 창)');
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  return link;
}

function kakaoPlace(name, point) {
  // 이름과 좌표 사이의 구분자가 기관명에 섞이지 않게 한다.
  const label = String(name).replace(/[,/]/g, ' ');
  return [encodeURIComponent(label), Number(point.위도), Number(point.경도)].join(',');
}

// 평가항목 묶음(병원 찾기의 전체 보기, 병원 상세의 공식 평가)
// 묶음은 화면에서만 쓴다. 여기에 없는 항목코드는 모두 '그 밖'이다.
const COLORECTAL_ITEM = '12';
const GASTRIC_ITEM = '13';
const CANCER_ITEMS = [COLORECTAL_ITEM, GASTRIC_ITEM, '14', '15'];
const ITEM_GROUPS = [
  ['암', CANCER_ITEMS],
  ['심뇌혈관', ['01', '06']],
  ['호흡기', ['16', '17', '18']],
  ['수술·중환자', ['05', '19', '20', '21']],
];

function groupItems(rows) {
  const named = new Set(ITEM_GROUPS.flatMap(group => group[1]));
  return ITEM_GROUPS
    .map(([name, codes]) => [name, rows.filter(r => codes.includes(String(r.항목코드)))])
    .concat([['그 밖', rows.filter(r => !named.has(String(r.항목코드)))]])
    .filter(group => group[1].length);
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
function makeRegion(onPick, { sido = $('sido'), sggu = $('sggu') } = {}) {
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
    setMsg(box, T.aiWait, 'loading');
    try {
      const r = await postJson(path, body);
      setMsg(box, '');
      renderExplain(box, r, kind);
      done = r.ok === true;
    } catch (e) {
      setMsg(box, messageOf(e), 'warn');
    }
    button.disabled = false;
  });
}

/* ===== 8. 병원 두 곳 비교(관심 목록, 병원 찾기) ===== */
function compareSummary(details, assessments, distances, itemName) {
  const names = details.map(d => d.기본.병원명);
  const grades = assessments.map(row => row && gradeText(row));
  const facts = [];
  if (itemName && grades.every(Boolean)) {
    facts.push(grades[0] === grades[1]
      ? '두 병원 모두 ' + itemName + ' 공식 평가 결과가 ' + grades[0] + '입니다.'
      : itemName + ' 공식 평가 결과는 ' + names[0] + ' ' + grades[0] + ', ' + names[1] + ' ' + grades[1] + '입니다.');
  } else if (itemName && grades.some(Boolean)) {
    const index = grades.findIndex(Boolean);
    facts.push(itemName + '의 공개 결과는 ' + names[index] + ' ' + grades[index] + '이며, ' + names[1 - index] + '은(는) 자료가 미확인입니다.');
  }
  if (distances.every(km => km !== null)) {
    const rounded = distances.map(km => Number(km.toFixed(1)));
    facts.push(rounded[0] === rounded[1] ? '표시 단위에서 두 병원의 직선거리가 같습니다.'
      : '선택한 위치에서는 ' + names[rounded[0] < rounded[1] ? 0 : 1] + '이(가) 더 가깝습니다.');
  }
  return facts.join(' ') || '확인할 수 있는 항목을 아래 표에 표시했습니다.';
}

function matchAssessmentText(row) {
  if (!row) return '자료 미확인';
  const grade = gradeText(row);
  return grade && grade !== row.상태 ? grade + ' · ' + row.상태 : row.상태;
}

function matchAssessmentPeriod(row) {
  return row?.결과구분 ? row.평가기간 || '기간 미확인' : '';
}

// details는 /api/hospitals/{키} 응답 두 개, distances는 km 또는 null이다.
// missingDistance는 거리가 없을 때 표에 적는 글자다.
function renderCompare(box, details, assessments, distances, { itemName, itemCode, missingDistance = T.noData, match = null, publicDistrict = null }) {
  const hospitals = details.map(d => d.기본);
  const evaluationRows = match ? match.criteria.map(item => [
    el('div', {}, el('span', { text: item.항목명 }), hiraDisclosureLink('심평원 기준', item.출처)),
    ...match.rows.map(row => {
      const result = row.평가[item.항목코드];
      const period = matchAssessmentPeriod(result);
      return el('div', {}, el('span', { text: matchAssessmentText(result) }),
        period ? el('small', { cls: 'match-period', text: period }) : null);
    }),
  ]) : [[itemName ? itemName + ' 공식 평가' : '공식 평가',
    ...assessments.map(row => itemName ? ((row && gradeText(row)) || T.noData) : '항목 선택 필요')]];
  const rows = [
    ...evaluationRows,
    ...(!match && itemName ? [['평가 기간', ...assessments.map(row => row ? '기간 미확인' : T.noData)]] : []),
    ['직선거리', ...distances.map(km => km === null ? missingDistance : fmt(km, 1, 'km'))],
    ['병원 종류', ...details.map(d => d.기본.종별명 || T.noData)],
    ['주소', ...details.map(d => d.기본.주소 || T.noData)],
  ];
  const directions = hospitals.map(hospitalDirectionsLink);
  if (directions.some(Boolean)) rows.push(['길찾기', ...directions.map(link => link || T.noData)]);
  box.replaceChildren(el('p', { cls: 'info compare-summary', text: compareSummary(details, assessments, distances, itemName) }),
    compareTable(hospitals.map(h => el('a', { href: hospitalHref(h.병원키), text: h.병원명 })), rows));
  if (!match && itemName) box.append(el('p', { cls: 'note' },
    el('span', { text: '심평원 병원평가정보서비스 · ' + COPY.HOSPITAL_GRADES_DATE + ' ' }),
    el('a', { cls: 'disclosure-link', href: COPY.HOSPITAL_GRADES_URL, text: '자료 출처' })));
  if (typeof window.transitPanel === 'function') box.append(window.transitPanel(hospitals, publicDistrict));
  const codes = match ? match.criteria.map(row => row.항목코드) : [itemCode];
  const resource = renderResourceReference(details, codes);
  if (resource) box.append(resource);
  box.append(renderServiceDisclosure(details));
  if (itemCode && !match) box.append(comparisonQuestions(hospitals, itemCode));
  box.append(renderFirstVisit(details, codes.some(code => CANCER_ITEMS.includes(code))));
  box.append(renderDischargeSupport(details));
  if (codes.includes(COLORECTAL_ITEM)) {
    const disclosure = renderColorectalDisclosure(details.map(d => d.대장암공시), hospitals);
    if (disclosure) box.append(disclosure);
  }
  if (codes.includes(GASTRIC_ITEM)) {
    const gastric = renderGastricEvidence(details);
    if (gastric) box.append(gastric);
  }
}

function comparisonQuestions(hospitals, itemCode) {
  const result = el('div', { live: 'polite' });
  const button = el('button', { cls: 'btn', type: 'button', text: 'AI로 확인 순서 보기' });
  button.addEventListener('click', async () => {
    button.disabled = true;
    setMsg(result, T.aiWait, 'loading');
    try {
      const body = await postJson('/api/explain/comparison', { 병원키: hospitals.map(h => h.병원키), 항목코드: itemCode });
      setMsg(result, body.ok ? '' : body.이유, body.ok ? '' : 'warn');
      if (body.ok) result.replaceChildren(el('ol', {}, ...body.문장.map(value => el('li', { text: value }))));
      else button.disabled = false;
    } catch (error) {
      setMsg(result, messageOf(error), 'warn');
      button.disabled = false;
    }
  });
  return el('details', { cls: 'method-note' }, el('summary', { text: '병원에 문의하기 전에' }),
    el('p', { cls: 'note', text: 'AI를 누르면 두 병원의 이름과 선택한 공개 평가 결과를 Gemini에 보냅니다. ' + COPY.GEMINI_DATA_NOTICE }),
    button, result);
}

// URL은 시범 병원의 공식 출처 목록에서 온다. 검색 내용과 방문자 정보는 넘기지 않는다.
function firstVisitLink(name, source, cls) {
  if (!source.주소.startsWith('https://')) return null;
  const link = el('a', { cls, href: source.주소, text: source.제목 + ' ↗' });
  link.setAttribute('aria-label', name + ' ' + source.제목 + ' (새 창)');
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  return link;
}

function resourceCell(row) {
  return row?.수 == null ? '자료 미확인' : fmt(row.수, 0, row.종류 === '전문의' ? '명' : '대');
}

function resourceSource() {
  return el('p', { cls: 'note' }, el('span', { text: COPY.HOSPITAL_RECORDS_DATE + ' · 행이 없는 항목은 자료 미확인으로 표시합니다. 자원 수만으로 평가 등급이나 시술 가능 여부를 판단할 수 없습니다. ' }),
    el('a', { cls: 'disclosure-link', href: COPY.HOSPITAL_RECORDS_URL, text: '심평원 신고 자료' }));
}

function renderResourceReference(details, codes) {
  const groups = new Map();
  const criteria = details.flatMap(d => d.참고자원 || []);
  for (const row of criteria) {
    if (codes && !codes.includes(row.항목코드)) continue;
    const rows = groups.get(row.항목명) || new Map();
    rows.set(row.종류 + row.이름, row);
    groups.set(row.항목명, rows);
  }
  if (!groups.size) return null;
  const tables = [...groups].map(([item, items]) => {
    const rows = [...items.values()].map(spec => {
      const label = el('div', {}, el('span', { text: spec.이름 + (spec.종류 === '전문의' ? ' 전문의' : '') }),
        el('small', { cls: 'match-period', text: spec.근거 }));
      return [label, ...details.map(d => resourceCell((d.참고자원 || []).find(
        row => row.항목코드 === spec.항목코드 && row.종류 === spec.종류 && row.이름 === spec.이름)))];
    });
    return el('div', {}, el('h4', { text: item }),
      compareTable(details.map(d => el('span', { text: d.기본.병원명 })), rows, item + ' 공개 자원'));
  });
  return el('details', { cls: 'method-note' }, el('summary', { text: '평가항목별 전문의·장비 자료' }),
    resourceSource(), ...tables);
}

function renderServiceDisclosure(details) {
  const names = details.map(d => el('span', { text: d.기본.병원명 }));
  const assessments = details.map(d => d.환자경험);
  const rows = [['2025년 5차 입원 환자경험', ...assessments.map(e => e
    ? fmt(e.종합점수, 2, '점') + ' · ' + e.등급 + '등급' : '기관 결과 미확인')]];
  if (assessments.some(e => e?.공개순위)) {
    rows.push(['기관이 공개한 동종 순위', ...assessments.map(e => {
      const rank = e?.공개순위;
      return rank ? rank.종별 + ' ' + rank.기관수 + '곳 중 ' + rank.순위 + '위' : T.dash;
    })]);
  }
  if (assessments.some(Boolean)) rows.push(['기관 발표', ...details.map(d => d.환자경험
    ? firstVisitLink(d.기본.병원명, { 제목: '2026년 7월 31일 공개 결과', 주소: d.환자경험.발표 }, 'disclosure-link') : T.dash)]);
  return el('details', { cls: 'method-note' }, el('summary', { text: '환자경험·비급여 항목 확인' }),
    compareTable(names, rows, '입원 환자경험 평가'),
    el('p', { cls: 'note', text: '입원 환자의 소통·치료 과정·병원 환경 등 응답에 대한 결과입니다. 프로젝트에서 기관 발표와 연결한 병원만 수치를 표시합니다.' }),
    el('p', { cls: 'note', text: '비급여는 병원명과 같은 항목을 심평원에서 확인하세요. 함께 받는 진료와 재료에 따라 실제 총액은 달라질 수 있습니다.' }),
    el('div', { cls: 'actions' },
      firstVisitLink('심평원', { 제목: '환자경험 평가 기준', 주소: COPY.PATIENT_EXPERIENCE_URL }, 'btn'),
      firstVisitLink('심평원', { 제목: '비급여 공식 조회', 주소: COPY.NONCOVERED_FEE_URL }, 'btn')));
}

function renderFirstVisit(details, forCancer) {
  const cards = details.map(({ 기본: hospital, 첫진료: guide }) => {
    const name = hospital.병원명;
    const card = el('article', { cls: 'card first-visit-card' }, el('h4', { text: name }));
    const number = guide?.예약전화.번호 || hospital.전화번호;
    const phone = telHref(number);
    const desk = guide?.예약전화.창구 || '공개 대표전화';
    const call = phone ? el('a', { cls: 'btn', href: phone, text: desk + ' ' + number }) : null;
    if (call) call.setAttribute('aria-label', name + ' ' + call.textContent);

    if (!guide) {
      card.append(el('p', { cls: 'note', text: '첫 진료 창구와 준비 서류는 병원에 확인해 주세요.' }));
      if (call) card.append(el('div', { cls: 'actions' }, call));
      return card;
    }

    card.append(el('p', { cls: 'note', text: '병원 공식 안내 · ' + guide.확인일 + ' 확인' }),
      el('h5', { text: '일반 초진' }),
      el('p', { text: guide.외래예약.방법 }),
      el('div', { cls: 'actions' }, call, firstVisitLink(name, guide.외래예약, 'btn')));

    if (forCancer) {
      const cancer = guide.암진료;
      card.append(el('h5', { text: '암 진단 후 첫 방문' }),
        el('p', { text: cancer?.방법 || '암 초진 전용 창구는 병원에 확인해 주세요.' }));
      if (cancer) card.append(el('div', { cls: 'actions' }, firstVisitLink(name, cancer, 'btn')));
    }

    card.append(el('h5', { text: '준비 서류' }),
      guide.준비서류.length ? el('ul', {}, ...guide.준비서류.map(doc => el('li', { text: doc })))
        : el('p', { text: '병원에 확인' }),
      el('div', { cls: 'first-visit-sources' }, ...guide.서류출처.map(source => firstVisitLink(name, source, 'disclosure-link'))));
    return card;
  });
  return el('section', { cls: 'first-visit' },
    el('h3', { text: '첫 진료 문의' }),
    el('p', { cls: 'note', text: '예약 가능일은 병원에 확인해 주세요.' }),
    el('div', { cls: 'first-visit-grid' }, ...cards));
}

function renderDischargeSupport(details) {
  const confirmed = details.filter(d => d.퇴원연계);
  const roster = confirmed[0]?.퇴원연계;
  return el('section', { cls: 'first-visit discharge-support' },
    el('h3', { text: COPY.DISCHARGE_TITLE }),
    el('p', { cls: 'note', text: '요양원·요양병원과 집에서 받을 돌봄을 알아보세요. 환자 주소지로 연계가 가능한지는 퇴원팀에 문의하세요.' }),
    confirmed.length ? el('ul', { cls: 'discharge-confirmed' }, ...confirmed.map(({ 기본: hospital, 퇴원연계: program }) =>
      el('li', { text: hospital.병원명 + ' · ' + program.지자체 + ' 협약 명단 (' + program.기준월 + ' 기준)' }))) : null,
    el('div', { cls: 'actions' },
      el('a', { cls: 'btn', href: COPY.DISCHARGE_PATH, text: '퇴원 후 돌봄 찾기' }),
      roster ? firstVisitLink('보건복지부', { 제목: '협약 명단 보기', 주소: roster.출처 }, 'btn') : null));
}

// heads는 열 머리의 요소, rows는 [항목 이름, 값...]이다. 값은 글자이거나 요소다.
function compareTable(heads, rows, label = '두 기관 비교') {
  const head = el('tr', {}, el('th', { text: '비교 항목' }), ...heads.map(node => el('th', {}, node)));
  for (const th of head.children) th.setAttribute('scope', 'col');
  const body = el('tbody', {}, ...rows.map(([label, ...values]) => {
    const heading = typeof label === 'string' ? el('th', { text: label }) : el('th', {}, label);
    heading.setAttribute('scope', 'row');
    return el('tr', {}, heading, ...values.map(v => (typeof v === 'string' ? el('td', { text: v }) : el('td', {}, v))));
  }));
  const table = el('table', { cls: 'tbl data compare-table' }, el('thead', {}, head), body);
  table.setAttribute('aria-label', label);
  return el('div', { cls: 'krds-table-wrap' }, table);
}

function hiraDisclosureLink(label, href) {
  if (!href) return null;
  try {
    if (new URL(href).origin !== 'https://www.hira.or.kr') return null;
  } catch (_error) {
    return null;
  }
  return el('a', { cls: 'disclosure-link', text: label, href });
}

function disclosurePercent(value, digits = 1) {
  if (value == null) return T.dash;
  return Number(value).toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: 4 }) + '%';
}

function disclosureStatus(panel) {
  if (panel?.차수결과 === '등급') return panel.차수등급 + '등급';
  if (panel?.차수결과) return panel.차수결과;
  if (panel?.기존결과 === '등급제외') return '상세 미제공 · 기존 공식 평가 등급제외';
  return '이 차수 상세 미확인';
}

function renderGastricResearch(name, research) {
  const trial = research.시험;
  const papers = research.논문.map(paper => {
    const href = 'https://pubmed.ncbi.nlm.nih.gov/' + encodeURIComponent(paper.PMID) + '/';
    return el('li', {},
      el('a', { cls: 'disclosure-link', href, text: paper.연도 + '년 · ' + paper.결과범위 + ' (PubMed)' }),
      el('p', { cls: 'note', text: '논문 소속 ' + paper.기관소속 }),
      paper.연결출처URL === href ? null
        : el('a', { cls: 'disclosure-link', href: paper.연결출처URL, text: '같은 시험에 해당하는 원문 근거' }));
  });
  return el('details', { cls: 'profile-more disclosure-method gastric-study' },
    el('summary', { text: name + ' · 등록 시험 1건 · 병원 소속 확인 논문 ' + research.병원소속확인논문수 + '편' }),
    el('a', { cls: 'disclosure-link', href: 'https://clinicaltrials.gov/study/' + encodeURIComponent(trial.등록번호),
      text: trial.시험명 + ' 임상시험 등록 (' + trial.등록번호 + ')' }),
    el('p', { cls: 'note', text: '등록된 참여 장소 ' + trial.등록기관명 }),
    el('p', { cls: 'note', text: research.출판시작연도 + '~' + research.출판종료연도 + '년 이 시험의 결과 논문 표본 · ' + research.확인일 + ' 확인' }),
    el('ul', {}, ...papers));
}

function renderGastricEvidence(details) {
  const national = details.find(d => d.위암근거)?.위암근거.전국;
  if (!national) return null;
  const title = '위암 전국 평가 참고';
  const rows = national.지표.map(metric => [
    el('div', {}, el('span', { text: metric.지표명 }), hiraDisclosureLink('집계 원문', metric.공시출처URL)),
    disclosurePercent(metric.전국공시비율),
    fmt(metric.평가기관수, 0, '곳') + ' · ' + fmt(metric.대상건수, 0, '건'),
  ]);
  const definitions = national.지표.map(metric => el('li', {},
    el('strong', { text: metric.지표명 }),
    el('dl', { cls: 'disclosure-definitions' },
      pairRow('분자', metric.분자정의), pairRow('분모', metric.분모정의), pairRow('제외 조건', metric.제외조건)),
    hiraDisclosureLink('평가 정의 원문', metric.정의출처URL)));
  const block = el('section', { cls: 'gastric-evidence' },
    el('h3', { text: title }),
    el('p', { cls: 'note disclosure-period', text: '심평원 ' + national.평가주기 + '주기 ' + national.평가차수 + '차 · '
      + national.진료시작일 + ' ~ ' + national.진료종료일 + ' 진료분' }),
    el('p', { cls: 'note gastric-scope', text: '위암 등급은 수집판 기준입니다. 아래 비율과 건수는 전국 집계이며, 병원별 세부 비율은 현재 미확인입니다.' }),
    compareTable([el('span', { text: '전국 비율' }), el('span', { text: '평가 규모' })], rows, title),
    el('details', { cls: 'profile-more disclosure-method' },
      el('summary', { text: '산출식과 평가 대상 보기' }),
      el('p', { cls: 'note', text: '각 비율은 기준을 충족한 건수를 평가 대상 건수로 나눈 뒤 100을 곱합니다.' }),
      el('ul', {}, ...definitions)),
    hiraDisclosureLink('심평원 위암 평가 안내', national.평가안내URL));
  const studies = details.filter(d => d.위암근거?.연구)
    .map(d => renderGastricResearch(d.기본.병원명, d.위암근거.연구));
  if (studies.length) block.append(el('h4', { text: '위암 연구 참여 근거' }), ...studies);
  return block;
}

function renderColorectalDisclosure(panels, hospitals) {
  const reference = panels.find(Boolean);
  if (!reference) return null;
  const isComparison = hospitals.length > 1;
  const title = isComparison ? '대장암 공시 지표 비교' : '대장암 공시 지표';
  const block = el('section', { cls: 'colorectal-disclosure' }, el('h3', { text: title }));
  if (panels.some(panel => panel && ['공시차수코드', '자료판번호', '진료시작일', '진료종료일']
    .some(key => panel[key] !== reference[key]))) {
    block.append(el('p', { cls: 'note', text: '같은 평가 차수와 자료판의 공시값을 모으면 이 표에서 비교할 수 있습니다.' }));
    return block;
  }

  const { 평가주기, 평가차수, 진료시작일, 진료종료일 } = reference;
  block.append(el('p', { cls: 'note disclosure-period',
    text: '심평원 ' + 평가주기 + '주기 ' + 평가차수 + '차 · ' + 진료시작일 + ' ~ ' + 진료종료일 + ' 진료분 · 대장암 통합' }));
  const indicators = panels.map(panel => new Map((panel?.지표 || []).map(metric => [metric.지표코드, metric])));
  const rows = [['이 차수 공식 평가', ...panels.map(disclosureStatus)]];
  for (const metric of reference.지표) {
    const hospitalMetrics = indicators.map(indicator => indicator.get(metric.지표코드));
    const readmission = metric.기관기준유형 === '예측재입원율95상한';
    const values = hospitalMetrics.map(row => row?.공시상태 === '대상없음' ? '대상 없음'
      : disclosurePercent(row?.공시비율, readmission ? 2 : 1));
    const label = el('div', {}, el('span', { text: metric.지표명 }));
    if (metric.전체병원기준비율 != null) {
      label.append(el('small', { cls: 'note disclosure-benchmark',
        text: '전체병원 기준 ' + disclosurePercent(metric.전체병원기준비율) }));
    }
    rows.push([label, ...values]);
    if (readmission) {
      rows.push(['병원별 예측재입원율 95% 신뢰구간 상한',
        ...hospitalMetrics.map(row => disclosurePercent(row?.예측재입원율상한, 2))]);
    }
  }
  if (panels.some(panel => panel?.기관원문URL)) {
    rows.push(['기관별 공시 원문', ...panels.map((panel, i) =>
      hiraDisclosureLink(hospitals[i].병원명 + ' 공시 원문', panel?.기관원문URL) || T.dash)]);
  }
  const heads = hospitals.map(h => isComparison
    ? el('a', { text: h.병원명, href: hospitalHref(h.병원키) + '#colorectal-disclosure' })
    : el('span', { text: '이 병원' }));
  block.append(compareTable(heads, rows, title),
    el('p', { cls: 'note disclosure-footnote',
      text: '30일 재입원율은 퇴원한 기관에 다시 입원한 비율입니다. 예측재입원율 상한은 심평원이 병원별로 제시한 비교 기준입니다.' }));

  const definitions = reference.지표.map(metric => el('li', {},
    el('strong', { text: metric.지표명 }),
    el('dl', { cls: 'disclosure-definitions' },
      pairRow('집계 기준', metric.분자정의), pairRow('평가 대상', metric.분모정의),
      pairRow('제외 조건', metric.적용및제외조건)),
    hiraDisclosureLink(metric.지표명 + ' 정의 원문', metric.정의출처URL)));
  const national = reference.지표.find(metric => metric.전체병원기준URL);
  block.append(el('details', { cls: 'profile-more disclosure-method' },
    el('summary', { text: '지표 정의와 평가 대상 보기' }), el('ul', {}, ...definitions)),
    el('div', { cls: 'disclosure-sources' },
      hiraDisclosureLink('심평원 평가 안내', reference.평가안내URL),
      hiraDisclosureLink('전체병원 기준 원문', national?.전체병원기준URL)));
  return block;
}

/* ===== 9. 큰 글씨(모든 화면) ===== */
const LARGE_STORE = '큰글씨';

// 저장소를 못 쓰면 이 화면에서만 켜고 끈다.
function initLargeText() {
  const button = $('large-text');
  const root = document.documentElement;
  const apply = on => {
    if (on) root.dataset.large = '1';
    else delete root.dataset.large;
    button.setAttribute('aria-pressed', String(on));
  };
  let saved = false;
  try {
    saved = window.localStorage.getItem(LARGE_STORE) === '1';
  } catch (_error) {
    // 읽지 못하면 보통 글씨로 시작한다
  }
  apply(saved);
  button.addEventListener('click', () => {
    const on = root.dataset.large !== '1';
    apply(on);
    try {
      window.localStorage.setItem(LARGE_STORE, on ? '1' : '0');
    } catch (_error) {
      // 남기지 못해도 화면은 바뀐다
    }
  });
}

initLargeText();
