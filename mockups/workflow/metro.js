// 노선도 그림. 쉽게 보기 A와 자세히 보기 A가 함께 쓴다
const C = ['#2f6fe0', '#1f9d6b', '#8a4fc4', '#1b2440', '#e0701a', '#d33a7c'];
// 역 자리 [x, y, 이름 자리(위 u, 아래 d, 왼쪽 l, 오른쪽 r)]
const P = {clarify: [70, 290, 'd'], ask_user: [175, 190, 'u'], summarize: [175, 390, 'd'], constraints: [285, 290, 's'], check_data: [450, 290, 'd'], free_api: [510, 150, 'u'], research_agent: [645, 150, 'u'], verify_sources: [780, 150, 'u'],
  domain_agent: [790, 290, 'd'], join: [895, 290, 'u'], plan_route: [1000, 290, 'd'], optimize_route: [1105, 290, 'u'], validate: [1210, 290, 'r2'], write_itinerary: [1315, 290, 'u'], infeasible: [1315, 390, 'd'], end: [1425, 290, 'r2'],
  suggest: [450, 480, 'd'], edit_request: [1290, 560, 'd'], revise: [1140, 560, 'd'], propose: [985, 560, 'd'], confirm: [830, 560, 'd'], apply_edit: [675, 560, 'd']};
const ln = (d, c, off) => `<path class="ln${off ? ' off' : ''}" d="${d}" stroke="${C[c]}"/>`, sign = (x, y, i) => { const w = [...W.stages[i].title].reduce((s, c) => s + (c === ' ' ? 4 : 13.6), 44); return `<rect x="${x}" y="${y}" width="${w}" height="28" rx="14" fill="${C[i]}"/><text class="nm" x="${x + 13}" y="${y + 19.5}">${i + 1}  ${W.stages[i].title}</text>`; };
const st = ([k, [x, y, at]]) => {
  const n = N[k], big = n.kind !== 'code', r = big ? 17 : 12, name = n.who.replace(' 에이전트', ''), row = {u: [x, y - 45, 'middle'], d: [x, y + 38, 'middle'], r2: [x, y - 45, 'middle'], s: [x - 12, y - 48, 'start']}[at];
  return `<g class="st ${n.kind}${n.n ? '' : ' skip'}" data-k="${k}" tabindex="0" role="button" aria-label="${n.who}"><circle class="halo" cx="${x}" cy="${y}" r="${r + 7}"/><circle cx="${x}" cy="${y}" r="${r}"/>${big ? `<text class="ic" x="${x}" y="${y + 4.5}" text-anchor="middle">${NAME[n.kind]}</text>` : ''}<text x="${row[0]}" y="${row[1]}" text-anchor="${row[2]}">${name}</text><text class="t" x="${row[0]}" y="${row[1] + 18}" text-anchor="${row[2]}">${time(n)}</text></g>`;
};
const drawMap = () => { $('#map').innerHTML = `<svg viewBox="0 40 1500 620" role="group" aria-label="workflow 노선도">
${ln('M285 290L215 200Q205 190 190 190H160Q145 190 135 200L70 290', 0)}${ln('M70 290L135 380Q145 390 160 390H190Q205 390 215 380L285 290', 0, 1)}
${ln('M285 290H450', 0)}${ln('M450 290H790', 1)}${ln('M450 290L500 163Q505 150 518 150H770Q780 150 781 162L790 290', 1, 1)}
<path class="back" d="M780 172Q768 238 700 238H530Q478 238 458 268" stroke="${C[1]}"/><text class="note" x="620" y="230" text-anchor="middle">모자라면 다시 찾기 (최대 2번)</text>
${ln('M790 290H1210', 2)}<path class="back" d="M1210 312Q1205 382 1150 382H1060Q1004 382 1001 358" stroke="${C[2]}"/><text class="note" x="1105" y="405" text-anchor="middle">어긋나면 다시 짜기 (3번)</text>
${ln('M1210 290H1425', 3)}${ln('M1210 290L1270 378Q1278 390 1292 390H1315', 3, 1)}
${ln('M285 290L340 465Q345 480 360 480H450', 5, 1)}<path class="back" d="M430 492H120Q70 492 70 440V345" stroke="${C[5]}"/><text class="note" x="250" y="514" text-anchor="middle">카드를 보여 주고 다시 대화로</text>
${ln('M1425 290V545Q1425 560 1410 560H635Q605 560 605 590V605Q605 630 635 630H1440Q1455 630 1455 615V330Q1455 300 1425 290', 4, 1)}<text class="note" x="1060" y="652" text-anchor="middle">승인하면 새 일정으로</text>
${sign(18, 60, 0)}${sign(560, 60, 1)}${sign(930, 180, 2)}${sign(1270, 180, 3)}${sign(1130, 480, 4)}${sign(385, 415, 5)}
${Object.entries(P).map(st).join('')}<g id="train" style="transform:translate(285px,290px)" visibility="hidden"><circle r="25" fill="none" stroke="#ffb300" stroke-width="7"/></g></svg>`; };
