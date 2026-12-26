// 편성판: 장수 셋, 병종과 병사 나누기, 전술, 대표 장수. 전역·공성·수비·결투장이 함께 써요.
import {$, $$, app, button, face, go, html, icon, issue, num, on, pop, put, screen, sprite, starOf, stars, toast, unit, unpop} from './core.js'
import {armyNow, sendCap} from './estate.js'
import {CLASS, pairList, pick} from './officers.js'
import {TACTIC, TYPE, place} from './battle.js'

const {min, max, floor, ceil, round} = Math, clamp = (v, a, b) => max(a, min(b, v))
// 서버(samguk_campaign_battle.spread)와 같은 나누기: 백 명씩, 남는 몫은 앞에서부터
export function spread(total, shares){
  const sum = shares.reduce((a, b) => a+b), men = shares.map(x => floor(total*x/sum/100+1e-9)*100)
  for (let i = 0, rest = floor(total/100)-men.reduce((a, b) => a+b)/100; i < rest; i++) men[i%men.length] += 100
  return men
}
// 한 장수는 전체의 6분의 1에서 절반까지 맡아요. i 번째를 v 로 맞추고 나머지 둘이 지금 비율대로 나눠 가져요.
export function share(total, men, i, v){
  const lo = max(100, ceil((total-500)/600)*100), hi = floor((total+100)/200)*100, out = [...men], [a, b] = [0, 1, 2].filter(k => k !== i)
  out[i] = clamp(round(v/100)*100, max(lo, total-2*hi), min(hi, total-2*lo))
  const rest = total-out[i]
  out[a] = clamp(round(rest*men[a]/(men[a]+men[b] || 1)/100)*100, max(lo, rest-hi), min(hi, rest-lo))
  out[b] = rest-out[a]
  return out
}
export const total = plan => plan.men.reduce((a, b) => a+b)
export const autoChief = (team, style) => { const w = app.R.weights[style], sum = c => { const g = unit(c); return w[0]*g.war+w[1]*g.lead+w[2]*g.intl }; return team.reduce((a, b) => sum(b) > sum(a) ? b : a) }

