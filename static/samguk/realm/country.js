// 천하도의 땅: 구역 번호가 같으면 강과 길, 다리, 숲이 늘 같은 자리에 있어요. 한 구역에 성 스물네 자리가 있어요.
import {SAND, WATER, WILD, GRASS, speckle} from './land.js'

export const WIDE = 1440, TALL = 960
const {floor, hypot, PI} = Math, COLS = 6, ROWS = 4, CW = WIDE/COLS, CH = TALL/ROWS
const shift = r => r%2 ? .2 : -.2, spot = (c, r) => [(c+.5+shift(r))*CW, (r+.62)*CH]
// 먼저 생긴 성이 가운데에 놓여요.
const ORDER = [8, 9, 14, 15, 7, 13, 10, 16, 2, 3, 20, 21, 1, 4, 19, 22, 6, 12, 11, 17, 0, 5, 18, 23]
export const site = slot => spot(ORDER[slot]%COLS, floor(ORDER[slot]/COLS))

const dice = seed => () => (seed = seed*16807%2147483647)/2147483647
// 점들을 차례로 지나는 매끄러운 곡선
function curve(pts, step = 14){
  const out = [], at = i => pts[Math.max(0, Math.min(pts.length-1, i))]
  for (let i = 0; i < pts.length-1; i++) for (let u = 0; u < 1; u += 1/step) {
    const [a, b, c, d] = [at(i-1), at(i), at(i+1), at(i+2)], f = k => .5*(2*b[k]+(c[k]-a[k])*u+(2*a[k]-5*b[k]+4*c[k]-d[k])*u*u+(3*b[k]-a[k]-3*c[k]+d[k])*u*u*u)
    out.push([f(0), f(1)])
  }
  return [...out, pts.at(-1)]
}
function plan(zone){
  const rnd = dice(zone*7919+31), gap = [2, 1, 3][zone%3], ends = zone%2 ? [0, 2] : [1, 3]
  const river = curve([[(gap+1.5)*CW, -80], ...Array.from({length: ROWS}, (_, r) => [(gap+1+shift(r))*CW, (r+.62)*CH]), [(gap+.6)*CW, TALL+90]])
  // 길: 모든 자리가 이어지도록 고르고, 강은 다리 두 곳으로만 건너요.
  const edges = []
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
    if (c < COLS-1 && (c !== gap || ends.includes(r))) edges.push([c === gap ? -1 : rnd(), [c, r], [c+1, r], c === gap])
    if (r < ROWS-1) edges.push([rnd()*.9, [c, r], [c, r+1], false])
  }
  const root = Array.from({length: COLS*ROWS}, (_, i) => i), top = i => root[i] === i ? i : top(root[i]), roads = [], bridges = []
  for (const [w, a, b, over] of edges.sort((p, q) => p[0]-q[0])) {
    const i = top(a[1]*COLS+a[0]), j = top(b[1]*COLS+b[0])
    if (i === j && !over && w < .84) continue
    root[i] = j
    const p = spot(...a), q = spot(...b), m = [(p[0]+q[0])/2, (p[1]+q[1])/2], k = over ? 0 : (rnd()-.5)*46, d = hypot(q[0]-p[0], q[1]-p[1])
    roads.push(curve([p, [m[0]-(q[1]-p[1])/d*k, m[1]+(q[0]-p[0])/d*k], q], 10))
    if (over) bridges.push(m)
  }
  return {rnd, river, roads, bridges}
}
const near = (x, y, pts, d) => pts.some(p => hypot(p[0]-x, p[1]-y) < d)
const load = (assets, name) => new Promise(done => { const i = new Image(); i.onload = () => done([name, i]); i.onerror = () => done([name, null]); i.src = `${assets.realm}land/${name}.webp?v=${assets.v}` })
const WOODS = ['grove1', 'grove2', 'pine', 'oak', 'plum', 'rock', 'bush', 'farm-1', 'farm-2']

