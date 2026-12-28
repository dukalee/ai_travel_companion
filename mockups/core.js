// 세 시안이 함께 쓰는 부분: 데이터 정리, 아이콘, 실제 지도(MapLibre + OpenFreeMap)
const $ = (s, root = document) => root.querySelector(s);
const won = (n) => n.toLocaleString('ko-KR') + '원';
const man = (n) => (n / 10000).toLocaleString('ko-KR') + '만원';
const KIND = {activities: '체험', restaurants: '식사', attractions: '관광', hotels: '숙소'};
const ICON = {
  activities: 'M4 9c2-2 4-2 6 0s4 2 6 0 4-2 5-1M4 14c2-2 4-2 6 0s4 2 6 0 4-2 5-1M4 19c2-2 4-2 6 0s4 2 6 0 4-2 5-1',
  restaurants: 'M7 3v18M4 3v5a3 3 0 0 0 6 0V3M17 21v-7M17 14c-3 0-3-11 0-11v11',
  attractions: 'M3 9l9-5 9 5M5 9v9M10 9v9M14 9v9M19 9v9M3 20h18',
  hotels: 'M3 19V6M3 16h18M21 19v-6a3 3 0 0 0-3-3h-8v6M6.5 12.5h.01',
};
const icon = (d) => '<svg viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + d + '"/></svg>';
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const min = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
const dur = (m) => (m >= 60 ? Math.floor(m / 60) + '시간' : '') + (m % 60 ? (m >= 60 ? ' ' : '') + m % 60 + '분' : '');
const toStops = (items) => { const count = {}; return items.map((i, index) => ({...i, index, stay: min(i.end) - min(i.start),
  label: i.domain === 'hotels' ? '숙' : (count[i.day] = (count[i.day] || 0) + 1)})); };
let STOPS = toStops(TRIP.items);
const toDays = () => [1, 2].map((d) => {
  const date = STOPS.find((s) => s.day === d).date, [, m, day] = date.split('-').map(Number);
  return {day: d, label: m + '월 ' + day + '일', week: '일월화수목금토'[new Date(date + 'T00:00').getDay()], stops: STOPS.filter((s) => s.day === d)};
});
let DAYS = toDays();
const setItems = (items) => { STOPS = toStops(items); DAYS = toDays(); };
const SPLIT = Object.entries(KIND).map(([k, name]) => ({key: k, name, sum: STOPS.filter((s) => s.domain === k).reduce((a, s) => a + s.cost, 0)}))
  .concat({key: 'travel', name: '교통', sum: STOPS.reduce((a, s) => a + s.travel_cost, 0)}).sort((a, b) => b.sum - a.sum);
const kakao = (s) => 'https://map.kakao.com/link/map/' + encodeURIComponent(s.name) + ',' + s.lat + ',' + s.lon;
const STEPS = ['여행 조건 읽기', '저장된 장소 확인', '어울리는 장소 고르기', '동선과 시간표 짜기', '영업시간과 예산 검사', '일정 정리'];

