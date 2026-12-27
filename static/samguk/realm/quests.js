// 할 일: 일일 미션 창, 행사, 열전 의뢰, 연합 토벌. 진행과 보상은 모두 서버가 정해요.
import {$, app, art, ask, bar, bit, button, face, html, icon, issue, mine, num, on, pop, put, screen, sfx, stageNo, stars, toast, unit} from './core.js'
import {play} from './battle.js'

// ── 일일 미션 ── 테크창 활동은 저절로 들어오고, 게임 안 미션만 단추로 받아요.
const WAY = {fight: 'war', arena: 'arena', guest: 'world', train: 'home', collect: 'home'}
export function missions(){
  const {site, game} = app.missions, ready = game.filter(m => m.ready), left = site.filter(m => !m.done).reduce((sum, m) => sum+m.points, 0)
  pop('일일 미션', html`<div class="twoway"><section class="sheetbox"><h3>게임 안 미션 ${ready.length > 1 ? button('claim', '모두 받기', {v: 'null', cls: 'gold'}) : html`<span>${game.filter(m => m.done).length} / ${game.length}</span>`}</h3>
      <ul class="todo">${game.map(m => html`<li class="${m.done ? 'done' : ''}"><div><b>${m.label}</b>${m.goal > 1 && !m.done ? bar(m.have/m.goal) : ''}</div><span class="cost">${bit('token')}${m.points}</span>${
        m.done ? html`<span class="ok">${icon('check')}받음</span>` : m.ready ? button('claim', '받기', {v: m.key, cls: 'gold'}) : WAY[m.key] && (app.link.world || !['world', 'arena'].includes(WAY[m.key])) ? button('go', '가기', {v: WAY[m.key]}) : html`<span class="ok">${m.have} / ${m.goal}</span>`}</li>`)}</ul></section>
    <section class="sheetbox"><h3>테크창 활동 <span>${left ? `${left}점 남음` : '모두 마침'}</span></h3>
      <ul class="todo">${site.map(m => html`<li class="${m.done ? 'done' : ''}"><div><b>${m.label}</b></div><span class="cost">${bit('token')}${m.points}</span><span class="ok">${m.done ? html`${icon('check')}받음` : '아직'}</span></li>`)}</ul>
      <div class="split"><small>활동을 마치면 저절로 들어와요.</small><a class="link" href="${app.link.columns}" target="_blank" rel="noopener">칼럼 보러 가기</a></div></section></div>
    <p class="note">미션은 매일 오전 6시에 새로 시작해요. 받은 점수는 객잔에서 장수를 영입할 때 써요.</p>`, {cls: 'wide'})
}
on('claim', async key => { const r = await issue('mission', key); sfx('drop', .3); toast(`영입점 ${r.points}점을 받았어요.`); missions() })

// ── 행사 ──
const GIFT = {scrolls: '초빙서', heroes: '영웅패', selectors: '4성 선택권', unseen: '4성 확정권', brothers: '의형제 선택권', lessons: '일기토 수련권', title: '칭호', banner: '깃발'}
const gift = r => Object.entries(r).map(([k, v]) => typeof v === 'number' ? `${GIFT[k]} ${v}장` : `${GIFT[k]} 〈${v}〉`).join(', ')
const GROUPS = {start: ['첫 출정', '전역에서 처음 이긴 기록을 모두 인정해요.'], road: ['군주의 길', '이미 이룬 것도 바로 받을 수 있어요. 결투장은 이기지 않아도 돼요.'], oath: ['도원결의', '1장을 마치면 유비, 관우, 장비 가운데 한 명을 골라요. 고른 장수와 함께 출전해요.'],
  festival: ['개막 축제', '1월 1일부터 14일까지예요. 기간 안에 받아 주세요. 연습 전투는 세지 않아요.'], weekly: ['주간 활동', '금요일 0시에 새 임무가 열려요.']}
