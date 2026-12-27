// 첫 화면: 영지 위에 머리 막대와 메뉴를 얹고, 주소 뒤 #이름 에 맞는 판을 열어요.
import {$, $$, app, art, bar, bit, boot, button, go, html, icon, issue, mute, now, num, on, pop, put, screens, setup, sfx, sound, speaker, strength, toast, unpop, watch, wire} from './core.js'
import {armyCap, armyNow, chatter, grainCap, hands, lv, mount, refresh, schedule} from './estate.js'

const root = $('#realm'), panel = $('.rl-panel', root), body = $('.rl-body', panel), E = () => app.S.estate
const NAV = [['home', '영지', 'home'], ['war', '전역', 'war'], ['world', '천하도', 'map'], ['arena', '결투장', 'arena'], ['officers', '장수', 'officer'], ['inn', '객잔', 'inn']]
const FILES = {war: './war.js', logs: './war.js', world: './world.js', visit: './world.js', mail: './world.js', arena: './arena.js', inn: './inn.js', codex: './inn.js', muster: './squad.js',
  rally: './quests.js', legends: './quests.js', league: './quests.js', story: './story.js'}
let map, current = 'home', turn = 0

// ── 머리 막대 ──
export const pills = () => {
  const e = E(), cap = grainCap(), army = armyNow(), most = armyCap(), idle = hands()-e.jobs.length
  return html`${button('reapAll', html`${bit('rice')}<b>${num(e.grain)}</b>${bar(e.grain/cap, e.grain >= cap ? 'full' : '')}`, {cls: 'pill', title: `군량 ${num(e.grain)} / ${num(cap)}. 누르면 농장을 모두 거둬요.`})}${
    button('levy', html`${bit('troop')}<b>${num(army)}</b>${bar(army/most)}`, {cls: 'pill', title: `병사 ${num(army)} / ${num(most)}명. 누르면 징병해요.`})}${
    button('mission', html`${bit('token')}<b>${num(app.S.points)}</b>`, {cls: 'pill', title: `영입점 ${num(app.S.points)}. 누르면 일일 미션을 봐요.`})}${
    button('shop', html`${bit('build')}<b>${idle}/${hands()}</b>`, {v: 'work', cls: 'pill hand', title: `쉬는 일꾼 ${idle}명. 누르면 짓기를 열어요.`})}`
}
const today = () => new Date(now()+9*3600000).toISOString().slice(0, 10)
export const due = () => { const w = app.S.welcome || {}; return (w.claimed || 0) < 7 && (w.last || '') < today() || (app.rally?.rows || []).some(r => r.ready) }
function quick(){
  const ready = app.missions?.game.filter(m => m.ready).length || 0, gifts = due(), mail = app.fort?.pending || 0
  return html`${button('mission', html`${art('mission')}<span>미션</span>${ready ? html`<em>${ready}</em>` : ''}`)}${button('go', html`${art('gift')}<span>행사</span>${gifts ? html`<em class="dot"></em>` : ''}`, {v: 'rally'})}${
    app.link.world ? button('go', html`${art('mail')}<span>서신</span>${mail ? html`<em>${mail}</em>` : ''}`, {v: 'mail'}) : ''}${button('go', html`${art('scroll')}<span>열전</span>${ready4legend() ? html`<em class="dot"></em>` : ''}`, {v: 'legends'})}${button('menu', html`${art('menu')}<span>메뉴</span>`)}`
}
const ready4legend = () => Object.values(app.S.legends || {}).some(r => r.done && !r.recruited)
// 처음 온 사람이 무엇을 할지 한 줄로 알려 줘요. 다 해 본 사람에게는 나오지 않아요.
function tip(){
  const S = app.S, has = k => E().b.some(b => b.k === k)
  return !has('farm') ? ['농장을 지어 군량을 모아요', 'hold', 'farm'] : S.level === 0 ? ['첫 전투 1-1에 나서요', 'go', 'war'] : S.first ? ['객잔에서 노식을 만나요', 'go', 'inn'] :
    !has('spear') ? ['창병 병영을 지어요', 'hold', 'spear'] : S.level < 3 ? [`1-${S.level+1} 전투에 나서요`, 'go', 'war'] : !has('yard') ? ['훈련장을 지어 장수를 키워요', 'hold', 'yard'] :
    lv('yard') && !E().yard.some(Boolean) ? ['훈련장에 장수를 맡겨요', 'yard', ''] : null
}
function hud(){
  const f = app.fort, step = tip()
  put($('.rl-plate', root), button('castle', html`<span class="lvl">${lv('hall')}</span><span><b>${f?.name || '내 성'}</b><small>전력 ${num(app.S.team.reduce((sum, c) => sum+strength(c), 0))}</small></span>`, {title: '내 성 정보'}))
  for (const el of $$('.pills', root)) put(el, pills())
  put($('.rl-quick', root), quick())
  put($('.rl-tip', root), step ? button(step[1], html`${bit('flag')}<span>${step[0]}</span>`, {v: step[2]}) : '')
}

