// 천하도: 성들이 모인 지도, 통합 채팅, 성 구경과 방명록, 서신. 판정은 서버(samguk_world.py, samguk_plaza.py)가 해요.
import {$, ago, app, ask, button, face, go, html, icon, issue, land, listen, now, num, on, perform, pop, put, screen, sfx, stars, talk, toast, unit, unpop, until, world} from './core.js'
import {TALL, WIDE, paint, site} from './country.js'
import {sizeOf, wrap} from './estate.js'
import {Land, lookOf} from './land.js'
import {TYPE, play} from './battle.js'
import {pick} from './officers.js'
import {prepare, spread, styleToday, warCap, warPlan} from './squad.js'
import {ARMY} from './quests.js'

const region = i => `${['청하 평원', '낙양 근교', '남양 분지', '형주 강변'][i%4]} ${i+1}구역`
const plain = name => name.split(' · ')[0]
const hall = level => land('hall-'+lookOf('hall', Math.max(1, level)))
const PLAN = ['team', 'types', 'men', 't', 'captain', 'map'], six = plan => Object.fromEntries(PLAN.map(k => [k, plan[k]]))
let M = null, host = null, view = null, drawn = ''

// 지도 자료가 함께 오는 답이면 화면에 바로 비춰요.
async function send(action, more = {}){
  const r = await world(action, {zone: M?.zone ?? app.fort?.zone ?? 0, ...more})
  if (r.cities) { M = r; if (host?.isConnected) draw() }
  return r
}
const me = () => M.cities.find(c => c.id === M.fort.id)
const known = id => M.cities.find(c => c.id === id)
const relation = id => M?.friends.find(f => f.id === id)?.relation || ''

// ── 지도 ──
function draw(){
  const f = M.fort, guard = f.shield > now() ? `보호 ${until(f.shield)}` : f.truce > now() ? `휴전 ${until(f.truce)}` : ''
  put($('.region', host), html`${button('zone', icon('left'), {v: M.zone-1, off: !M.zone, title: '앞 구역'})}<b>${region(M.zone)}</b>${button('zone', icon('right'), {v: M.zone+1, off: M.zone >= M.zones-1, title: '다음 구역'})}`)
  put($('.states', host), html`<li>${icon('war')}출정권 <b>${f.tickets}/${f.ticketMax}</b></li><li>${icon('flag')}명예 <b>${f.honor}</b></li>${guard ? html`<li>${icon('shield')}${guard}</li>` : ''}`)
  put($('.orders', host), html`${button('post', html`${icon('shield')}<span>${f.active ? '수비대' : '수비대 세우기'}</span>`, {cls: f.active ? '' : 'gold'})}${button('go', html`${icon('mail')}<span>서신</span>${f.pending ? html`<em>!</em>` : ''}`, {v: 'mail'})}${
    button('folk', html`${icon('people')}<span>이웃</span>${M.friends.some(p => p.relation === 'received') ? html`<em>!</em>` : ''}`)}${button('pass', html`${icon('lock')}<span>관문</span>${M.gate ? '' : html`<em class="dot"></em>`}`)}${f.zone === M.zone ? button('homeward', html`${icon('home')}<span>내 성</span>`) : button('zone', html`${icon('home')}<span>내 구역</span>`, {v: f.zone})}`)
  const key = M.zone+':'+M.cities.map(c => c.id)
  if (key !== drawn) { drawn = key; paint($('.country canvas', host), app.assets, M.zone, M.cities.map(c => (c.id-1)%24)).catch(() => {}) }
  put($('.forts', host), M.cities.map(c => {
    const [x, y] = site((c.id-1)%24), own = c.id === f.id, state = own ? 'own' : c.relation === 'friend' ? 'pal' : c.protected ? 'safe' : !c.team ? 'calm' : c.status ? 'rest' : 'open'
    return button('city', html`<img src="${hall(c.level)}" alt="">${state === 'open' ? html`<i class="mk">${icon('war')}</i>` : state === 'safe' ? html`<i class="mk">${icon('shield')}</i>` : c.relation === 'received' ? html`<i class="mk hi">${icon('people')}</i>` : ''}${c.flag ? html`<i class="crown" title="명예로운 성"></i>` : ''}<span><b>${plain(c.name)}</b><small>${own ? '내 성' : c.team ? `본채 ${c.level}` : c.relation === 'friend' ? '친구' : '중립'}</small></span>`,
      {v: c.id, cls: 'fort '+state, title: `${c.name}${own ? ', 내 성' : ''}`, style: `left:${(x/WIDE*100).toFixed(2)}%;top:${(y/TALL*100).toFixed(2)}%;--w:${74+13*lookOf('hall', Math.max(1, c.level))}px`})
  }))
}
function look(id, smooth){
  const [x, y] = site((id-1)%24), k = $('.country', host).clientWidth/WIDE
  view.scrollTo({left: x*k-view.clientWidth/2, top: y*k-view.clientHeight/2, behavior: smooth ? 'smooth' : 'instant'})
}
on('homeward', () => look(M.fort.id, true))
on('zone', async n => { await send('map', {zone: n}); if (M.fort.zone === n) look(M.fort.id); else view.scrollTo((view.scrollWidth-view.clientWidth)/2, (view.scrollHeight-view.clientHeight)/2) })
// 마우스로도 지도를 끌 수 있어요. 끈 뒤에는 성이 눌리지 않게 해요.
function drag(el){
  let from = null, moved = false
  el.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse' && e.button === 0) { from = [e.clientX, e.clientY, el.scrollLeft, el.scrollTop]; moved = false } })
  el.addEventListener('pointermove', e => {
    if (!from) return
    const dx = e.clientX-from[0], dy = e.clientY-from[1]
    if (!moved && Math.hypot(dx, dy) < 6) return
    if (!moved) { moved = true; el.setPointerCapture(e.pointerId) }
    el.scrollLeft = from[2]-dx
    el.scrollTop = from[3]-dy
  })
  const end = () => { from = null }
  el.addEventListener('pointerup', end)
  el.addEventListener('pointercancel', end)
  el.addEventListener('click', e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false } }, true)
}
screen('world', {title: '천하도', cls: 'worldroom', async open(el){
  host = el
  drawn = ''
  put(el, html`<section class="atlas"><div class="view" tabindex="0" aria-label="천하도. 끌어서 움직여요."><div class="country"><canvas></canvas><div class="forts"></div></div></div>
    <div class="sky"><div class="region"></div><ul class="states"></ul></div><div class="orders"></div></section>
    <aside class="plaza"><header><h2>${icon('chat')}통합 채팅</h2>${button('spread', icon('up'), {cls: 'grow', title: '채팅 크게 보기'})}</header><ol role="log" aria-label="통합 채팅"></ol><div class="say"></div></aside>`)
  view = $('.view', el)
  drag(view)
  hear(true)
  await send('map', {zone: M?.zone ?? app.fort?.zone ?? 0})
  if (M.fort.zone === M.zone) look(M.fort.id)
}, close(){ clearTimeout(ear); host = view = null }, resize(){ if (M?.fort.zone === M?.zone) look(M.fort.id) }})

