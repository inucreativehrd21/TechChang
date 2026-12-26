// 결투장: 다른 성주가 세워 둔 수비대에 도전하는 사다리예요. 삼영전은 장수 셋이 함께, 대장전은 한 명씩 이어 싸워요. 셈은 서버(samguk_arena.py)가 해요.
import {ago, app, bar, button, face, html, go, icon, num, on, put, screen, sfx, stars, toast, unit, world} from './core.js'
import {place, play} from './battle.js'
import {prepare, styleToday} from './squad.js'

const TELL = ['병사 없이 장수 셋이 한꺼번에 싸워요. 병과 조합과 전술이 맞물릴수록 강해져요.', '한 명씩 나와 겨루고, 이긴 장수가 남은 체력으로 다음 상대를 맞아요. 나서는 차례가 중요해요.']
const KIND = ['melee', 'relay'], signed = n => (n > 0 ? '+' : '')+n
let A = null, mode = 0, host = null

async function send(action, more = {}){
  const r = await world(action, more)
  A = r
  if (host?.isConnected) draw()
  return r
}
screen('arena', {title: '결투장', async open(el){ host = el; await send('arena') }, close(){ host = null }})
on('league2', n => { mode = n; draw() })

const next = text => new Date(Date.parse(text)+864e5).toISOString().slice(0, 10)
const day = text => { const [, m, d] = text.split('-').map(Number); return `${m}월 ${d}일` }
const trio = (team, up) => html`<span class="trio3">${team.map((c, i) => html`<span class="g-${unit(c).group}">${face(c)}${up ? stars(up[i], unit(c).tier) : ''}</span>`)}</span>`
function draw(){
  const B = A.modes[mode], S = A.season, pre = S.key === 'pre', month = +S.key.slice(5), d = B.defense
  put(host, html`<div class="tools"><div class="tabs">${A.modes.map(m => button('league2', m.name, {v: m.mode, pressed: m.mode === mode}))}</div><p class="note">${TELL[mode]}</p></div>
    <section class="scene ring"><img src="${place(d?.map || 'hulao')}" alt=""><div class="shade"><small>${pre ? '프리시즌' : `${month}월 시즌 · ${day(S.last)}까지`}</small><h2>${num(B.rating)}<em>점</em></h2><p>${B.rank ? `${B.rank}위 · ` : ''}${B.wins}승 ${B.losses}패 · 오늘 남은 도전 ${B.left}번</p></div>
      <div class="goal"><b>${pre ? `${day(next(S.last))}에 시즌 1이 열려요` : S.paid ? html`${icon('check')}이번 시즌 보상을 받았어요` : `시즌 보상까지 ${Math.max(0, S.goal-S.games)}판`}</b>${pre ? html`<small>그날 모두 ${num(A.start)}점에서 다시 시작해요. 지금 점수와 전적은 연습이에요.</small>` :
        html`${bar(S.games/S.goal)}<small>두 결투장을 더해 ${S.goal}판을 채우면 영웅패 ${S.reward.heroes}장과 초빙서 ${S.reward.scrolls}장. 지금 ${S.games}판</small>`}</div></section>
    <div class="ladder"><section>
      <div class="mine sheetbox${d ? '' : ' none'}">${d ? html`${trio(d.team)}<div><b>내 수비대</b><small>${app.R.places[d.map].name}에서 도전을 받아요</small></div>${button('arenaPost', '바꾸기', {cls: 'soft'})}` : html`<div><b>먼저 수비대를 세워 주세요</b><small>수비대를 세우면 도전도 하고 도전도 받아요.</small></div>${button('arenaPost', html`${icon('shield')}수비대 세우기`, {cls: 'gold'})}`}</div>
      <h3>도전할 상대 <span>점수가 가까운 순서</span></h3>
      <ul class="rivals">${B.rivals.map(r => html`<li>${trio(r.team, r.stars)}<div><b>${r.name}</b><small>${num(r.rating)}점 · ${app.R.places[r.map].name}</small></div><small class="stake"><b>이기면 ${signed(r.gain)}</b>지면 ${signed(r.risk)}</small>${button('challenge', r.done ? '오늘 겨뤘어요' : '도전', {v: r.id, cls: r.done ? 'soft' : 'green', off: r.done || !B.left || !d})}</li>`)}</ul>
      ${B.left ? '' : html`<p class="note">오늘의 도전을 모두 썼어요. 오전 6시에 다시 채워져요.</p>`}</section>
    <aside><section class="sheetbox"><h3>순위표</h3>${B.top.length ? html`<ol class="ranks">${B.top.map((t, i) => html`<li class="${t.me ? 'me' : ''}"><b>${i+1}</b><span>${t.name}</span><small>${t.wins}승 ${t.losses}패</small><strong>${num(t.rating)}</strong></li>`)}</ol>` : html`<p class="note">아직 수비대를 세운 성이 없어요.</p>`}</section>
      <section class="sheetbox"><h3>최근 결투</h3>${B.log.length ? html`<ul class="bouts">${B.log.map(m => html`<li class="${m.won ? 'won' : 'lost'}"><b>${m.won ? '승' : '패'}</b><div><span>${m.name}</span><small>${m.defend ? '도전을 받음' : '도전함'} · ${ago(m.time)}</small></div><strong>${signed(m.delta)}</strong>${m.kept ? button('arenaWatch', icon('play'), {v: m.id, cls: 'soft', title: `${m.name} 전투 보기`}) : ''}</li>`)}</ul>` : html`<p class="note">겨룬 기록이 여기에 남아요.</p>`}</section></aside></div>`)
}
// 결투장에서 쓰던 편성이 있으면 그것부터, 없으면 전역 편성으로 시작해요.
function lineup(guard){
  const d = A.modes[mode].defense, S = app.S, team = d?.team || [...S.team]
  return structuredClone({team, ...(mode ? {t: d?.t || [0, 1, 2]} : {t: d?.t ?? S.t, captain: d ? d.captain : null}), ...(guard ? {map: d?.map || Object.keys(app.R.places)[0]} : {})})
}
on('arenaPost', () => {
  if (app.S.level < 3) return toast('전역 1-3을 이기면 결투장에 나설 수 있어요.')
  const B = A.modes[mode]
  prepare({title: `${B.name} 수비대`, back: 'arena', kind: KIND[mode], guard: true, plan: lineup(true), label: html`${icon('shield')}${B.defense ? '이대로 바꾸기' : '수비대 세우기'}`,
    note: '이 편성이 다른 성주의 도전을 받아요. 장수가 자라면 수비대도 함께 강해져요.',
    run: async plan => { await send('arenaStation', {mode, version: B.version, plan}); sfx('sweep', .25); toast('결투장에 수비대를 세웠어요.'); go('arena') }})
})
on('challenge', id => {
  const B = A.modes[mode], r = B.rivals.find(x => x.id === id), nonce = crypto.randomUUID()
  prepare({title: B.name, back: 'arena', kind: KIND[mode], plan: lineup(false), style: mode ? null : styleToday(), map: r.map, small: app.R.places[r.map].name, head: r.name, text: `${num(r.rating)}점`, foes: {team: r.team, stars: r.stars},
    note: html`이기면 <b>${signed(r.gain)}점</b>, 지면 <b>${signed(r.risk)}점</b>. 오늘 남은 도전 ${B.left}번`, label: html`${icon('arena')}도전`,
    run: async plan => { const s = await send('arenaAttack', {mode, target: id, version: r.version, nonce, plan}); await play(s.battle, {title: `${r.name} 도전`, closed: () => go('arena')}) }})
})
on('arenaWatch', async id => { const r = await send('arenaWatch', {id}); await play(r.battle, {title: r.battle.title}) })
