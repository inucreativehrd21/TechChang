// 전역: 장과 전투를 고르고, 편성해서 싸워요. 산채 토벌과 지난 전투 다시 보기도 여기 있어요.
import {$, app, button, face, html, icon, issue, num, on, pop, put, screen, stageNo, stars, starOf, toast, unit, unpop} from './core.js'
import {armyNow, sendCap} from './estate.js'
import {TACTIC, TYPE, place, play, rerun} from './battle.js'
import {Squad, total} from './squad.js'
import {scene} from './story.js'

let host = null, squad = null, at = 0, timer = 0
const chapters = () => Math.min(app.link.chapterLimit, Math.floor(app.S.level/10)+1)
const planOf = s => ({team: s.team, types: s.types, men: s.men, t: s.t, captain: s.captain})
// 상대가 내 편성에 든 장수라면 그 장수의 부장이 대신 나와요.
const rivals = (n, team) => app.R.stages[n].team.map(c => team.includes(c) ? 'npc_sub_'+c : c)

function draw(){
  const S = app.S, open = chapters(), ch = Math.floor(at/10), first = at === S.level, locked = at > S.level, st = app.R.stages[at], done = S.level >= app.R.stages.length
  put(host, html`<div class="war"><aside class="road"><div class="chap">${button('warChap', icon('left'), {v: -1, off: !ch, title: '앞 장'})}<div><small>${ch+1}장</small><b>${app.R.chapters[ch]}</b></div>${button('warChap', icon('right'), {v: 1, off: ch >= open-1, title: '다음 장'})}</div>
      <ol class="stages">${Array.from({length: 10}, (_, i) => { const n = ch*10+i, s = app.R.stages[n]; return html`<li>${button('warAt', html`<span class="no">${n < S.level ? icon('check') : n > S.level ? icon('lock') : i+1}</span><span class="t"><b>${stageNo(n)} ${s.title}</b><small>${s.mission[2]}</small></span>`, {v: n, pressed: n === at, cls: n < S.level ? 'past' : n > S.level ? 'later' : 'next'})}</li>` })}</ol>
      ${button('camp', html`${icon('flag')}<span><b>산채 토벌</b><small>오늘 ${Math.max(0, 3-(S.daily.camp || 0))}번 남음 · 이기면 군량과 경험치</small></span>`, {cls: 'camp', off: (S.daily.camp || 0) >= 3})}</aside>
    <section class="field"><div class="scene"><img src="${place(st.place)}" alt=""><div class="shade"><small>${stageNo(at)} · ${app.R.places[st.place].name}</small><h2>${st.title}</h2><p>${icon('flag')}${st.mission[2]}</p></div>
      <ul class="foes">${rivals(at, S.team).map((c, i) => html`<li class="g-${unit(c).group}${i === st.captain ? ' chief' : ''}">${face(c)}<b>${unit(c).name}</b><small>${TYPE[st.types[i]]} ${num(st.men[i])}</small></li>`)}<li class="t"><b>${st.t < 0 ? '전술 없음' : TACTIC[st.t]}</b><small>상대 전술</small></li></ul></div>
      <div class="squad"></div>
      <div class="gofight"><p>${locked ? '앞 전투를 이겨야 나설 수 있어요. 연습은 할 수 있어요.' : first ? html`첫 승리 보상 <b>영입점 ${at === 0 || st.mission[0] === 'boss' ? 100 : 20}</b> · <b>장수마다 경험치 ${100+20*(ch+1)}</b>` : html`이기면 <b>장수마다 경험치 ${30+3*(ch+1)}</b>`}${done && first ? ' 모든 전역을 마쳤어요.' : ''}</p>${helper()}
        ${button('warGo', '연습', {v: 'practice', cls: 'soft'})}${button('warGo', html`${icon('war')}출전`, {v: 'go', cls: 'gold go', off: locked})}</div></section></div>`)
  squad = new Squad($('.squad', host), {plan: planOf(S), cap: sendCap(), foe: {...st, team: rivals(at, S.team)}, style: st.style, change: () => { ready(); later() }})
  ready()
  $('.stages [aria-pressed=true]', host)?.scrollIntoView({block: 'nearest', inline: 'center'})
}
function helper(){
  const S = app.S, guest = app.cities.find(c => c.id === S.guest)
  if (at > S.level) return ''
  if (S.aided === S.day) return html`<small class="aid">오늘은 지원군을 이미 불렀어요.</small>`
  if (at < S.level) return ''
  return button('aid', guest ? html`${icon('people')}지원군 ${unit(guest.envoy).name}` : html`${icon('people')}지원군 부르기`, {cls: 'soft'})
}
function ready(){
  const el = $('[data-do=warGo][data-v=go]', host), short = total(squad.plan) > armyNow()
  if (!el || at > app.S.level) return
  el.disabled = short
  put(el, short ? '병사가 모자라요' : html`${icon('war')}출전`)
}
// 바꾼 편성은 잠시 뒤 한 번에 저장해요.
const later = () => { clearTimeout(timer); timer = setTimeout(save, 1500) }
async function save(){
  clearTimeout(timer)
  timer = 0
  if (!squad) return
  try { await issue('plan', null, {plan: {...squad.plan, stage: at}}); Object.assign(app.S, structuredClone(squad.plan), {stage: at}) } catch {}
}
screen('war', {title: '전역', cls: 'warroom', open(el, arg){
  host = el
  const S = app.S
  at = Math.min(arg?.stage ?? (S.stage === S.level-1 ? S.level : S.stage), chapters()*10-1, app.R.stages.length-1)   // 막 이긴 전투였다면 다음 전투를 펴 둬요
  draw()
  if (arg?.add) swap(arg.add)
}, close(){ if (timer) save(); squad = null }, update(){ if (squad && !timer) ready() }})
// 장수 화면에서 '출전 편성에 넣기'를 누르면 바꿀 자리를 골라요.
function swap(code){
  pop('누구와 바꿀까요?', html`<div class="picks">${squad.plan.team.map((c, i) => button('swap', html`${face(c)}<b>${unit(c).name}</b>${stars(starOf(c), unit(c).tier)}`, {v: i, cls: 'pickcard g-'+unit(c).group}))}</div>`, {cls: 'mid'})
  on('swap', i => { unpop(); if (squad.plan.captain === squad.plan.team[i]) squad.plan.captain = null; squad.plan.team[i] = code; squad.touch() })
}
on('warAt', n => { if (timer) save(); at = n; draw() })
on('warChap', d => { if (timer) save(); const ch = Math.floor(at/10)+d; at = Math.min(ch*10+9, Math.max(ch*10, Math.min(app.S.level, app.R.stages.length-1))); draw() })

