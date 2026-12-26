// 영지: 빈 부지에 짓고, 옮기고, 올리고, 거두고, 맡겨요. 셈은 서버(samguk_estate.py)가 정하고 여기서는 같은 표로 미리 보여 줘요.
import {$, app, ask, bar, button, face, growth, html, icon, issue, land, now, num, on, pop, put, sfx, span, stars, toast, unit, unpop, until} from './core.js'
import {Land, lookOf, wallAt} from './land.js'
import {pick} from './officers.js'

const R = () => app.R.estate, E = () => app.S.estate, HOUR = 3600000
const DECOR = k => R().decor[k], RULE = k => R().kinds[k] || DECOR(k)
export const sizeOf = kind => RULE(kind).size
export const lv = (kind, e = E()) => Math.max(0, ...e.b.filter(b => b.k === kind).map(b => b.l))
const camps = e => R().camps.reduce((sum, k) => sum+lv(k, e), 0)
export const armyCap = (e = E()) => R().army[0]+R().army[1]*lv('hall', e)+R().army[2]*camps(e)
export const sendCap = (e = E()) => R().send[0]+R().send[1]*lv('hall', e)
export const grainCap = (e = E()) => { const n = lv('store', e); return n ? R().store[n-1] : R().cellar }
export const hands = (e = E()) => 2+R().hands.filter(n => lv('hall', e) >= n).length
const refill = (e = E()) => armyCap(e)/R().refill*(100+e.bonus[1])/100
const farmRate = (l, e = E()) => l ? R().harvest[l-1]*R().farmShare*(100+e.bonus[0])/100 : 0
const drillRate = l => l ? R().drill*(1+R().drillStep*(l-1)) : 0
export const armyNow = (e = E()) => Math.max(e.army.n, Math.min(armyCap(e), e.army.n+refill(e)*Math.max(0, now()-e.army.at)/HOUR))
const stock = (b, e = E()) => { const r = farmRate(b.l, e); return Math.max(b.s, Math.min(r*R().farmHours, b.s+r*Math.max(0, now()-b.at)/HOUR)) }
const price = b => { const hall = b.k === 'hall'; return [(hall ? R().hallCost : R().cost)[b.l], (hall ? R().hallTime : R().time)[b.l]] }
const TYPE = {spear: '창병', shield: '방패병', bow: '궁병'}

let map, host, place = null, chosen = null
const find = i => E().b.find(b => b.i === i)
const footprint = b => ({i: b.i, x: b.x, y: b.y, w: RULE(b.k).size, d: RULE(b.k).size})