// ── 성 ──
const WHY = {
  중립: c => c.team ? '내 수비대를 먼저 세워야 출정할 수 있어요.' : '수비대를 세우지 않은 성이에요. 구경은 언제든 갈 수 있어요.',
  '내 성 보호 중': () => `내 성이 보호받는 동안에는 출정할 수 없어요. ${until(M.fort.shield)} 남았어요.`,
  '출정권 소진': () => '오늘 출정권을 모두 썼어요. 오전 6시에 다시 채워져요.',
  '보호 중': () => '얼마 전 싸움에 져서 보호받고 있어요.',
  '수비 휴식': () => '방금 성을 지켜 내고 쉬고 있어요.',
  '재대결 대기': () => '사흘 안에 겨룬 상대예요. 조금 뒤에 다시 만나요.',
  '초심자 보호': c => `본채가 두 단계 넘게 낮은 성은 칠 수 없어요. 내 성이 ${c.far}단계 높아요.`,
}
const squadRow = d => html`<ul class="trio">${d.team.map((c, i) => html`<li class="g-${unit(c).group}">${face(c)}<b>${unit(c).name}</b>${d.stars ? stars(d.stars[i], unit(c).tier) : ''}<small>${d.men ? `${TYPE[d.types[i]]} ${num(d.men[i])}` : ''}</small></li>`)}</ul>`
const banner = (level, title, lines) => html`<div class="banner"><img src="${hall(level)}" alt=""><div><h3>${title}</h3>${lines}</div></div>`
function city(id){
  if (id === M.fort.id) return castle()
  const c = known(id), rel = c.relation
  pop('성 정보', html`${banner(c.level, c.name, html`<p>${c.team ? html`본채 ${c.level}단계 · 전력 <b>${num(c.power)}</b>` : '수비대가 없는 성'}</p>${c.flag ? html`<small>이번 주에 명예를 다섯 번 넘게 쌓은 성이에요.</small>` : ''}`)}
    ${c.team ? html`${squadRow(c)}<p class="note">${app.R.places[c.map].name}에서 맞아 싸워요.</p>` : ''}${c.status ? html`<p class="advice">${icon('help')}<span>${WHY[c.status]?.(c) || c.status}</span></p>` : ''}
    <div class="split end">${button('shun', '차단', {v: id, cls: 'soft'})}${rel === 'friend' ? '' : button('befriend', {received: '친구 수락', sent: '친구 신청함'}[rel] || '친구 신청', {v: id, cls: 'soft', off: rel === 'sent'})}${
      c.team && rel === 'friend' ? button('spar', '친선전', {v: id}) : ''}${button('goVisit', html`${icon('eye')}구경 가기`, {v: id, cls: 'gold'})}${c.team && !c.status ? button('march', html`${icon('war')}출정`, {v: id, cls: 'green'}) : ''}</div>`, {cls: 'mid'})
}
on('city', city)
on('goVisit', id => { unpop(); go('visit', {id}) })
on('befriend', async id => { const was = relation(id); await send('friend', {target: id}); toast(was === 'received' ? '이제 친구예요. 서로 지원군을 부를 수 있어요.' : '친구 신청을 보냈어요.'); unpop() })
on('shun', async id => {
  if (!await ask('차단', '서로의 성과 채팅이 보이지 않고, 친구 사이도 끊겨요. 이웃 창에서 되돌릴 수 있어요.', '차단하기')) return
  await send('block', {target: id})
  toast('차단했어요.')
})

