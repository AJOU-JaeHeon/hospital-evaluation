/* 두 병원 통원 비교. 출발지와 조회 결과는 열린 비교 화면의 메모리에만 둔다. */
'use strict';

// 대전교통공사 엘리베이터 위치정보 2025-12-31, 지상 출구 좌표.
// https://www.data.go.kr/data/15043922/fileData.do
const TRANSIT_STOPS = [
  { 이름: '대전역 도시철도 1번 출구', 위도: 36.3314374, 경도: 127.4327435 },
  { 이름: '정부청사역 1·2번 출구 쪽 엘리베이터', 위도: 36.3571858, 경도: 127.3811551 },
];

function transitDuration(seconds) {
  const minutes = Math.round(seconds / 60);
  return (minutes >= 60 ? Math.floor(minutes / 60) + '시간 ' : '') + minutes % 60 + '분';
}

function transitLegText(leg) {
  if (leg.상태 !== '조회 완료' && leg.상태 !== '직접 입력') return leg.상태;
  const fare = leg.요금_원 != null ? fmt(leg.요금_원, 0, '원') : (leg.철도요금확인 ? '철도 요금 별도 확인' : '요금 별도 확인');
  const time = leg.시간_초 == null ? '시간 별도 확인' : transitDuration(leg.시간_초);
  return [time, leg.환승 == null ? null : '환승 ' + leg.환승 + '회', fare].filter(Boolean).join(' · ');
}

function transitPreference(hospitals, times, fares) {
  const metric = [times, fares];
  const length = metric.map(values => Math.hypot(...values));
  const choices = [75, 50, 25].map(priority => {
    const weights = [priority / 100, 1 - priority / 100];
    const ranges = metric.map((values, i) => values.map(value => length[i] ? value / length[i] * weights[i] : 0));
    const rank = hospitals.map((_, index) => {
      const best = Math.hypot(...ranges.map(values => values[index] - Math.min(...values)));
      const worst = Math.hypot(...ranges.map(values => values[index] - Math.max(...values)));
      return worst / (best + worst);
    });
    const tied = Math.abs(rank[0] - rank[1]) < 1e-9;
    return ['시간 ' + priority + '% · 교통비 ' + (100 - priority) + '%',
      tied ? '같은 순위' : hospitals[rank[0] > rank[1] ? 0 : 1].병원명];
  });
  return el('details', { cls: 'method-note' },
    el('summary', { text: '시간과 교통비의 중요도를 바꿔 보기' }),
    el('p', { cls: 'note', text: '시간과 요금을 각 단위에서 나눠 비중을 적용했습니다. 두 후보만 비교한 TOPSIS 결과입니다.' }),
    compareTable([el('span', { text: '이 조건에서 앞서는 병원' })], choices, '시간·교통비 비중에 따른 순위'));
}

