// GeoJSON 원을 그려 지도를 확대해도 반지름의 미터 단위를 유지한다.
function distanceCircle(lat, lon, metres) {
  const radians = Math.PI / 180;
  const latitude = lat * radians;
  const longitude = lon * radians;
  const arc = metres / 6371008.8;
  const ring = Array.from({ length: 32 }, (_, index) => {
    const bearing = -index * Math.PI / 16;
    const y = Math.asin(Math.sin(latitude) * Math.cos(arc) + Math.cos(latitude) * Math.sin(arc) * Math.cos(bearing));
    const x = longitude + Math.atan2(Math.sin(bearing) * Math.sin(arc) * Math.cos(latitude),
      Math.cos(arc) - Math.sin(latitude) * Math.sin(y));
    return [x / radians, y / radians];
  });
  ring.push(ring[0]);
  return { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [ring] } };
}

export default function renderRegionMap({ data, parentElement }) {
  const box = parentElement.querySelector('[data-region-map]');
  const note = parentElement.querySelector('[data-region-note]');
  box.hidden = false;
  note.hidden = true;
  let base;

  function unavailable() {
    box.hidden = true;
    note.hidden = false;
  }

  function openMap() {
    const bounds = new window.maplibregl.LngLatBounds();
    for (const [lat, lon] of data.points) bounds.extend([lon, lat]);
    base = mountBasemap(box, { bounds, fitBoundsOptions: { padding: 32, maxZoom: 12 }, maxZoom: 17 }, unavailable);
    base.map.once('load', () => {
      base.map.addSource('region-distance', {
        type: 'geojson',
        data: { type: 'FeatureCollection', features: data.points.map(point => distanceCircle(...point)) },
      });
      base.map.addLayer({ id: 'region-distance-fill', type: 'fill', source: 'region-distance',
        paint: { 'fill-color': '#00786c', 'fill-opacity': 0.5, 'fill-outline-color': '#005f57' } });
    });
  }

  // 탭에서 실제 너비가 생겼을 때부터 지도 타일을 요청한다.
  function resize() {
    if (box.hidden || !box.getBoundingClientRect().width) return;
    if (base) { base.map.resize(); return; }
    try {
      if (!data.points.length) { unavailable(); return; }
      openMap();
    } catch (_error) {
      if (base) base.destroy();
      unavailable();
    }
  }
  const observer = new ResizeObserver(resize);
  observer.observe(box);
  resize();
  return () => { observer.disconnect(); if (base) base.destroy(); };
}