let live = null
export class Squad {
  // kind: 'war' 병사를 거느린 셋, 'melee' 장수 셋, 'relay' 차례로 나서는 셋. guard 면 전장도 골라요.
  constructor(host, {kind = 'war', plan, cap = 0, foe = null, style = null, guard = false, change = () => {}}){
    Object.assign(this, {host, kind, plan: structuredClone(plan), cap, foe, style, guard, change})
    live = this
    if (kind === 'war') this.size(guard ? cap : min(cap, total(this.plan)))
    this.draw()
  }
  size(n){ const p = this.plan, men = spread(clamp(floor(n/100)*100, 300, this.cap), p.men); p.men = share(men.reduce((a, b) => a+b), men, 0, men[0]) }
  touch(){ live = this; this.draw(); this.change(this.plan) }
  draw(){
    const p = this.plan, war = this.kind === 'war', relay = this.kind === 'relay', chief = p.captain || (relay ? null : this.style === null ? null : autoChief(p.team, this.style)), sum = war && total(p)
    const seg = (name, names, now, v, cls = '') => html`<span class="seg ${cls}">${names.map((t, i) => button(name, t, {v: v === undefined ? i : [v, i], pressed: i === now}))}</span>`
    put(this.host, html`<div class="mates">${p.team.map((c, i) => html`<div class="mate g-${unit(c).group}"><div class="frame">
        <button type="button" class="pose" data-do="sqPick" data-v="${i}" aria-label="${unit(c).name} 바꾸기">${relay ? html`<em class="turn">${i+1}</em>` : ''}${sprite(c, 1.35)}<span class="name">${unit(c).name}</span>${stars(starOf(c), unit(c).tier)}<span class="cls">${CLASS[unit(c).troop]}</span></button>${
          relay ? i < 2 ? button('sqSwap', icon('right'), {v: i, title: '다음 차례와 바꾸기', cls: 'swap'}) : '' : button('sqChief', html`${icon('flag')}대표${!p.captain && c === chief ? ' 예정' : ''}`, {v: c, pressed: p.captain === c, cls: 'chief'+(c === chief ? ' on' : '')})}</div>
        ${war ? html`${seg('sqType', ['창', '방패', '궁'], p.types[i], i, 'kinds')}<label class="men"><b>${num(p.men[i])}명</b><input type="range" min="${max(100, ceil((sum-500)/600)*100)}" max="${floor((sum+100)/200)*100}" step="100" value="${p.men[i]}" data-men="${i}" aria-label="${unit(c).name}의 병사"></label>` : ''}
        ${relay ? seg('sqTact', TACTIC, p.t[i], i, 'kinds') : ''}
      </div>`)}</div>
      ${war && this.guard ? html`<div class="total guard"><b>수비 병력</b><small>${num(this.cap)}명이 늘 지켜요. 본채 단계로 정해지고 병영의 병사를 쓰지 않아요.</small></div>` : war ? html`<div class="total"><b>출전 병력</b><input type="range" min="300" max="${max(300, this.cap)}" step="100" value="${sum}" data-total aria-label="출전 병력"><output>${num(sum)} / ${num(this.cap)}명</output>${button('sqMax', '모두', {cls: 'soft', off: sum >= this.cap})}${this.foe ? button('sqTip', '추천대로', {cls: 'soft'}) : ''}</div>` : ''}
      ${relay ? '' : html`<div class="tact"><b>전술</b>${seg('sqTact', TACTIC, p.t)}<small>${this.hint()}</small>${war && !this.guard ? button('sqKeep', '저장한 편성', {cls: 'soft'}) : ''}</div>`}
      ${this.style !== null && !relay ? html`<p class="note">오늘의 겨루기는 ${app.R.styles[this.style]}. ${this.weigh()} 높은 대표가 개전 일합에서 유리해요.</p>` : ''}
      ${this.guard ? html`<div class="ground"><img src="${place(p.map)}" alt=""><div><b>지킬 전장 · ${app.R.places[p.map].name}</b><small>${app.R.places[p.map].text}</small></div>${button('sqPlace', '전장 바꾸기', {cls: 'soft'})}</div>` : ''}
      <ul class="pairs mini">${pairList(p.team.map(c => unit(c).troop))}${new Set(p.team.map(c => unit(c).troop)).size < 2 ? html`<li><small>병과가 다른 장수를 함께 내보내면 조합 효과를 받아요.</small></li>` : ''}</ul>`)
    for (const el of $$('[data-men]', this.host)) { el.oninput = () => this.pour(+el.dataset.men, +el.value); el.onchange = () => this.touch() }
    const all = $('[data-total]', this.host)
    if (all) { all.oninput = () => { this.size(+all.value); this.count() }; all.onchange = () => this.touch() }
  }
  pour(i, v){ this.plan.men = share(total(this.plan), this.plan.men, i, v); this.count(i) }
  // 끄는 동안에는 숫자와 막대만 고쳐서 손에서 놓치지 않게 해요.
  count(held){
    const men = this.plan.men, sum = total(this.plan)
    for (const el of $$('[data-men]', this.host)) { const i = +el.dataset.men; el.min = max(100, ceil((sum-500)/600)*100); el.max = floor((sum+100)/200)*100; if (i !== held) el.value = men[i]; $('b', el.parentNode).textContent = num(men[i])+'명' }
    if (!this.guard) $('output', this.host).textContent = `${num(sum)} / ${num(this.cap)}명`
  }
  weigh(){ const w = app.R.weights[this.style], names = ['무력', '통솔', '지력'], order = [0, 1, 2].sort((a, b) => w[b]-w[a]); return `${names[order[0]]}${w[order[1]] > w[order[0]]*.45 ? `과 ${names[order[1]]}이` : '이'}` }
  hint(){
    const t = this.plan.t, foe = this.foe?.t
    if (foe === undefined || foe < 0) return ['돌파는 교란에 앞서요.', '교란은 수비에 앞서요.', '수비는 돌파에 앞서요.'][t]
    return (t+1)%3 === foe ? `상대는 ${TACTIC[foe]}. 우리 전술이 앞서요.` : t === foe ? `상대도 ${TACTIC[foe]}. 서로 비겨요.` : `상대는 ${TACTIC[foe]}. 우리 전술이 밀려요.`
  }
}
on('sqPick', i => {
  const me = live, p = me.plan
  pick({title: '장수 바꾸기', codes: app.S.owned.filter(c => p.team[i] === c || !p.team.includes(c)), now: p.team[i], done: c => { if (p.captain === p.team[i]) p.captain = null; p.team[i] = c; me.touch() }})
})
on('sqType', ([i, t]) => { live.plan.types[i] = t; live.touch() })
on('sqTact', v => { if (Array.isArray(v)) live.plan.t[v[0]] = v[1]; else live.plan.t = v; live.touch() })
on('sqChief', c => { live.plan.captain = live.plan.captain === c ? null : c; live.touch() })
on('sqSwap', i => { for (const list of [live.plan.team, live.plan.t]) [list[i], list[i+1]] = [list[i+1], list[i]]; live.touch() })
on('sqMax', () => { live.size(live.cap); live.touch() })
on('sqTip', async () => {
  const me = live, r = await issue('suggest', {team: me.plan.team, types: me.foe.types, men: me.foe.men, total: total(me.plan)})
  Object.assign(me.plan, r)
  me.touch()
  toast('상대 병종에 맞춰 나눴어요.')
})
on('sqPlace', () => {
  const me = live
  pop('전장 고르기', html`<div class="grounds">${Object.entries(app.R.places).map(([k, p]) => button('sqGround', html`<img src="${place(k)}" alt="" loading="lazy"><b>${p.name}</b><small>${p.text}</small>`, {v: k, pressed: k === me.plan.map}))}</div>`, {cls: 'wide'})
  on('sqGround', k => { unpop(); me.plan.map = k; me.touch() })
})

