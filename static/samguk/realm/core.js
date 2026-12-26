// 화면 묶음의 뼈대: 서버 요청과 상태, 안전한 HTML 조각, 창 여닫기, 자주 쓰는 셈.
import {stand} from './figure.js'

export const $ = (selector, root = document) => root.querySelector(selector)
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)]

// ── HTML 조각 ── 끼워 넣는 값은 모두 글자로 바꿔서 넣어요. 조각끼리만 그대로 이어져요.
class Raw { constructor(text) { this.text = text } }
const flat = v => v instanceof Raw ? v.text : Array.isArray(v) ? v.map(flat).join('') : v === null || v === undefined || v === false ? '' :
  String(v).replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';')
export const html = (parts, ...values) => new Raw(parts.reduce((out, part, i) => out+flat(values[i-1])+part))
export const put = (el, content) => { el.innerHTML = flat(content); dress(el); return el }

const ICONS = {
  home: 'M3 10l9-7 9 7M5 9v12h14V9M10 21v-6h4v6',
  war: 'M4 4l11 11M20 4L9 15M4 20l5-5M20 20l-5-5M12 17l5 5M12 17l-5 5',
  map: 'M2 6l7-3 6 3 7-3v15l-7 3-6-3-7 3zM9 3v15M15 6v15',
  arena: 'M5 22V3M5 4q4-2 8 0t8 0v10q-4 2-8 0t-8 0M2 22h7',
  officer: 'M4 12V9a8 8 0 0 1 16 0v3M2 12h20M5 12l-2 7 5 2v-9m8 0v9l5-2-2-7M9 18l3 4 3-4M12 3v5',
  inn: 'M3 10h18l-4-5H7zM8 5V3h8v2M5 10v10h14V10M10 20v-6h4v6M3 21h18',
  mission: 'M6 3h12v18l-6-4-6 4zM9 8h6M9 12h4',
  mail: 'M3 6h18v13H3zM3 7l9 7 9-7',
  gift: 'M4 11v10h16V11M2 7h20v4H2zM12 7v14M12 7C3 7 4 1 8 2q3 1 4 5 1-4 4-5c4-1 5 5-4 5',
  scroll: 'M6 4h12a2 2 0 0 1 2 2v2h-4M6 4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V6M8 9h5M8 13h5',
  menu: 'M4 6h16M4 12h16M4 18h16',
  build: 'M14 4l6 6-3 3-6-6zM12 8L3 17l4 4 9-9M14 4l-3-1-3 3',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
  people: 'M13 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0zM2 20v-2q1-4 7-4t7 4v2M16 5q6 3 0 6M18 14q4 1 4 5',
  chat: 'M4 4h16v12H10l-5 4v-4H4zM8 9h8M8 12h5',
  close: 'M6 6l12 12M18 6L6 18', plus: 'M12 5v14M5 12h14', minus: 'M5 12h14', left: 'M15 5l-7 7 7 7', right: 'M9 5l7 7-7 7',
  move: 'M12 3v18M3 12h18M9 6l3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3', up: 'M12 20V5M5 12l7-7 7 7', check: 'M4 12l6 6L20 6',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14', eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0z',
  sound: 'M4 9v6h4l6 5V4L8 9zM17 9q2 3 0 6M20 6q4 6 0 12', mute: 'M4 9v6h4l6 5V4L8 9zM17 9l5 6M22 9l-5 6', out: 'M10 4H4v16h6M9 12h12M17 8l4 4-4 4',
  play: 'M7 4l13 8-13 8z', flag: 'M5 22V3h13l-3 5 3 5H5', shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z', help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM9 9a3 3 0 1 1 5 2l-2 2v1M12 17v.1',
  lock: 'M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4', fit: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5', more: 'M5 12h.1M12 12h.1M19 12h.1',
}
export const icon = name => new Raw(`<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`)
// 단추: 누르면 on(이름) 으로 등록한 일을 해요. 요청이 끝날 때까지 같은 단추를 두 번 누를 수 없어요.
export const button = (name, label, {v = '', cls = '', off = false, title = '', style = '', pressed} = {}) => html`<button type="button" class="${cls}"${style ? html` style="${style}"` : ''} data-do="${name}" data-v="${
  typeof v === 'string' ? v : JSON.stringify(v)}"${off ? html` disabled` : ''}${title ? html` aria-label="${title}" title="${title}"` : ''}${
  pressed === undefined ? '' : html` aria-pressed="${pressed}"`}>${label}</button>`

