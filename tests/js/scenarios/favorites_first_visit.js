// page: favorites
var __STORE_INIT = JSON.stringify({ hospitals: ['A', 'B'], ltc: [] });
var __SEARCH_INIT = { item: '15' };
var __routes = path => {
  if (path === '/api/items') return [200, [{ 항목코드: '15', 항목명: '폐암' }, { 항목코드: '18', 항목명: '폐렴' }]];
  if (path === '/api/sido') return [200, []];
  if (path === '/api/hospitals/A') return [200, {
    기본: { 병원키: 'A', 병원명: '건양대학교병원' },
    퇴원연계: { 지자체: '대전광역시', 기준월: '2026년 10월', 출처: COPY.DISCHARGE_ROSTER_URL },
    첫진료: {
      확인일: '2026-12-05',
      예약전화: { 창구: '예약상담센터', 번호: '1577-3330' },
      외래예약: { 제목: '외래 예약 안내', 주소: 'https://www.kyuh.ac.kr/main/sub02_0102.do', 방법: '전화 예약' },
      암진료: { 제목: '암 초진 상담 신청', 주소: 'https://m.kyuh.ac.kr/prog/cancerResve/form.do', 방법: '암 초진 상담' },
      준비서류: ['신분증'],
      서류출처: [{ 제목: '외래 접수 안내', 주소: 'https://m.kyuh.ac.kr/main/sub01_0501.do' }],
    },
  }];
  if (path === '/api/hospitals/B') return [200, { 기본: { 병원키: 'B', 병원명: 'B', 전화번호: '042-600-9999' } }];
  return [404, {}];
};
//--run
async function run() {
  await __ticks();
  for (const input of $('fav-hospitals').find(n => n.tag === 'input')) {
    input.checked = true;
    await input.change();
  }
  const cards = () => $('compare-result').find(n => n.className === 'card first-visit-card');
  const [a, b] = cards();
  assert(a.textContent.includes('2026-12-05 확인') && a.textContent.includes('신분증'), 'official date and preparation');
  const links = a.find(n => n.tag === 'a');
  eq(links.map(n => n.attrs.href).join('|'),
    'tel:1577-3330|https://www.kyuh.ac.kr/main/sub02_0102.do|https://m.kyuh.ac.kr/prog/cancerResve/form.do|https://m.kyuh.ac.kr/main/sub01_0501.do',
    'general and cancer appointments stay with the right hospital');
  assert(links.slice(1).every(n => n.attrs.rel === 'noopener noreferrer'), 'no referring search information');
  assert(b.textContent.includes('병원에 확인') && b.textContent.includes('공개 대표전화'), 'unverified guidance is identified');
  eq(b.find(n => n.tag === 'a').map(n => n.attrs.href).join('|'), 'tel:042-600-9999', 'public number only');
  assert(!b.textContent.includes('예약상담센터'), 'the other hospital does not inherit a verified desk');
  const discharge = $('compare-result').find(n => n.className === 'first-visit discharge-support')[0];
  eq(discharge.find(n => n.tag === 'li').map(n => n.textContent).join(),
    '건양대학교병원 · 대전광역시 협약 명단 (2026년 10월 기준)', 'only the verified referral is listed');
  eq(discharge.find(n => n.tag === 'a').map(n => n.attrs.href).join('|'),
    '/부모님?care=discharge|' + COPY.DISCHARGE_ROSTER_URL, 'care mode and official referral source');
  $('compare-item').value = '18';
  await $('compare-item').change();
  assert(!cards()[0].textContent.includes('암 초진 상담 신청'), 'non-cancer search hides the cancer channel');
  assert(cards()[0].textContent.includes('외래 예약 안내'), 'general booking remains available');
}
