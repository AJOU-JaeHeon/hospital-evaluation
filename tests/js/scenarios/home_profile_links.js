// page: home
// DB 표에 병원키가 있을 때만 같은 이름의 병원을 구분해 상세로 연결한다.
var __routes = () => [200, []];
//--run
async function run() {
  await __ticks();
  const rows = [
    { 병원명: '같은 이름', 병원키: 'A' },
    { 병원명: '같은 이름', 병원키: 'B' },
    { 병원명: '이름만 있는 곳', 병원키: null }
  ];
  const table = askResult(rows, false)[1];
  const links = table.find(node => node.tag === 'a');
  eq(links.map(link => link.attrs.href).join(','), '/병원/A,/병원/B', 'stable institution links');
  assert(table.textContent.includes('이름만 있는 곳'), 'unidentified row remains text');
  eq(askResult([{ 병원수: 3 }], false)[1].find(node => node.tag === 'a').length, 0, 'aggregate has no institution link');
}
