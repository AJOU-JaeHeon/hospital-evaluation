/* 관심 목록 화면(비교 포함). common.js의 함수를 쓴다. */
'use strict';

function initFavorites() {
  const msg = $('fav-msg');
  const fav = readFav();
  if (!fav.ok) setMsg(msg, T.noStorage, 'warn');

  function removeButton(onRemove, label) {
    const b = el('button', { cls: 'btn', type: 'button', text: T.favRemove, on: { click: onRemove } });
    b.setAttribute('aria-label', T.favRemove + ': ' + label);
    return b;
  }

  function save(next) {
    if (!writeFav(next)) setMsg(msg, T.noStorage, 'warn');
  }

  function toggleEmpty(listEl, emptyEl) {
    show(emptyEl, listEl.children.length === 0);
  }

  const hospList = $('fav-hospitals');
  const ltcList = $('fav-ltc');
  const compare = initCompare(new Set(fav.hospitals).size >= 2);

  for (const key of new Set(fav.hospitals)) {
    const nameBox = el('span', { cls: 'name', text: T.loading });
    const item = el('li', { cls: 'card' });
    const remove = removeButton(() => {
      const cur = readFav();
      cur.hospitals = cur.hospitals.filter((k) => k !== key);
      if (!cur.ok || !writeFav(cur)) {
        setMsg(msg, T.noStorage, 'warn');
        return;
      }
      item.remove();
      compare.remove(key, hospList.children.length);
      toggleEmpty(hospList, $('fav-hospitals-empty'));
    }, '병원');
    item.append(el('div', { cls: 'row' }, nameBox), remove);
    hospList.append(item);
    getJson('/api/hospitals/' + encodeURIComponent(key))
      .then((d) => {
        const link = el('a', { cls: 'name', href: hospitalHref(key), text: d.기본.병원명 });
        nameBox.replaceWith(link);
        remove.setAttribute('aria-label', T.favRemove + ': ' + d.기본.병원명);
        link.after(el('p', { cls: 'sub', text: d.기본.종별명 + ' · ' + d.기본.시도명 + ' ' + d.기본.시군구명 }));
        if (item.parentNode === hospList) compare.add(key, d, item);
      })
      .catch((e) => {
        nameBox.textContent = messageOf(e);
      });
  }
  toggleEmpty(hospList, $('fav-hospitals-empty'));

  for (const x of fav.ltc) {
    const item = el('li', { cls: 'card' });
    const remove = removeButton(() => {
      const cur = readFav();
      cur.ltc = cur.ltc.filter((y) => y.code !== x.code);
      save(cur);
      item.remove();
      toggleEmpty(ltcList, $('fav-ltc-empty'));
    }, x.name);
    item.append(el('div', { cls: 'row' }, el('span', { cls: 'name', text: x.name })), remove);
    ltcList.append(item);
  }
  toggleEmpty(ltcList, $('fav-ltc-empty'));
}

function straightDistance(point, hospital) {
  if ([point.lat, point.lon, hospital.위도, hospital.경도].some(value => value == null || !Number.isFinite(Number(value)))) {
    return null;
  }
  const rad = value => Number(value) * Math.PI / 180;
  const start = rad(point.lat);
  const end = rad(hospital.위도);
  const a = Math.sin((end - start) / 2) ** 2
    + Math.cos(start) * Math.cos(end) * Math.sin(rad(hospital.경도 - point.lon) / 2) ** 2;
  return 6371.0088 * 2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}

function compareSummary(details, assessments, distances, itemName) {
  const names = details.map(d => d.기본.병원명);
  const grades = assessments.map(row => row && gradeText(row));
  const facts = [];
  if (itemName && grades.every(Boolean)) {
    facts.push(grades[0] === grades[1]
      ? '두 병원 모두 ' + itemName + ' 공식 평가 결과가 ' + grades[0] + '입니다.'
      : itemName + ' 공식 평가 결과는 ' + names[0] + ' ' + grades[0] + ', ' + names[1] + ' ' + grades[1] + '입니다.');
  }
  if (distances.every(km => km !== null)) {
    const rounded = distances.map(km => Number(km.toFixed(1)));
    facts.push(rounded[0] === rounded[1] ? '표시 단위에서 두 병원의 직선거리가 같습니다.'
      : '선택한 위치에서는 ' + names[rounded[0] < rounded[1] ? 0 : 1] + '이(가) 더 가깝습니다.');
  }
  return facts.join(' ') || '확인할 수 있는 항목을 아래 표에 표시했습니다.';
}