// ── 저장해 둔 편성 ── 세 칸에 담아 두고 바꿔 써요.
on('sqKeep', () => {
  const me = live, row = n => {
    const p = app.S.presets[n]
    return html`<li><b>${n+1}</b><div class="faces">${p ? p.team.map(c => face(c)) : html`<small>비어 있어요</small>`}</div>${p ? button('sqLoad', '부르기', {v: n, cls: 'gold'}) : ''}${button('sqSave', '지금 편성 담기', {v: n, cls: 'soft'})}</li>`
  }
  pop('저장한 편성', html`<ol class="keeps">${[0, 1, 2].map(row)}</ol>`, {cls: 'mid'})
  on('sqLoad', n => { const p = structuredClone(app.S.presets[n]); Object.assign(me.plan, p); me.size(min(me.cap, total(p))); unpop(); me.touch() })
  on('sqSave', async n => { const {team, types, men, t, captain} = me.plan; await issue('savePreset', n, {plan: {team, types, men, t, captain}}); unpop(); toast(`${n+1}번 칸에 담았어요.`) })
})

// ── 편성 화면 ── 전역 밖에서 편성할 때(출정, 수비대, 결투장) 열어요.
// job: title, back, kind·plan·cap·foe·style·guard(Squad 와 같아요), map·small·head·text·foes(장면), note, extra, label, army(병사를 쓰는지), run(plan)
let job = null
const muster = {title: '편성', back: 'world', cls: 'warroom', open(el){
  if (!job) return go('world')
  const j = job
  put(el, html`<section class="field muster">${j.map ? html`<div class="scene"><img src="${place(j.map)}" alt=""><div class="shade"><small>${j.small}</small><h2>${j.head}</h2>${j.text ? html`<p>${icon('flag')}${j.text}</p>` : ''}</div>${j.foes ? html`<ul class="foes">${j.foes.team.map((c, i) => html`<li class="g-${unit(c).group}${c === j.foes.captain ? ' chief' : ''}">${face(c)}<b>${unit(c).name}</b>${j.foes.stars ? stars(j.foes.stars[i], unit(c).tier) : ''}${j.foes.types ? html`<small>${TYPE[j.foes.types[i]]} ${num(j.foes.men[i])}</small>` : ''}</li>`)}</ul>` : ''}</div>` : ''}
    <div class="squad"></div><div class="gofight"><p>${j.note}</p>${j.extra || ''}${button('musterGo', '', {cls: 'gold go'})}</div></section>`)
  j.squad = new Squad($('.squad', el), {...j, change: ready})
  ready()
}, close(){ job = null }, update(){ if (job?.squad) ready() }}
screen('muster', muster)
function ready(){
  const el = $('[data-do=musterGo]'), short = job.army && total(job.squad.plan) > armyNow()
  if (!el) return
  el.disabled = short
  put(el, short ? '병사가 모자라요' : job.label)
}
export function prepare(next){
  job = next
  muster.title = next.title
  muster.back = next.back || 'world'
  go('muster')
}
on('musterGo', () => job.run(structuredClone(job.squad.plan)))
// 전역에서 쓰던 편성에서 필요한 것만 골라 와요.
export const warPlan = () => { const {team, types, men, t, captain} = app.S; return structuredClone({team, types, men, t, captain}) }
export const warCap = sendCap
// 오늘의 겨루기 번호. 서버의 day.toordinal() % 4 와 같아요.
export const styleToday = () => (Date.parse(app.S.day)/864e5+719163)%4