function renderTransitResults(host, result, hospitals, originLabel, { visits, companions, hourly }, mode = '대중교통') {
  const byHospital = new Map(result.경로.map(trip => [trip.병원키, trip]));
  const routes = hospitals.map(hospital => byHospital.get(hospital.병원키));
  const sum = (trip, key) => {
    const there = trip.가는길[key];
    const back = trip.오는길[key];
    return [there, back, there + back].every(Number.isSafeInteger) ? there + back : null;
  };
  const times = routes.map(trip => sum(trip, '시간_초'));
  const fares = routes.map(trip => sum(trip, '요금_원'));
  const timesText = values => values.map(v => v === null ? '왕복 경로 미확인' : transitDuration(v));
  const faresText = values => values.map(v => v === null ? '별도 확인' : fmt(v, 0, '원'));
  const rows = [
    ['가는 길', ...routes.map(trip => transitLegText(trip.가는길))],
    ['오는 길', ...routes.map(trip => transitLegText(trip.오는길))],
    ['1회 왕복 시간', ...timesText(times)],
    ['1회 왕복 교통비', ...faresText(fares)],
  ];
  const scale = (values, factor) => values.map(value => value !== null && factor !== null &&
    Number.isSafeInteger(value * factor) ? value * factor : null);
  const totalTimes = scale(times, visits);
  const totalFares = scale(fares, visits);
  const facts = [];
  if (visits !== null && visits > 1) {
    rows.push([visits + '회 누적 시간', ...timesText(totalTimes)], [visits + '회 누적 교통비', ...faresText(totalFares)]);
  }
  if (visits !== null && companions > 0) {
    const hours = scale(totalTimes, companions);
    rows.push(['보호자 총 이동시간', ...timesText(hours)]);
    if (hourly !== null) {
      const cost = hours.map(seconds => seconds === null ? null : Math.round(seconds / 3600 * hourly));
      rows.push(['보호자 시간 가치 (직접 입력 기준)', ...faresText(cost.map(value => Number.isSafeInteger(value) ? value : null))]);
    }
  }
  if (visits !== null && totalTimes.every(Number.isFinite)) {
    const displayMinutes = totalTimes.map(t => Math.round(t / 60));
    const difference = displayMinutes[0] - displayMinutes[1];
    if (difference) facts.push(hospitals[difference < 0 ? 0 : 1].병원명 + '이(가) ' + transitDuration(Math.abs(difference) * 60) + ' 덜 걸려요.');
  }
  if (visits !== null && totalFares.every(Number.isFinite)) {
    const difference = totalFares[0] - totalFares[1];
    if (difference) facts.push(hospitals[difference < 0 ? 0 : 1].병원명 + '의 교통비가 ' + fmt(Math.abs(difference), 0, '원') + ' 더 적어요.');
  }
  const [timeGap, fareGap] = [totalTimes, totalFares].map(([a, b]) => a === null || b === null ? null : a - b);
  const tradeoff = timeGap && fareGap && Math.sign(timeGap) !== Math.sign(fareGap);
  if (tradeoff) {
    facts.push('시간이 짧은 곳과 교통비가 적은 곳이 달라요.');
  }
  const source = result.조회시각 ? '카카오맵 조회 ' + new Date(result.조회시각).toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' })
    : '카카오맵에서 확인해 직접 입력한 값';
  const content = [
    el('p', { cls: 'note', text: '출발지 ' + originLabel + ' · ' + mode + ' · ' + source }),
    facts.length ? el('p', { cls: 'info compare-summary', text: visits + '회 왕복 기준. ' + facts.join(' ') }) : null,
    compareTable(hospitals.map(h => el('span', { text: h.병원명 })), rows, '두 병원 ' + mode + ' 비교'),
    tradeoff ? transitPreference(hospitals, totalTimes, totalFares) : null,
    companions > 0 ? el('p', { cls: 'note', text: '보호자 이동시간은 왕복 시간 × 방문 횟수 × 동행 인원입니다. 시간 가치는 입력한 시간당 금액으로 환산합니다.' }) : null,
    result.조회시각 ? el('p', { cls: 'note', text: '방향별로 조회된 경로 중 예상 시간이 가장 짧은 경로 기준이에요.' }) : null,
  ];
  host.replaceChildren(...content.filter(Boolean));
}

