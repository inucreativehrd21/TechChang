// 등각 영지 그리개: 땅과 성벽, 건물, 숲을 겹치는 순서대로 그리고 사람들을 걷게 해요. 규칙과 요청은 estate.js 가 맡아요.
// 칸 (x, y) 는 화면에서 오른쪽 아래와 왼쪽 아래로 뻗어요. 한 칸은 64×32, 그림은 두 배 크기로 찍어 두었어요.
import {figure, soldier} from './figure.js'
import {THINGS} from './core.js'

export const LOT = 20
const W = 32, H = 16, SEG = 20/3, {floor, min, max, round, hypot, abs} = Math
const clamp = (v, a, b) => max(a, min(b, v))
export const lookOf = (kind, level) => kind === 'hall' ? Math.ceil(level/2) : level <= 2 ? 1 : level <= 4 ? 2 : level <= 7 ? 3 : 4
export const wallLook = level => level === 0 ? 0 : level <= 3 ? 1 : level <= 6 ? 2 : 3
const LEVELED = new Set(['hall', 'farm', 'store', 'spear', 'shield', 'bow', 'yard', 'clinic'])
// 성벽 열두 칸: 위(0~2) 오른쪽(3~5) 아래(6~8) 왼쪽(9~11). 7번이 성문이에요.
export const GATE = 7
export const wallAt = n => {
  const side = floor(n/3), u = n%3*SEG
  return side === 0 ? [u, -1, SEG, 1] : side === 1 ? [LOT, u, 1, SEG] : side === 2 ? [u, LOT, SEG, 1] : [-1, u, 1, SEG]
}

let art = null
const pics = new Map()
async function table(assets){
  art ||= fetch(`${assets.realm}land/art.json?v=${assets.v}`).then(r => r.json())
  return art = await art
}

// 부지 바깥 풍경은 늘 같은 자리에 있어요.
const SCENE = (() => {
  let seed = 20
  const rnd = () => (seed = seed*16807%2147483647)/2147483647, list = [], room = (x, y, n) => list.every(o => x+n <= o.x || o.x+o.n <= x || y+n <= o.y || o.y+o.n <= y)
  const put = (name, x, y, n) => { if (room(x, y, n)) list.push({name, x, y, n}) }
  for (let i = 0; i < 900 && list.length < 120; i++) {
    const x = round(rnd()*44-13), y = round(rnd()*44-13), out = max(-x, -y, x-LOT, y-LOT), back = x < -3 || y < -3
    if (out < 3 || y > LOT && abs(x-9) < 4 || x > 24 && x < 31) continue
    const r = rnd()
    if (back || out > 7) put(r < .5 ? 'grove1' : 'grove2', x, y, 3)
    else put(r < .4 ? 'pine' : r < .75 ? 'oak' : r < .9 ? 'rock' : 'bush', x, y, 1)
  }
  return list
})()

export const GRASS = ['#8ccb52', '#83c24c', '#96d45a', '#7cba48'], WILD = ['#6fae45', '#67a43f', '#78b84d', '#5e9a3b'], SAND = ['#e2c48c', '#d8b87d', '#ecd19b', '#cfae72'], WATER = ['#58b7d4', '#51aecc', '#64c2dc', '#79cfe4']
export function speckle(colors){
  const c = Object.assign(document.createElement('canvas'), {width: 128, height: 128}), g = c.getContext('2d')
  let seed = colors[0].charCodeAt(2)*97+5
  const rnd = n => (seed = seed*16807%2147483647)%n
  g.fillStyle = colors[0]; g.fillRect(0, 0, 128, 128)
  for (let i = 0; i < 26; i++) { g.fillStyle = colors[1+rnd(3)]; g.globalAlpha = .35; const x = rnd(128), y = rnd(128), r = 6+rnd(16); for (const [a, b] of [[0, 0], [128, 0], [0, 128], [128, 128]]) { g.beginPath(); g.ellipse(x-a, y-b, r*1.7, r*.8, 0, 0, 7); g.fill() } }
  g.globalAlpha = 1
  for (let i = 0; i < 230; i++) { g.fillStyle = colors[1+rnd(3)]; g.fillRect(rnd(126), rnd(127), 2+rnd(2), 1+rnd(2)) }
  return c
}

