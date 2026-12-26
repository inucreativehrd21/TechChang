// 장수: 카드로 넘겨 보고, 키우고(승급·한계돌파), 기술을 확인해요. 다른 화면이 장수를 고를 때도 여기 있는 고르기 창을 써요.
import {$, $$, app, bar, button, face, go, GROUP, groupName, growth, html, icon, issue, limitOf, mine, NEED, num, numbers, on, passiveOf, pop, put, screen, sfx, sprite, starOf, stars, strength, toast, unit, unpop} from './core.js'

const ART = {
  slash: 'M4 20C14 18 20 10 20 3 13 5 6 11 4 20z', multi: 'M12 3a9 9 0 1 1-8 5M12 7a5 5 0 1 1-4 3', charge: 'M3 12h13M11 6l7 6-7 6M3 7h5M3 17h5', thrust: 'M3 21L17 7M14 4h6v6z',
  daggers: 'M4 21l7-7M4 12l6-6M13 20l8-8M8 4l4 4M18 10l4 4M9 12l4 4', wave: 'M2 9q4-5 8 0t8 0 4-2M2 16q4-5 8 0t8 0 4-2', volley: 'M5 3v14l-2-3M5 17l2-3M12 7v14l-2-3M12 21l2-3M19 3v14l-2-3M19 17l2-3',
  snipe: 'M5 3q9 9 0 18M5 3v18M5 12h15M16 9l4 3-4 3', fire: 'M12 2q6 6 5 12a5 5 0 0 1-10 0q0-3 2-5 0 3 2 3 2-4 1-10z', bolt: 'M13 2L5 14h6l-1 8 9-13h-6z', siege: 'M3 21h18M5 21V10h4v3h6v-3h4v11M12 3v6M9 6l3 3 3-3',
  ambush: 'M3 19h18M4 19l3-9 3 9 2-9 3 9 2-9 3 9', bagua: 'M8 2h8l6 6v8l-6 6H8l-6-6V8zM8 9h8M8 12h3M13 12h3M8 15h8', roar: 'M4 9v6h4l5 4V5L8 9zM16 8q3 4 0 8M19 5q5 7 0 14', moon: 'M19 15A8 8 0 1 1 10 4a7 7 0 0 0 9 11z',
  poison: 'M12 2q7 9 7 13a7 7 0 0 1-14 0q0-4 7-13zM9.500 14v.1M14.500 14v.1M10 18h4', wall: 'M3 5h18v14H3zM3 10h18M3 14.500h18M9 5v5M15 10v4.500M9 14.500V19', shields: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM12 7v10M8 11h8',
  supply: 'M5 9h14l1 11H4zM8 9q0-5 4-5t4 5M9 14h6', bloom: 'M12 10q-4-7 0-8 4 1 0 8zM12 14q-4 7 0 8 4-1 0-8zM10 12q-7-4-8 0 1 4 8 0zM14 12q7-4 8 0-1 4-8 0z', talisman: 'M7 2h10v20l-5-4-5 4zM10 7h4M12 7v7M10 11h4',
}
const BRANCH = {정면: 'front', 설치: 'lay', 교란: 'vex', 지원: 'aid'}, CLASS = ['돌', '기', '수', '책', '방', '궁']
const CLASSNAME = n => app.R.growth.classes[n]
const artOf = g => { const [branch, text] = app.R.arts[g.mk]; return {name: g.artName, branch, text, cls: BRANCH[branch]} }
const seal = (cls, body, label) => html`<span class="seal ${cls}" title="${label}" role="img" aria-label="${label}">${body}</span>`
const pict = mk => html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ART[mk]}"/></svg>`
const limitText = (g, n) => { const [label, step, unit_] = app.R.growth.limit[g.troop]; return `${label} ${step > 0 ? '+' : ''}${(step*n).toFixed(1).replace(/\.0$/, '')}${unit_}` }
export const cardsLeft = code => app.S.cards[code] || 0
export const canLimit = code => limitOf(code) < app.R.growth.limitMax && cardsLeft(code) > limitOf(code)