/** 실제 지도. colors(day, selected)로 날짜 색을, onPick(index)으로 핀 클릭을 받는다. */
function tripMap(id, {style = 'positron', color, pad = 60, onPick = () => {}}) {
  const map = new maplibregl.Map({container: id, style: 'https://tiles.openfreemap.org/styles/' + style,
    center: [127.6, 36.3], zoom: 6.2, attributionControl: {compact: true}});
  map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-right');
  const ready = new Promise((ok) => map.once('load', () => {
    map.getStyle().layers.filter((l) => l.type === 'symbol' && JSON.stringify(l.layout?.['text-field'] || '').includes('name'))
      .forEach((l) => map.setLayoutProperty(l.id, 'text-field', ['coalesce', ['get', 'name:ko'], ['get', 'name']]));  // 지명은 한글로
    ok();
  }));
  let pins = [], picked = null;
  const spread = () => {  // 겹치는 핀은 옆으로 비켜 놓는다
    const placed = [];
    pins.forEach((p) => {
      const at = map.project([p.stop.lon, p.stop.lat]);
      let x = at.x;
      while (placed.some(([px, py]) => Math.hypot(px - x, py - at.y) < 15)) x += 16;
      placed.push([x, at.y]);
      p.marker.setOffset([x - at.x, 0]);
    });
  };
  map.on('move', spread);
  const clear = () => { pins.forEach((p) => p.marker.remove()); pins = [];
    DAYS.forEach((d) => { if (map.getLayer('r' + d.day)) { map.removeLayer('r' + d.day); map.removeSource('r' + d.day); } }); };
  return {
    map,
    async show(day) {  // day 0은 전체
      await ready; clear();
      const order = [...DAYS].sort((a, b) => (a.day === day) - (b.day === day));
      order.forEach((d) => {
        const before = STOPS.filter((s) => s.day === d.day - 1 && s.domain === 'hotels');
        map.addSource('r' + d.day, {type: 'geojson', data: {type: 'Feature', properties: {}, geometry: {type: 'LineString', coordinates: [...before, ...d.stops].map((s) => [s.lon, s.lat])}}});
        map.addLayer({id: 'r' + d.day, type: 'line', source: 'r' + d.day, layout: {'line-cap': 'round', 'line-join': 'round'},
          paint: {'line-color': color(d.day, day), 'line-width': !day || d.day === day ? 4 : 2.5, 'line-opacity': !day || d.day === day ? .9 : .5}});
      });
      const front = STOPS.filter((s) => !day || s.day === day || (s.day === day - 1 && s.domain === 'hotels'));
      [...front, ...STOPS.filter((s) => !front.includes(s))].forEach((s) => {
        const el = document.createElement('button');
        el.type = 'button'; el.className = 'pin ' + s.domain + (front.includes(s) ? '' : ' dim');
        el.style.setProperty('--c', color(s.day, day)); el.innerHTML = s.domain === 'hotels' ? icon(ICON.hotels) : s.label;
        el.setAttribute('aria-label', s.day + '일차 ' + s.name);
        el.onclick = (e) => { e.stopPropagation(); onPick(s.index); };
        pins.push({stop: s, el, marker: new maplibregl.Marker({element: el}).setLngLat([s.lon, s.lat]).addTo(map)});
      });
      const box = new maplibregl.LngLatBounds();
      front.forEach((s) => box.extend([s.lon, s.lat]));
      map.fitBounds(box, {padding: typeof pad === 'function' ? pad() : pad, maxZoom: 15.5, duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900});
      spread(); if (picked !== null) this.pick(picked, false);
    },
    pick(index, move = true) {
      picked = index;
      pins.forEach((p) => p.el.classList.toggle('on', p.stop.index === index));
      if (move && index !== null) map.easeTo({center: [STOPS[index].lon, STOPS[index].lat], zoom: Math.max(map.getZoom(), 13), padding: typeof pad === 'function' ? pad() : pad});
    },
    async city() { await ready; clear(); picked = null; map.easeTo({center: [127.44, 37.24], zoom: 10.5, padding: typeof pad === 'function' ? pad() : pad}); },
    async home() { await ready; clear(); picked = null; map.easeTo({center: [127.9, 36.4], zoom: innerWidth <= 760 ? 5.4 : 6.6, padding: typeof pad === 'function' ? pad() : pad}); },
    async cities(onCity) {
      await ready;
      [['이천', 127.44, 37.27], ['강릉', 128.88, 37.75]].forEach(([name, lon, lat]) => {
        const el = document.createElement('button'); el.type = 'button'; el.className = 'city'; el.textContent = name; el.onclick = () => onCity(name);
        pins.push({stop: {lon, lat, index: -1}, el, marker: new maplibregl.Marker({element: el}).setLngLat([lon, lat]).addTo(map)});
      });
    },
  };
}

/** 시안 확인용 막대. 디자인의 일부가 아니다. */
function mockBar(name, render, states = [['home', '처음'], ['working', '만드는 중'], ['result', '결과']]) {
  const bar = document.createElement('nav');
  bar.className = 'mockbar'; bar.setAttribute('aria-label', '시안 상태');
  bar.innerHTML = '<a href="index.html">시안 목록</a><b>' + name + '</b>' + states.map(([k, t]) => '<button type="button" data-s="' + k + '">' + t + '</button>').join('');
  document.body.append(bar);
  let timer;
  const go = () => {
    const s = states.some(([k]) => k === location.hash.slice(1)) ? location.hash.slice(1) : 'home';
    clearInterval(timer);
    document.body.dataset.state = s;
    bar.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.s === s));
    render(s);
    if (s === 'working') {
      let n = 0;
      const tick = () => { document.querySelectorAll('[data-step]').forEach((e) => { const i = Number(e.dataset.step); e.dataset.now = i < n ? 'done' : i === n ? 'run' : 'wait'; }); if (n++ > STEPS.length) location.hash = 'result'; };
      tick(); timer = setInterval(tick, 900);
    }
  };
  bar.onclick = (e) => { if (e.target.dataset.s) location.hash = e.target.dataset.s; };
  addEventListener('hashchange', go);
  if (new URLSearchParams(location.search).has('embed')) bar.hidden = true;
  go();
}
const steps = () => '<ol class="steps">' + STEPS.map((s, i) => '<li data-step="' + i + '">' + s + '</li>').join('') + '</ol>';
