/* 지역·평가항목 검색과 자연어 질문. 대화는 화면에만 둔다. */
'use strict';

const ITEMS_FAILED = '평가항목 목록을 불러오지 못해 AI가 고른 항목만 보입니다. 다른 항목은 병원 찾기에서 고르세요.';

function initHome() {
  const items = getJson('/api/items').catch(() => null);
  initHomeSearch(items);
  initAsk(items);
  items.then(rows => {
    for (const row of featuredItems(rows || [])) {
      const params = new URLSearchParams({ item: row.항목코드 });
      $('home-topic-links').append(el('a', { href: '/찾기?' + params, text: row.항목명 }));
    }
    renderHomePreview(rows);
  });
}

function initHomeSearch(items) {
  const form = $('home-search-form');
  const item = $('home-item');
  const sido = $('sido');
  const sggu = $('sggu');
  const submit = $('home-search-submit');
  const status = $('home-search-msg');
  const region = makeRegion(updateControls);
  let ready = false;

  function updateControls() {
    sggu.disabled = !sido.value;
    submit.disabled = !ready;
    const params = new URLSearchParams({ origin: 'loc' });
    if (item.value) params.set('item', item.value);
    $('home-near-link').setAttribute('href', '/찾기?' + params);
  }

  item.addEventListener('change', updateControls);
  form.addEventListener('submit', event => {
    if (!ready || !item.value || !region.selected()) event.preventDefault();
  });
  Promise.all([items, region.ready]).then(([rows]) => {
    setOptions(item, (rows || []).map(row => [row.항목코드, row.항목명]),
      rows?.length ? '평가항목 선택' : T.noItem);
    ready = Boolean(rows?.length && sido.children.length > 1);
    const message = !rows || sido.children.length <= 1 ? '검색 조건을 불러오지 못했습니다. 페이지를 새로고침해 주세요.'
      : !rows.length ? T.noItem : '';
    setMsg(status, message, ready ? undefined : 'warn');
    show(status, !ready);
    updateControls();
  });
}

async function renderHomePreview(items) {
  const { sggu, item, region } = $('home-preview').dataset;
  const assessment = items?.find(row => row.항목코드 === item);
  const status = $('home-preview-status');
  if (!assessment) {
    setMsg(status, '공개 평가 예시를 불러오지 못했습니다.', 'empty');
    return;
  }
  $('home-preview-title').textContent = region + ' · ' + assessment.항목명;
  try {
    const rows = await getJson(candidatePath(sggu, item, 'all', null));
    if (!rows.length) {
      setMsg(status, '이 예시 지역에서 공개된 평가 결과가 없습니다.', 'empty');
      return;
    }
    for (const row of rows.slice(0, 3)) {
      const grade = gradeText(row);
      const name = el('th', {}, hospitalNameLink(row.병원키, row.병원명));
      name.setAttribute('scope', 'row');
      $('home-preview-rows').append(el('tr', {}, name,
        el('td', { cls: grade === '1등급' ? 'home-top-grade' : '', text: grade || T.noData }),
        el('td', { text: fmt(row.거리_km, 1, ' km') })));
    }
    show(status, false);
    show($('home-preview-table'), true);
    show($('home-preview-link'), true);
  } catch (error) {
    setMsg(status, messageOf(error), 'warn');
  }
}

function appendAskMessage(log, kind, ...content) {
  const message = el('li', { cls: 'ask-message ' + kind }, ...content);
  log.append(message);
  show(log, true);
  if (message.scrollIntoView) message.scrollIntoView({ block: 'nearest' });
}

function hasAskHospital(row) {
  return typeof row.병원키 === 'string' && row.병원키.length > 0
    && typeof row.병원명 === 'string' && row.병원명.length > 0;
}