// 카드에 늘 같은 순서로 놓이는 다섯 칸: 고유 기술, 패시브, 일기토 기술, 한계돌파, 병과
export function icons(code){
  const g = unit(code), art = artOf(g), p = passiveOf(code), gear = app.S.duelGear?.[code], n = limitOf(code)
  return html`<div class="seals">${seal(art.cls, pict(g.mk), `고유 기술 ${art.name}. ${art.text}`)}${
    p ? seal('pas', html`<b lang="zh-Hant">${p[2][0]}</b>`, `패시브 ${p[0]}. ${p[1]}`) : seal('none', '', '패시브는 3성부터 익혀요')}${
    gear ? seal('duel', html`<b>${gear[0]}</b>`, `일기토 기술 ${gear}. ${app.R.duelSkills[gear]}`) : seal('none', '', '익힌 일기토 기술이 없어요')}${
    n ? seal('limit', html`<b>${n}</b>`, `${n}돌파. ${limitText(g, n)}`) : seal('none', '', '아직 돌파하지 않았어요')}${
    seal('class', html`<b>${CLASS[g.troop]}</b>`, `${CLASSNAME(g.troop)} 병과`)}</div>`
}
export function nums(code, over){
  const n = numbers(code, over)
  return html`<dl class="nums"><div><dt>공격</dt><dd>${num(n.atk)}</dd></div><div><dt>기술</dt><dd>${num(n.art)}</dd></div><div><dt>체력</dt><dd>${num(n.hp)}</dd></div><div><dt>통솔</dt><dd>${n.lead}</dd></div></dl>`
}
const duty = code => app.S.team.includes(code) ? '출전' : app.S.estate.yard.some(s => s?.c === code) ? '훈련' : app.S.estate.gov.includes(code) ? '벼슬' : ''

// ── 카드 넘겨 보기 ──
const view = {tab: 'all', group: '', sort: 'power', page: 0, q: ''}
const SORT = {power: ['전력 높은 순', (a, b) => strength(b)-strength(a)], star: ['성급 높은 순', (a, b) => starOf(b)-starOf(a) || strength(b)-strength(a)], limit: ['돌파 높은 순', (a, b) => limitOf(b)-limitOf(a) || strength(b)-strength(a)],
  recent: ['최근 영입 순', (a, b) => app.S.owned.indexOf(b)-app.S.owned.indexOf(a)], name: ['이름 순', (a, b) => unit(a).name.localeCompare(unit(b).name, 'ko')]}