export class Land {
  constructor(canvas, assets, {onTap = () => {}, onDrop = () => {}, onHold = () => {}} = {}){
    Object.assign(this, {canvas, assets, onTap, onDrop, onHold, cam: {x: 0, y: LOT*H, z: 1}, things: [], people: [], marks: [], floats: [], sel: null, ghost: null, dirty: true, on: false, blocked: null})
    this.g = canvas.getContext('2d')
    this.base = document.createElement('canvas')
    this.tex = [GRASS, WILD, SAND, WATER].map(speckle)
    this.ready = table(assets).then(() => { this.dirty = true })
    for (const o of SCENE) this.pic(o.name)
    this.gestures()
    new ResizeObserver(() => this.resize()).observe(canvas)
    this.resize()
  }
  resize(){
    const {clientWidth: w, clientHeight: h} = this.canvas, dpr = min(2, devicePixelRatio || 1)
    if (!w || w === this.w && h === this.h && dpr === this.dpr) return
    const first = !this.w
    Object.assign(this, {w, h, dpr})
    this.canvas.width = this.base.width = round(w*dpr)
    this.canvas.height = this.base.height = round(h*dpr)
    if (first) this.fit()
    this.dirty = true
  }
  // 성벽까지 화면에 알맞게 들어오는 크기
  fit(){ this.cam = {x: 0, y: LOT*H-8, z: clamp(max(this.w/(22*2*W), this.h/(27*2*H)), .42, 1.3)}; this.dirty = true }
  least(){ return clamp(min(this.w/(30*2*W), this.h/(34*2*H)), .3, .8) }
  zoom(k, px = this.w/2, py = this.h/2){
    const c = this.cam, z = clamp(c.z*k, this.least(), 2.2), a = this.world(px, py)
    c.z = z
    c.x = a[0]-(px-this.w/2)/z
    c.y = a[1]-(py-this.h/2)/z
    this.hem()
  }
  hem(){ const c = this.cam; c.x = clamp(c.x, -LOT*W, LOT*W); c.y = clamp(c.y, -40, LOT*2*H+60); this.dirty = true }
  center(x, y){ this.cam.x = (x-y)*W; this.cam.y = (x+y)*H; this.hem() }
  world(px, py){ const c = this.cam; return [(px-this.w/2)/c.z+c.x, (py-this.h/2)/c.z+c.y] }
  screen(x, y, h = 0){ const c = this.cam; return [((x-y)*W-c.x)*c.z+this.w/2, ((x+y)*H-h*39.2-c.y)*c.z+this.h/2] }
  cell(px, py){ const [a, b] = this.world(px, py); return [(a/W+b/H)/2, (b/H-a/W)/2] }

  // ── 놓인 것들 ──
  pic(name){
    let p = pics.get(name)
    if (!p) {
      p = new Image()
      p.src = `${this.assets.realm}land/${name}.webp${name[0] === '.' ? '' : '?v='+this.assets.v}`   // ui 그림은 스타일과 같은 주소라야 두 번 받지 않아요
      p.onload = () => { p.ok = true; this.dirty = true }
      pics.set(name, p)
    }
    return p.ok ? p : null
  }
  // scene: {b: [{i, k, x, y, l}], walls: [열두 칸], jobs: [{i, at, end}]}, size(kind) 는 칸 수
  layout(scene, size){
    this.scene = scene
    this.size = size
    const list = SCENE.map(o => ({...o, tree: true})), at = new Map(scene.b.filter(b => b.k === 'fence').map(b => [b.x+','+b.y, b]))
    for (const b of scene.b) {
      const n = size(b.k), building = scene.jobs?.find(j => j.i === b.i)
      const name = !b.l ? 'site'+n : LEVELED.has(b.k) ? `${b.k}-${lookOf(b.k, b.l)}` : b.k !== 'fence' ? b.k :
        (at.has(`${b.x},${b.y-1}`) || at.has(`${b.x},${b.y+1}`)) && !at.has(`${b.x-1},${b.y}`) && !at.has(`${b.x+1},${b.y}`) ? 'fence2' : 'fence'
      list.push({name, x: b.x, y: b.y, n, b, job: building, flat: b.k === 'path'})
    }
    scene.walls.forEach((level, n) => {
      const [x, y, w, d] = wallAt(n), look = wallLook(level)
      list.push({name: n === GATE ? 'gate'+look : 'wall'+(w > d ? 'x' : 'y')+look, x, y, w, d, wall: n})
    })
    for (const [x, y, a, b] of [[-1, -1, 0, 11], [LOT, -1, 2, 3], [LOT, LOT, 5, 8], [-1, LOT, 6, 9]]) list.push({name: 'post'+wallLook(min(scene.walls[a], scene.walls[b])), x, y, n: 1})
    for (const o of list) { o.w ??= o.n; o.d ??= o.n }
    this.things = sort(list)
    this.blocked = new Uint8Array(LOT*LOT)
    for (const o of this.things) if (o.b && !o.flat) for (let y = o.y; y < o.y+o.d; y++) for (let x = o.x; x < o.x+o.w; x++) if (o.b.k !== 'yard' || y < o.y+2) this.blocked[y*LOT+x] = 1
    for (const p of this.people) if (p.path && this.blocked[floor(p.y)*LOT+floor(p.x)]) this.drop(p)
    this.dirty = true
  }
  free(x, y, n, skip){
    return x >= 0 && y >= 0 && x+n <= LOT && y+n <= LOT && this.scene.b.every(b => b.i === skip || x+n <= b.x || b.x+this.size(b.k) <= x || y+n <= b.y || b.y+this.size(b.k) <= y)
  }
  // (x, y) 에서 가장 가까운 빈자리
  room(n, x, y, skip){
    let best = null
    for (let j = 0; j <= LOT-n; j++) for (let i = 0; i <= LOT-n; i++) {
      const d = hypot(i-x, j-y)
      if ((!best || d < best[2]) && this.free(i, j, n, skip)) best = [i, j, d]
    }
    return best
  }