// ── 영지 그리기 ──
export function mount(canvas, bar_){
  host = bar_
  map = new Land(canvas, app.assets, {
    onTap: tap,
    onHold: o => o.b && carry(o.b),
    onDrop: () => {},
  })
  return map
}
export function refresh(){
  if (!map) return
  const e = E()
  map.layout(e, sizeOf)
  map.marks = [
    ...e.jobs.map(j => { const b = find(j.i), n = RULE(b.k).size; return {kind: 'job', i: b.i, x: b.x+n/2, y: b.y+n/2, h: 1.6, part: () => Math.min(1, (now()-j.at)/(j.end-j.at)), text: () => j.end > now() ? until(j.end) : '다 됐어요'} }),
    ...e.b.filter(b => b.k === 'farm' && b.l).map(b => ({kind: 'farm', i: b.i, x: b.x+1.5, y: b.y+1.5, h: 1.5, glyph: '米', color: '#ffe08a',
      when: () => stock(b) >= Math.max(60, farmRate(b.l)*.5), full: () => stock(b) >= farmRate(b.l)*R().farmHours*.98})),
    ...e.b.filter(b => b.k === 'yard' && b.l).map(b => ({kind: 'yard', i: b.i, x: b.x+2, y: b.y+1.2, h: 1.9, glyph: e.yard.some(s => !s) ? '+' : '升', color: '#a8e3df',
      when: () => e.yard.some(s => !s) || e.yard.some(s => s && growth(s.c).ready)})),
  ]
  people()
  if (chosen) select(chosen)
}
function people(){
  const e = E(), yard = e.b.find(b => b.k === 'yard' && b.l), list = []
  if (yard) e.yard.forEach((s, i) => s && list.push({key: 'y'+s.c, unit: unit(s.c), at: [yard.x+1.1+i*.85, yard.y+2.5+(i%2)*.5]}))
  const busy = new Set(e.yard.filter(Boolean).map(s => s.c))
  for (const c of [...new Set([...app.S.team, ...e.gov.filter(Boolean)])]) if (!busy.has(c)) list.push({key: 'o'+c, unit: unit(c)})
  R().camps.forEach((k, t) => { if (lv(k)) for (let i = 0; i < Math.min(2, 1+(lv(k) > 4)); i++) list.push({key: k+i, troop: t}) })
  map.crowd(list)
}
// 가끔 한마디씩 해요. 영지 형편을 알려 주는 말이 먼저 나와요.
const CHAT = ['오늘은 바람이 잔잔하군.', '성벽 아래까지 한 바퀴 돌고 오겠소.', '갑옷 끈을 다시 매어야겠어.', '백성들 얼굴이 밝아졌소.', '저 아이가 내 이름을 외웠더군.', '창끝을 갈아 두었으니 언제든 부르시오.', '밥 짓는 냄새가 여기까지 나는군.', '북소리가 들리면 바로 모이겠소.']
export function chatter(){
  if (!map?.people.some(p => p.unit)) return
  const e = E(), tips = []
  if (E().grain >= grainCap()*.97) tips.push('곳간이 넘칩니다. 창고를 넓혀야겠어요.')
  if (e.jobs.length < hands() && e.b.length > 1) tips.push('일꾼이 쉬고 있소. 맡길 일이 있소?')
  if (e.yard.some(s => s && growth(s.c).ready)) tips.push('훈련을 마친 장수가 있습니다. 승급을 살펴 주십시오.')
  if (armyNow() < sendCap()) tips.push('병영이 비었소. 병사가 모이길 기다려야 하오.')
  if (e.b.some(b => b.k === 'farm' && b.l && stock(b) > farmRate(b.l)*6)) tips.push('이삭이 고개를 숙였습니다. 거둘 때예요.')
  const from = tips.length && Math.random() < .6 ? tips : CHAT, text = from[Math.floor(Math.random()*from.length)], who = map.people.filter(p => p.unit), p = who[Math.floor(Math.random()*who.length)]
  p.say = wrap(text)
  p.till = p.t+4.5
}
export const wrap = text => { const out = ['']; for (const w of text.split(' ')) (out.at(-1)+w).length > 13 ? out.push(w) : out[out.length-1] += (out.at(-1) ? ' ' : '')+w; return out }

