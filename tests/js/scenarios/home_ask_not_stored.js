// page: home
// 질문과 답은 화면(DOM)에만 둔다. 저장소와 주소에 질문 글자가 남지 않는다
var __sent = 0;
async function __routes(path) {
  if (path === '/api/items') return [200, [{ 항목코드: '12', 항목명: '대장암' }]];
  if (path === '/api/ask') {
    __sent += 1;
    if (__sent === 1) {
      return [200, { ok: true, 검색조건: { item: '12', itemName: '대장암', sido: '110000', sidoName: '서울',
        sggu: '110001', sgguName: '종로구', origin: 'region', scope: 'all', sort: 'grade', radius: null } }];
    }
    if (__sent === 2) return [200, { ok: false, 안내: '안전하게 조회할 수 없는 질문입니다' }];
    return [503, { 안내: '지금은 답할 수 없습니다' }];
  }
  if (path.startsWith('/api/sggu/')) return [200, [{ 병원키: 'A', 병원명: 'A병원', 결과구분: '등급', 등급: 1, 거리_km: 2 }]];
  return [404, {}];
}
//--run
async function run() {
  var session = {};
  window.sessionStorage = { getItem: (k) => session[k] || null, setItem: (k, v) => { session[k] = v; } };
  await __ticks();
  const topics = $('home-topic-links').children;
  eq(topics.length, 1, 'only available featured items');
  eq(topics[0].attrs.href, '/찾기?item=12', 'opens location step for that item');
  eq(topics[0].textContent, '대장암', 'label from DB');
  const ask = async (text) => {
    $('ask-input').value = text;
    for (const f of $('ask-form').listeners.submit) await f({ preventDefault() {} });
    await __ticks();
  };
  await ask('비밀표식 첫째');
  assert($('ask-log').textContent.includes('AI가 읽은 검색 조건'), 'search card');
  await ask('비밀표식 둘째');
  assert($('ask-log').textContent.includes('안전하게 조회할 수 없는'), 'refusal');
  eq($('ask-input').value, '비밀표식 둘째', 'failed question returns to input');
  $('ask-input').value = '';
  await ask('비밀표식 셋째');
  assert($('ask-log').textContent.includes('지금은 답할 수 없습니다'), '503');
  eq($('ask-log').find((n) => n.className === 'msg warn').length, 2, 'common error look');
  eq($('ask-log').children.length, 6, 'log keeps every turn');
  assert(!JSON.stringify(__store).includes('비밀표식'), 'localStorage');
  assert(!JSON.stringify(session).includes('비밀표식'), 'sessionStorage');
  assert(__log.every((e) => !e.path.includes('비밀표식')), 'URL');
}