const TABS = {all: ['전체', () => true], duty: ['맡은 일 있음', c => duty(c)], ready: ['승급·돌파 가능', c => growth(c).ready || canLimit(c)]}
const cols = () => innerWidth < 760 ? 2 : innerWidth < 1080 ? 3 : 4, per = () => cols()*(innerWidth < 760 ? 4 : 1)
function chosen(){
  const all = app.S.owned.filter(c => (!view.group || unit(c).group === view.group) && (!view.q || unit(c).name.includes(view.q)))
  return all.filter(TABS[view.tab][1]).sort(SORT[view.sort][1])
}
export function card(code){
  const g = unit(code), up = growth(code), job = duty(code)
  const act = up.ready ? button('promote', `${up.star+1}성으로 승급`, {v: code, cls: 'gold wide'}) : canLimit(code) ? button('limit', `${limitOf(code)+1}돌파 하기`, {v: code, cls: 'gold wide'}) : button('officer', '자세히 보기', {v: code, cls: 'green wide'})
  return html`<article class="card g-${g.group} t${g.tier}"><button type="button" class="pose" data-do="officer" data-v="${code}" aria-label="${g.name} 자세히 보기">
    <span class="name">${g.name}</span>${stars(up.star, g.tier)}${job ? html`<span class="duty">${job}</span>` : ''}${sprite(code, 2)}</button>
    <div class="lv"><b>${up.top ? '완성' : `Lv.${up.level}`}</b>${bar(up.part, up.ready ? 'full' : '')}</div>${icons(code)}${nums(code)}${act}</article>`
}
function list(root){
  const rows = chosen(), n = per(), pages = Math.max(1, Math.ceil(rows.length/n))
  view.page = Math.min(view.page, pages-1)
  put($('.deck', root), rows.length ? rows.slice(view.page*n, view.page*n+n).map(card) : html`<p class="empty">${view.tab === 'ready' ? '지금 승급하거나 돌파할 수 있는 장수가 없어요. 훈련장에 맡기거나 전투에 데려가면 경험치가 쌓여요.' : '찾는 장수가 없어요.'}</p>`)
  $('.deck', root).style.setProperty('--n', cols())
  put($('.pager', root), html`${button('page', icon('left'), {v: -1, off: !view.page, title: '앞 장'})}<b>${view.page+1} / ${pages}</b>${button('page', icon('right'), {v: 1, off: view.page >= pages-1, title: '다음 장'})}`)
}
let root = null
screen('officers', {title: '장수', cls: 'deckwall', open(el){
  root = el
  const ready = app.S.owned.filter(TABS.ready[1]).length
  put(el, html`<div class="tools"><div class="tabs">${Object.entries(TABS).map(([k, [name]]) => button('cards', html`${name}${k === 'ready' && ready ? html`<em>${ready}</em>` : k === 'all' ? html`<em>${app.S.owned.length}</em>` : ''}`, {v: k, pressed: view.tab === k}))}</div>
    <select data-set="group" aria-label="세력">${[['', '모든 세력'], ...Object.entries(GROUP)].map(([v, t]) => html`<option value="${v}"${v === view.group ? html` selected` : ''}>${t}</option>`)}</select>
    <select data-set="sort" aria-label="정렬">${Object.entries(SORT).map(([v, [t]]) => html`<option value="${v}"${v === view.sort ? html` selected` : ''}>${t}</option>`)}</select>
    <input type="search" data-set="q" placeholder="이름 찾기" value="${view.q}" aria-label="이름 찾기" maxlength="8">${button('go', html`${icon('inn')}영입`, {v: 'inn', cls: 'soft'})}${button('go', html`${icon('book')}도감`, {v: 'codex', cls: 'soft'})}</div>
    <div class="deck"></div><div class="pager"></div>`)
  for (const input of $$('[data-set]', el)) input.oninput = () => { view[input.dataset.set] = input.value.trim(); view.page = 0; list(el) }
  list(el)
}, close(){ root = null }, update(el){ list(el) }, resize(el){ list(el) }})
on('cards', tab => { view.tab = tab; view.page = 0; screenOpen() })
on('page', step => { view.page += step; list(root); root.scrollTop = 0 })
const screenOpen = () => dispatchEvent(new Event('rl:route'))