// ── 화면 옮기기 ──
async function route(){
  const name = decodeURIComponent(location.hash.slice(1)) || 'home', mark = ++turn, arg = app.arg
  app.arg = undefined
  try {
    if (FILES[name] && !screens.has(name)) await import(FILES[name])
  } catch { return toast('화면을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.') }
  if (mark !== turn) return
  const def = screens.get(name), moved = current !== name
  if (moved) { screens.get(current)?.close?.(); if ($('#rl-pop').open) unpop() }
  current = def ? name : 'home'
  panel.hidden = !def
  root.classList.toggle('is-panel', !!def)
  for (const el of $$('.rl-nav button', root)) el.toggleAttribute('aria-current', el.dataset.v === current)
  if (!def) { body.replaceChildren(); map.start(); return refresh() }
  map.stop()
  panel.className = 'rl-panel '+(def.cls || '')
  put($('header', panel), html`${button('go', icon('left'), {v: def.back || 'home', cls: 'back', title: '돌아가기'})}<h1>${def.title}</h1><div class="pills">${pills()}</div>`)
  if (moved) { body.replaceChildren(); panel.scrollTop = body.scrollTop = 0 }
  try { await def.open(body, arg) } catch (error) {
    if (!error.status) console.error(error)
    if (mark === turn) put(body, html`<p class="empty">${error.message && error.status ? error.message : '불러오지 못했어요.'} ${button('go', '다시 열기', {v: name, cls: 'gold'})}</p>`)
  }
}