// renderCompare에서 새 비교를 그릴 때마다 패널 하나를 만든다.
window.transitPanel = function (hospitals, publicDistrict) {
  const panel = el('details', { cls: 'transit-panel' }, el('summary', { text: '통원 시간·교통비 비교' }));
  const notice = el('p', { cls: 'note', text: '역·정류장 이름 검색과 길찾기 요청은 카카오맵을 사용해요. 길찾기에는 출발·도착 좌표만 보내요. 집 주소는 입력하지 마세요.' });
  const status = el('p', { cls: 'msg' });
  status.setAttribute('role', 'status');
  const visitStatus = el('p', { cls: 'note' });
  visitStatus.setAttribute('role', 'status');
  const result = el('div', { cls: 'transit-results', live: 'polite' });
  const keyword = el('input', { type: 'search' });
  const visits = transitNumber(1);
  const companions = transitNumber(0);
  const hourly = transitNumber(0);
  keyword.setAttribute('maxlength', '60');
  keyword.setAttribute('autocomplete', 'off');
  keyword.setAttribute('placeholder', '예: 대전역');
  visits.value = '1';
  const choice = el('select', { cls: 'krds-form-select medium' });
  const find = el('button', { cls: 'btn', type: 'button', text: '출발지 찾기' });
  const compare = el('button', { cls: 'btn krds-btn medium primary', type: 'button', text: '선택한 출발지로 비교' });
  const locate = el('button', { cls: 'btn', type: 'button', text: '내 위치로 비교' });
  compare.disabled = true;
  const originRow = el('div', { cls: 'select-field' }, transitField('transit-origin', '검색한 출발지', choice));
  originRow.hidden = true;
  const controls = el('div', { cls: 'transit-controls' },
    notice,
    el('div', { cls: 'transit-find' }, transitField('transit-keyword', '역·정류장 이름', keyword), find),
    originRow,
    el('div', { cls: 'actions' }, compare, locate));
  controls.hidden = true;
  const manual = transitManualPanel(hospitals, publicDistrict, draw);
  panel.append(status, transitField('transit-visits', '예상 방문 횟수', visits), visitStatus,
    el('details', { cls: 'method-note' },
      el('summary', { text: '보호자 동행도 계산하기' }),
      transitField('transit-companions', '매번 함께 가는 보호자 수', companions),
      transitField('transit-hourly', '보호자 1명당 시간 가치 (원/시간, 선택)', hourly)),
    controls, result, manual.panel);

  let checked = false;
  let busy = false;
  let stations = [];
  let latest = null;
  let originLabel = '';

  function lock(on) {
    busy = on;
    for (const element of [keyword, choice, find, locate]) element.disabled = on;
    compare.disabled = on || choice.value === '';
  }

  function clearResult() {
    latest = null;
    clear(result);
  }

  function draw() {
    const count = Number(visits.value);
    const numberOrEmpty = field => /^\d+$/.test(field.value) && Number.isSafeInteger(Number(field.value)) ? Number(field.value) : null;
    // 표시 수치의 정밀도를 지키기 위해 입력은 양의 안전한 정수로 받는다.
    const valid = Number.isSafeInteger(count) && count > 0;
    const settings = { visits: valid ? count : null, companions: numberOrEmpty(companions), hourly: numberOrEmpty(hourly) };
    const invalid = (companions.value && settings.companions === null) || (hourly.value && settings.hourly === null);
    visitStatus.textContent = !valid ? '방문 횟수는 1 이상의 정수를 입력해 주세요.'
      : invalid ? '보호자 수와 시간당 금액은 0 이상의 정수를 입력해 주세요.' : '';
    if (latest) renderTransitResults(result, latest, hospitals, originLabel, settings);
    manual.draw(settings);
  }

  async function stationSearch() {
    if (busy) return;
    const name = keyword.value.trim();
    if (!/^[가-힣A-Za-z0-9 .·()\-]+(?:역|정류장|터미널)$/.test(name)) {
      setMsg(status, '서울역처럼 역·정류장·터미널 이름을 입력해 주세요.', 'warn');
      return;
    }
    lock(true);
    clearResult();
    setOptions(choice, [], '출발지를 고르세요');
    show(originRow, false);
    setMsg(status, T.loading, 'loading');
    try {
      stations = (await postJson('/api/transit/origins', { 이름: name })).출발지;
      setOptions(choice, stations.map((place, i) => [String(i), [place.이름, place.주소].filter(Boolean).join(' · ')]), '출발지를 고르세요');
      show(originRow, stations.length > 0);
      setMsg(status, stations.length ? '검색한 출발지를 고른 뒤 비교해 주세요.' : '검색한 역·정류장을 찾지 못했어요. 이름을 확인해 주세요.');
    } catch (error) {
      setMsg(status, messageOf(error), 'warn');
      manual.panel.open = true;
    } finally {
      lock(false);
    }
  }

  async function searchRoutes(useLocation) {
    if (busy || (!useLocation && choice.value === '')) return;
    lock(true);
    clearResult();
    setMsg(status, useLocation ? T.geoWait : T.loading, 'loading');
    try {
      const place = useLocation ? await getPosition().catch(() => {
        throw new ApiError('위치를 확인하지 못했어요. 역·정류장을 출발지로 골라 주세요.');
      }) : stations[Number(choice.value)];
      originLabel = useLocation ? '내 위치' : place.이름;
      setMsg(status, '대중교통 왕복 경로를 조회하고 있어요.', 'loading');
      latest = await postJson('/api/transit/compare', { 병원키: hospitals.map(h => h.병원키), lat: place.lat, lon: place.lon });
      draw();
      setMsg(status, '');
    } catch (error) {
      setMsg(status, messageOf(error), 'warn');
      manual.panel.open = true;
    } finally {
      lock(false);
    }
  }

  panel.addEventListener('toggle', async () => {
    if (!panel.open || checked) return;
    checked = true;
    setMsg(status, T.loading, 'loading');
    try {
      const ready = (await getJson('/api/transit/status')).설정됨;
      show(controls, ready);
      if (!ready) manual.panel.open = true;
      setMsg(status, ready ? '' : '자동 조회에는 카카오맵 연결 설정이 필요해요.');
    } catch (error) {
      checked = false;
      manual.panel.open = true;
      setMsg(status, messageOf(error), 'warn');
    }
  });
  find.addEventListener('click', stationSearch);
  keyword.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      stationSearch();
    }
  });
  choice.addEventListener('change', () => { clearResult(); lock(false); });
  compare.addEventListener('click', () => searchRoutes(false));
  locate.addEventListener('click', () => searchRoutes(true));
  visits.addEventListener('input', draw);
  companions.addEventListener('input', draw);
  hourly.addEventListener('input', draw);
  return panel;
};