  // ── 사람들 ── 장수는 {unit}, 병사는 {troop: 병종}. at 이 있으면 그 자리에 서 있어요.
  crowd(list){
    const turn = this.turn = (this.turn || 0)+1
    this.people = this.people.filter(p => list.some(q => q.key === p.key && !q.at === !p.at))
    return Promise.all(list.map(q => {
      const old = this.people.find(p => p.key === q.key)
      if (old) { if (q.at) [old.x, old.y] = q.at; return }
      // 서 있는 그림이 오는 대로 세우고, 걷는 그림이 마저 오면 걸어요.
      const come = (idle, walk) => {
        if (turn !== this.turn) return
        const p = {...q, idle, walk, dir: 1, t: Math.random()*9, wait: Math.random()*3, k: q.unit ? .44 : .56}
        if (q.at) [p.x, p.y] = q.at
        else this.drop(p)
        this.people.push(p)
        return p
      }
      const move = p => { if (p && !q.at) figure(this.assets, q.unit, 'walk', 1, 2).then(walk => { p.walk = walk }).catch(() => {}) }
      return (q.unit ? figure(this.assets, q.unit).then(idle => move(come(idle))) : soldier(this.assets, q.troop).then(set => { come(...set) })).catch(() => {})
    }))
  }
  drop(p){
    for (let i = 0; i < 60; i++) { const x = floor(Math.random()*LOT), y = floor(Math.random()*LOT); if (!this.blocked?.[y*LOT+x]) { p.x = x+.5; p.y = y+.5; break } }
    p.x ??= 10.5; p.y ??= 19.5
    p.path = []
  }
  // 빈 칸으로만 걷는 가장 짧은 길
  route(p){
    const from = floor(p.y)*LOT+floor(p.x), prev = new Int16Array(LOT*LOT).fill(-1), queue = [from]
    prev[from] = from
    for (let i = 0; i < queue.length; i++) { const c = queue[i], x = c%LOT; for (const n of [x ? c-1 : -1, x < LOT-1 ? c+1 : -1, c-LOT, c+LOT]) if (n >= 0 && n < LOT*LOT && prev[n] < 0 && !this.blocked[n]) { prev[n] = c; queue.push(n) } }
    if (queue.length < 4) return []
    const path = []
    for (let c = queue[floor(Math.random()*queue.length)]; c !== from; c = prev[c]) path.push([c%LOT+.5, floor(c/LOT)+.5])
    return path.reverse()
  }
  live(dt){
    for (const p of this.people) {
      p.t += dt
      if (p.say && p.t > p.till) p.say = null
      if (p.at) continue
      if (p.wait > 0 || !(p.walk?.n > 1)) { p.wait -= dt; continue }
      if (!p.path.length) { p.path = this.route(p); if (!p.path.length) p.wait = 5; continue }
      const [x, y] = p.path[0], d = hypot(x-p.x, y-p.y), v = p.unit ? 1.15 : 1.5, step = min(d, v*dt), sx = (x-p.x)-(y-p.y)
      if (abs(sx) > .01) p.dir = sx > 0 ? 1 : -1
      p.x += (x-p.x)/(d || 1)*step
      p.y += (y-p.y)/(d || 1)*step
      if (d < .02) { p.path.shift(); if (!p.path.length) p.wait = 2+Math.random()*7 }
    }
  }
  body(g, p){
    const moving = !p.at && p.wait <= 0 && p.walk?.n > 1, set = moving ? p.walk : p.idle, f = set[floor(p.t*(moving ? p.unit ? 13 : 10 : 3.3))%set.n], z = this.cam.z*p.k, [x, y] = this.screen(p.x, p.y)
    g.fillStyle = '#1c2a1a55'
    g.beginPath(); g.ellipse(x, y, 13*this.cam.z, 5*this.cam.z, 0, 0, 7); g.fill()
    g.save()
    g.translate(x, y)
    g.scale(p.dir*z, z)
    g.drawImage(f, -set.ax, -set.ay)
    g.restore()
    p.box = [x-30*this.cam.z, y-62*this.cam.z, 60*this.cam.z, 66*this.cam.z]
  }