// ── 메뉴 ──
on('zoom', k => k ? map.zoom(k) : (map.fit(), refresh()))
on('mission', async () => (await import('./quests.js')).missions())
on('castle', async () => app.link.world ? (await import('./world.js')).castle() : toast('성 이름은 천하도가 열리면 정할 수 있어요.'))
on('menu', () => {
  const row = (name, v, label, note) => button(name, html`<b>${label}</b><small>${note}</small>`, {v, cls: 'line'})
  pop('메뉴', html`<div class="rows">${row('go', 'story', '이야기', '지나온 이야기를 다시 읽어요')}${row('go', 'logs', '전투 기록', '최근 스무 판을 다시 봐요')}${row('go', 'codex', '도감과 인연', '만난 장수와 인연 보상')}${
    row('go', 'league', '연합 토벌', '한 주에 한 연합을 골라 함께 싸워요')}${row('guide', '', '놀이 방법', '영지, 전투, 성장을 짧게 정리했어요')}${row('feedback', '', '의견 보내기', app.S.feedbackRewarded ? '운영자에게 바로 전해져요' : `첫 의견에 영입점 ${app.link.feedbackReward}점을 드려요`)}${
    row('mute', '', '소리', sound.off ? '꺼져 있어요' : '켜져 있어요')}${row('leave', '', '테크창으로', '게임을 나가요')}</div>`, {cls: 'mid'})
})
on('mute', () => { mute(); toast(sound.off ? '소리를 껐어요.' : '소리를 켰어요.'); sfx('drop'); unpop() })
on('leave', () => { location.href = app.link.exit })
on('feedback', () => {
  const box = pop('의견 보내기', html`<p>불편한 점이나 바라는 점을 적어 주세요.${app.S.feedbackRewarded ? '' : ` 첫 의견에 영입점 ${app.link.feedbackReward}점을 드려요.`}</p><textarea rows="5" maxlength="${app.link.feedbackLimit}" aria-label="의견"></textarea><div class="split end"><small></small>${button('feedbackSend', '보내기', {cls: 'gold'})}</div>`, {cls: 'mid'})
  const area = $('textarea', box), show = () => { $('small', box).textContent = `${area.value.length} / ${app.link.feedbackLimit}` }
  area.oninput = show
  show()
  area.focus()
  on('feedbackSend', async () => { const r = await issue('feedback', area.value); unpop(); toast(r.reward ? `고마워요. 영입점 ${r.reward}점을 드렸어요.` : '고마워요. 잘 전달됐어요.') })
})
const GUIDE = [
  ['영지', '빈 땅에 건물을 하나씩 지어요. 본채 단계가 올라야 다른 건물도 그만큼 올릴 수 있고, 자리는 언제든 옮길 수 있어요. 건물을 누르면 아래에 할 일이 나와요.'],
  ['군량과 병사', '농장에서 거둔 군량으로 짓고 징병해요. 병사는 모두 한 병영에 모여 있고 시간이 지나면 저절로 늘어요. 전투에서 쓰러진 병사는 의원이 일부를 되돌려 줘요.'],
  ['전투', '장수 셋과 병종, 데려갈 병사를 나눠 정하면 전투는 저절로 펼쳐져요. 창병은 궁병을 먼저 노리고, 방패병은 궁병 앞을 지키고, 궁병은 언덕과 엄폐물 뒤에서 쏴요.'],
  ['병과 조합', '돌격, 기병, 수군, 책략, 수비, 궁술. 서로 다른 병과가 함께 나서면 짝마다 다른 효과가 붙어요. 셋이 모두 다르면 효과도 세 가지예요.'],
  ['별과 돌파', '모든 장수가 5성까지 자라요. 훈련장에 맡기거나 전투에 데려가 경험치를 채우면 승급해요. 같은 장수 카드를 모으면 병과마다 정해진 능력이 오르는 한계돌파를 할 수 있어요.'],
  ['천하도와 결투장', '다른 성에 구경을 가서 인사를 남기거나, 성을 칠 수 있어요. 본채가 내 성보다 두 단계 넘게 낮은 성은 칠 수 없어요. 결투장의 삼영전은 병사 없이 장수 셋끼리, 대장전은 한 명씩 이어 싸워요.'],
]
on('guide', () => pop('놀이 방법', html`<dl class="guide">${GUIDE.map(([t, d]) => html`<dt>${t}</dt><dd>${d}</dd>`)}</dl>
  <p class="note">효과음: <a href="https://opengameart.org/content/rpg-sound-package" target="_blank" rel="noopener">Tuomo Untinen, RPG Sound Package</a>, <a href="https://creativecommons.org/licenses/by/3.0/" target="_blank" rel="noopener">CC BY 3.0</a>, 잘라서 다시 섞었어요.</p>`, {cls: 'mid'}))

// 전면 개편 전부터 하던 회원에게 바뀐 점을 한 번 알려 줘요(samguk_convert 가 표시해 둬요).
const news = n => pop('성이 새로워졌어요', html`<dl class="guide"><dt>영지</dt><dd>건물을 하나씩 사서 원하는 자리에 놓아요. 지어 둔 건물과 군량은 그대로예요.</dd>
  <dt>병사</dt><dd>창, 방패, 궁으로 나뉘어 있던 병사를 하나로 합쳤어요. 전투마다 세 장수에게 나눠 맡겨요.</dd>
  <dt>장수</dt><dd>훈련장을 지으면 누구나 5성까지 자라요.${n ? ` 돌파했던 장수 ${n}명은 타고난 별로 돌아가고, 그때 쓴 카드는 경험치로 바꿔 뒀어요.` : ''} 남은 카드는 새 한계돌파에 써요.</dd>
  <dt>결투장</dt><dd>장수 셋이 병사 없이 함께 싸우는 삼영전이 생겼어요. 1월 1일 시즌 1은 모두 1,000점에서 시작해요.</dd></dl>
  <div class="split end">${button('guide', '놀이 방법')}${button('unpop', '둘러보기', {cls: 'gold'})}</div>`, {cls: 'mid'})

