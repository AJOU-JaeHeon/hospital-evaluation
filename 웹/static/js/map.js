/* 병원 찾기 결과의 지도. Leaflet(static/vendor/leaflet)과 OpenStreetMap 타일을 쓴다.
   핀과 풍선은 DOM 요소로만 만든다. 좌표는 지도에 그리는 데만 쓰고 저장하지 않는다. */
'use strict';

// 타일은 보는 화면의 것만 받는다. 미리 받거나 서비스 워커에 담지 않는다.
const TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const COPYRIGHT_URL = 'https://www.openstreetmap.org/copyright';
const TILE_WAIT_MS = 8000; // 이때까지 타일을 하나도 못 받으면 목록으로 바꾼다
// 처음 화면에 담는 가까운 병원 수. 나머지 핀은 지도를 줄이면 보인다.
const FRAME_COUNT = 5;
const TILE_OPTIONS = {
  maxZoom: 19,
  // 바깥 서버에는 주소의 출처만 보낸다(경로와 검색 조건은 빠진다). OSM은 Referer를 요구한다.
  referrerPolicy: 'strict-origin-when-cross-origin',
};

// Leaflet이 없거나 지도를 만들 수 없으면 null. show()는 좌표가 있는 행만 번호 핀으로 찍는다.
function createMap(box, { onSelect, onFail }) {
  const L = window.L;
  if (!L) return null;
  let map = null;
  let layer = null;
  let dead = false;
  let loaded = false;
  let pins = new Map();
  let timer = null;

  function stopTimer() {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  }

  function destroy() {
    if (dead) return;
    dead = true;
    stopTimer();
    pins = new Map();
    if (map) map.remove();
  }

  // 타일을 하나도 받기 전에 오류가 나면 지도를 못 쓰는 것으로 본다.
  function fail() {
    if (dead || loaded) return;
    loaded = true;
    stopTimer();
    // Leaflet이 타일 처리를 마친 뒤에 지도를 없앤다.
    Promise.resolve().then(() => { if (!dead) onFail(); });
  }

  try {
    // Leaflet의 출처 칸은 HTML 문자열을 쓴다. 끄고 링크를 직접 만든다.
    map = L.map(box, { attributionControl: false });
    const credit = el('a', { cls: 'map-credit', href: COPYRIGHT_URL, text: '© OpenStreetMap' });
    credit.setAttribute('target', '_blank');
    credit.setAttribute('rel', 'noopener noreferrer');
    box.append(credit);
    const tiles = L.tileLayer(TILE_URL, TILE_OPTIONS);
    tiles.on('tileload', () => { loaded = true; stopTimer(); });
    tiles.on('tileerror', fail);
    tiles.addTo(map);
    layer = L.layerGroup().addTo(map);
  } catch (e) {
    destroy();
    return null;
  }

  // 고른 핀과 비교로 고른 핀을 표시한다. 이름은 번호만이 아니라 병원명까지 읽히게 한다.
  function mark(key, compared) {
    for (const [id, { pin, label }] of pins) {
      const node = pin.getElement();
      if (!node) continue;
      const on = compared.includes(id);
      node.setAttribute('aria-current', String(id === key));
      node.setAttribute('data-compare', String(on));
      node.setAttribute('aria-label', on ? label + ', 비교 선택됨' : label);
    }
  }

  // rows는 화면의 카드 순서다. 핀 번호는 카드 번호와 같다.
  function show(rows, origin, selected, compared) {
    if (dead) return;
    layer.clearLayers();
    pins = new Map();
    map.invalidateSize();
    rows.forEach((row, i) => {
      if (!hasPoint(row)) return;
      const point = [Number(row.위도), Number(row.경도)];
      const label = (i + 1) + '. ' + row.병원명;
      const pin = L.marker(point, {
        title: label,
        icon: L.divIcon({ className: 'map-pin-icon', iconSize: [44, 44], html: el('span', { cls: 'map-pin', text: i + 1 }) }),
      });
      pin.bindPopup(el('span', { text: label }));
      // 키보드의 Enter는 click 없이 풍선만 연다.
      pin.on('click', () => onSelect(row.병원키));
      pin.on('popupopen', () => onSelect(row.병원키));
      pins.set(row.병원키, { pin, label });
    });
    // 가까운 몇 곳과 고른 곳만 담는다. 거리가 없는 목록(요양병원)은 목록 순서를 쓴다.
    const distance = row => row.거리_km ?? Number.MAX_VALUE;
    const placed = rows.filter(hasPoint);
    const near = [...placed].sort((a, b) => distance(a) - distance(b)).slice(0, FRAME_COUNT);
    const points = placed.filter(row => near.includes(row) || row.병원키 === selected)
      .map(row => [Number(row.위도), Number(row.경도)]);
    if (origin && origin.kind === 'loc') {
      const here = [origin.lat, origin.lon];
      points.push(here);
      L.circleMarker(here, { radius: 8, interactive: false }).addTo(layer);
    }
    if (points.length) map.fitBounds(points, { padding: [30, 30], maxZoom: 15, animate: false });
    // 화면 범위를 정한 뒤에 핀을 올려야 요소가 만들어진다.
    for (const { pin } of pins.values()) pin.addTo(layer);
    mark(selected, compared);
    if (!loaded && timer === null) timer = setTimeout(fail, TILE_WAIT_MS);
  }

  return { show, mark, destroy };
}