function transitNumber(minimum) {
  const field = el('input', { type: 'number' });
  field.setAttribute('min', String(minimum));
  field.setAttribute('step', '1');
  field.setAttribute('inputmode', 'numeric');
  field.setAttribute('autocomplete', 'off');
  return field;
}

function transitDistrictPoint(district) {
  if (!district) return null;
  const point = { 이름: regionLabel(district.시도명, district.시군구명) + ' 대표 지점', 위도: district.대표위도, 경도: district.대표경도 };
  return hasPoint(point) ? point : null;
}

function transitKakaoLink(hospital, origin, outbound, mode) {
  if (!hasPoint(hospital)) return el('p', { cls: 'note', text: '병원 위치 미확인' });
  const points = [kakaoPlace(origin.이름, origin), kakaoPlace(hospital.병원명, hospital)];
  if (!outbound) points.reverse();
  const label = outbound ? '가는 길' : '오는 길';
  const route = mode === 'traffic' ? 'traffic' : 'car';
  const link = el('a', { cls: 'btn', text: label + ' 카카오맵 ↗', href: 'https://map.kakao.com/link/by/' + route + '/' + points.join('/') });
  link.setAttribute('target', '_blank');
  link.setAttribute('rel', 'noopener noreferrer');
  link.setAttribute('aria-label', hospital.병원명 + ' ' + label + ' 카카오맵 (새 창)');
  return link;
}

function transitManualLeg(hospital, index, key, label, draw) {
  const time = transitNumber(0);
  const fare = transitNumber(0);
  const link = el('div', { cls: 'transit-map-link' });
  const prefix = 'transit-map-' + index + '-' + key;
  time.setAttribute('aria-label', hospital.병원명 + ' ' + label + ' 시간(분)');
  fare.setAttribute('aria-label', hospital.병원명 + ' ' + label + ' 요금(원)');
  for (const field of [time, fare]) field.addEventListener('input', draw);
  return {
    outbound: key === 'out', time, fare, link,
    node: el('fieldset', { cls: 'transit-map-leg' }, el('legend', { text: label }), link,
      el('div', { cls: 'transit-map-numbers' },
        transitField(prefix + '-time', '시간(분)', time), transitField(prefix + '-fare', '요금(원)', fare))),
  };
}

