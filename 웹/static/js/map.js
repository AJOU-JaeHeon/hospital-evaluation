/* 웹앱의 병원 지도. 카드 번호와 공개 좌표를 병원키로 연결한다. */
'use strict';

function createMap(box, { onSelect, onFail, singlePlace = false }) {
  const api = window.maplibregl;
  if (!api?.Map || typeof mountBasemap !== 'function') return null;
  const point = row => [Number(row.경도), Number(row.위도)];
  const pins = new Map();
  let base, popup, originPin;

  function mark(key, compared) {
    for (const [id, { node, label }] of pins) {
      const comparedHere = compared.includes(id);
      node.setAttribute('aria-current', String(id === key));
      node.setAttribute('data-compare', String(comparedHere));
      node.setAttribute('aria-label', comparedHere ? label + ', 비교 선택됨' : label);
      node.style.zIndex = id === key ? '2' : comparedHere ? '1' : '0';
    }
  }

  function clearPins() {
    if (popup) popup.remove();
    for (const { marker } of pins.values()) marker.remove();
    pins.clear();
    if (originPin) { originPin.remove(); originPin = null; }
  }

  function show(rows, origin, selected, compared) {
    const placed = rows.filter(hasPoint);
    if (!placed.length) return;
    const distance = row => row.거리_km ?? Infinity;
    const near = [...placed].sort((a, b) => distance(a) - distance(b)).slice(0, 5);
    const frame = placed.filter(row => near.includes(row) || row.병원키 === selected).map(point);
    const here = origin?.kind === 'loc' ? [origin.lon, origin.lat] : null;
    if (here) frame.push(here);

    if (!base) {
      base = mountBasemap(box, {
        center: frame[0], zoom: 15, maxZoom: 19,
      }, onFail);
      if (!singlePlace) popup = new api.Popup({ closeButton: false, offset: 26, focusAfterOpen: false, maxWidth: '16rem' });
    }
    const map = base.map;
    clearPins();
    map.resize();

    rows.forEach((row, index) => {
      if (!hasPoint(row)) return;
      const key = row.병원키;
      const label = singlePlace ? row.병원명 : (index + 1) + '. ' + row.병원명;
      const face = el('span', { cls: 'hospital-pin-face', text: singlePlace ? '+' : index + 1 });
      face.setAttribute('aria-hidden', 'true');
      const node = el(singlePlace ? 'span' : 'button', {
        cls: 'hospital-map-pin', type: singlePlace ? null : 'button',
      }, face);
      node.setAttribute('title', label);
      if (singlePlace) node.setAttribute('role', 'img');
      else {
        const select = () => {
          popup.setLngLat(point(row)).setDOMContent(el('span', { cls: 'hospital-pin-label', text: label })).addTo(map);
          onSelect(key);
        };
        node.addEventListener('click', select);
        node.addEventListener('keydown', event => {
          if (event.key !== 'Enter' && event.key !== ' ') return;
          event.preventDefault();
          event.stopPropagation();
          select();
        });
      }
      const marker = new api.Marker({ element: node, anchor: 'center' }).setLngLat(point(row)).addTo(map);
      pins.set(key, { marker, node, label });
    });
    if (here) {
      const dot = el('span', { cls: 'map-my-location' });
      dot.setAttribute('title', '내 위치');
      dot.setAttribute('role', 'img');
      dot.setAttribute('aria-label', '내 위치');
      originPin = new api.Marker({ element: dot, anchor: 'center' }).setLngLat(here).addTo(map);
    }
    if (frame.length === 1) map.jumpTo({ center: frame[0], zoom: 15 });
    else {
      const bounds = new api.LngLatBounds();
      for (const location of frame) bounds.extend(location);
      map.fitBounds(bounds, { padding: { top: 36, right: 36, bottom: 64, left: 36 }, maxZoom: 15, duration: 0 });
    }
    mark(selected, compared);
  }

  function destroy() {
    clearPins();
    if (base) base.destroy();
    base = null;
  }
  return { show, mark, destroy };
}
