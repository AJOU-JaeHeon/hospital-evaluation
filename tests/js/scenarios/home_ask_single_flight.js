// page: home
// 답을 기다리는 동안 다시 보내도(버튼, Enter) 요청은 하나만 나간다
var __release;
async function __routes(path) {
  if (path === '/api/items') return [200, []];
  if (path === '/api/ask') {
    await new Promise((resolve) => { __release = resolve; });
    return [200, { ok: true, rows: [{ 병원수: 5 }], 잘림: false }];
  }
  return [404, {}];
}
//--run
async function run() {
  await __ticks();
  const form = $('ask-form');
  const send = () => form.listeners.submit.map((f) => f({ preventDefault() {} }));
  const posts = () => __log.filter((e) => e.path === '/api/ask').length;
  form.requestSubmit = send;
  $('ask-input').value = '병원 수를 알려 줘';
  const first = send();
  await __ticks();
  eq($('ask-submit').disabled, true, 'button is locked while waiting');
  eq($('ask-status').className, 'msg loading', 'loading look');
  $('ask-input').value = '두 번째 질문';
  send();
  for (const f of $('ask-input').listeners.keydown) f({ key: 'Enter', preventDefault() {} });
  await __ticks();
  eq(posts(), 1, 'one POST');
  eq($('ask-input').value, '두 번째 질문', 'unsent text stays');
  __release();
  await Promise.all(first);
  eq($('ask-log').children.length, 2, 'question and answer');
  assert($('ask-log').textContent.includes('공개 평가 DB 결과 1건'), 'table answer');
  eq($('ask-submit').disabled, false, 'unlocked');
}