// ── 시작 ──
function frame(){
  put($('.rl-nav', root), NAV.filter(([k]) => app.link.world || k !== 'world' && k !== 'arena').map(([k, label, ic]) => button('go', html`${art(ic)}<span>${label}</span>`, {v: k})))
  put($('.rl-tools', root), html`${button('zoom', icon('plus'), {v: 1.25, title: '크게'})}${button('zoom', icon('minus'), {v: .8, title: '작게'})}${button('zoom', icon('fit'), {v: 0, title: '한눈에 보기'})}${button('shop', html`${art('build')}<span>짓기</span>`, {v: 'work', cls: 'gold'})}`)
}
async function start(){
  put($('.rl-wait', root), html`<p>성문을 여는 중이에요.</p>`)
  try {
    const ready = boot(JSON.parse($('#rl-data').textContent))
    map ||= mount($('canvas', root), $('.rl-act', root))          // 상태를 기다리는 동안 땅과 숲 그림을 먼저 받아요
    await ready
  } catch (error) {
    console.error(error)
    return put($('.rl-wait', root), html`<p>${error.status ? error.message : '성문이 열리지 않았어요. 연결을 확인하고 다시 눌러 주세요.'}</p>${button('retry', '다시 열기', {cls: 'gold'})}`)
  }
  frame()
  watch(() => { hud(); schedule(); current === 'home' ? refresh() : screens.get(current)?.update?.(body) })   // 영지는 돌아올 때 새로 그려요
  hud(); refresh(); schedule()
  root.classList.add('is-ready')
  addEventListener('hashchange', route)
  addEventListener('rl:route', route)
  let wide = innerWidth
  addEventListener('resize', () => { if (wide !== innerWidth) { wide = innerWidth; screens.get(current)?.resize?.(body) } })
  route()
  if (app.S.moved !== undefined) news(app.S.moved)
  setInterval(() => { if (!document.hidden) for (const el of $$('.pills', root)) if (!el.matches(':focus-within')) put(el, pills()) }, 6000)
  const talk = () => setTimeout(() => { if (!document.hidden && current === 'home') chatter(); talk() }, 8000+Math.random()*8000)
  talk()
  // 칼럼을 읽거나 댓글을 달고 돌아오면 활동 보상이 바로 들어와 있도록 다시 받아 와요.
  let last = Date.now()
  const again = () => { if (document.hidden || Date.now()-last < 30000) return; last = Date.now(); issue('sync').catch(() => {}) }
  document.addEventListener('visibilitychange', again)
  addEventListener('focus', again)
  setInterval(() => { if (Date.now()-last > 170000) again() }, 60000)
  issue('events').then(r => { app.rally = r.events; put($('.rl-quick', root), quick()) }).catch(() => {})
  setTimeout(warm, 1500)
}
// 판을 처음 열 때 틀과 그림이 늦게 뜨지 않도록, 스타일이 쓰는 그림과 화면 코드를 미리 받고 소리 장치를 열어 둬요.
async function warm(){
  const css = [...document.styleSheets].find(s => s.href?.includes('/samguk/realm/realm.'))
  for (const url of new Set([...css?.cssRules || []].flatMap(r => r.cssText.match(/[^"(]*ui\/\w+\.webp/g) || []))) new Image().src = new URL(url, css.href)
  for (const file of new Set(Object.values(FILES))) await import(file).catch(() => {})
  speaker()
}
on('retry', start)
document.addEventListener('keydown', event => { if (event.key === 'Escape' && !$('#rl-pop').open && current !== 'home') go('home') })
setup()
wire(root)
start()