function askResult(rows, truncated) {
  if (!rows.length) return [el('p', { cls: 'msg empty', text: '조건에 맞는 결과가 없습니다.' })];
  const columns = Object.keys(rows[0]);
  const heading = el('tr', {}, ...columns.map(column => el('th', { text: column })));
  for (const cell of heading.children) cell.setAttribute('scope', 'col');
  const body = el('tbody');
  for (const row of rows) {
    const hasHospital = hasAskHospital(row);
    const cells = columns.map(column => {
      if (column === '병원명' && hasHospital) {
        return el('td', {}, hospitalNameLink(row.병원키, row.병원명));
      }
      return el('td', { text: showValue(row[column]) });
    });
    body.append(el('tr', {}, ...cells));
  }
  const table = el('table', { cls: 'ask-results' }, el('thead', {}, heading), body);
  const scroll = el('div', { cls: 'ask-table-scroll' }, table);
  scroll.setAttribute('tabindex', '0');
  scroll.setAttribute('role', 'region');
  scroll.setAttribute('aria-label', '검색 결과 표');
  const count = truncated ? '조회 결과 중 처음 ' + rows.length + '건' : '공개 평가 DB 결과 ' + rows.length + '건';
  return [el('p', { cls: 'ask-result-count', text: count }), scroll];
}

function askHospitalDisclosure(hospital, { named = false, initiallyOpen = false } = {}) {
  const label = named ? hospital.병원명 : '대장암 세부 지표 보기';
  const out = el('div', { cls: 'ask-disclosure-body' });
  const section = el('details', { cls: 'ask-disclosure' }, el('summary', { text: label }), out);
  let requested = false;

  async function loadPanel() {
    if (!section.open || requested) return;
    requested = true;
    out.replaceChildren(el('p', { cls: 'msg loading', text: T.loading }));
    try {
      const result = await getJson('/api/hospitals/' + encodeURIComponent(hospital.병원키));
      const base = result.기본;
      if (base?.병원키 !== hospital.병원키 || base.병원명 !== hospital.병원명) {
        out.replaceChildren(el('p', { cls: 'note', text: '이 결과와 일치하는 기관의 공시를 확인하지 못했습니다.' }));
        return;
      }
      const panel = renderColorectalDisclosure([result.대장암공시], [base]);
      const href = hospitalHref(base.병원키) + (panel ? '#colorectal-disclosure' : '');
      out.replaceChildren(panel || el('p', { cls: 'note', text: '이 병원의 대장암 세부 공시를 확인하지 못했습니다.' }),
        el('a', { cls: 'disclosure-link', href, text: '병원 상세에서 확인' }));
    } catch (error) {
      requested = false;
      out.replaceChildren(el('p', { cls: 'msg warn', text: messageOf(error) + ' 접었다 다시 열면 재시도할 수 있습니다.' }));
    }
  }

  section.addEventListener('toggle', loadPanel);
  section.open = initiallyOpen;
  return section;
}

function askDisclosureResult(rows) {
  const hospitals = new Map();
  for (const row of rows) {
    if (hasAskHospital(row) && !hospitals.has(row.병원키)) hospitals.set(row.병원키, row);
  }
  if (!hospitals.size) return [el('p', { cls: 'msg empty', text: '공시를 확인할 병원을 찾지 못했습니다. 병원 이름이나 지역을 명확히 적어 보세요.' })];
  const shown = Array.from(hospitals.values()).slice(0, 3);
  return [
    el('p', { cls: 'ask-result-count', text: '대장암 세부 공시' }),
    el('p', { cls: 'note', text: '처음 ' + shown.length + '곳을 표시합니다. 세부 수치 조건은 병원별 공시를 열어 확인해 주세요.' }),
    ...shown.map((hospital, i) => askHospitalDisclosure(hospital, { named: true, initiallyOpen: i === 0 })),
  ];
}