let host = null, tab = 'start'
function rally(){
  const e = app.rally, groups = Object.keys(GROUPS).filter(k => e.rows.some(r => r.group === k)), ready = e.attendance || e.rows.some(r => r.ready)
  if (!groups.includes(tab)) tab = groups.find(k => e.rows.some(r => r.group === k && r.ready)) || groups[0]
  put(host, html`<section class="sheetbox"><h3>7일 출석 <span>${e.days}일째</span></h3><ol class="week">${e.gifts.map((g, i) => { const [[k, n]] = Object.entries(g), today = i === e.days && e.attendance; return html`<li class="${i < e.days ? 'done' : today ? 'today' : ''}"><small>${i+1}일</small>${art({heroes: 'tally', lessons: 'lesson', unseen: 'jade', selectors: 'jade', brothers: 'jade'}[k] || 'letter')}<b>${GIFT[k].split(' ').at(-1)}</b><small>${i < e.days ? '받음' : `${n}장`}</small></li>` })}</ol>
      <div class="split"><small>${e.attendance ? '오늘 몫을 받을 수 있어요.' : e.days < 7 ? '내일 0시에 다음 선물이 열려요. 하루 쉬어도 이어져요.' : '이레를 모두 채웠어요.'}${!e.launched ? ' 엿새째 선물은 1월 1일부터 받아요.' : ''}</small>${ready ? button('eventClaim', '받을 수 있는 선물 모두 받기', {v: 'all', cls: 'gold'}) : ''}</div></section>
    ${['selectors', 'unseen', 'brothers', 'heroes', 'scrolls'].some(k => app.S[k] > 0) ? html`<div class="split want"><small>가진 것: ${['scrolls', 'heroes', 'selectors', 'unseen', 'brothers', 'lessons'].filter(k => app.S[k] > 0).map(k => `${GIFT[k]} ${app.S[k]}장`).join(', ')}</small>${button('go', '객잔에서 쓰기', {v: 'inn'})}</div>` : ''}
    <section class="sheetbox"><div class="tabs">${groups.map(k => button('rallyTab', html`${GROUPS[k][0]}${e.rows.some(r => r.group === k && r.ready) ? html`<em>받기</em>` : ''}`, {v: k, pressed: k === tab}))}</div>
      <p class="note">${GROUPS[tab][1]}${tab === 'weekly' ? ` 이번 주는 ${e.week[0].slice(5).replace('-', '.')}부터 ${e.week[1].slice(5).replace('-', '.')}까지예요.` : ''}</p>
      <ul class="todo">${e.rows.filter(r => r.group === tab).map(r => html`<li class="${r.done ? 'done' : ''}"><div><b>${r.label}</b><small>${gift(r.reward)}</small>${r.goal > 1 && !r.done ? bar(r.have/r.goal) : ''}</div>${r.done ? html`<span class="ok">${icon('check')}받음</span>` : r.ready ? button('eventClaim', '받기', {v: r.key, cls: 'gold'}) : html`<span class="ok">${num(r.have)} / ${num(r.goal)}</span>`}</li>`)}</ul>
      ${e.launched ? '' : html`<p class="note">군주의 길, 도원결의, 개막 축제, 주간 활동은 1월 1일 0시에 열려요.</p>`}</section>
    ${app.S.honors?.length ? html`<p class="note">얻은 칭호와 깃발: ${app.S.honors.join(', ')}</p>` : ''}`)
}
screen('rally', {title: '행사', async open(el){ host = el; if (app.rally) rally(); app.rally = (await issue('events')).events; rally() }})
on('rallyTab', k => { tab = k; rally() })
on('eventClaim', async key => {
  const r = await issue('eventClaim', key), sum = {}
  app.rally = r.events
  for (const {day, ...got} of Object.values(r.rewards)) for (const [k, v] of Object.entries(got)) sum[k] = typeof v === 'number' ? (sum[k] || 0)+v : v
  sfx('drop', .3)
  toast(Object.keys(sum).length ? `선물을 받았어요. ${gift(sum)}` : '출석을 적었어요. 선물은 1월 1일부터 받아요.')
  rally()
})

// ── 열전 의뢰 ──
let shelf = 'now'
const rank = r => r.done ? 0 : r.step || r.progress.count ? 1 : 2
function legends(){
  const S = app.S, all = Object.entries(app.R.quests).map(([key, q]) => [key, q, S.legends[key]]), list = all.filter(([,, r]) => r.recruited === (shelf === 'met')).sort((a, b) => rank(a[2])-rank(b[2]))
  put(host, html`<div class="tools"><div class="tabs">${button('shelf', html`찾아가는 중<em>${all.filter(([,, r]) => !r.recruited).length}</em>`, {v: 'now', pressed: shelf === 'now'})}${button('shelf', html`만난 장수<em>${all.filter(([,, r]) => r.recruited).length}</em>`, {v: 'met', pressed: shelf === 'met'})}</div><small>전역 재도전도 진행에 들어가요. 의뢰 전투는 병사를 잃지 않아요.</small></div>
    <ul class="tales">${list.length ? list.map(([key, q, r]) => {
      const st = q.steps[r.step], n = r.progress.count || 0, wait = key === 'dongcheon' && r.progress.day === S.day
      const act = r.recruited ? '' : r.done ? button('legend', html`서신에 답하기 <span class="cost">${bit('token')}${q.cost}</span>`, {v: key, cls: 'gold wide', off: S.points < q.cost}) : key === 'guanlu' && r.step === 1 ? button('rumor', `소문 듣기 ${S.rumors || 0} / 5`, {v: key, cls: 'green wide'}) : st?.side ? button('side', wait ? '내일 다시 나설 수 있어요' : '지금 편성으로 나서기', {v: key, cls: 'green wide', off: wait}) : ''
      return html`<li class="sheetbox g-${unit(q.codes[0]).group}"><div class="faces">${q.codes.map(c => button('officer', face(c), {v: c, cls: 'who'+(mine(c) ? '' : ' away'), title: unit(c).name}))}<div><b>${q.names}</b>${stars(unit(q.codes[0]).tier)}</div></div>
        ${r.recruited ? '' : html`<div class="steps" role="img" aria-label="${q.steps.length}단계 가운데 ${r.step}단계 마침">${q.steps.map((_, i) => html`<i class="${i < r.step ? 'on' : i === r.step ? 'now' : ''}"></i>`)}</div>`}
        <p>${r.recruited ? unit(q.codes[0]).note : r.done ? '함께하겠다는 서신이 왔어요.' : html`${st.text}${st.n > 1 ? html` <em>${n} / ${st.n}</em>` : ''}`}</p>${r.recruited || r.done ? '' : html`<small class="hint">${key === 'guanlu' && r.step === 2 ? `예언의 전투는 ${stageNo(S.prophecy)}` : r.progress.team ? `남은 병사로 이어 싸워요. ${r.progress.team.map(c => unit(c).name).join(', ')} 순서 그대로 나서야 해요.` : q.hints[0]}</small>`}${act}</li>` }) : html`<li class="empty">${shelf === 'met' ? '아직 열전에서 만난 장수가 없어요.' : '열전의 장수를 모두 만났어요.'}</li>`}</ul>`)
}
screen('legends', {title: '열전', open(el){ host = el; legends() }, update(){ legends() }})
on('shelf', k => { shelf = k; legends() })
on('legend', async key => { const r = await issue('legend', key), g = unit(r.codes[0]); sfx('impact2', .25)
  pop('새 장수가 왔어요', html`<div class="fanfare g-${g.group}"><div class="faces">${r.codes.map(c => face(c))}</div><h3>${r.codes.map(c => unit(c).name).join(', ')}</h3><p>${g.note}</p>${button('officer', '자세히 보기', {v: g.code, cls: 'gold'})}</div>`, {cls: 'slim'}) })