// built: 자리 번호들. 성이 있는 자리 옆에는 밭을 그려요.
export async function paint(canvas, assets, zone, built){
  const {rnd, river, roads, bridges} = plan(zone), k = Math.min(2, Math.max(1, devicePixelRatio || 1))
  const [art, pics] = await Promise.all([fetch(`${assets.realm}land/art.json?v=${assets.v}`).then(r => r.json()), Promise.all(WOODS.map(n => load(assets, n))).then(Object.fromEntries)])
  canvas.width = WIDE*k
  canvas.height = TALL*k
  const g = canvas.getContext('2d'), tex = colors => { const p = g.createPattern(speckle(colors), 'repeat'); p.setTransform(new DOMMatrix([.7, 0, 0, .7, 0, 0])); return p }
  const line = (pts, width, style, dash = []) => { g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.lineWidth = width; g.strokeStyle = style; g.setLineDash(dash); g.stroke(); g.setLineDash([]) }
  g.scale(k, k)
  g.lineCap = g.lineJoin = 'round'
  g.fillStyle = tex(WILD)
  g.fillRect(0, 0, WIDE, TALL)
  // 볕이 드는 들판
  const grass = tex(GRASS), sites = Array.from({length: 24}, (_, i) => site(i))
  const round = (x, y, w, h, style) => { g.fillStyle = style; g.beginPath(); g.ellipse(x, y, w, h, 0, 0, 2*PI); g.fill() }
  g.globalAlpha = .16
  for (const [x, y] of sites) { const [a, b] = [(rnd()-.5)*50, 100+rnd()*45]; for (let i = 0; i < 6; i++) round(x+a, y+6, b*(1.25-i*.13), b*(1.25-i*.13)*.56, grass) }
  g.globalAlpha = 1
  const sand = tex(SAND), water = tex(WATER)
  line(river, 84, '#58883a'); line(river, 78, sand); line(river, 56, '#3f93b4'); line(river, 50, water)
  line(river.map(([x, y]) => [x-11, y]), 2.5, '#d8f4fb80', [26, 58]); line(river.map(([x, y]) => [x+12, y+20]), 2.5, '#d8f4fb66', [18, 74])
  for (const r of roads) line(r, 16, '#a9824f')
  for (const [x, y] of sites) round(x, y, 45, 24, '#a9824f')
  for (const r of roads) line(r, 11.5, sand)
  for (const [x, y] of sites) round(x, y, 42.5, 21.5, sand)
  for (const [x, y] of bridges) {
    g.fillStyle = '#1d2a3055'; g.fillRect(x-50, y+10, 100, 12)
    g.fillStyle = '#6d4328'; g.fillRect(x-54, y-15, 108, 30)
    for (let i = 0; i < 12; i++) { g.fillStyle = i%2 ? '#b07a48' : '#bd8853'; g.fillRect(x-53+i*9, y-12, 8, 24) }
    g.fillStyle = '#8a5633'; g.fillRect(x-56, y-18, 112, 5); g.fillRect(x-56, y+13, 112, 5)
    g.fillStyle = '#4d2d1b'; for (const i of [-56, -20, 16, 51]) { g.fillRect(x+i, y-22, 5, 10); g.fillRect(x+i, y+9, 5, 11) }
  }
  const things = [], put = (name, x, y, z) => things.push({name, x, y, z}), ways = roads.flat()
  for (const slot of built) { const [x, y] = site(slot), left = rnd() < .5 ? -1 : 1; for (const s of [left, -left]) if (!near(x+s*88, y+20, river, 74) && !near(x+s*88, y+26, ways, 30)) { put(rnd() < .5 ? 'farm-1' : 'farm-2', x+s*88, y+4, .2); break } }
  for (let i = 0; i < 900 && things.length < 190; i++) {
    const x = rnd()*(WIDE+60)-30, y = rnd()*(TALL+40)-10, r = rnd(), big = r < .4
    if (near(x, y, sites, big ? 104 : 84) || near(x, y, river, big ? 78 : 56) || near(x, y, ways, big ? 48 : 24) || things.some(t => hypot(t.x-x, (t.y-y)*1.6) < (big ? 54 : 26))) continue
    put(big ? r < .2 ? 'grove1' : 'grove2' : r < .6 ? 'pine' : r < .78 ? 'oak' : r < .82 ? 'plum' : r < .92 ? 'bush' : 'rock', x, y, .27)
  }
  g.imageSmoothingQuality = 'high'
  for (const t of things.sort((a, b) => a.y-b.y)) if (pics[t.name]) { const a = art[t.name], [w, h] = [a[3]*t.z, a[4]*t.z]; g.drawImage(pics[t.name], t.x-w/2, t.y-h*.7, w, h) }
}