// ── 출정과 친선전 ──
const scene = c => ({map: c.map, small: app.R.places[c.map].name, head: plain(c.name), foes: c, foe: {types: c.types, men: c.men}})
const back = to => ({closed: () => go(to)})
on('march', id => {
  const c = known(id), nonce = crypto.randomUUID()
  unpop()
  prepare({title: '출정', kind: 'war', plan: warPlan(), cap: warCap(), style: styleToday(), army: true, ...scene(c), text: `본채 ${c.level}단계 성을 쳐요`,
    note: html`이기면 <b>장수마다 경험치 400</b>과 군량을 얻고, 지면 출정권 하나를 써요.`, label: html`${icon('war')}출정`,
    extra: html`<label class="letter"><small>이기면 남길 말</small><select data-letter>${M.letters.map((t, i) => html`<option value="${i}">${t}</option>`)}</select></label>`,
    run: async plan => { const r = await send('attack', {target: id, version: c.version, nonce, plan, letter: +$('[data-letter]').value}); await play(r.battle, {title: `${plain(c.name)} 공략`, ...back('world')}) }})
})
on('spar', id => {
  const c = known(id)
  unpop()
  prepare({title: '친선전', kind: 'war', plan: warPlan(), cap: warCap(), style: styleToday(), ...scene(c), text: '친구의 수비대와 가볍게 겨뤄요', note: '병사와 출정권은 줄지 않아요.', label: html`${icon('war')}겨루기`,
    run: async plan => { const r = await send('spar', {target: id, version: c.version, plan}); await play(r.battle, {title: `${plain(c.name)} 친선전`}) }})
})

// ── 수비대 ──
function post(){
  const d = M.defense?.types && M.defense
  prepare({title: '수비대', kind: 'war', guard: true, plan: d ? six(d) : {...warPlan(), map: Object.keys(app.R.places)[0]}, cap: warCap(), label: html`${icon('shield')}${d ? '이대로 바꾸기' : '수비대 세우기'}`,
    note: '다른 성주가 쳐들어오면 이 편성이 성을 지켜요. 수비대에 넣은 장수도 전투와 훈련에 그대로 나설 수 있어요.', extra: d ? button('drill', '모의 방어', {cls: 'soft'}) : '',
    run: async plan => { await send('station', {version: M.fort.version, plan}); sfx('sweep', .25); toast('수비대가 성을 지켜요.'); go('world') }})
}
on('post', async () => { if (app.S.level < 3) return toast('전역 1-3을 이기면 수비대를 세울 수 있어요.'); if (!M) await send('map'); unpop(); post() })
on('drill', () => {
  const c = me() || M.defense
  prepare({title: '모의 방어', kind: 'war', plan: warPlan(), cap: warCap(), style: styleToday(), map: M.defense.map, small: app.R.places[M.defense.map].name, head: '내 수비대', text: '이 편성으로 내 성을 쳐 봐요', foes: c, foe: {types: M.defense.types, men: spread(warCap(), M.defense.men)},
    note: '병사와 출정권은 줄지 않아요. 수비대가 막아 내면 승리예요.', label: html`${icon('shield')}시험하기`, run: async plan => { const r = await send('drill', {plan}); await play(r.battle, {title: '모의 방어'}) }})
})
on('truce', async () => {
  if (!await ask('휴전', '수비대를 거두면 아무도 쳐들어오지 못해요. 나도 출정할 수 없고, 하루가 지나야 다시 세울 수 있어요.', '거두기')) return
  await send('retire', {version: M.fort.version})
  toast('수비대를 거뒀어요.')
})