// ── 상태 ──
export const app = {S: null, R: null, fort: null, missions: null, cities: [], total: 0, revision: 0, offset: 0, link: {}, assets: {}}
export const now = () => Date.now()+app.offset
export const calm = matchMedia('(prefers-reduced-motion: reduce)').matches
const watchers = new Set()
export const watch = fn => { watchers.add(fn); return () => watchers.delete(fn) }
export const changed = () => watchers.forEach(fn => fn())

export class Refused extends Error {}
let chain = Promise.resolve()
async function post(url, body){
  const response = await fetch(url, {method: 'POST', credentials: 'same-origin', cache: 'no-store', body: JSON.stringify(body),
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': $('#realm [name=csrfmiddlewaretoken]').value}})
  if (response.redirected || !response.headers.get('content-type')?.includes('application/json'))
    throw Object.assign(Error(response.status === 429 ? '요청이 많았어요. 잠시 뒤 다시 눌러 주세요.' : '로그인을 다시 확인해 주세요.'), {status: response.status})
  const data = await response.json()
  if (response.status === 409) throw Object.assign(Error(data.error), {status: 409})
  if (!response.ok) throw new Refused(data.error || '잠시 뒤 다시 시도해 주세요.')
  return data
}
export const talk = body => post(app.link.chat, body)
export async function listen(after){
  const response = await fetch(`${app.link.chat}?after=${after}`, {credentials: 'same-origin', cache: 'no-store'})
  if (!response.ok || response.redirected) throw Error()
  return response.json()
}

function take(data){
  app.revision = data.revision
  app.offset = data.now-Date.now()
  if (data.state) app.S = data.state
  if (data.missions) app.missions = data.missions
  const r = data.result
  if (r.fort) app.fort = r.fort
  if (r.cities && !r.inbox) app.cities = r.cities
  if (r.total !== undefined) app.total = r.total
  if (data.state || r.fort) changed()
  return r
}
// 요청은 한 줄로 서요. 다른 창에서 바뀌었으면(409) 조용히 새로 받아 오고 다시 누르게 해요.
export function issue(op, value = null, {plan} = {}){
  const work = chain.then(async () => {
    try {
      return take(await post(app.link.command, {op, value, revision: app.revision, ...plan && {plan}}))
    } catch (error) {
      if (error.status !== 409) throw error
      take(await post(app.link.command, {op: 'sync'}))
      throw new Refused('다른 화면에서 바뀐 내용을 불러왔어요. 다시 눌러 주세요.')
    }
  })
  chain = work.catch(() => {})
  return work
}
export const world = (action, more = {}) => issue('world', {action, ...more})

// ── 누르기 ──
const deeds = new Map()
export const on = (name, fn) => deeds.set(name, fn)
const read = text => { if (!/^[\[{\d-]|^(null|true|false)$/.test(text)) return text; try { return JSON.parse(text) } catch { return text } }
export async function perform(name, value, el){
  try {
    await deeds.get(name)?.(value, el)
  } catch (error) {
    toast(error instanceof Refused || error.status ? error.message : '연결이 고르지 않아요. 잠시 뒤 다시 시도해 주세요.')
    if (!(error instanceof Refused) && !error.status) console.error(error)
  }
}
export function wire(root){
  root.addEventListener('click', async event => {
    const el = event.target.closest('[data-do]')
    if (!el || el.disabled || !root.contains(el)) return
    el.disabled = true
    await perform(el.dataset.do, read(el.dataset.v), el)
    if (el.isConnected) el.disabled = false
  })
}

// ── 알림과 창 ──
let hush = 0
export function toast(text){
  const el = $('#rl-toast')
  el.textContent = text
  el.classList.add('on')
  if (el.showPopover) { if (el.matches(':popover-open')) el.hidePopover(); el.showPopover() }   // 열려 있는 창보다 위에 떠요
  clearTimeout(hush)
  hush = setTimeout(() => { el.classList.remove('on'); el.hidePopover?.() }, 3200)
}
let after = null
export function pop(title, content, {cls = '', done} = {}){
  const box = $('#rl-pop')
  if (box.open && after) after()
  after = done || null
  box.className = 'rl-pop '+cls
  put(box, html`<header><h2>${title}</h2>${button('unpop', icon('close'), {cls: 'x', title: '닫기'})}</header><div class="rl-pop-body">${content}</div>`)
  if (!box.open) box.showModal()
  box.scrollTop = 0
  return $('.rl-pop-body', box)
}
// 닫은 뒤 처리를 바로 해요. close 소식은 늦게 와서, 이어서 연 새 창을 비워 버릴 수 있어요.
const shut = () => { const fn = after; after = null; $('#rl-pop').replaceChildren(); fn?.() }
export function unpop(){ const box = $('#rl-pop'); if (box.open) { box.close(); shut() } }
on('unpop', unpop)
export function ask(title, text, yes, no = '그만두기'){
  return new Promise(done => {
    let answer = false
    pop(title, html`<p>${text}</p><div class="split end">${button('unpop', no, {cls: 'soft'})}${button('answer', yes, {cls: 'gold'})}</div>`, {cls: 'slim', done: () => done(answer)})
    on('answer', () => { answer = true; unpop() })
  })
}
export function setup(){
  const box = $('#rl-pop')
  box.addEventListener('close', () => { if (!box.open && box.firstChild) shut() })   // Esc 로 닫았을 때
  box.addEventListener('click', event => { if (event.target === box) box.close() })
}

// 화면(판): 영지 위에 겹쳐 열려요. 주소 뒤 #이름 으로 옮겨 다녀서 뒤로 가기로 닫혀요.
export const screens = new Map()
export const screen = (name, def) => screens.set(name, def)
export function go(name, arg){
  app.arg = arg
  const hash = name && name !== 'home' ? '#'+name : ''
  if (location.hash === hash || !location.hash && !hash) return dispatchEvent(new Event('rl:route'))
  if (hash) location.hash = hash
  else { history.pushState(null, '', location.pathname+location.search); dispatchEvent(new Event('rl:route')) }
}
on('go', name => go(name))

// ── 숫자와 시간 ──
export const num = n => Math.floor(n).toLocaleString('ko-KR')
export const span = ms => {
  const m = Math.max(1, Math.ceil(ms/60000)), h = Math.floor(m/60), d = Math.floor(h/24)
  return d ? `${d}일${h%24 ? ` ${h%24}시간` : ''}` : h ? `${h}시간${m%60 ? ` ${m%60}분` : ''}` : `${m}분`
}
export const until = at => span(at-now())
export const ago = at => {
  const m = Math.floor((now()-at)/60000)
  return m < 1 ? '방금' : m < 60 ? `${m}분 전` : m < 1440 ? `${Math.floor(m/60)}시간 전` : `${Math.floor(m/1440)}일 전`
}
export const stars = (star, tier = 0) => html`<span class="stars" aria-label="${star}성">${[1, 2, 3, 4, 5].map(i => html`<i class="${i <= star ? i > tier && tier ? 'up' : 'on' : ''}"></i>`)}</span>`
export const bar = (part, cls = '') => html`<span class="bar ${cls}"><i style="--p:${Math.max(0, Math.min(1, part)).toFixed(4)}"></i></span>`
export const stageNo = n => `${Math.floor(n/10)+1}-${n%10+1}`

// ── 장수 ── 서버 규칙(samguk_growth.py)과 같은 셈이에요. 화면에 보여 줄 때만 써요.
export const GROUP = {shu: '촉', wei: '위', wu: '오', qun: '군웅', yi: '이민족', gaiden: '외전', giyeon: '기연'}
export const groupName = g => GROUP[g]
export const unit = code => app.R.roster[code] || app.R.foes[code]
export const mine = code => app.S.owned.includes(code)
export const starOf = code => Math.max(unit(code).tier || 1, app.S.stars[code] || 0)
export const limitOf = code => app.S.limits[code] || 0
export const NEED = star => app.R.growth.need[star]
export function growth(code){
  const star = starOf(code), top = star >= 5, exp = app.S.exp[code] || 0, need = top ? 0 : NEED(star), part = top ? 1 : Math.min(1, exp/need)
  return {star, top, exp, need, part, level: Math.floor(part*10+1e-9), ready: !top && exp >= need}
}
export function powerOf(tier, star, level){
  const row = app.R.growth.power[tier], here = row[star-1]
  return star >= 5 ? here : here+(row[star]-here)*.08*level
}
// 화면의 네 숫자: 전투 규칙이 쓰는 체력·공격·기술 위력에 성장과 한계돌파를 곱해요.
export function numbers(code, {star, level, limit} = {}){
  const g = unit(code), now_ = mine(code) ? growth(code) : {star: g.tier || 1, level: 0}
  star ??= now_.star; level ??= now_.level; limit ??= limitOf(code)
  const p = g.tier ? powerOf(g.tier, star, level) : 1, [hp, atk, art] = g.face || [0, 0, 0], step = kind => g.troop === kind ? limit : 0
  return {hp: Math.round((hp+20*step(4)/10)*p*10), atk: Math.round((atk+2.2*step(0)/1.9)*p), art: Math.round((art+app.R.arts[g.mk][2]*2.1*step(3)/190)*p), lead: g.lead}
}
export function strength(code){
  const g = unit(code), {star, level} = growth(code)
  return Math.round((2*g.lead+g.war+g.intl)*powerOf(g.tier, star, level)*(1+.02*limitOf(code)))
}
export const passiveOf = code => {
  const g = unit(code)
  return g.passive || (g.tier && starOf(code) >= app.R.growth.kindStar ? app.R.kinds[g.skill] : null)
}

// ── 그림 ── put() 이 붙인 조각에서 장수 자리를 찾아 그려요.
export const sprite = (code, z = 1.5, cls = '') => html`<canvas class="unit ${cls}" data-unit="${code}" data-z="${z}" role="img" aria-label="${unit(code).name}"></canvas>`
function draw(el){
  if (el.dataset.unit) return stand(app.assets, el, unit(el.dataset.unit), +el.dataset.z, calm)
  const u = unit(el.dataset.face)
  import('../field/player.js').then(m => m.face(el, app.assets.field, app.assets.v, u.rig || u.code, u.group)).catch(() => {})
}
// 화면에 보이는 자리만 그려요.
const seen = new IntersectionObserver(rows => rows.forEach(row => { if (row.isIntersecting) { seen.unobserve(row.target); draw(row.target) } }), {rootMargin: '80px'})
export const dress = root => $$('canvas:is([data-unit],[data-face])', root).forEach(el => seen.observe(el))
export const face = (code, cls = '') => html`<canvas class="face ${cls} g-${unit(code).group}" data-face="${code}" role="img" aria-label="${unit(code).name}"></canvas>`
export const land = name => `${app.assets.realm}land/${name}.webp?v=${app.assets.v}`

// ── 소리 ──
export const sound = {off: false}
try { sound.off = localStorage.getItem('sr-mute') === 'yes' } catch {}
export function mute(){
  sound.off = !sound.off
  try { localStorage.setItem('sr-mute', sound.off ? 'yes' : 'no') } catch {}
}
const clips = new Map()
let audio = null
// 휴대폰은 한 번 누른 뒤에야 소리를 낼 수 있어요.
function wake(){
  if (sound.off || !window.AudioContext) return
  audio ||= new AudioContext()
  if (audio.state !== 'running') audio.resume().catch(() => {})
}
for (const type of ['pointerup', 'keydown']) addEventListener(type, wake)
function clip(name){
  if (!clips.has(name)) clips.set(name, fetch(`${app.assets.rpg}sounds/${name}.wav?v=${app.assets.v}`).then(r => { if (!r.ok) throw Error(name); return r.arrayBuffer() }).then(b => audio.decodeAudioData(b)).catch(() => null))
  return clips.get(name)
}
export async function sfx(name, volume = .3, rate = 1){
  wake()
  const buffer = audio && !sound.off && await clip(name)
  if (!buffer || sound.off || audio.state !== 'running') return
  const from = audio.createBufferSource(), gain = audio.createGain()
  from.buffer = buffer
  from.playbackRate.value = rate
  gain.gain.value = volume
  from.connect(gain).connect(audio.destination)
  from.start()
}
// 전투 소리는 첫 일합에 늦지 않게 미리 받아 둬요.
export function tune(){
  wake()
  if (audio && !sound.off) for (const name of 'clash impact hoof'.split(' ')) for (const i of [0, 1, 2]) clip(name+i)
  if (audio && !sound.off) ['loose', 'sweep', 'drop'].forEach(clip)
}

export async function boot(link){
  app.link = link
  app.assets = link.assets
  const [rules] = await Promise.all([fetch(link.rules, {credentials: 'same-origin'}).then(r => { if (!r.ok) throw Error('rules'); return r.json() }),
    post(link.command, {op: 'sync'}).then(data => { app.first = data })])
  app.R = rules
  take(app.first)
}