// ── 고르기와 아래 단추 줄 ──
function tap({mark, person, o}){
  if (mark?.kind === 'farm') return act(() => collect(mark.i))
  if (mark?.kind === 'yard') return yard()
  if (person) return import('./officers.js').then(m => m.detail(person.unit.code))
  if (o?.wall !== undefined) return select({wall: o.wall})
  select(o?.b ? {i: o.b.i} : null)
}
const act = fn => Promise.resolve().then(fn).catch(error => toast(error.message))
export function select(what){
  chosen = what
  const b = what?.i && find(what.i)
  if (what?.i && !b) what = chosen = null
  map.sel = !what ? null : b ? footprint(b) : (([x, y, w, d]) => ({wall: what.wall, x, y, w, d}))(wallAt(what.wall))
  if (!what) { host.hidden = true; host.replaceChildren(); return }
  host.hidden = false
  put(host, b ? about(b) : wallBar(what.wall))
}
const buy = (cost, minutes) => html`<span class="cost${E().grain < cost ? ' lack' : ''}"><i class="gr"></i>${num(cost)}</span>${minutes ? html`<span class="mins">${span(minutes*60000)}</span>` : ''}`
function about(b){
  const rule = RULE(b.k), job = E().jobs.find(j => j.i === b.i)
  if (DECOR(b.k)) return html`<div class="who"><b>${rule.name}</b><span>끌어서 옮길 수 있어요.</span></div><div class="acts">${button('carry', html`${icon('move')}옮기기`, {v: b.i})}${
    button('raze', html`${icon('trash')}치우기 <small>+${num(Math.floor(rule.price/2))}</small>`, {v: b.i})}</div>`
  const [cost, minutes] = b.l < R().max ? price(b) : [], capped = b.k !== 'hall' && b.l >= lv('hall')
  const main = {
    farm: () => button('reap', html`거두기 <small>${num(stock(b))}</small>`, {v: b.i, cls: 'gold'}),
    yard: () => button('yard', '훈련 맡기기', {cls: 'gold'}), hall: () => button('govern', '벼슬 맡기기'),
    spear: () => button('levy', '징병'), shield: () => button('levy', '징병'), bow: () => button('levy', '징병'),
  }[b.k]
  return html`<div class="who"><b>${rule.name} <em>${b.l ? b.l+'단계' : '짓는 중'}</em></b><span>${job ? html`${b.l ? '올리는' : '짓는'} 중이에요. ${until(job.end)} 남았어요.` : effect(b.k, b.l)}</span>${
    !job && b.l && b.l < R().max ? html`<span class="next">다음 단계: ${gain(b.k, b.l)}</span>` : ''}</div>
  <div class="acts">${b.l && main ? main() : ''}${job || !b.l ? '' : b.l >= R().max ? html`<span class="done">가장 높은 단계</span>` :
    button('raise', html`올리기 ${capped ? html`<small>본채 ${b.l+1}단계부터</small>` : buy(cost, minutes)}`, {v: b.i, off: capped})}${button('carry', html`${icon('move')}옮기기`, {v: b.i})}</div>`
}
function wallBar(n){
  const level = E().walls[n], low = Math.min(...E().walls), many = E().walls.filter(v => v === low).length, top = level >= lv('hall'), c = R().wallCost
  return html`<div class="who"><b>성벽 <em>${level ? level+'단계' : '울타리'}</em></b><span>열두 칸의 평균이 한 단계 오를 때마다 수비 병사가 1% 늘어난 만큼 버텨요. 지금 +${(E().walls.reduce((a, b) => a+b)/12).toFixed(1)}%</span></div>
  <div class="acts">${button('wall', html`이 칸 올리기 ${top ? html`<small>${level >= R().max ? '가장 높은 단계' : `본채 ${level+1}단계부터`}</small>` : buy(c[level])}`, {v: n, off: top})}${
    low < lv('hall') ? button('wall', html`낮은 ${many}칸 모두 ${buy(c[low]*many)}`, {v: 'all'}) : ''}</div>`
}
function effect(k, l){
  const e = E()
  return {
    hall: () => `한 판에 ${num(sendCap())}명까지 출전해요. 다른 건물은 ${l}단계까지 올릴 수 있어요.`,
    farm: () => `한 시간에 군량 ${num(farmRate(l))}. ${R().farmHours}시간분까지 쌓여요.`,
    store: () => `군량을 ${num(R().store[l-1])}까지 담아요.`,
    yard: () => `맡긴 장수마다 한 시간에 경험치 ${num(drillRate(l))}. 자리 ${R().slots.filter(n => l >= n).length}곳.`,
    clinic: () => `쓰러진 병사 가운데 이기면 ${Math.round((R().heal[0]+R().heal[2]*l)*100)}%, 지면 ${Math.round((R().heal[1]+R().heal[2]*l)*100)}%가 돌아와요.`,
  }[k]?.() || `${TYPE[k]}이 주는 피해 +${l}%. 병사는 한 시간에 ${num(refill(e))}명씩 저절로 모여요.`
}
function gain(k, l){
  const open = Object.values(R().kinds).filter(r => r.hall.includes(l+1)).map(r => r.name)
  return {
    hall: () => `출전 병력 ${num(sendCap())} → ${num(sendCap()+R().send[1])}${open.length ? `, ${open.join('·')} 지을 자리` : ''}${R().hands.includes(l+1) ? ', 일꾼 +1' : ''}`,
    farm: () => `한 시간에 ${num(farmRate(l))} → ${num(farmRate(l+1))}`, store: () => `${num(R().store[l-1])} → ${num(R().store[l])}`,
    yard: () => `한 시간 경험치 ${num(drillRate(l))} → ${num(drillRate(l+1))}${R().slots.includes(l+1) ? ', 자리 +1' : ''}`, clinic: () => `돌아오는 병사 +${R().heal[2]*100}%p`,
  }[k]?.() || `병영 +${num(R().army[2])}명, ${TYPE[k]} 피해 +1%`
}