// ── 내 성 ──
export async function castle(){
  if (!M) await send('map')
  const f = M.fort, S = app.S, guard = f.shield > now() ? `${until(f.shield)} 동안 보호받아요.` : f.truce > now() ? `${until(f.truce)} 뒤에 수비대를 세울 수 있어요.` : f.active ? '수비대가 성을 지켜요.' : '아직 수비대가 없어요.'
  const level = me()?.level || Math.max(...S.estate.b.filter(b => b.k === 'hall').map(b => b.l)), row = (name, v, ic, label, note) => button(name, html`${icon(ic)}<b>${label}</b><small>${note}</small>`, {v, cls: 'line'})
  const box = pop('내 성', html`${banner(level, f.name, html`<p>본채 ${level}단계 · 명예 <b>${f.honor}</b> · 출정권 <b>${f.tickets}/${f.ticketMax}</b></p><small>${guard}</small>`)}
    <div class="rename"><input type="text" maxlength="8" value="${plain(f.name)}" aria-label="성 이름" autocomplete="off">${button('rename', '이름 바꾸기', {cls: 'soft'})}</div>
    <div class="rows">${row('post', '', 'shield', '수비대', f.active ? '편성을 바꾸거나 시험해 봐요' : '전역 1-3을 이기면 세울 수 있어요')}${row('goVisit', f.id, 'book', '방명록', '다녀간 성주들의 인사를 읽어요')}${
      row('showOff', '', 'officer', '맞이할 장수', S.display ? `${unit(S.display).name} · 구경 온 성주에게 가장 먼저 보여요` : '구경 온 성주에게 보여 줄 장수를 골라요')}${f.active ? row('truce', '', 'out', '휴전', '수비대를 거두고 하루 쉬어요') : ''}</div>`, {cls: 'mid'})
  $('input', box).onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) perform('rename') }
}
on('rename', async () => { const name = $('.rename input').value.trim(); if (name === plain(M.fort.name)) return; await send('name', {version: M.fort.version, name}); toast(`성 이름을 바꿨어요. ${plain(M.fort.name)}`); castle() })
on('showOff', () => pick({title: '맞이할 장수', note: '타고난 별이 셋 이상인 장수만 보여요.', codes: app.S.owned.filter(c => unit(c).tier >= 3), now: app.S.display, clear: app.S.display ? '정하지 않기' : '',
  done: async c => { await issue('showcase', c); castle() }}))

// ── 이웃 ──
function folk(){
  const row = (p, acts) => html`<li><b>${p.name}</b><div class="acts">${acts}</div></li>`, of = kind => M.friends.filter(p => p.relation === kind), visit = p => button('goVisit', '구경', {v: p.id, cls: 'soft'})
  const part = (title, list, acts) => list.length ? html`<h3>${title} <span>${list.length}</span></h3><ul class="people">${list.map(p => row(p, acts(p)))}</ul>` : ''
  pop('이웃', html`${part('받은 신청', of('received'), p => [visit(p), button('unfriend', '거절', {v: p.id, cls: 'soft'}), button('accept', '수락', {v: p.id, cls: 'gold'})])}${part('친구', of('friend'), p => [button('unfriend', '끊기', {v: p.id, cls: 'soft'}), visit(p)])}${
    part('보낸 신청', of('sent'), p => [button('unfriend', '거두기', {v: p.id, cls: 'soft'})])}${part('차단한 성', M.blocked, p => [button('unblock', '차단 풀기', {v: p.id, cls: 'soft'})])}${
    M.friends.length+M.blocked.length ? '' : html`<p class="empty">아직 이웃이 없어요. 지도에서 성을 누르거나 방명록에 인사를 남기고 친구를 신청해 보세요.</p>`}
    <div class="split"><small>친구가 부를 내 장수: <b>${app.S.envoy ? unit(app.S.envoy).name : '없음'}</b></small>${button('lend', '바꾸기', {cls: 'soft'})}</div>`, {cls: 'mid'})
}
on('folk', folk)
on('accept', async id => { await send('friend', {target: id}); toast('이제 친구예요. 서로 지원군을 부를 수 있어요.'); folk() })
on('unfriend', async id => { await send('unfriend', {target: id}); folk() })
on('unblock', async id => { await send('unblock', {target: id}); folk() })
on('lend', () => pick({title: '친구에게 보낼 장수', note: '통솔이 높을수록 더 많은 병사가 따라가요.', codes: app.S.owned, sort: 'lead', now: app.S.envoy, clear: app.S.envoy ? '보내지 않기' : '', done: async c => { await issue('envoy', c); folk() }}))

