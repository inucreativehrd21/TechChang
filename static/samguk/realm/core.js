// 화면 묶음의 뼈대: 서버 요청과 상태, 안전한 HTML 조각, 창 여닫기, 자주 쓰는 셈.
import {stand} from './figure.js'
import {seat} from '../field/faces.js'

export const $ = (selector, root = document) => root.querySelector(selector)
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)]

// ── HTML 조각 ── 끼워 넣는 값은 모두 글자로 바꿔서 넣어요. 조각끼리만 그대로 이어져요.
class Raw { constructor(text) { this.text = text } }
const flat = v => v instanceof Raw ? v.text : Array.isArray(v) ? v.map(flat).join('') : v === null || v === undefined || v === false ? '' :
  String(v).replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';')
export const html = (parts, ...values) => new Raw(parts.reduce((out, part, i) => out+flat(values[i-1])+part))
export const put = (el, content) => { el.innerHTML = flat(content); dress(el); return el }

// 조작 표시: 붓으로 눌러 찍은 듯 끝이 뾰족한 채움 그림이에요.
const ICONS = {
  left: 'M16 3 5 12l11 9-3.500-9z', right: 'M8 3l11 9-11 9 3.500-9z', up: 'M3 16 12 5l9 11-9-3.500z', plus: 'M9.500 3.500l5-.5.3 6.200 6.200.3v5l-6.200.3-.3 6.200h-5l-.3-6.200L3 14.500v-5l6.200-.3z', minus: 'M3 9.500 21 9v5.500L3 15z',
  close: 'M5 2.500 12 9l7-6.500L21.500 5 15 12l6.500 7-2.500 2.500-7-6.500-7 6.500L2.500 19 9 12 2.500 5z', check: 'M2.500 13 7 9.500l4 4.500Q14.500 7.500 21.500 3 15.500 10.500 12 21q-4-5-9.500-8z', play: 'M6 3 21 12 6 21 8 12z',
  fit: 'M3 3h7v3.500H6.500V10H3zM14 3h7v7h-3.500V6.500H14zM3 14h3.500v3.500H10V21H3zM17.500 14H21v7h-7v-3.500h3.500z', sound: 'M3 8.500h4.500L13 3.500v17l-5.500-5H3zM15.500 7.500q5 4.500 0 9l1.800 2q7.200-6.500 0-13z', mute: 'M3 8.500h4.500L13 3.500v17l-5.500-5H3zM15 8.500l2-2 2.500 3.300L22 6.500l1.500 2-2.200 3.500 2.200 3.500-1.500 2-2.500-3.300-2.500 3.300-2-2 2.300-3.500z',
}
export const icon = name => new Raw(`<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[name]}"/></svg>`)
// 그린 물건들: 그림판(ui/*.webp)에서 이름의 차례에 맞는 한 칸을 보여 줘요. 차례는 그림판과 같아야 해요.
const sheet = (cls, names, cols) => { const list = names.split(' '); return name => { const i = list.indexOf(name); return i < 0 ? '' : new Raw(`<i class="${cls}" style="--c:${i%cols};--r:${Math.floor(i/cols)}" aria-hidden="true"></i>`) } }
export const THINGS = 'home war map arena officer inn rice troop build token mission gift mail scroll menu shield people gate ticket honor letter tally lesson jade sword drop horse ship fan bow spear axe flag lock'
export const TILES = 'slash multi charge thrust daggers wave volley snipe fire bolt siege ambush bagua roar moon poison wall shields supply bloom talisman duel'
export const SEALS = '望梅止渴 隱忍自重 遼來遼來 先見 王佐之才 拔矢啖睛 六日千里 樊城死守 長驅直入 巧變 古之惡來 裸衣 十二奇策 毒士 陰平險路 野心 十面埋伏 擡棺決戰 禪讓 沈着 陳倉死守 桃園結義 五關斬將 萬人之敵 單騎救主 空城計 錦馬超 百發百中 連環計 恩怨分明 九伐中原 子午谷 破陣 背後一刀 父子協攻 斷頭將軍 街亭收兵 先登 破竹之勢 決斷 延燒 以逸待勞 白衣渡江 百騎劫營 雙矢 孫劉同盟 苦肉之計 西陵對峙 身被十二創 三世老將 疑城 雪中短兵 東興堤 人中呂布 四世三公 徵發 符水 美人計 濮陽火計 河北上將 復讐 白馬義從 陷陣營 西涼鐵騎 直言 持久戰 汜水關 汴水伏兵 落鳳坡 長社火攻 七縱七擒 飛刀回收 靑囊書 水鏡知人 木牛流馬 遁甲 占候 怨魂 丸都再起 決死隊 詐降 賑貸法 沙道之風 律令 鬼道 佯退 安市城 五千決死 花郞世俗五戒 永樂大業 龜州大捷 必死則生 間合 鵯越 車懸 風林火山 赤備突擊 先驅 馳突 正中 順流 火種 先着 堡壘 分糧 德望 威名 奇襲 固守'
export const art = sheet('art', THINGS, 6), bit = sheet('art s', THINGS, 6), tile = sheet('tile', TILES, 6)   // 큰 물건, 작은 물건, 기술 그림
const seal = sheet('carve', SEALS, 11)
export const carved = hanja => seal(hanja) || html`<i class="carve live" lang="zh-Hant" aria-hidden="true">${hanja}</i>`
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
// sent: 이미 보내 둔 요청이 있으면 그 답을 써요.
async function post(url, body, sent){
  const response = await (sent || fetch(url, {method: 'POST', credentials: 'same-origin', cache: 'no-store', body: JSON.stringify(body),
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': $('#realm [name=csrfmiddlewaretoken]').value}}))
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
  return $('.rl-pop-body', box)
}
// 닫은 뒤 처리를 바로 해요. close 소식은 늦게 와서, 이어서 연 새 창을 비워 버릴 수 있어요.
const shut = () => { const fn = after; after = null; $('#rl-pop').replaceChildren(); fn?.() }
export function unpop(){ const box = $('#rl-pop'); if (box.open) { box.close(); shut() } }
on('unpop', unpop)
export function ask(title, text, yes, no = '그만두기'){
  return new Promise(done => {
    let answer = false
    pop(title, html`<p>${text}</p><div class="split end">${button('unpop', no)}${button('answer', yes, {cls: 'gold'})}</div>`, {cls: 'slim', done: () => done(answer)})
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

// ── 그림 ── 서 있는 장수는 put() 이 붙인 조각에서 자리를 찾아 그려요. 얼굴은 미리 그려 둔 그림판의 한 칸이에요.
export const sprite = (code, z = 1.5, cls = '') => html`<canvas class="unit ${cls}" data-unit="${code}" data-z="${z}" role="img" aria-label="${unit(code).name}"></canvas>`
// 화면에 보이는 자리만 그려요.
const seen = new IntersectionObserver(rows => rows.forEach(({isIntersecting, target: el}) => { if (isIntersecting) { seen.unobserve(el); stand(app.assets, el, unit(el.dataset.unit), +el.dataset.z, calm) } }), {rootMargin: '80px'})
export const dress = root => $$('canvas[data-unit]', root).forEach(el => seen.observe(el))
export const face = code => { const u = unit(code), [c, r] = seat(u.rig || u.code); return html`<i class="face g-${u.group}" style="--c:${c};--r:${r}" role="img" aria-label="${u.name}"></i>` }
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
// 소리 장치를 여는 데 오래 걸리는 기기가 많아서(느린 휴대폰은 0.3초) 한가할 때 미리 열어 둬요.
export function speaker(){
  if (!sound.off && window.AudioContext) audio ||= new AudioContext()
  return audio
}
// 휴대폰은 한 번 누른 뒤에야 소리를 낼 수 있어요.
function wake(){ if (!sound.off && speaker()?.state !== 'running') audio?.resume().catch(() => {}) }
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

// 첫 상태는 페이지가 이 코드를 받는 동안 미리 물어봐 뒀어요(realm.html 의 rlFirst).
export async function boot(link){
  app.link = link
  app.assets = link.assets
  const sent = window.rlFirst
  window.rlFirst = null
  const [rules, first] = await Promise.all([fetch(link.rules, {credentials: 'same-origin'}).then(r => { if (!r.ok) throw Error('rules'); return r.json() }), post(link.command, {op: 'sync'}, sent)])
  app.R = rules
  take(first)
}