// ── 짓기와 옮기기 ──
const have = k => E().b.filter(b => b.k === k).length
const USE = {hall: '영지의 중심이에요', farm: '군량을 길러요', store: '군량을 더 담아요', spear: '창병이 강해져요', shield: '방패병이 강해져요', bow: '궁병이 강해져요', yard: '장수를 키워요', clinic: '다친 병사를 돌봐요'}
function shop(tab = 'work'){
  const list = Object.entries(tab === 'work' ? R().kinds : R().decor), decor = E().b.filter(b => DECOR(b.k)).length
  const idle = hands()-E().jobs.length
  pop('짓기', html`<div class="tabs">${button('shop', '건물', {v: 'work', pressed: tab === 'work'})}${button('shop', '꾸미기', {v: 'decor', pressed: tab === 'decor'})}${button('shop', '내 건물', {v: 'mine', pressed: tab === 'mine'})}</div>
  <p class="note">${tab === 'work' ? `쉬는 일꾼 ${idle}명 · 지은 뒤에도 언제든 옮길 수 있어요.` : tab === 'decor' ? `꾸미는 물건은 바로 놓여요. ${decor}/${R().decorMax}개` : '이름을 누르면 그 건물로 가요.'}</p>
  ${tab === 'mine' ? html`<div class="rows">${E().b.filter(b => !DECOR(b.k)).map(b => button('find', html`<img src="${land(`${b.k}-${lookOf(b.k, b.l || 1)}`)}" alt=""><b>${RULE(b.k).name}</b><small>${b.l ? b.l+'단계' : '짓는 중'}</small>`, {v: b.i, cls: 'line'}))}</div>` :
    html`<div class="shop ${tab}">${list.map(([k, r]) => {
      if (k === 'hall') return button('find', html`<img src="${land('hall-'+lookOf(k, lv(k)))}" alt=""><b>${r.name}</b><small>${USE[k]}</small><small>지금 ${lv(k)}단계</small>`, {v: E().b.find(b => b.k === k).i, cls: 'ware'})
      const n = have(k), full = r.hall && n >= r.hall.length, lock = r.hall && !full && lv('hall') < r.hall[n]
      return button('hold', html`<img src="${land(r.hall ? k+'-1' : k)}" alt="" loading="lazy"><b>${r.name}</b>${USE[k] ? html`<small>${USE[k]}</small>` : ''}${full ? html`<small>모두 지었어요</small>` : lock ? html`<small>${icon('lock')}본채 ${r.hall[n]}단계</small>` : buy(r.price, r.minutes)}${r.hall ? html`<em>${n}/${r.hall.length}</em>` : n ? html`<em>${n}</em>` : ''}`, {v: k, cls: 'ware', off: full || lock})
    })}</div>`}`, {cls: 'wide'})
}
function setting(){
  const g = map.ghost, rule = RULE(g.kind)
  host.hidden = false
  put(host, html`<div class="who"><b>${rule.name}${g.i ? ' 옮기기' : ''}</b><span>${g.ok ? '빈자리예요. 끌거나 눌러서 자리를 바꿀 수 있어요.' : '다른 것과 겹쳐요. 빈자리로 옮겨 주세요.'}</span></div>
  <div class="acts">${button('settle', html`${icon('check')}${g.i ? '여기로' : '여기에 짓기'} ${g.i ? '' : buy(rule.price, rule.minutes)}`, {cls: 'gold', off: !g.ok})}${button('drop', '그만두기', {cls: 'soft'})}</div>`)
}
function carry(b){ chosen = null; map.hold(b.k, {from: b, moved: setting}); setting() }
function drop(){ map.let_go(); place = null; select(null) }
on('shop', shop)
on('hold', kind => { unpop(); place = kind; map.hold(kind, {moved: setting}); setting() })
on('carry', i => carry(find(i)))
on('drop', drop)
on('settle', async () => {
  const g = map.ghost, moving = g.i
  if (moving) { await issue('move', [g.i, g.x, g.y]); map.let_go(); sfx('drop'); return select({i: moving}) }
  await issue('build', [g.kind, g.x, g.y])
  sfx('impact0', .22)
  // 꾸미는 물건은 옆자리에 이어서 놓을 수 있어요.
  if (DECOR(g.kind) && E().grain >= DECOR(g.kind).price) { const next = map.room(g.n, g.x+(g.kind === 'path' ? 0 : 1), g.y+(g.kind === 'path' ? 1 : 0)); map.hold(g.kind, {moved: setting}); if (next) map.carry(next[0], next[1]); return setting() }
  drop()
})
on('raise', async i => { await issue('raise', i); sfx('impact0', .22); select({i}) })
on('wall', async n => { const r = await issue('wall', n === 'all' ? null : n); sfx('impact1', .22); toast(`성벽 ${r.walls.length}칸을 올렸어요.`) })
on('raze', async i => { const b = find(i); if (RULE(b.k).price >= 900 && !await ask(`${RULE(b.k).name} 치우기`, `치우면 군량 ${num(Math.floor(RULE(b.k).price/2))}을 돌려받아요.`, '치우기')) return; await issue('remove', i); select(null) })
on('find', i => { unpop(); const b = find(i), n = RULE(b.k).size; map.center(b.x+n/2, b.y+n/2); select({i}) })