// ── 관문 ──
on('pass', () => {
  const top = Math.max(1, ...M.scores), army = app.S.army
  pop('관문', html`<p>세 연합이 구역마다 관문 하나를 두고 겨뤄요. 하루 한 번 나서서 적 병사를 많이 쓰러뜨릴수록 점수가 커요. 한 주 동안 가장 많이 모은 연합이 다음 주에 관문을 지녀요.</p>
    <ul class="gates">${ARMY.map((name, i) => html`<li class="army${i}"><b>${name}${M.owner === i ? html` <em>관문의 주인</em>` : ''}</b><span class="bar"><i style="--p:${(M.scores[i]/top).toFixed(3)}"></i></span><small>${num(M.scores[i])}</small></li>`)}</ul>
    <div class="split end">${typeof army !== 'number' ? button('go', '연합 고르기', {v: 'league', cls: 'gold'}) : button('gate', M.gate ? '오늘은 다녀왔어요' : `${ARMY[army]}으로 나서기`, {cls: 'gold', off: M.gate})}</div>`, {cls: 'mid'})
})
on('gate', () => {
  const men = spread(2*warCap(), [1, 1, 1]), team = ['liaohua', 'zhoucang', 'jianyong']   // 서버의 START 와 같아요
  unpop()
  prepare({title: '관문전', kind: 'war', plan: warPlan(), cap: warCap(), style: styleToday(), map: 'hulao', small: region(M.zone), head: '관문전', text: '두 배나 되는 적을 되도록 많이 쓰러뜨려요', foes: {team, types: [0, 1, 2], men}, foe: {types: [0, 1, 2], men, t: styleToday()%3},
    note: '병사는 줄지 않아요. 쓰러뜨린 적 병사만큼 연합에 점수가 쌓여요.', label: html`${icon('flag')}나서기`, run: async plan => { const r = await send('gate', {plan}); await play(r.battle, {title: '관문전', ...back('world')}) }})
})

