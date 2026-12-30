// 시안 셋이 함께 쓰는 것: 대화 칸, 숫자 표기, 지도
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const KIND = {hotels: '숙소', restaurants: '식사', activities: '체험', attractions: '관광'}, COLOR = {1: '#1a5cff', 2: '#d9380b', 3: '#7a2fd0', go: '#46506b', back: '#46506b'};
const won = (n) => n.toLocaleString('ko-KR') + '원', min = (t) => +t.slice(0, 2) * 60 + +t.slice(3), clock = (m) => String(m / 60 | 0).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');
const dur = (m) => [m >= 60 && (m / 60 | 0) + '시간', m % 60 && m % 60 + '분'].filter(Boolean).join(' ') || '0분', sum = (a, f) => a.reduce((s, x) => s + f(x), 0);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const DATE = {1: '1월 15일 금요일', 2: '1월 16일 토요일', 3: '1월 17일 일요일'};
D.items.forEach((s, i) => { s.i = i; s.info = D.about[s.place_id] || {}; s.pic = s.info.photos?.[0]?.image; });
const dayOf = (d) => D.items.filter((s) => s.day === d), legsOf = (g) => D.legs.filter((l) => l.group === String(g));
const price = (s) => (s.price_unknown ? '요금 확인 필요' : s.cost ? won(s.cost) : '무료');
const how = (l) => (l.walk ? '걸어서 ' : '차로 ') + dur(l.min) + (l.km && !l.walk ? ', ' + l.km + 'km' : '');
const img = (s, cls = '') => (s.pic ? `<img class="${cls}" src="${esc(s.pic)}" alt="" referrerpolicy="no-referrer">` : '');
const nav = (s) => 'https://map.kakao.com/link/to/' + encodeURIComponent(s.name.replaceAll(',', ' ')) + ',' + s.lat + ',' + s.lon;
const used = {숙소: 0, 식사: 0, 체험: 0, 관광: 0, 교통: 0};
D.items.forEach((s) => { used[KIND[s.domain]] += s.cost; }); used['교통'] = sum(D.legs, (l) => l.cost);
const left = D.trip.budget_krw - D.cost;
document.body.insertAdjacentHTML('afterbegin', `<section class="chat"><header>AI Travel Companion</header><div class="log">
<p class="me">강릉으로 1월 15일부터 2박 3일, 서울역에서 차로 둘이 가</p><p>강릉 2박 3일 일정을 만들었습니다. 모두 ${won(D.cost)}으로, 예산에서 ${won(left)} 남습니다.</p><p>바꾸고 싶은 점이 있으면 말씀해 주세요.</p>
<div class="chips"><span>액티비티 추천해줘</span><span>더 저렴하게 바꿔줘</span></div></div><div class="box">바꾸고 싶은 점을 적어 주세요</div></section>`);
/** 지도. show(그룹 목록)으로 보일 날을 바꾼다. */
function makeMap(box, opt = {}) {
  const map = new maplibregl.Map({container: box, style: 'https://tiles.openfreemap.org/styles/positron', center: [128.9, 37.77], zoom: 11, attributionControl: {compact: true}, interactive: opt.still !== true});
  if (!opt.still) map.addControl(new maplibregl.NavigationControl({showCompass: false}), 'top-right');
  let ready = false, now = opt.show || ['1'], pins = [];
  const draw = () => {
    const legs = D.legs.filter((l) => now.includes(l.group));
    map.getSource('w').setData({type: 'FeatureCollection', features: legs.map((l) => ({type: 'Feature', properties: {c: COLOR[l.group], walk: l.walk}, geometry: {type: 'LineString', coordinates: l.line}}))});
  };
  const pinsOf = () => {
    pins.forEach((p) => p.m.remove());
    const seen = new Set(), stops = D.items.filter((s, i) => now.includes(String(s.day)) || (s.domain === 'hotels' && now.includes(String(s.day + 1)) && now.length === 1)).filter((s) => !seen.has(s.place_id) && seen.add(s.place_id));
    pins = stops.map((s) => {
      const b = document.createElement('button'); b.className = 'pin ' + s.domain; b.textContent = s.label; b.style.setProperty('--c', now.length === 1 ? COLOR[now[0]] : COLOR[s.day]); b.setAttribute('aria-label', s.name);
      b.onclick = () => opt.pick?.(s.i);
      return {s, b, m: new maplibregl.Marker({element: b}).setLngLat([s.lon, s.lat]).addTo(map)};
    });
    const box = new maplibregl.LngLatBounds(); stops.forEach((s) => box.extend([s.lon, s.lat]));
    D.legs.filter((l) => now.includes(l.group)).forEach((l) => l.line.forEach((p) => box.extend(p)));
    map.fitBounds(box, {padding: opt.pad || 56, maxZoom: 14.5, duration: 0});
  };
  map.once('load', () => {
    map.getStyle().layers.filter((l) => l.type === 'symbol' && JSON.stringify(l.layout?.['text-field'] || '').includes('name')).forEach((l) => map.setLayoutProperty(l.id, 'text-field', ['coalesce', ['get', 'name:ko'], ['get', 'name']]));
    map.addSource('w', {type: 'geojson', data: {type: 'FeatureCollection', features: []}});
    const round = {'line-cap': 'round', 'line-join': 'round'};
    map.addLayer({id: 'e', type: 'line', source: 'w', filter: ['!', ['get', 'walk']], layout: round, paint: {'line-color': '#fff', 'line-width': 9}});
    map.addLayer({id: 'l', type: 'line', source: 'w', filter: ['!', ['get', 'walk']], layout: round, paint: {'line-color': ['get', 'c'], 'line-width': 5.5}});
    map.addLayer({id: 'k', type: 'line', source: 'w', filter: ['get', 'walk'], paint: {'line-color': ['get', 'c'], 'line-width': 4, 'line-dasharray': [1.2, 1]}});
    ready = true; draw();
  });
  pinsOf();
  return {show(g) { now = g; pinsOf(); if (ready) draw(); }, mark(i, move) { pins.forEach((p) => p.b.classList.toggle('on', p.s.place_id === D.items[i]?.place_id)); if (move && D.items[i]) map.easeTo({center: [D.items[i].lon, D.items[i].lat], duration: 500}); }};
}