  // ── 그리기 ──
  shape(g, pts){ g.beginPath(); pts.forEach(([x, y], i) => { const s = this.screen(x, y); i ? g.lineTo(...s) : g.moveTo(...s) }); g.closePath() }
  fill(g, pts, tex){
    const c = this.cam, p = g.createPattern(this.tex[tex], 'repeat'), z = c.z, m = new DOMMatrix([z, 0, 0, z, this.w/2-c.x*z, this.h/2-c.y*z])
    p.setTransform(m)
    this.shape(g, pts)
    g.fillStyle = p
    g.fill()
  }
  ground(g){
    const far = 60
    g.fillStyle = WILD[0]
    g.fillRect(0, 0, this.w, this.h)
    this.fill(g, [[-far, -far], [far, -far], [far, far], [-far, far]], 1)
    const band = (a, b, tex) => this.fill(g, [[a, -far], [b, -far], [b, far], [a, far]], tex)
    band(25, 30.6, 2)
    band(25.5, 30.1, 3)
    this.fill(g, [[8, LOT+.6], [12, LOT+.6], [11.8, far], [8.2, far]], 2)
    this.fill(g, [[-1, -1], [LOT+1, -1], [LOT+1, LOT+1], [-1, LOT+1]], 2)
    this.fill(g, [[0, 0], [LOT, 0], [LOT, LOT], [0, LOT]], 0)
    g.beginPath()
    for (let y = 0; y < LOT; y++) for (let x = y%2; x < LOT; x += 2) { const a = this.screen(x, y), b = this.screen(x+1, y), c = this.screen(x+1, y+1), d = this.screen(x, y+1); g.moveTo(...a); g.lineTo(...b); g.lineTo(...c); g.lineTo(...d) }
    g.fillStyle = '#ffffe014'
    g.fill()
  }
  thing(g, o, alpha = 1){
    const p = this.pic(o.name), a = art?.[o.name]
    if (!p || !a) return
    const [x, y] = this.screen(o.x, o.y), k = this.cam.z/2
    if (x+a[3]*k < 0 || x-a[1]*k > this.w || y-a[2]*k > this.h || y+a[4]*k < 0) return
    g.globalAlpha = alpha
    g.drawImage(p, x-a[1]*k, y-a[2]*k, a[3]*k, a[4]*k)
    g.globalAlpha = 1
    o.box = [x-a[1]*k, y-a[2]*k, a[3]*k, a[4]*k]
  }
  bake(){
    const g = this.base.getContext('2d')
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0)
    g.imageSmoothingQuality = 'high'
    this.ground(g)
    const moving = this.ghost?.i
    for (const o of this.things) if (o.flat && o.b.i !== moving) this.thing(g, o)
    for (const o of this.things) if (!o.flat && (!o.b || o.b.i !== moving)) this.thing(g, o)
    this.dirty = false
  }
  frame(dt){
    if (!this.w || typeof art?.then === 'function' || !art) return
    this.live(dt)
    if (this.dirty) this.bake()
    const g = this.g
    g.setTransform(1, 0, 0, 1, 0, 0)
    g.drawImage(this.base, 0, 0)
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0)
    g.imageSmoothingQuality = 'high'
    if (this.sel) this.ring(g, this.sel)
    // 사람을 그린 뒤, 그 사람을 가리는 건물만 다시 덮어 그려요.
    for (const p of this.people.sort((a, b) => a.x+a.y-b.x-b.y)) {
      this.body(g, p)
      const [x, y, w, h] = p.box
      for (const o of this.things) if (!o.flat && o.box && (p.x <= o.x || p.y <= o.y) && p.x < o.x+o.w && p.y < o.y+o.d && !(p.at && o.b?.k === 'yard') && o.box[0] < x+w && x < o.box[0]+o.box[2] && o.box[1] < y+h && y < o.box[1]+o.box[3]) this.thing(g, o)
    }
    if (this.ghost) this.phantom(g)
    this.signs(g, dt)
  }
  ring(g, o){
    const {x, y, w, d} = o, on = this.things.find(t => o.wall === undefined ? t.b?.i === o.i : t.wall === o.wall)
    this.shape(g, [[x, y], [x+w, y], [x+w, y+d], [x, y+d]])
    g.fillStyle = '#ffe37a66'; g.fill()
    g.lineWidth = 2.5; g.strokeStyle = '#fff6c9'; g.stroke()
    if (on) this.thing(g, on)
  }
  phantom(g){
    const {x, y, n, ok, name} = this.ghost, w = n
    g.beginPath()
    for (let i = 0; i <= LOT; i++) { g.moveTo(...this.screen(i, 0)); g.lineTo(...this.screen(i, LOT)); g.moveTo(...this.screen(0, i)); g.lineTo(...this.screen(LOT, i)) }
    g.lineWidth = 1; g.strokeStyle = '#ffffff40'; g.stroke()
    this.shape(g, [[x, y], [x+w, y], [x+w, y+w], [x, y+w]])
    g.fillStyle = ok ? '#7dff6a80' : '#ff5a4a90'; g.fill()
    g.lineWidth = 2; g.strokeStyle = ok ? '#e8ffd9' : '#ffd9d2'; g.stroke()
    this.thing(g, {name, x, y}, .86)
  }
  // 거두기 표시, 공사 막대, 떠오르는 숫자, 말풍선
  signs(g, dt){
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    const font = (size, weight = 800) => { g.font = `${weight} ${size}px "Pretendard Variable",Pretendard,sans-serif` }
    for (const m of this.marks) {
      const [x, y] = this.screen(m.x, m.y, m.h || 0)
      if (m.kind === 'job') {
        const w = clamp(74*this.cam.z, 56, 96), p = m.part()
        g.fillStyle = INK; g.fillRect(x-w/2-2, y, w+4, 10)
        g.fillStyle = '#6b3a24'; g.fillRect(x-w/2, y+2, w, 6)
        g.fillStyle = '#e9ab3a'; g.fillRect(x-w/2, y+2, w*p, 6)
        g.fillStyle = '#ffe28f'; g.fillRect(x-w/2, y+2, w*p, 2)
        for (const s of [-1, 1]) { g.fillStyle = INK; g.fillRect(x+s*(w/2+2)-4, y-2, 8, 14); g.fillStyle = '#dcae54'; g.fillRect(x+s*(w/2+2)-2, y, 4, 10) }
        font(13); outline(g, m.text(), x, y-10)
        m.box = [x-w/2, y-11, w, 22]
      } else if (!m.when || m.when()) {
        // 거둘 때가 된 물건이 건물 위에서 가볍게 들썩여요. 가득 차면 더 크게 보여요.
        const r = clamp(24*this.cam.z, 20, 34)*(m.full?.() ? 1.2 : 1), b = Math.abs(Math.sin(performance.now()/420+m.x))*-5, sheet = this.pic('../ui/things'), n = THINGS.split(' ').indexOf(m.pic)
        g.fillStyle = '#1c2a1a55'; g.beginPath(); g.ellipse(x, y+r*.92, r*.62, r*.2, 0, 0, 7); g.fill()
        if (sheet) g.drawImage(sheet, n%6*112, floor(n/6)*112, 112, 112, x-r, y-r+b, 2*r, 2*r)
        m.box = [x-r-4, y-r-8, 2*r+8, 2*r+14]
      } else m.box = null
    }
    for (const p of this.people) if (p.say) {
      const [x, y] = this.screen(p.x, p.y), s = 13, lines = p.say
      font(s, 700)
      const w = max(...lines.map(t => g.measureText(t).width))+18, h = lines.length*18+10, X = clamp(x, w/2+6, this.w-w/2-6), Y = y-60*this.cam.z-h/2
      g.fillStyle = INK; box(g, X-w/2-2, Y-h/2-2, w+4, h+4, 4); g.fill()
      g.beginPath(); g.moveTo(x-7, Y+h/2+1); g.lineTo(x+7, Y+h/2+1); g.lineTo(x+1, Y+h/2+10); g.fill()
      g.fillStyle = '#f5e7c7'; box(g, X-w/2, Y-h/2, w, h, 2.5); g.fill()
      g.fillStyle = INK; lines.forEach((t, i) => g.fillText(t, X, Y-h/2+14+i*18))
    }
    this.floats = this.floats.filter(f => (f.t += dt) < 1.5)
    for (const f of this.floats) {
      const [x, y] = this.screen(f.x, f.y, f.h || 1.4)
      font(17, 900); g.globalAlpha = min(1, (1.5-f.t)*2); outline(g, f.text, x, y-f.t*34, f.color || '#ffe28f'); g.globalAlpha = 1
    }
  }
  float(o, text, color){ this.floats.push({x: o.x+o.w/2, y: o.y+o.d/2, text, color, t: 0}) }
  start(){
    if (this.on) return
    this.on = true
    let last = performance.now()
    const tick = t => {
      if (!this.on) return
      this.raf = requestAnimationFrame(tick)
      const dt = (t-last)/1000
      if (document.hidden || this.canvas.closest('[inert]') || dt < (this.dirty || this.drag ? .012 : .03)) return   // 전투가 덮고 있으면 쉬어요
      last = t
      this.frame(min(dt, .1))
    }
    this.raf = requestAnimationFrame(tick)
  }
  stop(){ this.on = false; cancelAnimationFrame(this.raf) }

  // ── 누르고 끌기 ──
  hit(px, py){
    const inside = r => r && px >= r[0] && px <= r[0]+r[2] && py >= r[1] && py <= r[1]+r[3]
    const mark = [...this.marks].reverse().find(m => inside(m.box))
    if (mark) return {mark, o: this.things.find(t => t.b?.i === mark.i)}
    const [cx, cy] = this.cell(px, py)
    for (let i = this.people.length-1; i >= 0; i--) { const p = this.people[i], b = p.box; if (p.unit && b && px > b[0]+b[2]*.25 && px < b[0]+b[2]*.75 && py > b[1]+b[3]*.2 && py < b[1]+b[3]) return {person: p} }
    for (let i = this.things.length-1; i >= 0; i--) {
      const o = this.things[i]
      if (o.tree || !o.b && o.wall === undefined) continue
      if (cx >= o.x && cx < o.x+o.w && cy >= o.y && cy < o.y+o.d || inside(o.box) && this.solid(o, px, py)) return {o}
    }
    return {}
  }
  solid(o, px, py){
    const a = art[o.name], k = this.cam.z/2, g = (this.eye ||= Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d', {willReadFrequently: true}))
    g.clearRect(0, 0, 1, 1)
    g.drawImage(this.pic(o.name), (px-o.box[0])/k, (py-o.box[1])/k, 1, 1, 0, 0, 1, 1)
    return g.getImageData(0, 0, 1, 1).data[3] > 160 && a
  }
  gestures(){
    const el = this.canvas, at = new Map()
    let start = null, pinch = 0
    const spot = e => { const r = el.getBoundingClientRect(); return [e.clientX-r.left, e.clientY-r.top] }
    el.addEventListener('pointerdown', e => {
      el.setPointerCapture(e.pointerId)
      const p = spot(e)
      at.set(e.pointerId, p)
      if (at.size === 2) { const [a, b] = [...at.values()]; pinch = hypot(a[0]-b[0], a[1]-b[1]); start = null; return }
      const G = this.ghost, [cx, cy] = this.cell(...p)
      start = {p, moved: false, ghost: G && cx >= G.x-.6 && cx < G.x+G.n+.6 && cy >= G.y-.6 && cy < G.y+G.n+.6 ? [cx-G.x, cy-G.y] : null}
      if (!G && this.sel?.i) { const o = this.hit(...p).o; if (o?.b?.i === this.sel.i) start.lift = o }
    })
    el.addEventListener('pointermove', e => {
      const old = at.get(e.pointerId)
      if (!old) return
      const p = spot(e)
      at.set(e.pointerId, p)
      if (at.size === 2) {
        const [a, b] = [...at.values()], d = hypot(a[0]-b[0], a[1]-b[1])
        if (pinch) this.zoom(d/pinch, (a[0]+b[0])/2, (a[1]+b[1])/2)
        pinch = d
        return
      }
      if (!start) return
      if (!start.moved && hypot(p[0]-start.p[0], p[1]-start.p[1]) < 7) return
      if (!start.moved && start.lift) { const o = start.lift, c = this.cell(...start.p); this.onHold(o); if (this.ghost) start.ghost = [c[0]-o.x, c[1]-o.y] }
      start.moved = this.drag = true
      if (start.ghost) { const c = this.cell(...p); this.carry(round(c[0]-start.ghost[0]), round(c[1]-start.ghost[1])) }
      else { this.cam.x -= (p[0]-old[0])/this.cam.z; this.cam.y -= (p[1]-old[1])/this.cam.z; this.hem() }
    })
    const end = e => {
      const p = at.get(e.pointerId)
      at.delete(e.pointerId)
      pinch = 0
      this.drag = false
      if (!start || !p) return
      const s = start
      start = null
      if (e.type === 'pointercancel') return
      if (s.moved) { if (s.ghost) this.onDrop() }
      else if (this.ghost) { const c = this.cell(...p); this.carry(round(c[0]-this.ghost.n/2), round(c[1]-this.ghost.n/2)) }
      else this.onTap(this.hit(...p))
    }
    el.addEventListener('pointerup', end)
    el.addEventListener('pointercancel', end)
    el.addEventListener('wheel', e => { e.preventDefault(); this.zoom(Math.exp(-e.deltaY*.0014), ...spot(e)) }, {passive: false})
  }
  carry(x, y){
    const G = this.ghost
    x = clamp(x, 0, LOT-G.n); y = clamp(y, 0, LOT-G.n)
    if (x === G.x && y === G.y) return
    Object.assign(G, {x, y, ok: this.free(x, y, G.n, G.i)})
    G.moved?.()
  }
  // kind 를 들고 놓을 자리를 골라요. from 이 있으면 이미 있는 것을 옮기는 거예요.
  hold(kind, {from, moved} = {}){
    const n = this.size(kind), c = this.cell(this.w/2, this.h*.45), spot = from ? [from.x, from.y] : this.room(n, c[0]-n/2, c[1]-n/2) || [0, 0]
    const name = from ? this.things.find(o => o.b?.i === from.i).name : LEVELED.has(kind) ? kind+'-1' : kind
    this.ghost = {kind, n, x: spot[0], y: spot[1], i: from?.i, name, moved}
    this.ghost.ok = this.free(spot[0], spot[1], n, from?.i)
    this.sel = null
    this.dirty = true
  }
  let_go(){ this.ghost = null; this.dirty = true }
}

