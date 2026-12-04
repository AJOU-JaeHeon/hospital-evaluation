// page: detail
var __MAPLIBRE = 'no-webgl';
var __routes = () => [404, {}];
//--run
async function run() {
  const base = { 병원키: 'A', 병원명: '시험 병원', 주소: '대전 동구 1', 위도: 36, 경도: 127 };
  renderLocation(base);
  await __ticks();
  eq(__map.maps, 0, 'WebGL failure never creates a map');
  assert($('profile-map').hidden && !$('map-fallback').hidden, 'no empty map');
  eq($('map-open').children[0].attrs.href, 'https://map.kakao.com/link/search/' + encodeURIComponent(base.주소), 'public address is usable');
  eq(__timerDelays().length, 0, 'timer cleared');
}