on('side', async key => { const q = app.R.quests[key], text = q.steps[app.S.legends[key].step].text, r = await issue('side', key); await play(r.battle, {title: q.names, note: text, kept: '의뢰 전투라 병사는 줄지 않았어요.'}) })
on('rumor', async key => { const r = await issue('rumor', key); pop('객잔에서 들은 소문', html`<p class="quote">“${r.hint}”</p><p class="note">${app.S.rumors < 5 ? `아직 ${5-app.S.rumors}가지 소문이 더 있어요.` : '관로가 어느 전투를 이야기하는지 알 것 같아요.'}</p>`, {cls: 'slim'}) })

// ── 연합 토벌 ──
export const ARMY = ['청룡군', '백호군', '주작군']
function league(){
  const S = app.S, done = S.raidDay === S.day, goal = 1500
  put(host, html`<div class="scene tall"><img src="${app.assets.field}maps/hulao.webp?v=${app.assets.v}" alt=""><div class="shade"><small>매주 월요일 오전 6시에 새로 시작해요</small><h2>장안 토벌</h2><p>같은 군을 고른 성주들과 점수 ${num(goal)}점을 모으면 모두 영입점 100점을 받아요.</p></div></div>
    ${S.army === null || S.army === undefined ? html`<ul class="armies">${ARMY.map((name, i) => html`<li class="sheetbox army${i}">${art('flag')}<h3>${name}</h3>${button('join', '함께하기', {v: i, cls: 'gold wide'})}</li>`)}</ul><p class="note">한 번 고르면 이번 주에는 바꿀 수 없어요.</p>`
    : html`<section class="sheetbox army${S.army}"><h3>${ARMY[S.army]} <span>${num(app.total)} / ${num(goal)}</span></h3>${bar(app.total/goal, app.total >= goal ? 'full' : '')}<p>내가 보탠 점수 <b>${num(S.contribution)}</b></p>
      <div class="faces">${S.team.map(c => html`<span class="who">${face(c)}<small>${unit(c).name}</small></span>`)}</div>
      <div class="split end">${button('go', '편성 바꾸기', {v: 'war'})}${S.prize ? html`<span class="ok">${icon('check')}이번 주 보상을 받았어요</span>` : app.total >= goal && S.contribution ? button('prize', '영입점 100점 받기', {cls: 'gold'}) : ''}${button('raid', done ? '오늘은 다녀왔어요' : '토벌 나서기', {cls: 'green', off: done})}</div>
      <p class="note">하루에 한 번 나설 수 있어요. 병사는 줄지 않고, 적 병사를 많이 쓰러뜨릴수록 점수가 높아요.</p></section>`}`)
}
screen('league', {title: '연합 토벌', open(el){ host = el; league() }, update(){ league() }})
on('join', async i => { if (await ask(ARMY[i], '이번 주에는 다른 군으로 옮길 수 없어요. 함께할까요?', '함께하기', '다시 고르기')) { await issue('join', i); toast(`${ARMY[i]}에 들어갔어요.`) } })
on('raid', async () => { const r = await issue('raid'); await play(r.battle, {title: '장안 토벌', note: `${ARMY[app.S.army]}과 함께`}) })
on('prize', async () => { const r = await issue('prize'); sfx('impact2', .25); toast(`영입점 ${r.reward}점을 받았어요.`) })
