// page: favorites
// 담은 것이 있으면 두 묶음, 마지막 것을 빼면 빈 상자 하나만 남는다
var __STORE_INIT = JSON.stringify({ hospitals: [], ltc: [{ code: 'L1', name: '가요양원' }] });
var __routes = (p) => [404, { detail: 'x' }];
//--run
async function run() {
  await __ticks();
  assert($('fav-empty').hidden && !$('fav-groups').hidden, 'groups shown while something is saved');
  assert(!$('fav-hospitals-empty').hidden && $('fav-ltc-empty').hidden, 'per group note');
  await $('fav-ltc').find((n) => n.tag === 'button')[0].click();
  assert(!$('fav-empty').hidden, 'single box');
  assert($('fav-groups').hidden && $('compare-panel').hidden, 'nothing else');
  eq(JSON.parse(__store['hospital-favorites-v1']).ltc.length, 0, 'removed from storage');
  eq(__log.length, 0, 'no requests');
}
