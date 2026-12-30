// 자세히 보기 시안 셋이 함께 쓰는 것: 데이터 이름, 값 보여 주기, 이번에 지나간 길
const KO = {request: '대화', origin: '출발지', constraints: '여행 조건', missing: '빠진 조건', confirmed: '확인 여부', question: '질문', clarify_count: '답한 횟수', suggest: '추천 요청', suggestions: '추천 카드', suggested: '추천한 곳', research_jobs: '더 찾을 목록', api_report: '공공데이터 결과', research: '홈페이지 결과', research_report: '확인한 장소', research_round: '찾은 횟수', shortage: '모자란 것', candidates: '분야별 추천', pool: '전체 후보', route: '하루 구성', plan_round: '짠 횟수', itinerary: '시간표', cost_sum: '총비용', violations: '고칠 점', draft: '보류한 안', excluded_ids: '뺄 장소', retry_count: '실패 횟수', unmet_wishes: '못 넣은 것', response: '보낼 글', message: '고칠 말', edit: '바꿀 내용', proposal: '수정안', decision: '결정', passed: '거절한 곳', history: '이전 일정', talk: '최근 대화'};
const AREA = {attractions: '관광지', restaurants: '식당', hotels: '숙소', activities: '액티비티', must_visit: '지정 장소'};
const nameOf = (k) => (k === 'start' ? '내 요청' : N[k].who);
const L = X.log; L.forEach((l, i) => { l.i = i; l.round = L.slice(0, i + 1).filter((o) => o.node === l.node && o.domain === l.domain).length; });
const went = new Set(['start>constraints', 'write_itinerary>end']); L.forEach((l, i) => { const p = L.slice(0, i).reverse().find((o) => o.node !== l.node); if (p) went.add(p.node + '>' + l.node); });
const used = new Set(L.map((l) => l.node)); used.add('end');
Object.values(N).forEach((n) => { n.n = used.has(n.node) ? L.filter((l) => l.node === n.node).length || 1 : 0; });
const runTime = (k) => (used.has(k) ? (L.filter((l) => l.node === k).length > 1 ? L.filter((l) => l.node === k).length + (k === 'domain_agent' ? '분야 동시에' : '번') : '한 번') : '이번엔 건너뜀');
const empty = (v) => v === null || v === undefined || v === '' || (Array.isArray(v) && !v.length) || (typeof v === 'object' && !Object.keys(v).length);
function view(v, d = 0) {
  if (empty(v)) return '<span class="none">없음</span>';
  if (typeof v === 'boolean') return v ? '예' : '아니요';
  if (typeof v !== 'object') return esc(v);
  if (Array.isArray(v)) return v.every((x) => typeof x !== 'object') ? esc(v.join(', ')) : '<ol>' + v.map((x) => `<li>${typeof x === 'object' && x && x.name && d < 3 ? `<details><summary>${esc(x.name)}${x.start ? ' ' + x.start : ''}</summary>${view(x, d + 1)}</details>` : view(x, d + 1)}</li>`).join('') + '</ol>';
  const rows = Object.entries(v), full = rows.filter(([, x]) => !empty(x)), none = rows.filter(([, x]) => empty(x)).map(([k]) => KO[k] || AREA[k] || k);
  return '<div class="kv">' + full.map(([k, x]) => `<span>${esc(KO[k] || AREA[k] || k)}</span><div>${view(x, d + 1)}</div>`).join('') + '</div>' + (none.length ? `<p class="none">비어 있음: ${esc(none.join(', '))}</p>` : '');
}
const brief = (v) => (empty(v) ? '없음' : typeof v === 'boolean' ? (v ? '예' : '아니요') : typeof v === 'number' && v > 9999 ? v.toLocaleString('ko-KR') : Array.isArray(v) ? (v.length === 5 && /^외 /.test(v[4]) ? 4 + parseInt(v[4].slice(2)) : v.length) + '건' : typeof v === 'object' ? Object.keys(v).length + '항목' : String(v).slice(0, 26));
const vals = (o, open) => (empty(o) ? '<p class="sub">없음</p>' : Object.entries(o).map(([k, v]) => `<details class="val"${open ? ' open' : ''}><summary>${KO[k] || k}<small>${esc(brief(v))}</small></summary><div class="v">${view(v)}</div></details>`).join(''));
const pretty = (s) => { try { return `<div class="v">${view(JSON.parse(s))}</div>`; } catch { return esc(s); } };
const calls = (l) => l.calls.map((c) => (c.type === 'tool' ? `<div class="tool"><b>${esc(c.tool)}</b><span>${esc(c.note)}</span><span>${esc(brief(c.result))}</span></div>`
  : `<div class="say sys long"><b>AI에게 준 지시</b>${esc(c.messages[0].content)}</div><div class="say usr long"><b>함께 보낸 내용</b>${esc(c.messages.slice(1).map((m) => m.content).join('\n'))}</div><div class="say ans"><b>AI의 답 (${esc(c.schema)})</b><div class="v">${view(c.output)}</div></div>`)).join('');
const config = (k) => { const x = X.nodes[k]; return '<dl class="kvs">' + [['노드', k], ['자세한 설명', x.does], ['함수', x.tools.join(', ')], ['답 형식', x.schema], ['한도', x.limit], ['API', x.apis.join(', ')], ['읽는 파일', x.files_in.join(', ')], ['쓰는 파일', x.files_out], ['밖과 주고받기', x.outside]].filter(([, v]) => v).map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join('') + '</dl>'; };
const edges = (k) => ['in', 'outw'].map((d) => { const list = X.edges.filter((e) => (d === 'in' ? e.to : e.from) === k); return list.length ? `<h3>${d === 'in' ? '어디서 오나' : '어디로 가나'}</h3>` + list.map((e) => { const o = d === 'in' ? e.from : e.to; return `<button class="link ${d}${went.has(e.from + '>' + e.to) ? ' went' : ''}" data-go="${o}"><i>${d === 'in' ? '←' : '→'}</i><b>${nameOf(o)}</b><span>${[e.when, e.fields.length && '넘기는 것: ' + e.fields.map((f) => KO[f]).join(', ')].filter(Boolean).join('. ')}</span></button>`; }).join('') : ''; }).join('');
const runTabs = (k, now) => { const all = L.filter((l) => l.node === k); return all.length > 1 ? '<div class="runs">' + all.map((l, i) => `<button data-run="${i}" aria-pressed="${i === now}">${l.domain ? AREA[l.domain] : i + 1 + '번째'}</button>`).join('') + '</div>' : ''; };