// ── 자세히 ──
const FIGHT = {무력: 'war', 지력: 'intl', 정치: 'pol'}
export function detail(code){
  const g = unit(code), have = mine(code), up = have ? growth(code) : {star: g.tier || 1, part: 0, level: 0, exp: 0}, art = artOf(g), p = passiveOf(code) || (g.tier ? app.R.kinds[g.skill] : null), known = passiveOf(code), n = have ? limitOf(code) : 0, cards = have ? cardsLeft(code) : 0
  const book = app.S.duelBook?.[code] || [], gear = app.S.duelGear?.[code], left = Object.keys(app.R.duelSkills).length-book.length
  const body = pop(g.name, html`<div class="sheet g-${g.group}"><div class="stagebox"><div class="pose big">${sprite(code, 3)}</div><div class="demo" hidden></div>${button('demo', html`${icon('play')}기술 보기`, {v: code, cls: 'soft wide'})}
      <p class="about">${g.hanja ? html`<span lang="zh-Hant">${g.hanja}</span> · ` : ''}${groupName(g.group)}</p>${g.note ? html`<p class="note">${g.note}</p>` : ''}</div>
    <div class="facts">
      <section><h3>${stars(up.star, g.tier)}<span>${have ? up.top ? '더 오를 곳이 없어요' : `Lv.${up.level}` : '아직 만나지 못한 장수예요'}</span></h3>
        ${have && !up.top ? html`${bar(up.part, up.ready ? 'full' : '')}<div class="split"><small>경험치 ${num(up.exp)} / ${num(up.need)}</small>${up.ready ? button('promote', `${up.star+1}성으로 승급`, {v: code, cls: 'gold'}) : button('go', '훈련장으로', {v: 'home', cls: 'soft'})}</div>` : ''}
        ${nums(code)}<dl class="base">${Object.entries(FIGHT).map(([t, k]) => html`<div><dt>${t}</dt><dd>${g[k]}</dd></div>`)}</dl></section>
      <section class="art">${seal(art.cls, pict(g.mk), art.branch)}<div><h4>${art.name} <em>${art.branch}</em></h4><p>${art.text}</p></div></section>
      ${p ? html`<section class="art${known ? '' : ' shut'}">${seal(known ? 'pas' : 'none', html`<b lang="zh-Hant">${p[2][0]}</b>`, '패시브')}<div><h4>${p[0]} <em>${known ? '패시브' : '3성에 익혀요'}</em></h4><p>${p[1]}</p></div></section>` : ''}
      <section class="art">${seal('class', html`<b>${CLASS[g.troop]}</b>`, '병과')}<div><h4>${CLASSNAME(g.troop)} 병과</h4><p>다른 병과와 함께 나서면 조합 효과를 받아요. ${button('pairs', '조합 보기', {v: g.troop, cls: 'link'})}</p></div></section>
      ${have ? html`<section><h3>한계돌파 <span>${n} / ${app.R.growth.limitMax}</span></h3><div class="pips">${Array.from({length: app.R.growth.limitMax}, (_, i) => html`<i class="${i < n ? 'on' : ''}"></i>`)}</div>
        <div class="split"><small>${n ? limitText(g, n) : `돌파마다 ${limitText(g, 1)}`}${n < 10 ? ` · 같은 장수 카드 ${cards} / ${n+1}장` : ''}</small>${n < 10 ? button('limit', `${n+1}돌파`, {v: code, cls: 'gold', off: !canLimit(code)}) : ''}</div></section>
      <section><h3>일기토 기술 <span>${book.length}개 익힘</span></h3>${book.length ? html`<div class="skills">${book.map(k => button('duelEquip', html`<b>${k}</b><small>${app.R.duelSkills[k]}</small>`, {v: [code, k === gear ? null : k], pressed: k === gear}))}</div>` : html`<p class="note">수련하면 무작위로 하나를 익혀요. 익힌 것 가운데 하나를 골라 지녀요.</p>`}
        ${left ? button('duelRoll', app.S.lessons ? `무료 수련권으로 수련 (${app.S.lessons}장)` : `수련하기 · 영입점 ${app.R.duelCost}`, {v: [code, book.length], cls: 'soft wide'}) : ''}</section>
      <div class="split">${button('field', app.S.team.includes(code) ? '출전하고 있어요' : '출전 편성에 넣기', {v: code, cls: 'green', off: app.S.team.includes(code)})}${app.S.owned.length ? button('showcase', app.S.display === code ? '대표 전시 내리기' : '성에 전시하기', {v: app.S.display === code ? null : code, cls: 'soft', off: g.tier < 3}) : ''}</div>` : ''}
    </div></div>`, {cls: 'wide', done: () => { player?.close(); player = null }})
  return body
}
let player = null
on('officer', detail)
on('demo', async (code, el) => {
  const box = el.closest('.stagebox'), g = unit(code)
  const [{Player, officer}, {sample}] = await Promise.all([import('../field/player.js'), import('../field/sample.js')]), r = await officer(app.assets.field, app.assets.v, g.rig || code)
  if (!box.isConnected) return
  const who = u => ({code: u.code, rig: u.rig, name: u.name, group: u.group, art: u.artName}), foe = unit(code === 'lubu' ? 'guanyu' : 'lubu')
  $('.pose', box).hidden = el.hidden = true
  el.closest('.sheet').classList.add('playing')
  const demo = $('.demo', box)
  demo.hidden = false
  if (!player) player = new Player(demo, {base: app.assets.field, v: app.assets.v, sound: sfx})
  await player.open(sample(who(g), who(foe), r.def.style))
})
on('promote', async code => {
  const before = numbers(code), r = await issue('promote', code), after = numbers(code)
  sfx('impact2', .25)
  pop('승급했어요', html`<div class="fanfare g-${unit(code).group}"><div class="pose big">${sprite(code, 3)}</div><h3>${unit(code).name}</h3>${stars(r.star, unit(code).tier)}<p>공격 ${num(before.atk)} → <b>${num(after.atk)}</b> · 체력 ${num(before.hp)} → <b>${num(after.hp)}</b></p>${r.star === app.R.growth.kindStar && !unit(code).passive ? html`<p>새 패시브 <b>${passiveOf(code)[0]}</b></p>` : ''}${button('officer', '자세히 보기', {v: code, cls: 'gold'})}</div>`, {cls: 'slim'})
})
on('limit', async code => { const r = await issue('limit', code); sfx('impact2', .25); toast(`${unit(code).name} ${r.limit}돌파! ${limitText(unit(code), r.limit)}`); if ($('#rl-pop').open) detail(code) })
on('duelRoll', async ([code, n]) => { const r = await issue('duelRoll', [code, n]); sfx('clash0', .25); toast(`새 기술 〈${r.skill}〉. ${app.R.duelSkills[r.skill]}`); detail(code) })
on('duelEquip', async v => { await issue('duelEquip', v); detail(v[0]) })
on('showcase', async code => { await issue('showcase', code); toast(code ? '구경 온 성주에게 이 장수를 보여 줘요.' : '전시를 내렸어요.'); unpop() })
on('field', code => { unpop(); go('war', {add: code}) })
export function pairList(kinds, focus){
  const have = new Set(kinds)
  return app.R.growth.pairs.filter(([a, b]) => focus === undefined ? have.has(a) && have.has(b) : a === focus || b === focus).map(([a, b, name, text]) => html`<li><span class="duo"><b>${CLASS[a]}</b><b>${CLASS[b]}</b></span><div><strong>${name}</strong><small>${text}</small></div></li>`)
}
on('pairs', kind => pop(`${CLASSNAME(kind)} 조합`, html`<p>다른 병과끼리 함께 나서면 셋 모두가 효과를 받아요. 세 병과가 모두 다르면 세 가지를 한꺼번에 받아요.</p><ul class="pairs">${pairList([], kind)}</ul>`, {cls: 'mid'}))

