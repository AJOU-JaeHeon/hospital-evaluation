// page: home
// 항목 목록을 못 받은 까닭을 검색 조건 카드에 알리고, 422와 네트워크 오류를 대화에 보인다
var __sent = 0;
async function __routes(path) {
  if (path === '/api/items') return [503, {}];
  if (path === '/api/ask') {
    __sent += 1;
    if (__sent === 1) {
      return [200, { ok: true, 검색조건: { item: '12', itemName: '대장암', sido: '', sidoName: '',
        sggu: '', sgguName: '', origin: 'region', scope: 'all', sort: 'grade', radius: null } }];
    }
    if (__sent === 2) return [422, { message: '질문을 확인해 주세요' }];
    throw new Error('offline');
  }
  return [404, {}];
}
//--run
async function run() {
  await __ticks();
  const ask = async (text) => {
    $('ask-input').value = text;
    for (const f of $('ask-form').listeners.submit) await f({ preventDefault() {} });
    await __ticks();
  };
  const last = () => $('ask-log').children[$('ask-log').children.length - 1];
  await ask('첫째');
  assert(last().textContent.includes('평가항목 목록을 불러오지 못해'), 'item list failure is explained');
  await ask('둘째');
  eq(last().textContent, '질문을 확인해 주세요', '422');
  eq(last().find((n) => n.className === 'msg warn').length, 1, '422 look');
  $('ask-input').value = '';
  await ask('셋째');
  assert(last().textContent.includes('서버에 연결하지 못했습니다'), 'network');
  eq(last().find((n) => n.className === 'msg warn').length, 1, 'network look');
  eq($('ask-submit').disabled, false, 'unlocked');
}
