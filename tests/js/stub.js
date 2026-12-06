// 가짜 DOM과 가짜 fetch. jsc(JavaScriptCore 셸)에서 웹/static/js/의 스크립트를 돌리기 위한 최소 구현이다.
// 좌표는 아래 고정 값만 쓰고, 출력하지 않는다. 시험은 이 값이 주소나 저장소에 없는지만 본다.
const FAKE_LAT = 35.1;
const FAKE_LON = 129.0;
class N {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.listeners = {}; this.hidden = false; this.style = {}; this._text = ''; this._v = ''; this.dataset = {}; this.className = ''; this.parent = null; this.disabled = false; }
  get textContent() { return this._text + this.children.map((c) => c.textContent).join(''); }
  set textContent(v) { this.children = []; this._text = String(v); }
  get firstChild() { return this.children[0]; }
  get parentNode() { return this.parent; }
  get value() { if (this.tag === 'select') { const o = this.children.filter((c) => c.tag === 'option'); return o.some((c) => c.value === this._v) ? this._v : (o[0] ? o[0].value : ''); } return this._v; }
  set value(v) { this._v = String(v); }
  append(...k) { for (let x of k) { if (typeof x === 'string') { const t = new N('#text'); t._text = x; x = t; } x.parent = this; this.children.push(x); } }
  prepend(...k) { for (const n of k) n.parent = this; this.children.unshift(...k); }
  replaceChildren(...k) { this.children = []; this._text = ''; this.append(...k); }
  setAttribute(k, v) { this.attrs[k] = v; }
  addEventListener(n, f) { (this.listeners[n] = this.listeners[n] || []).push(f); }
  removeEventListener(n, f) { this.listeners[n] = (this.listeners[n] || []).filter(fn => fn !== f); }
  querySelectorAll(selector) { return selector === '[data-hospital-pin]' ? this.find(node => node.dataset.hospitalPin) : []; }
  focus() { document.activeElement = this; }
  async click() { for (const f of (this.listeners.click || [])) await f({}); }
  async change() { for (const f of (this.listeners.change || [])) await f({}); }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter((c) => c !== this); }
  replaceWith(n) { const p = this.parent; const i = p.children.indexOf(this); n.parent = p; p.children[i] = n; }
  after(n) { const p = this.parent; const i = p.children.indexOf(this); n.parent = p; p.children.splice(i + 1, 0, n); }
  find(pred, acc = []) { if (pred(this)) acc.push(this); this.children.forEach((c) => c.find(pred, acc)); return acc; }
}
const __nodes = {};
for (const [tag, id, hid] of __IDS) { const n = new N(tag === 'select' ? 'select' : tag); n.id = id; n.hidden = hid; __nodes[id] = n; }
__nodes.copy.textContent = JSON.stringify(__COPY);
if (__nodes['grade-scope']) {
  for (const value of ['top', 'all']) { const n = new N('option'); n.value = value; __nodes['grade-scope'].append(n); }
}
var URLSearchParams = class {
  constructor(entries) { this.entries = { ...entries }; }
  set(key, value) { this.entries[key] = value; }
  toString() { return Object.entries(this.entries).map(([k, v]) => encodeURIComponent(k) + '=' + encodeURIComponent(v)).join('&'); }
};
var document = {
  getElementById: (id) => __nodes[id] || null,
  body: { dataset: { page: __PAGE } },
  title: '',
  documentElement: new N('html'),
  querySelector: () => ({ value: 'both' }),
  querySelectorAll: () => [],
  createElement: (t) => new N(t),
  createElementNS: (_ns, t) => new N(t),
};
if (__nodes.detail) __nodes.detail.dataset.key = 'A<b>&"';
if (__nodes['home-preview'] && typeof __HOME_PREVIEW !== 'undefined') __nodes['home-preview'].dataset = __HOME_PREVIEW;
if (typeof __DATASETS !== 'undefined') {
  for (const [id, dataset] of Object.entries(__DATASETS)) __nodes[id].dataset = dataset;
}