// ── 장수 고르기 창 ── done(코드) 를 한 번 불러요. clear 가 있으면 비우기(null)도 고를 수 있어요.
export function pick({title, note = '', codes, sort = 'power', now, clear = '', done}){
  const by = {power: c => strength(c), pol: c => unit(c).pol, near: c => { const g = growth(c); return g.star+g.part }}[sort] || (c => unit(c)[sort] || 0)
  const word = {power: c => `전력 ${num(strength(c))}`, pol: c => `정치 ${unit(c).pol}`, near: c => { const g = growth(c); return g.ready ? '승급 가능' : `Lv.${g.level}` }}[sort] || (c => '')
  const rows = [...codes].sort((a, b) => by(b)-by(a)), body = pop(title, html`${note ? html`<p class="note">${note}</p>` : ''}<div class="tools"><input type="search" placeholder="이름 찾기" aria-label="이름 찾기" maxlength="8">${clear ? button('picked', clear, {v: 'null', cls: 'soft'}) : ''}</div><div class="picks"></div>`, {cls: 'wide'})
  const draw = q => put($('.picks', body), rows.filter(c => !q || unit(c).name.includes(q)).slice(0, 60).map(c => button('picked', html`${face(c)}<b>${unit(c).name}</b>${stars(starOf(c), unit(c).tier)}<small>${word(c)}</small>${duty(c) ? html`<em>${duty(c)}</em>` : ''}`, {v: c, cls: 'pickcard g-'+unit(c).group, pressed: c === now})))
  $('input', body).oninput = e => draw(e.target.value.trim())
  draw('')
  on('picked', async code => { unpop(); await done(code) })
}
export {CLASS, artOf, limitText, seal, pict, NEED}
