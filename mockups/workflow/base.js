const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const N = W.nodes, NAME = {ai: 'AI', code: '프로그램', me: '나'}, ORDER = W.stages.flatMap((s) => s.steps);
N.end.kind = 'code';
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
const time = (n) => (!n.n ? '이번엔 건너뜀' : n.kind === 'me' ? n.n + '번 답함' : n.sec < .1 ? '바로 끝남' : (n.sec < 10 ? n.sec.toFixed(1) : Math.round(n.sec)) + '초' + (n.n > 1 && n.kind === 'ai' && n.node !== 'domain_agent' ? ', ' + n.n + '번' : ''));
const who = (n) => `<span class="who ${n.kind}">${NAME[n.kind]}</span>`;
const list = (a) => '<ul>' + a.map((x) => `<li>${Array.isArray(x) ? `<b>${esc(x[0])}</b><small>${esc(x[1])}</small>` : esc(x)}</li>`).join('') + '</ul>';
const sources = (n) => (n.sources.length ? `<table class="src"><tr><th>분야</th><th>부르는 곳</th><th>받는 것</th></tr>${n.sources.map((s, i, a) => `<tr><td>${i && a[i - 1][0] === s[0] ? '' : esc(s[0])}</td><td title="${esc(s[3])}">${esc(s[1])}</td><td>${esc(s[2])}</td></tr>`).join('')}</table>` : '');
const PATH = ['constraints', 'ask_user', 'clarify', 'constraints', 'check_data', 'domain_agent', 'join', 'plan_route', 'optimize_route', 'validate', 'write_itinerary', 'end'];  // 이번 실행이 지나간 길
let timer = null;
function play(button, step, ms = 1300) {  // 이번 실행을 처음부터 다시 보여 준다
  if (timer) { clearInterval(timer); timer = null; button.textContent = '이번 실행 재생'; return; }
  let i = 0; button.textContent = '멈추기'; step(PATH[0], 0);
  timer = setInterval(() => { if (++i >= PATH.length) { clearInterval(timer); timer = null; button.textContent = '이번 실행 재생'; return; } step(PATH[i], i); }, ms);
}
const KEY = '<span class="key"><span><span class="who ai">AI</span> 모델이 생각</span><span><span class="who code">프로그램</span> 계산과 확인</span><span><span class="who me">나</span> 답하거나 승인</span></span>';