// ── 통합 채팅 ── 5초마다 새 글만 받아 와요. 화면을 떠나거나 창을 가리면 멈춰요.
const lines = new Map()
let ear = 0, last = 0, staff = false
async function hear(first){
  clearTimeout(ear)
  if (first) { last = 0; lines.clear() }
  const list = $('.plaza ol', host)
  if (first || !document.hidden) try {
    const r = await listen(last)
    if (!list.isConnected) return
    if (first) stance(r)
    if (!r.open) return
    staff = r.staff
    r.gone?.forEach(id => { lines.delete(id); $(`[data-line="${id}"]`, list)?.remove() })
    append(list, r.items, first)
    last = Math.max(last, r.last)
  } catch { if (first) put(list, html`<li class="told">채팅을 불러오지 못했어요. 잠시 뒤 다시 이어 볼게요.</li>`) }
  if (list?.isConnected) ear = setTimeout(hear, 5000)
}
function append(list, items, first){
  const low = first || list.scrollHeight-list.scrollTop-list.clientHeight < 60
  if (first) put(list, items.length ? '' : html`<li class="told">첫 인사를 건네 보세요.</li>`)
  for (const m of items) {
    if (lines.has(m.id)) continue
    lines.set(m.id, m)
    $('.told', list)?.remove()
    const li = document.createElement('li')
    li.dataset.line = m.id
    li.className = (m.mine ? 'mine' : '')+(m.hidden ? ' hid' : '')
    put(li, button('line', html`<b>${m.name}</b><span>${m.text}</span><time>${clock(m.at)}</time>${m.reports ? html`<em>신고 ${m.reports}</em>` : ''}`, {v: m.id}))
    list.append(li)
  }
  while (list.children.length > 150) list.firstChild.remove()
  if (low) list.scrollTop = list.scrollHeight
}
const clock = at => new Date(at).toLocaleTimeString('ko-KR', {hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Seoul'})
// 아래 입력 칸: 아직 열리지 않았거나 쉬는 중이면 까닭을 적어요.
function stance(r){
  const box = $('.plaza .say', host)
  if (!r.open) {
    const [, m, d] = r.opens.split('-').map(Number)
    put($('.plaza ol', host), html`<li class="told">통합 채팅은 <b>${m}월 ${d}일</b>에 열려요.<br>채팅 기록을 어떻게 다루는지 적은 새 개인정보 처리방침이 그날부터 적용돼요.</li>`)
    return put(box, '')
  }
  if (r.muted) return put(box, html`<p>신고가 확인되어 ${until(r.muted)} 동안 채팅을 쉬어요.</p>`)
  put(box, html`<div><input type="text" maxlength="100" placeholder="천하에 한마디" aria-label="채팅 글" autocomplete="off" enterkeyhint="send">${button('say', '보내기', {cls: 'gold'})}</div><small>욕설, 도배, 링크는 보낼 수 없어요. 글은 7일 뒤 지워져요.</small>`)
  $('input', box).onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) perform('say') }
}
let sending = false
on('say', async () => {
  const input = $('.plaza input', host), text = input.value.trim()
  if (!text || sending) return
  sending = true
  try { const m = await talk({op: 'say', text}); input.value = ''; append($('.plaza ol', host), [m]); const list = $('.plaza ol', host); list.scrollTop = list.scrollHeight } finally { sending = false }
  input.focus()
})
on('line', id => {
  const m = lines.get(id)
  pop(m.name, html`<blockquote class="quote">${m.text}</blockquote><div class="split end">${m.mine || staff ? button('chatDel', '지우기', {v: id, cls: 'soft'}) : ''}${staff && !m.mine ? button('chatMute', '하루 쉬게 하기', {v: id, cls: 'soft'}) : ''}${
    m.mine ? '' : html`${button('chatReport', '신고하기', {v: id, cls: 'soft'})}${button('goVisit', html`${icon('eye')}성 구경`, {v: m.fort, cls: 'gold'})}`}</div>${m.mine ? '' : html`<small>신고한 글은 운영자가 확인해요. 여러 성에서 신고하면 먼저 가려져요.</small>`}`, {cls: 'slim'})
})
async function mind(op, id, text){
  const r = await talk({op, id})
  if (r.hidden) { lines.delete(id); $(`[data-line="${id}"]`, host)?.remove() }
  unpop()
  toast(text)
}
on('chatReport', id => mind('report', id, '신고했어요. 운영자가 확인할게요.'))
on('chatDel', id => mind('delete', id, '글을 지웠어요.'))
on('chatMute', id => mind('mute', id, '하루 동안 채팅을 쉬게 했어요.'))
on('spread', (_, el) => { const wide = host.classList.toggle('is-chat'); el.setAttribute('aria-pressed', wide); const list = $('.plaza ol', host); list.scrollTop = list.scrollHeight })

