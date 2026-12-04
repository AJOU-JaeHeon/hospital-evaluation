/* 우수병원 화면. common.js의 함수를 쓴다. */
'use strict';

function initHidden() {
  const select = $('hidden-sido');
  const status = $('hidden-status');
  const list = $('hidden-list');
  getJson('/api/hidden-hospitals').then(rows => {
    const regions = [...new Set(rows.map(row => row.시도명))].sort((a, b) => a.localeCompare(b, 'ko'));
    setOptions(select, regions.map(name => [name, name]), '전국');
    function render() {
      const filtered = select.value ? rows.filter(row => row.시도명 === select.value) : rows;
      setMsg(status, filtered.length ? '규모 대비 평가가 좋은 병원 ' + filtered.length + '곳' : '표시할 병원이 없습니다. 다른 시도를 골라 주세요.',
        filtered.length ? '' : 'empty');
      list.replaceChildren(...filtered.map(row => el('li', { cls: 'card listing' },
        el('div', { cls: 'row' }, el('a', { cls: 'name', href: hospitalHref(row.병원키), text: row.병원명 })),
        el('div', { cls: 'listing-classification' },
          el('span', { cls: 'sub', text: row.종별명 + ' · ' + regionLabel(row.시도명, row.시군구명) })),
        hiddenReason(row), candidateFavorite(row))));
    }
    select.addEventListener('change', render);
    render();
  }).catch(error => setMsg(status, messageOf(error), 'warn'));
}

initHidden();