function askSearchResult(search, loaded) {
  const items = loaded || [];
  const summary = [
    search.origin === 'loc' ? '내 위치 기준' : regionLabel(search.sidoName, search.sgguName) || '지역 선택 필요',
    search.scope === 'all' ? '모든 공개 평가 결과' : '1등급 또는 천식 양호',
    search.sort === 'grade' ? '평가순' : '거리순',
    search.radius === null ? '반경 전체' : search.radius + 'km 이내',
  ];
  const select = el('select', { cls: 'krds-form-select medium' });
  setOptions(select, items.map(row => [row.항목코드, row.항목명]), '평가항목을 고르세요');
  if (!items.length && search.item) setOptions(select, [[search.item, search.itemName]], '평가항목을 고르세요');
  select.value = search.item;
  const preview = el('div', { cls: 'ask-preview' });
  const link = el('a', { cls: 'btn primary', text: '검색 조건 수정·결과 보기' });
  let revision = 0;

  async function renderPreview() {
    const mine = ++revision;
    const item = select.value;
    const query = new URLSearchParams({ item, sido: search.sido, sggu: search.sggu, scope: search.scope,
      sort: search.sort, radius: search.radius ?? '', origin: search.origin });
    link.setAttribute('href', '/찾기?' + query);
    clear(preview);
    if (!item || !search.sggu) {
      const message = !item ? '평가항목을 고르면 검색 조건에 반영돼요.'
        : search.origin === 'loc' ? '검색 화면에서 위치 사용을 선택하면 거리를 확인할 수 있어요.'
          : '검색 화면에서 시군구를 고르면 후보를 확인할 수 있어요.';
      preview.append(el('p', { cls: 'note', text: message }));
      return;
    }
    preview.append(el('p', { cls: 'msg loading', text: T.loading }));
    try {
      const rows = await getJson(candidatePath(search.sggu, item, search.scope, search.radius));
      if (mine !== revision) return;
      rememberSearch(item, search.sido, search.sggu,
        { scope: search.scope, radius: String(search.radius ?? ''), sort: search.sort });
      const ordered = orderedCandidates(rows, search.sort);
      const list = el('ul', { cls: 'cards ask-candidates' });
      const gradeLabel = item === COLORECTAL_ITEM ? '수집판 공식 평가' : '공식 평가';
      for (const row of ordered.slice(0, 3)) {
        list.append(el('li', { cls: 'ask-candidate' },
          hospitalNameLink(row.병원키, row.병원명),
          el('p', { cls: 'match-reason', text: gradeLabel + ' ' + gradeText(row) + ' · 직선거리 ' + fmt(row.거리_km, 1, 'km') }),
          item === COLORECTAL_ITEM ? askHospitalDisclosure(row) : null,
          row.숨은우수여부 ? hiddenReason(row) : null, candidateFavorite(row)));
      }
      preview.replaceChildren(el('p', { cls: 'note', text: rows.length
        ? '시군구 대표 위치 기준 · 후보 ' + rows.length + '곳 중 ' + Math.min(rows.length, 3) + '곳'
        : '이 조건에 맞는 병원이 없어요. 평가항목이나 지역을 바꿔 보세요.' }), list);
    } catch (error) {
      if (mine === revision) preview.replaceChildren(el('p', { cls: 'msg warn', text: messageOf(error) }));
    }
  }

  select.addEventListener('change', renderPreview);
  renderPreview();
  return [el('p', { cls: 'ask-result-count', text: 'AI가 읽은 검색 조건' }),
    el('ul', { cls: 'condition-list' }, ...summary.map(text => el('li', { text }))),
    el('label', { cls: 'select-field' }, '질환·평가항목', select),
    loaded ? null : el('p', { cls: 'msg warn', text: ITEMS_FAILED }), preview, link].filter(Boolean);
}

function initAsk(items) {
  const form = $('ask-form');
  const input = $('ask-input');
  const submit = $('ask-submit');
  const status = $('ask-status');
  const log = $('ask-log');
  submit.disabled = false;
  for (const example of document.querySelectorAll('.ask-example')) {
    example.addEventListener('click', () => {
      input.value = example.textContent.trim();
      input.focus();
    });
  }
  input.addEventListener('keydown', event => {
    // Safari에서 한글 입력을 확정하는 Enter는 keyCode 229로 들어올 수 있다.
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      if (!submit.disabled) form.requestSubmit();
    }
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const question = input.value.trim();
    if (submit.disabled || !question) return;
    submit.disabled = true;
    input.value = '';
    appendAskMessage(log, 'ask-user', el('p', { text: question }));
    setMsg(status, '공개 평가 DB를 조회하고 있습니다.', 'loading');
    try {
      const result = await postJson('/api/ask', { '질문': question, '검색조건': true });
      if (!result.ok) throw new ApiError(result.안내);
      const content = result.검색조건 ? askSearchResult(result.검색조건, await items)
        : result.공시항목 === COLORECTAL_ITEM ? askDisclosureResult(result.rows) : askResult(result.rows, result.잘림);
      appendAskMessage(log, 'ask-answer', ...content);
    } catch (error) {
      appendAskMessage(log, 'ask-error', el('p', { cls: 'msg warn', text: messageOf(error) }));
      if (!input.value) input.value = question;
    } finally {
      setMsg(status, '');
      submit.disabled = false;
    }
  });
}

initHome();