async function fight(n, practice){
  const S = app.S, tale = !practice && !S.scenes.includes(n+'-3'), r = await issue('fight', practice ? 'practice' : null, {plan: {...squad.plan, stage: n}}), a = r.battle, ep = await scene(n)
  const next = a.win && !r.practice && n+1 < chapters()*10 && n+1 <= app.S.level
  await play(a, {title: `${stageNo(n)} ${app.R.stages[n].title}`, reward: r.reward, story: tale && ep ? ep : null, before: tale && ep ? ep.before : [], after: tale && ep || a.win && r.reward && ep ? (a.win ? ep.win : ep.loss) : [],
    note: practice ? '연습 전투 · '+a.objective : a.objective, closed: () => { if (host?.isConnected && squad) draw() },
    acts: next ? button('warNext', '다음 전투', {v: n+1, cls: 'green'}) : !a.win ? button('warRetry', '다시 도전', {v: [n, r.practice], cls: 'green'}) : ''})
}
on('warGo', kind => { clearTimeout(timer); timer = 0; return fight(at, kind === 'practice') })
on('warNext', n => { at = n; unpop() })
on('warRetry', async ([n, practice]) => { unpop(); await fight(n, practice) })
on('camp', async () => {
  clearTimeout(timer); timer = 0
  const r = await issue('camp', null, {plan: squad ? {...squad.plan, stage: at} : planOf(app.S)})
  await play(r.battle, {note: '산채의 도적을 몰아내요', closed: () => { if (host?.isConnected && squad) draw() }})
})
on('aid', () => {
  const S = app.S, list = app.cities
  pop('지원군', html`<p>친구가 보내 둔 대표 장수를 하루 한 번, 아직 이기지 못한 전투에 부를 수 있어요. 데려간 병사의 ${'4~8'}%쯤이 더 따라와요.</p><div class="rows">${list.length ? list.map(c => button('invite', html`${face(c.envoy)}<b>${unit(c.envoy).name}</b><small>${c.name}</small>`, {v: c.id === S.guest ? null : c.id, cls: 'line', pressed: c.id === S.guest})) : html`<p class="empty">지원군을 보내 준 친구가 아직 없어요. 천하도에서 친구를 맺어 보세요.</p>`}</div>
    <div class="split"><small>내가 친구에게 보낼 장수: <b>${S.envoy ? unit(S.envoy).name : '없음'}</b></small>${button('envoy', '바꾸기', {cls: 'soft'})}</div>`, {cls: 'mid'})
})
on('invite', async id => { await issue('invite', id); unpop(); draw() })
on('envoy', async () => { const {pick} = await import('./officers.js'); pick({title: '친구에게 보낼 장수', note: '통솔이 높을수록 더 많은 병사가 따라가요.', codes: app.S.owned, sort: 'lead', now: app.S.envoy, clear: app.S.envoy ? '보내지 않기' : '', done: async c => { await issue('envoy', c); toast('친구들이 이 장수를 부를 수 있어요.') }}) })

// ── 지난 전투 ──
const KIND = {fight: '전역', camp: '산채', raid: '연합 토벌', side: '의뢰', gate: '관문'}
screen('logs', {title: '전투 기록', open(el){
  const logs = app.S.logs
  put(el, logs.length ? html`<ul class="logs">${logs.map(a => html`<li class="${a.win || a.score !== undefined ? 'won' : 'lost'}"><b class="r">${a.score ?? (a.win ? '승' : '패')}</b><div><b>${KIND[a.op] || ''} ${a.stage !== undefined ? stageNo(a.stage)+' ' : ''}${a.title}</b><small>${a.ids.slice(0, a.kind === 'duel' ? 1 : 3).map(c => unit(c).name).join(', ')} 대 ${a.ids.slice(a.kind === 'duel' ? 1 : 3).map(c => unit(c).name).join(', ')} · ${a.t}초</small></div>${button('replay', html`${icon('play')}다시 보기`, {v: a.id, cls: 'soft'})}</li>`)}</ul>` : html`<p class="empty">아직 치른 전투가 없어요. ${button('go', '전역으로', {v: 'war', cls: 'gold'})}</p>`)
}})
on('replay', id => rerun(async () => { const r = await issue('replay', id), log = app.S.logs.find(a => a.id === id); return log ? {...log, rec: r.rec} : {title: r.rec.place, win: r.rec.win, ids: r.rec.units.map(u => u.code), left: r.rec.units.map(() => 0), men: r.rec.units.map(() => 1), types: r.rec.units.map(() => 0), kind: 'war', rec: r.rec, final: true} }))