// ── 구경과 방명록 ──
let tour = null, seat = null, V = null
const HELLO = ['어서 오시오. 천천히 둘러보시오.', '멀리서 오셨군요. 차 한잔하고 가시지요.', '이 성은 처음이시오? 길을 안내하겠소.', '반갑소! 방명록에 이름을 남겨 주시오.']
screen('visit', {title: '성 구경', back: 'world', cls: 'visitroom', async open(el, arg){
  const id = arg?.id ?? V?.id ?? app.fort?.id, r = await (id && id !== app.fort?.id ? world('visit', {target: id}) : world('guestbook'))
  V = r.visit
  if (!M) await send('map')
  tour?.stop()
  put(el, html`<div class="tour"><canvas aria-label="${V.name}의 영지"></canvas></div><aside class="guestbook"></aside>`)
  seat = $('.guestbook', el)
  tour = new Land($('canvas', el), app.assets, {onTap: ({person}) => person && greetings(person)})
  tour.layout({b: V.b, walls: V.walls, jobs: []}, sizeOf)
  tour.start()
  aside()
  await tour.crowd(V.team.map(c => ({key: c, unit: unit(c)})))
  if (tour?.people[0]) greetings(tour.people.find(p => p.key === V.team[0]) || tour.people[0])
}, close(){ tour?.stop(); tour = seat = null }})
function greetings(p){ p.say = wrap(V.mine ? '성은 이상 없습니다.' : HELLO[Math.floor(Math.random()*HELLO.length)]); p.till = p.t+5 }
function aside(){
  const rel = relation(V.id)
  put(seat, html`<section class="sheetbox"><h2>${V.name}</h2><dl class="base"><div><dt>본채</dt><dd>${V.level}단계</dd></div><div><dt>전력</dt><dd>${num(V.power)}</dd></div><div><dt>장수</dt><dd>${V.officers}명</dd></div><div><dt>전역</dt><dd>${V.stage}승</dd></div></dl>
      <div class="faces">${V.team.map(c => button('officer', html`${face(c)}<small>${unit(c).name}</small>`, {v: c, cls: 'who'}))}</div>${V.honors.length ? html`<p class="note">${V.honors.join(', ')}</p>` : ''}
      ${V.mine || rel === 'friend' ? '' : html`<div class="split end">${button('befriendHere', {received: '친구 수락', sent: '친구 신청함'}[rel] || '친구 신청', {v: V.id, cls: 'soft', off: rel === 'sent'})}</div>`}</section>
    <section class="sheetbox"><h3>방명록 <span>${V.notes.length ? `최근 ${V.notes.length}개` : ''}</span></h3>
      ${V.mine ? '' : V.wrote ? html`<p class="ok">${icon('check')}오늘의 인사를 남겼어요</p>` : html`<div class="write"><input type="text" maxlength="100" placeholder="인사말을 남겨요" aria-label="방명록 글" autocomplete="off">${button('greet', '남기기', {cls: 'gold'})}</div>`}
      <ul class="notes">${V.notes.map(n => html`<li class="${n.hidden ? 'hid' : ''}"><p>${n.text}</p><small><b>${n.name}</b> · ${n.day.slice(5).replace('-', '.')}</small><div class="acts">${n.fort && !n.mine ? button('goVisit', V.mine ? '답방' : '구경', {v: n.fort, cls: 'link'}) : ''}${V.mine ? button('note', n.hidden ? '보이기' : '가리기', {v: ['hide', n.id], cls: 'link'}) : ''}${
        V.mine || n.mine ? button('note', '지우기', {v: ['delete', n.id], cls: 'link'}) : ''}${n.mine ? '' : button('note', '신고', {v: ['report', n.id], cls: 'link'})}</div></li>`)}</ul>${V.notes.length ? '' : html`<p class="empty">${V.mine ? '아직 받은 인사가 없어요. 다른 성에 먼저 인사를 남겨 보세요.' : '첫 인사를 남겨 보세요.'}</p>`}</section>`)
  const input = $('.write input', seat)
  if (input) input.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) perform('greet') }
}
on('greet', async () => { const text = $('.write input', seat).value.trim(); if (!text) return; V = (await world('greet', {target: V.id, text})).visit; aside(); toast('인사를 남겼어요.') })
on('note', async ([how, id]) => {
  if (how === 'delete' && !await ask('지우기', '이 글을 지우면 되돌릴 수 없어요.', '지우기')) return
  V = (await world('tidy', {how, id})).visit
  aside()
  if (how === 'report') toast('신고했어요. 운영자가 확인할게요.')
})
on('befriendHere', async id => { await send('friend', {target: id}); toast(relation(id) === 'friend' ? '이제 친구예요.' : '친구 신청을 보냈어요.'); aside() })