const INK = '#2a1913'
function box(g, x, y, w, h, r){ g.beginPath(); g.roundRect(x, y, w, h, r) }
function outline(g, text, x, y, color = '#fff8e6'){ g.lineJoin = 'round'; g.lineWidth = 4; g.strokeStyle = INK; g.strokeText(text, x, y); g.fillStyle = color; g.fillText(text, x, y) }

// 겹쳐 보이는 것끼리 뒤에 있는 것부터 그리도록 줄을 세워요.
function sort(list){
  const out = [], state = new Map(), behind = (a, b) => (a.x+a.w <= b.x+1e-6 || a.y+a.d <= b.y+1e-6) && !(b.x+b.w <= a.x+1e-6 || b.y+b.d <= a.y+1e-6)
  const near = (a, b) => a.x-a.y-a.d < b.x+b.w-b.y+1.2 && b.x-b.y-b.d < a.x+a.w-a.y+1.2
  const visit = o => {
    if (state.has(o)) return
    state.set(o, 1)
    for (const p of list) if (p !== o && near(p, o) && behind(p, o)) visit(p)
    out.push(o)
  }
  list.sort((a, b) => a.x+a.y+(a.w+a.d)/2-b.x-b.y-(b.w+b.d)/2)
  list.forEach(visit)
  return out
}
