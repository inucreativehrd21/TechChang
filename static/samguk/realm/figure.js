// 장수 그림: 전투와 같은 관절 그림을 카드에 세우고 영지를 걷게 해요. 한 번 찍은 장면은 화면을 닫을 때까지 다시 써요.
import {officer} from '../field/player.js'
import {Show} from '../field/show.js'
import {Stage} from '../field/stage.js'
import {unpackMen} from '../field/men.js'

const Y = 435                                                    // 이 높이에 서면 원근 배율이 1이에요
const kept = new Map(), queue = []
let busy = false

// 무거운 그리기는 한 프레임에 하나씩만 해서 화면이 끊기지 않게 해요.
function next(){
  const job = queue.shift()
  if (!job) return void (busy = false)
  busy = true
  requestAnimationFrame(() => { job(); next() })
}
const inTurn = work => new Promise((done, fail) => {
  queue.push(() => { try { done(work()) } catch (e) { fail(e) } })
  if (!busy) next()
})

async function shoot(assets, code, group, z, walking, frames){
  const r = await officer(assets.field, assets.v, code)
  const w = Math.ceil(170*z), h = Math.ceil(150*z), bg = {px: new Uint32Array(1), w: 1, h: 1}
  const show = new Show({[code]: r}, bg, {w, h}), S = show.S = new Stage(w, h, bg, 2)
  const a = show.actor(code, {group, dir: 1, x: 0, y: Y})
  S.cam = {x: 0, y: Y-h/z/2+12, z}
  // 걷기는 두 걸음(왼발, 오른발)을 고르게 나눠 이어 붙여도 매끄럽게 돌아요.
  const gait = walking && a.go(300, Y, 0, {style: 'walk'}).S, step = walking ? 2*gait.tau/frames : .3, from = walking ? gait.T*.3 : .1
  for (let t = from-.6; t < from; t += 1/30) a.step(t, 1/30)
  const out = []
  for (let i = 0; i < frames; i++) out.push(await inTurn(() => {
    const t = from+i*step
    a.step(t, step)
    S.cam.x = a.posAt(t).x
    S.fb.fill(0)
    S.officer(a)
    const c = Object.assign(document.createElement('canvas'), {width: w, height: h})
    c.getContext('2d').putImageData(new ImageData(S.out, w, h), 0, 0)
    return c
  }))
  return Object.assign(out, {w, h, ax: w/2, ay: S.Y(Y)})
}

// kind: 'idle' 숨 쉬는 장면, 'walk' 걷는 장면. z 는 그림 크기(1이면 키가 예순 점쯤)예요.
export function figure(assets, unit, kind = 'idle', z = 1){
  const code = unit.rig || unit.code, key = [code, unit.group, kind, z].join()
  if (!kept.has(key)) {
    const made = shoot(assets, code, unit.group, z, kind === 'walk', kind === 'walk' ? 8 : 6)
    kept.set(key, made)
    made.catch(() => kept.delete(key))
    if (kept.size > 160) kept.delete(kept.keys().next().value)
  }
  return kept.get(key)
}

// 영지를 도는 병사: 병종 번호(창병·방패병·궁병)로 [서 있는 장면들, 걷는 장면들] 을 돌려줘요.
let men = null
async function drill(assets){
  const [d, im] = await Promise.all([fetch(`${assets.field}maps/men.json?v=${assets.v}`).then(r => r.json()), new Promise((ok, no) => {
    const im = new Image(); im.onload = () => ok(im); im.onerror = no; im.src = `${assets.field}maps/men.webp?v=${assets.v}` })])
  const c = Object.assign(document.createElement('canvas'), {width: im.width, height: im.height}), g = c.getContext('2d', {willReadFrequently: true})
  g.drawImage(im, 0, 0)
  const {f, s} = unpackMen(d, new Uint32Array(g.getImageData(0, 0, c.width, c.height).data.buffer))
  const still = id => { const m = s[id], c = Object.assign(document.createElement('canvas'), {width: m.w, height: m.h}); c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(m.px.buffer), m.w, m.h), 0, 0); return Object.assign(c, {ax: m.ax, ay: m.ay}) }
  return [0, 1, 2].map(type => ['idle', 'walk'].map(kind => {
    const frames = f[kind][type*2].map(still)
    return frames.map(im => { const c = Object.assign(document.createElement('canvas'), {width: 80, height: 70}); c.getContext('2d').drawImage(im, 40-im.ax-im.width*.12, 66-im.ay); return c })
  })).map(pair => pair.map(frames => Object.assign(frames, {ax: 40, ay: 66})))
}
export const soldier = (assets, type) => (men ||= drill(assets).catch(error => { men = null; throw error })).then(all => all[type])

// 화면에 놓인 <canvas data-unit="코드"> 를 찾아 숨 쉬는 장수를 그려요.
const live = new Set()
let timer = 0
export function stand(assets, canvas, unit, z, calm){
  const fit = Math.min(z, 3)
  return figure(assets, unit, 'idle', fit).then(frames => {
    if (!canvas.isConnected) return
    canvas.width = frames.w
    canvas.height = frames.h
    const paint = k => { const c = canvas.getContext('2d'); c.clearRect(0, 0, frames.w, frames.h); c.drawImage(frames[k], 0, 0) }
    paint(0)
    canvas.classList.add('on')
    if (calm) return
    live.add({canvas, paint, n: frames.length, k: Math.floor(Math.random()*frames.length)})
    timer ||= setInterval(() => {
      for (const one of live) {
        if (!one.canvas.isConnected) { live.delete(one); continue }
        if (document.hidden || !one.canvas.offsetParent) continue
        one.k = (one.k+1)%one.n
        one.paint(one.k)
      }
      if (!live.size) timer = clearInterval(timer)
    }, 300)
  }).catch(() => {})
}