// ── 거두기, 징병, 훈련장, 벼슬 ──
async function collect(i = null){
  const before = new Map(E().b.filter(b => b.k === 'farm').map(b => [b.i, stock(b)])), r = await issue('collect', i)
  sfx('drop', .35)
  for (const o of map.things) if (o.b?.k === 'farm' && (i === null || o.b.i === i) && before.get(o.b.i) > 1) map.float(o, '+'+num(Math.min(before.get(o.b.i), r.grain)))
}
on('reap', i => collect(i))
on('reapAll', () => collect())
function levy(){
  const room = Math.floor((armyCap()-armyNow())/100)*100, most = Math.min(room, Math.floor(E().grain/100)*100)
  const body = pop('징병', html`<p>군량 1로 병사 한 명을 바로 모아요. 기다리면 한 시간에 ${num(refill())}명씩 저절로 모여요.</p>
  <p class="big">${num(armyNow())} / ${num(armyCap())}명</p>${most >= 100 ? html`<label class="slide"><input type="range" min="100" max="${most}" step="100" value="${most}" aria-label="모을 병사"><b></b></label>${button('levyGo', '', {cls: 'gold wide'})}` :
    html`<p class="note">${room < 100 ? '병영이 가득 찼어요.' : '군량이 모자라요.'}</p>`}`, {cls: 'slim'}), input = $('input', body)
  if (!input) return
  const show = () => { $('.slide b', body).textContent = num(input.value)+'명'; $('[data-do=levyGo]', body).textContent = `군량 ${num(input.value)}으로 모으기` }
  input.oninput = show
  show()
  on('levyGo', async () => { await issue('levy', +input.value); sfx('sweep', .25); unpop(); toast('병사가 병영에 들어왔어요.') })
}
on('levy', levy)
export function yard(){
  const e = E(), l = lv('yard')
  if (!l) return toast('훈련장을 먼저 지어 주세요.')
  pop('훈련장', html`<p>맡겨 두면 한 시간에 경험치 ${num(drillRate(l))}씩 쌓여요. 전투에 나가도 훈련은 이어져요.</p><div class="seats">${[0, 1, 2, 3].map(n => {
    if (n >= e.yard.length) return html`<div class="seat shut">${icon('lock')}<small>훈련장 ${R().slots[n]}단계</small></div>`
    const s = e.yard[n]
    if (!s) return button('seat', html`${icon('plus')}<b>장수 맡기기</b>`, {v: n, cls: 'seat empty'})
    const g = growth(s.c)
    return html`<div class="seat">${face(s.c)}<div><b>${unit(s.c).name}</b>${stars(g.star, unit(s.c).tier)}${bar(g.part, g.ready ? 'full' : '')}<small>${g.ready ? '경험치를 다 채웠어요' : `${num(g.exp)} / ${num(g.need)} · ${span((g.need-g.exp)/drillRate(l)*HOUR)}`}</small></div>
      ${g.ready ? button('promote', '승급', {v: s.c, cls: 'gold'}) : ''}${button('seat', '바꾸기', {v: n, cls: 'soft'})}</div>`
  })}</div>`, {cls: 'mid'})
}
on('yard', yard)
on('seat', n => {
  const busy = new Set(E().yard.map((s, i) => s && i !== n && s.c))
  pick({title: '훈련할 장수', note: '5성까지 자랄 수 있는 장수만 보여요.', codes: app.S.owned.filter(c => !growth(c).top && !busy.has(c)), sort: 'near', now: E().yard[n]?.c, clear: E().yard[n] ? '자리 비우기' : '',
    done: async code => { await issue('train', [n, code]); yard() }})
})
function govern(){
  const [farm, army] = E().gov, [a, b] = E().bonus, line = (n, name, who, text) => html`<div class="seat">${who ? face(who) : html`<span class="face none">${icon('officer')}</span>`}<div><b>${name}</b><small>${who ? `${unit(who).name} · 정치 ${unit(who).pol}` : '비어 있어요'}</small><small>${text}</small></div>${button('office', who ? '바꾸기' : '맡기기', {v: n, cls: who ? 'soft' : 'gold'})}</div>`
  pop('벼슬 맡기기', html`<p>정치가 높은 장수에게 맡길수록 효과가 커요. 출전과 훈련을 함께 할 수 있어요.</p><div class="seats">${line(0, '농관', farm, `농장 생산 +${a}%`)}${line(1, '병관', army, `병사가 모이는 속도 +${b}%`)}</div>`, {cls: 'mid'})
}
on('govern', govern)
on('office', n => pick({title: n ? '병관을 맡길 장수' : '농관을 맡길 장수', codes: app.S.owned.filter(c => c !== E().gov[1-n]), sort: 'pol', now: E().gov[n], clear: E().gov[n] ? '자리 비우기' : '',
  done: async code => { const next = [...E().gov]; next[n] = code; await issue('appoint', next); govern() }}))
export {shop}

// 공사가 끝나는 때에 맞춰 새 상태를 받아 와요.
let bell = 0
export function schedule(){
  clearTimeout(bell)
  const end = Math.min(...E().jobs.map(j => j.end))
  if (Number.isFinite(end)) bell = setTimeout(async () => {
    const before = E().jobs.filter(j => j.end <= now()).map(j => j.i)
    try { await issue('sync') } catch { return }
    for (const i of before) { const b = find(i), o = map.things.find(t => t.b?.i === i); if (b && o) { sfx('impact1', .25); map.float(o, b.l === 1 ? '다 지었어요' : `${b.l}단계`, '#fff3c4'); toast(`${RULE(b.k).name} ${b.l === 1 ? '공사가 끝났어요.' : `${b.l}단계가 됐어요.`}`) } }
  }, Math.min(2**31-1, Math.max(300, end-now()+400)))
}