// ── 서신 ──
let desk = null
screen('mail', {title: '서신', async open(el){ desk = el; await send('map'); letters() }, close(){ desk = null }})
function letters(){
  if (!desk) return
  put(desk, M.inbox.length ? html`<ul class="logs mail">${M.inbox.map(m => html`<li class="${m.won ? 'won' : 'lost'}${m.pending ? ' new' : ''}"><b class="r">${m.won ? '승' : '패'}</b><div><b>${m.name}${m.defend ? '의 공격' : ' 공략'}${m.pending ? html` <em>새 서신</em>` : ''}</b><small>${ago(m.time)} · ${m.defend ? m.won ? '성을 지켜 냈어요' : m.result ? '복수에 성공했어요' : `빼앗긴 군량 ${num(m.robbed)}` : m.won ? '성을 함락했어요' : '성벽을 넘지 못했어요'}</small></div>${button('letter', m.pending ? '열어 보기' : '자세히', {v: m.id, cls: m.pending ? 'gold' : 'soft'})}</li>`)}</ul>` :
    html`<p class="empty">아직 오간 서신이 없어요. 수비대를 세우면 다른 성주와 겨룰 수 있어요. ${button('go', '천하도로', {v: 'world', cls: 'gold'})}</p>`)
}
const mailOf = id => M.inbox.find(m => m.id === id), at = m => ({id: m.id, target: m.target})
async function letter(id){
  let m = mailOf(id)
  if (m.pending) { await send('read', at(m)); m = mailOf(id); letters() }
  const lost = m.defend && !m.won, chance = lost && m.kept && m.target && m.result === null && m.expires > now()
  pop(m.defend ? `${plain(m.name)}의 공격` : `${plain(m.name)} 공략`, html`${lost && m.letter ? html`<blockquote class="quote">${m.letter}<cite>${m.name}</cite></blockquote>` : ''}${m.reply ? html`<blockquote class="quote">${m.reply}<cite>${m.defend ? '내 답장' : m.name}</cite></blockquote>` : ''}
    <p>${m.defend ? m.won ? '수비대가 성을 지켜 냈어요.' : `수비대가 무너졌어요. 빼앗긴 군량 ${num(m.robbed)}.` : m.won ? '성을 함락했어요.' : '성벽을 넘지 못하고 돌아왔어요.'}${lost && m.result !== null ? m.result ? ' 복수전에서 막아 내 군량을 되찾았어요.' : ' 복수전에서도 막지 못했어요.' : ''}</p>
    ${chance ? html`<p class="advice">${icon('help')}<span>그날 온 적을 새 편성으로 다시 막아 볼 수 있어요. 막아 내면 잃은 군량을 되찾아요. ${until(m.expires)} 남았어요.</span></p>` : ''}
    ${lost && m.letter && !m.reply && m.target ? html`<label class="letter"><small>답장</small><select data-reply>${M.replies.map((t, i) => html`<option value="${i}">${t}</option>`)}</select>${button('reply', '보내기', {v: id, cls: 'soft'})}</label>` : ''}
    <div class="split end">${m.target ? button('shun', '차단', {v: m.target, cls: 'soft'}) : ''}${lost && m.letter ? button('mailAct', m.reported ? '신고했어요' : '신고', {v: ['report', id], cls: 'soft', off: m.reported}) : ''}${lost && m.letter ? button('mailAct', '서신 가리기', {v: ['hide', id], cls: 'soft'}) : ''}${
      m.target ? button('goVisit', '성 구경', {v: m.target, cls: 'soft'}) : ''}${m.kept ? button('mailWatch', html`${icon('play')}전투 보기`, {v: id}) : ''}${lost && m.kept ? button('again', chance ? '복수전' : '연습하기', {v: [id, chance], cls: chance ? 'gold' : 'soft'}) : ''}</div>`, {cls: 'mid'})
}
on('letter', letter)
on('reply', async id => { await send('reply', {...at(mailOf(id)), reply: +$('[data-reply]').value}); toast('답장을 보냈어요.'); letters(); letter(id) })
on('mailAct', async ([op, id]) => { await send(op, at(mailOf(id))); toast(op === 'hide' ? '서신을 가렸어요.' : '신고했어요. 운영자가 확인할게요.'); letters(); unpop() })
on('mailWatch', async id => { const m = mailOf(id), r = await send('watch', at(m)); unpop(); await play(r.battle, {title: m.defend ? `${plain(m.name)}의 공격` : `${plain(m.name)} 공략`}) })
on('again', async ([id, real]) => {
  const m = mailOf(id), {plan} = await world('recall', {id})
  unpop()
  prepare({title: real ? '복수전' : '패전 연습', back: 'mail', kind: 'war', guard: true, plan: six(plan), cap: warCap(), label: html`${icon('shield')}${real ? '다시 막기' : '연습하기'}`,
    note: real ? html`한 번만 도전할 수 있어요. 막아 내면 잃은 군량 <b>${num(m.robbed)}</b>만큼 되찾아요.` : '그날 온 적을 이 편성으로 다시 막아 봐요. 결과는 남지 않아요.',
    run: async p => { const r = await send(real ? 'revenge' : 'retry', {...at(m), plan: p}); await play(r.battle, {title: real ? '복수전' : '패전 연습', ...real ? back('mail') : {}}) }})
})
