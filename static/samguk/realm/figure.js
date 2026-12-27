// 장수 그림: 전투와 같은 관절 그림을 카드에 세우고 영지를 걷게 해요. 한 번 찍은 장면은 모아 두고 다시 써요.
import {officer} from '../field/player.js'
import {Show} from '../field/show.js'
import {unpackMen} from '../field/men.js'

const Y = 435                                                    // 이 높이에 서면 원근 배율이 1이에요
const kept = new Map(), MOST = 64e6
const lines = [[], [], []]                                       // 먼저 할 차례: 카드의 첫 장면, 영지 사람의 첫 장면, 나머지 장면
let busy = false

// 무거운 그리기는 한 프레임에 8ms 쯤만 해서 화면이 끊기지 않게 해요.
function draw(){
  const from = performance.now()
  let line
  while ((line = lines.find(l => l.length)) && performance.now()-from < 8) line.shift()()
  busy = !!line
  if (busy) requestAnimationFrame(draw)
}
function queue(rank, job){
  lines[rank].push(job)
  if (!busy) { busy = true; requestAnimationFrame(draw) }
}

// 첫 장면을 찍는 대로 돌려주고 나머지는 이어서 찍어요. n 은 지금 돌려 볼 수 있는 장면 수예요.
async function shoot(assets, code, group, z, walking, rank){
  const r = await officer(assets.field, assets.v, code), w = Math.ceil(170*z), h = Math.ceil(150*z), frames = walking ? 8 : 6, set = Object.assign([], {w, h, ax: w/2, n: 1})
  let a, S, from, step
  const snap = i => {
    const t = from+i*step
    a.step(t, step)
    S.cam.x = a.posAt(t).x
    S.fb.fill(0)
    S.officer(a)
    set[i] = Object.assign(document.createElement('canvas'), {width: w, height: h})
    set[i].getContext('2d').putImageData(new ImageData(S.out, w, h), 0, 0)
  }
  await new Promise((done, fail) => queue(rank, () => {
    try {
      const show = new Show({[code]: r}, {px: new Uint32Array(1), w: 1, h: 1}, {w, h})
      S = show.S
      a = show.actor(code, {group, dir: 1, x: 0, y: Y})
      a.p.hz = a.p.settle = 60                                   // 천이 얌전히 흔들려서 전투의 절반만 셈해도 같아 보여요
      S.cam = {x: 0, y: Y-h/z/2+12, z}
      set.ay = S.Y(Y)
      // 걷기는 두 걸음(왼발, 오른발)을 고르게 나눠 이어 붙여도 매끄럽게 돌아요.
      const gait = walking && a.go(300, Y, 0, {style: 'walk'}).S
      step = walking ? 2*gait.tau/frames : .3
      from = walking ? gait.T*.3 : .1
      if (walking) for (let t = from-.6; t < from; t += 1/30) a.step(t, 1/30)
      snap(0)
      done()
    } catch (error) { fail(error) }
  }))
  for (let i = 1; i < frames; i++) queue(2, () => { snap(i); if (i === frames-1) set.n = frames })
  return set
}

// kind: 'idle' 숨 쉬는 장면, 'walk' 걷는 장면. z 는 그림 크기(1이면 키가 예순 점쯤), rank 는 위의 차례예요.
export function figure(assets, unit, kind = 'idle', z = 1, rank = 1){
  const code = unit.rig || unit.code, key = [code, unit.group, kind, z].join()
  let one = kept.get(key)
  if (one) kept.delete(key)                                      // 다시 쓴 그림은 맨 뒤로 보내서 늦게 버려요
  else {
    one = {made: shoot(assets, code, unit.group, z, kind === 'walk', rank), bytes: 170*150*4*z*z*(kind === 'walk' ? 8 : 6)}
    one.made.catch(() => kept.delete(key))
  }
  kept.set(key, one)
  // 아이폰은 그림을 너무 많이 들고 있으면 새 그림이 비어 버려요. 오래 안 쓴 것부터 버려요.
  let sum = 0
  for (const o of kept.values()) sum += o.bytes
  for (const [k, o] of kept) { if (sum <= MOST) break; sum -= o.bytes; kept.delete(k) }
  return one.made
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
  })).map(pair => pair.map(frames => Object.assign(frames, {n: frames.length, ax: 40, ay: 66})))
}
export const soldier = (assets, type) => (men ||= drill(assets).catch(error => { men = null; throw error })).then(all => all[type])

// 화면에 놓인 <canvas data-unit="코드"> 를 찾아 숨 쉬는 장수를 그려요.
const live = new Set()
let timer = 0
export function stand(assets, canvas, unit, z, calm){
  return figure(assets, unit, 'idle', Math.min(z, 3), 0).then(set => {
    if (!canvas.isConnected) return
    canvas.width = set.w
    canvas.height = set.h
    const paint = k => { const c = canvas.getContext('2d'); c.clearRect(0, 0, set.w, set.h); c.drawImage(set[k], 0, 0) }
    paint(0)
    canvas.classList.add('on')
    if (calm) return
    live.add({canvas, paint, set, k: Math.floor(Math.random()*6)})
    timer ||= setInterval(() => {
      if (document.hidden) return
      for (const one of live) {
        if (!one.canvas.isConnected) live.delete(one)
        else if (one.set.n > 1 && !one.canvas.closest('[inert]')) one.paint(one.k = (one.k+1)%one.set.n)   // 전투가 덮고 있으면 쉬어요
      }
      if (!live.size) timer = clearInterval(timer)
    }, 300)
  }).catch(() => {})
}
