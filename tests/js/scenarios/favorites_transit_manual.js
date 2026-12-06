// page: favorites
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B'], ltc: [] });
var __routes = path => {
  if (path === '/api/items') return [200, []];
  if (path === '/api/sido') return [200, [{ 시도코드: '250000', 시도명: '대전' }]];
  if (path === '/api/sido/250000/sggu') return [200, [
    { 시군구코드: '250004', 시도명: '대전', 시군구명: '동구', 대표위도: 36.32, 대표경도: 127.43 },
  ]];
  if (path === '/api/transit/status') return [200, { 설정됨: false }];
  if (path.startsWith('/api/hospitals/')) {
    const key = path.split('/').pop();
    return [200, { 기본: { 병원키: key, 병원명: '병원 ' + key, 위도: 36.3, 경도: key === 'A' ? 127.41 : 127.42 }, 평가: [] }];
  }
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  for (const node of $('fav-hospitals').find(node => node.tag === 'input')) { node.checked = true; await node.change(); }
  const root = $('compare-result');
  const panel = root.find(n => n.className === 'transit-panel')[0];
  const manual = panel.find(n => n.className === 'transit-manual')[0];
  const field = id => panel.find(n => n.attrs.id === id)[0];
  const links = () => manual.find(n => n.tag === 'a');
  const result = panel.find(n => n.className === 'transit-map-results')[0];
  const write = (id, value) => {
    const node = field(id);
    node.value = value;
    node.listeners.input[0]();
  };
  assert(!__log.some(e => e.path.startsWith('/api/transit/')), 'automatic availability is checked on demand');
  panel.open = true;
  await panel.listeners.toggle[0]();
  assert(manual.open, 'map-based comparison is available without an API key');
  eq(links().length, 0, 'the visitor chooses a public start');

  field('transit-map-origin').value = '0';
  await field('transit-map-origin').change();
  const hrefs = links().map(n => decodeURIComponent(n.attrs.href));
  const base = 'https://map.kakao.com/link/by/traffic/';
  const start = '대전역 도시철도 1번 출구,36.3314374,127.4327435';
  eq(hrefs.join('|'), [base + start + '/병원 A,36.3,127.41', base + '병원 A,36.3,127.41/' + start,
    base + start + '/병원 B,36.3,127.42', base + '병원 B,36.3,127.42/' + start].join('|'), 'public origin and both directions');
  assert(links().every(n => n.attrs.rel === 'noopener noreferrer' && n.attrs.target === '_blank'), 'only public map destination links');

  for (const [id, value] of Object.entries({
    '0-out-time': '30', '0-back-time': '35', '1-out-time': '55', '1-back-time': '50',
    '0-out-fare': '1500', '0-back-fare': '1800', '1-out-fare': '2000',
  })) write('transit-map-' + id, value);
  write('transit-visits', '3');
  assert(result.textContent.includes('카카오맵에서 확인해 직접 입력한 값'), 'typed amounts have a clear source');
  assert(result.textContent.includes('1회 왕복 시간1시간 5분1시간 45분'), 'returns are counted separately');
  assert(result.textContent.includes('3회 누적 시간3시간 15분5시간 15분'), 'visits scale both trips');
  assert(result.textContent.includes('3회 누적 교통비9,900원별도 확인'), 'blank fare stays missing');
  assert(!result.textContent.includes('교통비가'), 'a partial fare is not compared');
  write('transit-map-1-back-fare', '0');
  assert(result.textContent.includes('3회 누적 교통비9,900원6,000원'), 'known zero fare is counted');
  assert(result.textContent.includes('교통비가 3,900원 더 적어요'), 'compares known costs');
  assert(result.textContent.includes('시간이 짧은 곳과 교통비가 적은 곳이 달라요.'), 'different tradeoff winners');
  const choices = result.find(n => n.tag === 'table' && n.attrs['aria-label'] === '시간·교통비 비중에 따른 순위')[0];
  assert(choices.textContent.includes('시간 75% · 교통비 25%병원 A') &&
    choices.textContent.includes('시간 25% · 교통비 75%병원 B'), 'priority can change the preferred route');
  write('transit-companions', '2');
  write('transit-hourly', '10000');
  assert(result.textContent.includes('보호자 총 이동시간6시간 30분10시간 30분'), 'two companions for three visits');
  assert(result.textContent.includes('기준)65,000원105,000원'), 'time value uses the entered hourly amount');
  assert(result.textContent.includes('3회 누적 교통비9,900원6,000원'), 'care time leaves route fares untouched');
  field('transit-map-mode').value = 'taxi';
  await field('transit-map-mode').change();
  assert(!result.textContent && links().every(node => node.attrs.href.includes('/link/by/car/')), 'mode change discards transit values and opens car routes');

  field('transit-map-origin').value = 'region';
  await field('transit-map-origin').change(); await __ticks();
  assert(!result.textContent && !links().length, 'a new origin clears previous calculations');
  field('transit-map-sido').value = '250000';
  await field('transit-map-sido').change(); await __ticks();
  field('transit-map-sggu').value = '250004';
  await field('transit-map-sggu').change();
  eq(links().length, 4, 'district representative point is an alternate public origin');
  assert(decodeURIComponent(links()[0].attrs.href).includes('대전 동구 대표 지점,36.32,127.43'), 'correct district is used');
  assert(__log.every(e => e.method === 'GET' && e.path.startsWith('/api/')), 'no route lookup or data send during typing');
  assert(!JSON.stringify(__session).includes('36.3314374') && !JSON.stringify(__store).includes('36.3314374'), 'origin stays in the panel');
}
