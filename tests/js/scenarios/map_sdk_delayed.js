// page: find
var __MAPLIBRE = true;
var __routes = () => [200, []];
//--run
async function run() {
  const box = $('find-map');
  const rows = [{ 병원키: 'A', 병원명: '시험 병원', 위도: 36, 경도: 127 }];
  let failures = 0;
  const options = { onSelect() {}, onFail() { failures++; } };
  const first = createMap(box, options);
  first.show(rows, null, 'A', []);
  __map.instances[0].fire('error');
  first.destroy();
  const second = createMap(box, options);
  second.show(rows, null, 'A', []);
  await __ticks();
  eq(failures, 0, 'queued error from a destroyed map is cancelled');
  __runTimers();
  await __ticks();
  eq(failures, 1, 'only the active map times out');
  __map.instances[1].fire('load');
  eq(__map.removed, 2, 'late load cannot revive the map');
}