// 시험이 바꾸는 값: __GEO('ok'|'denied'|'timeout'|'none'), __STORAGE('ok'|'throws'), __STORE_INIT(문자열 또는 undefined)
var __store = {};
if (typeof __STORE_INIT !== 'undefined') __store['hospital-favorites-v1'] = __STORE_INIT;
if (typeof __LARGE_INIT !== 'undefined') __store['큰글씨'] = __LARGE_INIT;
const __throws = typeof __STORAGE !== 'undefined' && __STORAGE === 'throws';
// __SEARCH_INIT: 직전 검색(객체). 있을 때만 sessionStorage에 담아 둔다.
var __session = {};
if (typeof __SEARCH_INIT !== 'undefined') __session['hospital-search-context-v1'] = JSON.stringify(__SEARCH_INIT);
var window = {
  isSecureContext: true,
  location: { hash: typeof __HASH === 'undefined' ? '' : __HASH },
  sessionStorage: {
    getItem: (k) => { if (__throws) throw new Error('blocked'); return k in __session ? __session[k] : null; },
    setItem: (k, v) => { if (__throws) throw new Error('blocked'); __session[k] = v; },
  },
  localStorage: {
    getItem: (k) => { if (__throws) throw new Error('blocked'); return k in __store ? __store[k] : null; },
    setItem: (k, v) => { if (__throws) throw new Error('blocked'); __store[k] = v; },
  },
};
const __geo = typeof __GEO === 'undefined' ? 'ok' : __GEO;
var navigator = __geo === 'none' ? {} : {
  geolocation: {
    getCurrentPosition: (ok, err) => {
      if (__geo === 'ok') ok({ coords: { latitude: FAKE_LAT, longitude: FAKE_LON } });
      else err({ code: __geo === 'timeout' ? 3 : 1 });
    },
  },
};
var __log = [];
var fetch = async (path, opts) => {
  __log.push({ method: (opts && opts.method) || 'GET', path, body: opts && opts.body });
  const r = await __routes(path, opts);
  return { ok: r[0] < 400, status: r[0], json: async () => r[1], headers: {get: k => (r[2] || {})[k] ?? null} };
};
async function __ticks(n = 40) { for (let i = 0; i < n; i++) await Promise.resolve(); }
function assert(cond, msg) { if (!cond) throw new Error('assert: ' + msg); }
function eq(a, b, msg) { if (a !== b) throw new Error('eq: ' + msg + ' | ' + JSON.stringify(a) + ' != ' + JSON.stringify(b)); }
// 좌표 숫자가 주소나 저장소에 새지 않았는지
function assertNoCoordsLeak() {
  const needles = [String(FAKE_LAT), String(FAKE_LON)];
  for (const e of __log) for (const n of needles) assert(!e.path.includes(n), 'coordinate in URL');
  const stored = JSON.stringify(__store);
  for (const n of needles) assert(!stored.includes(n), 'coordinate in storage');
  for (const id of Object.keys(__nodes)) for (const n of needles) assert(!__nodes[id].textContent.includes(n) || id === 'copy', 'coordinate in DOM ' + id);
}

// MapLibre와 배경 지도 이벤트를 네트워크·WebGL 없이 시험한다.
var __map = { maps: 0, removed: 0, instances: [], pins: [], dots: 0, views: [] };
if (typeof __MAPLIBRE !== 'undefined') {
  const timers = new Map();
  let nextTimer = 1;
  globalThis.setTimeout = (fn, ms) => { timers.set(nextTimer, { fn, ms }); return nextTimer++; };
  globalThis.clearTimeout = (id) => timers.delete(id);
  globalThis.__timerDelays = () => [...timers.values()].map(t => t.ms);
  globalThis.__runTimers = () => { const due = [...timers.values()]; timers.clear(); for (const t of due) t.fn(); };

  class TestMap {
    constructor(options) {
      if (__MAPLIBRE === 'no-webgl') throw new Error('WebGL unavailable');
      this.box = options.container;
      this.options = options;
      this.handlers = new Map();
      this.touchZoomRotate = { disableRotation() {} };
      __map.maps++;
      __map.instances.push(this);
    }
    on(name, fn) {
      const list = this.handlers.get(name) || [];
      this.handlers.set(name, [...list, fn]);
    }
    once(name, fn) {
      const next = () => { this.handlers.set(name, this.handlers.get(name).filter(f => f !== next)); fn(); };
      this.on(name, next);
    }
    fire(name) { for (const fn of this.handlers.get(name) || []) fn({}); }
    resize() {}
    addControl() {}
    setStyle(url, options) { this.styleURL = url; this.transformStyle = options.transformStyle; }
    jumpTo({ center, zoom }) { this.center = center; this.zoom = zoom; }
    fitBounds(bounds, options) {
      if (__map.throwFit) throw new Error('fit');
      __map.views.push(bounds.points.length);
      __map.frame = { points: bounds.points, options };
    }
    remove() { __map.removed++; this.handlers.clear(); }
  }
  class Marker {
    constructor(options) {
      this.options = options;
      this.element = options.element;
      this.dot = this.element.className === 'map-my-location';
    }
    setLngLat(point) { this.point = point; return this; }
    addTo(map) {
      map.box.append(this.element);
      if (this.dot) __map.dots++;
      else __map.pins.push(this);
      return this;
    }
    remove() {
      this.element.remove();
      if (this.dot) __map.dots--;
      else __map.pins = __map.pins.filter(p => p !== this);
    }
  }
  window.maplibregl = {
    Map: TestMap, Marker, NavigationControl: class {},
    LngLatBounds: class {
      constructor() { this.points = []; }
      extend(point) { this.points.push(point); }
    },
    Popup: class {
      setLngLat() { return this; }
      setDOMContent(node) { this.node = node; return this; }
      addTo() { __map.popup = this.node; return this; }
      remove() { __map.popup = null; }
    },
  };
}
