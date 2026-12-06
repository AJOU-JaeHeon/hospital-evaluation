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
const ITEM_GROUPS = [
  ['암', ['12', '13', '14', '15']],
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
  const codes = match ? match.criteria.map(row => row.항목코드) : [itemCode];
  const resource = renderResourceReference(details, codes);
  if (resource) box.append(resource);
  box.append(renderDischargeSupport());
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

function renderDischargeSupport() {
  return el('section', { cls: 'first-visit discharge-support' },
    el('h3', { text: COPY.DISCHARGE_TITLE }),
    el('p', { cls: 'note', text: '요양원·요양병원과 집에서 받을 돌봄을 알아보세요. 환자 주소지로 연계가 가능한지는 퇴원팀에 문의하세요.' }),
    el('div', { cls: 'actions' },
      el('a', { cls: 'btn', href: COPY.DISCHARGE_PATH, text: '퇴원 후 돌봄 찾기' })));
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