function initCompare(enabled) {
  const panel = $('compare-panel');
  const status = $('compare-status');
  const filters = $('compare-filters');
  const item = $('compare-item');
  const result = $('compare-result');
  const locate = $('compare-locate');
  const locStatus = $('compare-location-status');
  const entries = new Map();
  const selected = new Set();
  const previous = lastSearch();
  let gpsDistances = null;
  let revision = 0;
  let region;

  show(panel, enabled);
  if (enabled) {
    region = makeRegion(() => {
      clearLocation();
      render();
    });
    getJson('/api/items').then(rows => {
      setOptions(item, rows.map(row => [row.항목코드, row.항목명]), '평가항목을 고르세요');
      if (rows.some(row => row.항목코드 === previous.item)) item.value = previous.item;
      render();
    }).catch(error => setMsg(status, messageOf(error), 'warn'));
    if (previous.sido && previous.sggu) region.choose(previous.sido, previous.sggu).then(render);
  }

  function clearLocation() {
    revision++;
    gpsDistances = null;
    setMsg(locStatus, '');
  }

  function render() {
    const ready = selected.size === 2;
    setMsg(status, ready ? '선택한 병원 두 곳을 비교합니다.' : '아래에서 비교할 병원 두 곳을 선택하세요. (' + selected.size + '/2)');
    show(filters, ready);
    show(result, ready);
    show($('compare-jump'), ready);
    for (const [key, entry] of entries) entry.checkbox.disabled = !enabled || (ready && !selected.has(key));
    if (!ready) return;

    const details = [...selected].map(key => entries.get(key).data);
    const itemName = item.value ? Array.from(item.children).find(option => option.value === item.value)?.textContent : '';
    const assessments = details.map(data => (data.평가 || []).find(row => row.항목코드 === item.value));
    const district = region.selected();
    const distances = gpsDistances || details.map(data => district
      ? straightDistance({ lat: district.대표위도, lon: district.대표경도 }, data.기본) : null);
    $('compare-basis').textContent = gpsDistances ? '내 위치에서 잰 직선거리입니다.'
      : district ? regionLabel(district.시도명, district.시군구명) + ' 대표 위치에서 잰 직선거리입니다.'
        : '거리 비교는 시군구를 고르거나 내 위치에서 거리 비교를 누르면 표시됩니다.';
    const rows = [
      [itemName ? itemName + ' 공식 평가' : '공식 평가', ...assessments.map(row => itemName ? ((row && gradeText(row)) || T.noData) : '항목 선택 필요')],
      ['직선거리', ...distances.map(km => km === null ? (district || gpsDistances ? T.noData : '기준 위치 선택 필요') : fmt(km, 1, 'km'))],
      ['병원 종류', ...details.map(d => d.기본.종별명 || T.noData)],
      ['주소', ...details.map(d => d.기본.주소 || T.noData)],
    ];
    const head = el('tr', {}, el('th', { text: '비교 항목' }),
      ...details.map(d => el('th', {}, el('a', { href: hospitalHref(d.기본.병원키), text: d.기본.병원명 }))));
    for (const th of head.children) th.setAttribute('scope', 'col');
    const body = el('tbody', {}, ...rows.map(([label, ...values]) => {
      const heading = el('th', { text: label });
      heading.setAttribute('scope', 'row');
      return el('tr', {}, heading, ...values.map(text => el('td', { text })));
    }));
    result.replaceChildren(el('p', { cls: 'info compare-summary', text: compareSummary(details, assessments, distances, itemName) }),
      el('table', { cls: 'compare-table' }, el('thead', {}, head), body));
  }

  item.addEventListener('change', render);
  locate.addEventListener('click', async () => {
    if (selected.size !== 2) return;
    const mine = ++revision;
    locate.disabled = true;
    setMsg(locStatus, T.geoWait, 'loading');
    try {
      const point = await getPosition();
      if (mine !== revision) return;
      gpsDistances = [...selected].map(key => straightDistance(point, entries.get(key).data.기본));
      setMsg(locStatus, '');
      render();
    } catch (error) {
      if (mine === revision) setMsg(locStatus, geoMessage(error), 'warn');
    } finally {
      locate.disabled = false;
    }
  });

  return {
    add(key, data, card) {
      if (!enabled) return;
      const checkbox = el('input', { type: 'checkbox' });
      checkbox.setAttribute('aria-label', data.기본.병원명 + ' 비교에 추가');
      checkbox.addEventListener('change', () => {
        if (checkbox.checked && selected.size < 2) selected.add(key);
        else selected.delete(key);
        clearLocation();
        render();
      });
      entries.set(key, { data, checkbox });
      card.append(el('label', { cls: 'compare-pick' }, checkbox, '비교하기'));
      render();
    },
    remove(key, remaining) {
      entries.delete(key);
      selected.delete(key);
      enabled = remaining >= 2;
      show(panel, enabled);
      clearLocation();
      render();
    },
  };
}

initFavorites();
