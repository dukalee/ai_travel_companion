// 세 시안이 함께 쓰는 예시 대화. 값의 모양은 nodes.facts가 만드는 줄과 같다
const NAMES = ['도착지', '출발지', '날짜', '인원', '교통수단', '목적', '하고 싶은 것', '식사', '숙소', '예산'];
const FULL = {도착지: '강릉', 출발지: '서울역', 날짜: '1월 15일(금)부터 1월 17일(일)까지, 2박 3일', 인원: '2명, 친구', 교통수단: '자가용', 목적: '바다 보며 쉬기, 보통 속도', '하고 싶은 것': '하늘자전거 같은 체험', 식사: '해산물, 한우', 숙소: '호텔, 바다 전망', 예산: '전체 900,000원'};
const SHOTS = [
  {title: '막 시작했을 때', n: 2, fresh: [], ask: '날짜', log: [['a', '어디로 여행을 가실 예정이실까요?'], ['u', '출발지: 서울역, 도착지: 강릉'], ['a', '강릉으로 가시는군요. 언제 출발하실 예정이세요?']]},
  {title: '이야기하는 중', n: 5, fresh: ['인원', '교통수단'], ask: '목적', log: [['u', '1월 15일부터 2박 3일이요'], ['a', '누구와 함께, 무엇을 타고 가세요?'], ['u', '친구랑 둘이 차로 가요'], ['a', '이번 여행에서는 무엇을 하고 싶으세요?']]},
  {title: '다 모였을 때', n: 10, fresh: ['예산'], ask: null, log: [['a', '예산은 모두 얼마쯤 생각하세요?'], ['u', '90만원이요'], ['a', '필요한 것을 다 들었습니다. 이대로 일정을 짤까요?']]}];
SHOTS.forEach((s) => { s.rows = NAMES.map((k, i) => [k, i < s.n ? FULL[k] : null]); s.get = Object.fromEntries(s.rows); });
const $$ = (q, r = document) => [...r.querySelectorAll(q)];
/** box: 정보 칸을 그리는 함수. top이면 출발지·도착지 줄 자리에, 아니면 입력칸 위에 놓는다. */
function build(box, {top = false} = {}) {
  document.body.innerHTML = '<div class="panels">' + SHOTS.map((s, i) => `<figure><figcaption>${s.title}<span>${s.n}/10</span></figcaption><section class="chat" data-i="${i}"><div class="top">AI Travel Companion<span>workflow 보기</span></div>${top ? '<div class="box"></div>' : '<div class="way">서울역 <i>→</i> 강릉<button data-fact="도착지">바꾸기</button></div>'}<div class="log">${s.log.map(([w, t]) => `<p class="${w}">${t}</p>`).join('')}</div>${top ? '' : '<div class="box"></div>'}<form class="write"><input aria-label="메시지" placeholder="답변을 적어 주세요"><button>보내기</button></form></section></figure>`).join('') + '</div>';
  $$('.chat').forEach((c) => {
    const s = SHOTS[c.dataset.i]; c.querySelector('.box').innerHTML = box(s);
    c.onsubmit = (e) => e.preventDefault();
    c.addEventListener('click', (e) => { const b = e.target.closest('[data-fact]'); if (b) { const input = c.querySelector('.write input'); input.value = b.dataset.fact + ': '; input.focus(); } });
  });
}