function transitManualPanel(hospitals, publicDistrict, draw) {
  const panel = el('details', { cls: 'transit-manual' }, el('summary', { text: '지도에서 왕복 경로 확인' }));
  const start = transitDistrictPoint(publicDistrict);
  const places = start ? [start, ...TRANSIT_STOPS] : TRANSIT_STOPS;
  const select = el('select', { cls: 'krds-form-select medium' });
  const transport = el('select', { cls: 'krds-form-select medium' });
  const modes = new Map([['traffic', '대중교통'], ['car', '자가용'], ['taxi', '택시']]);
  const modeCopy = {
    traffic: '두 병원 모두 같은 기준으로 1인 요금과 시간을 입력하세요.',
    car: '두 병원 모두 같은 조건으로 확인한 통행료와 유류비의 합계를 입력하세요.',
    taxi: '자동차 경로의 예상 시간과 같은 조건에서 확인한 택시 예상 요금을 입력하세요.',
  };
  for (const [value, name] of modes) {
    const option = el('option', { text: name });
    option.value = value;
    transport.append(option);
  }
  transport.value = 'traffic';
  const sido = el('select', { cls: 'krds-form-select medium' });
  const sggu = el('select', { cls: 'krds-form-select medium' });
  setOptions(select, [...places.map((place, i) => [String(i), place.이름]), ['region', '다른 시군구 대표 지점 고르기']], '공개 출발지를 고르세요');
  if (start) select.value = '0';
  setOptions(sido, [], T.loading);
  setOptions(sggu, [], T.pickSido);
  const regionFields = el('div', { cls: 'transit-map-region' },
    el('div', { cls: 'select-field' }, transitField('transit-map-sido', '출발 시도', sido)),
    el('div', { cls: 'select-field' }, transitField('transit-map-sggu', '출발 시군구', sggu)));
  regionFields.hidden = true;

  const rows = hospitals.map((hospital, index) => {
    const legs = [
      transitManualLeg(hospital, index, 'out', '가는 길', draw),
      transitManualLeg(hospital, index, 'back', '오는 길', draw),
    ];
    return { hospital, legs, node: el('article', { cls: 'card transit-map-card' },
      el('h4', { text: hospital.병원명 }), ...legs.map(leg => leg.node)) };
  });
  const modeHint = el('p', { cls: 'note' });
  const routes = el('div', { cls: 'transit-map-routes' }, modeHint,
    el('div', { cls: 'transit-map-grid' }, ...rows.map(row => row.node)));
  const result = el('div', { cls: 'transit-map-results', live: 'polite' });
  const status = el('p', { cls: 'msg', live: 'polite' });
  panel.append(el('p', { cls: 'note', text: '지도를 열 때 선택한 공개 출발지와 병원 위치를 카카오맵에 전달해요.' }),
    el('div', { cls: 'select-field' }, transitField('transit-map-mode', '이동수단', transport)),
    el('div', { cls: 'select-field' }, transitField('transit-map-origin', '지도 출발지', select)), regionFields, status, routes, result);
  let region;
  let origin = start;

  function reset() {
    origin = select.value === 'region' ? transitDistrictPoint(region?.selected()) : places[select.value];
    show(routes, Boolean(origin));
    modeHint.textContent = modeCopy[transport.value] + ' 모르는 항목은 비워 두세요.';
    setMsg(status, select.value === 'region' && region?.selected() && !origin ? '시군구 대표 지점의 위치를 확인하지 못했어요.' : '');
    for (const { hospital, legs } of rows) {
      for (const leg of legs) {
        leg.time.value = leg.fare.value = '';
        leg.link.replaceChildren(...(origin ? [transitKakaoLink(hospital, origin, leg.outbound, transport.value)] : []));
      }
    }
    clear(result);
  }

  select.addEventListener('change', () => {
    const useRegion = select.value === 'region';
    show(regionFields, useRegion);
    if (useRegion && !region) region = makeRegion(reset, { sido, sggu });
    reset();
  });
  transport.addEventListener('change', reset);
  reset();

  return {
    panel,
    draw(settings) {
      const read = (field, scale) => {
        const value = field.value.trim();
        const number = Number(value) * scale;
        return /^\d+$/.test(value) && Number.isSafeInteger(number) ? number : null;
      };
      const trips = rows.map(({ hospital, legs }) => {
        const [there, back] = legs.map(({ time, fare }) => {
          const seconds = read(time, 60);
          const won = read(fare, 1);
          return { 상태: seconds === null && won === null ? '입력값 없음' : '직접 입력', 시간_초: seconds, 요금_원: won };
        });
        return { 병원키: hospital.병원키, 가는길: there, 오는길: back };
      });
      if (origin && trips.some(trip => [trip.가는길, trip.오는길].some(leg => leg.상태 === '직접 입력'))) {
        renderTransitResults(result, { 경로: trips }, hospitals, origin.이름, settings, modes.get(transport.value));
      } else {
        clear(result);
      }
    },
  };
}

function transitField(id, text, field) {
  const label = el('label', { text });
  label.setAttribute('for', id);
  field.setAttribute('id', id);
  return el('div', { cls: 'transit-field' }, label, field);
}
