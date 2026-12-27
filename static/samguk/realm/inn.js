// 객잔: 장수를 영입하고 지정 장수, 교환 도장, 돌파 카드, 선택권을 써요. 도감과 인연도 여기서 열어요.
import {$, app, art, bar, bit, button, face, GROUP, html, icon, issue, mine, num, on, pop, put, screen, sfx, sprite, stageNo, stars, toast, unit} from './core.js'
import {canLimit, pick} from './officers.js'

const PASS = {selectors: ['4성 명장 선택권', '4성 장수 한 명을 골라 만나요'], unseen: ['미보유 4성 확정권', '아직 없는 4성 장수 가운데 한 명을 만나요'], brothers: ['의형제 선택권', '유비, 관우, 장비 가운데 한 명을 골라요']}
const COIN = {point: ['영입점', () => app.S.points, 100, null], scroll: ['현인초빙서', () => app.S.scrolls || 0, 1, 'scroll']}
const MONEY = {point: 'token', scroll: 'letter'}, RATE = [0, 50, 35, 12, 3], BROTHERS = ['liubei', 'guanyu', 'zhangfei']
const open = tier => Object.values(app.R.roster).filter(g => !g.hidden && g.tier === tier)
const gifts = () => app.R.cardStages.filter(n => n <= app.S.level).length-(app.S.cardClaims || 0)
let coin = null, host = null

// ── 객잔 ──
function inn(){
  const S = app.S, who = S.first ? 'luzhi' : S.target, sure = S.first || S.count >= 29, [, have, cost] = COIN[coin], free = S.first && coin === 'point', price = n => html`${bit(MONEY[coin])}${num(cost*n)}`
  const pull = (n, note) => button('draw', html`<b>${n}명 영입</b><span class="cost">${note}</span>`, {v: n, cls: n === 1 ? '' : 'gold', off: have() < cost*n && !(free && n === 1)})
  put(host, html`<div class="inn"><section class="counter g-${unit(who).group}"><div class="guest">${sprite(who, 3)}</div>
      <div class="sign"><small>${sure ? '다음에 꼭 만나요' : '지정한 4성 장수'}</small><h2>${unit(who).name}</h2>${stars(unit(who).tier)}${S.first ? html`<p>처음 한 번은 값을 받지 않아요.</p>` : html`<p>${sure ? '이번 영입에서 반드시 와요.' : `${30-S.count}번 안에 반드시 와요.`}</p>${bar((S.count+1)/30)}${button('innTarget', '지정 장수 바꾸기')}`}</div></section>
    <section class="sheetbox"><div class="seg coin">${Object.entries(COIN).map(([k, [label, has]]) => button('coin', html`${bit(MONEY[k])}<span>${label}</span><b>${num(has())}</b>`, {v: k, pressed: k === coin}))}</div>
      <div class="pulls">${pull(1, free ? '첫 영입 무료' : price(1))}${pull(10, price(10))}</div>
      <div class="split"><small>${S.first ? '무료로 만난 뒤부터 지정 횟수를 세요.' : S.count >= 29 ? '이번 영입은 지정 장수 확정이에요.' : '1성 50%, 2성 35%, 3성 12%, 4성 3%'}</small>${button('rates', '장수별 확률', {cls: 'link'})}</div>
      ${have() < cost && !free ? html`<div class="split want"><small>${coin === 'point' ? '영입점은 전투 첫 승리와 일일 미션으로 모아요.' : '초빙서는 행사에서 받아요.'}</small>${coin === 'point' ? button('mission', '미션 보기') : button('go', '행사 보기', {v: 'rally'})}</div>` : ''}
      ${S.heroes ? button('hero', html`${art('tally')}<span><b>영웅패 쓰기</b><small>아직 없는 3성이나 4성 장수를 꼭 만나요</small></span><em>${S.heroes}장</em>`, {cls: 'pass'}) : ''}
      ${Object.entries(PASS).filter(([k]) => S[k] > 0).map(([k, [label, note]]) => button('pass', html`${art('jade')}<span><b>${label}</b><small>${note}</small></span><em>${S[k]}장</em>`, {v: k, cls: 'pass'}))}</section>
    <ul class="desk">
      <li class="sheetbox"><h3>교환 도장 <span>${S.stamps} / 5</span></h3><p class="note">같은 장수를 다시 만나면 한 개씩 모여요. 다섯 개로 아직 없는 1성이나 2성 장수를 골라 데려와요.</p>${button('redeemPick', '골라 데려오기', {off: S.stamps < 5})}</li>
      <li class="sheetbox"><h3>전역 선물 카드 <span>${gifts()}장</span></h3><p class="note">${app.R.cardStages.length > (S.cardClaims || 0) ? `다음 선물은 ${stageNo(app.R.cardStages[S.cardClaims || 0]-1)} 승리. ` : ''}가진 1성이나 2성 장수의 카드를 한 장 골라 받아요.</p>${button('cardPick', '카드 고르기', {cls: gifts() > 0 ? 'gold' : '', off: gifts() <= 0})}</li>
      <li class="sheetbox"><h3>숙박부 <span>최근 ${S.history.length}명</span></h3><div class="faces">${S.history.slice(0, 6).map(c => face(c))}</div>${button('recent', '언제 만났는지 보기', {off: !S.history.length})}</li></ul></div>`)
}
screen('inn', {title: '객잔', open(el){ host = el; coin ||= (app.S.scrolls || 0) > 0 && !app.S.first ? 'scroll' : 'point'; inn() }, update(){ inn() }})
on('coin', k => { coin = k; inn() })

const again = n => { const [, have, cost] = COIN[coin]; return have() >= cost*n ? button('draw', html`${n === 1 ? '한 번' : '열 번'} 더 <span class="cost">${bit(MONEY[coin])}${num(cost*n)}</span>`, {v: n, cls: 'gold'}) : '' }
function meet({code, dup}, more = ''){
  const g = unit(code), n = app.S.cards[code] || 0
  sfx(g.tier >= 3 ? 'impact2' : 'drop', .25)
  pop(dup ? '다시 만났어요' : '새 장수가 왔어요', html`<div class="fanfare arrive t${g.tier} g-${g.group}"><div class="port"><div class="pose big">${sprite(code, 3)}<i></i><i></i></div></div>${stars(g.tier)}<h3>${g.name} <small>${GROUP[g.group]}</small></h3><p>${dup ? html`같은 장수 카드 <b>${n}장</b>, 교환 도장 <b>${app.S.stamps}개</b>` : g.note}</p>
    <div class="split">${dup && canLimit(code) ? button('limit', '한계돌파', {v: code, cls: 'green'}) : button('officer', '자세히 보기', {v: code})}${more}</div></div>`, {cls: 'slim'})
}
on('draw', async n => {
  if (n === 1) return meet(await issue('draw', COIN[coin][3]), again(1))
  const r = await issue('drawTen', COIN[coin][3]), best = Math.max(...r.cards.map(c => unit(c.code).tier))
  sfx(best >= 3 ? 'impact2' : 'drop', .25)
  pop('열 명을 만났어요', html`${r.bonus ? html`<p class="note">노식은 따로 합류했어요.</p>` : ''}<div class="ten">${r.cards.map((c, i) => html`<button type="button" class="chip g-${unit(c.code).group} t${unit(c.code).tier}" data-do="officer" data-v="${c.code}" style="--i:${i}">${face(c.code)}${stars(unit(c.code).tier)}<b>${unit(c.code).name}</b><small>${c.dup ? '카드 +1' : '새 장수'}</small></button>`)}</div>
    <div class="split"><small>${unit(app.S.target).name}까지 최대 ${30-app.S.count}번, 도장 ${app.S.stamps}개</small>${again(10)}</div>`, {cls: 'mid'})
})
on('hero', async () => meet(await issue('hero'), app.S.heroes ? button('hero', `영웅패 한 번 더 (${app.S.heroes}장)`, {cls: 'gold'}) : ''))
on('pass', kind => {
  const use = async code => { const r = await issue('passUse', [kind, code]); meet(r) }
  if (kind !== 'unseen') return pick({title: PASS[kind][0], note: '이미 있는 장수를 고르면 같은 장수 카드를 한 장 받아요.', codes: kind === 'brothers' ? BROTHERS : open(4).map(g => g.code), done: use})
  const left = open(4).filter(g => !mine(g.code)).length
  if (!left) return toast('4성 장수를 모두 만났어요. 확정권은 그대로 남아요.')
  return use(null)
})
on('innTarget', () => pick({title: '지정 장수', note: '4성 가운데 한 명을 정해 두면 서른 번 안에 꼭 만나요. 바꿔도 지금까지 센 횟수는 그대로예요.', codes: open(4).map(g => g.code), now: app.S.target,
  done: async c => { const {team, types, men, t, captain, stage} = app.S; await issue('plan', null, {plan: {team, types, men, t, captain, stage, target: c}}); app.S.target = c; inn() }}))
on('redeemPick', () => pick({title: '도장 다섯 개로 데려올 장수', codes: [...open(2), ...open(1)].map(g => g.code).filter(c => !mine(c)), sort: 'war', done: async c => meet(await issue('redeem', c))}))
on('cardPick', () => pick({title: '카드를 받을 장수', note: '1성이나 2성 장수의 돌파 카드를 한 장 받아요.', codes: app.S.owned.filter(c => unit(c).tier <= 2 && (app.S.limits[c] || 0) < app.R.growth.limitMax),
  done: async c => { await issue('card', c); toast(`${unit(c).name} 카드 한 장을 받았어요.`) }}))
on('rates', () => pop('장수별 확률', html`<p class="note">지정 장수는 서른 번째에 확정이에요. 열전에서 만나는 장수는 객잔에 오지 않아요.</p>${[4, 3, 2, 1].map(t => { const list = open(t); return html`<details class="odds"><summary><b>${t}성 ${RATE[t]}%</b><small>${list.length}명, 한 명마다 ${(RATE[t]/list.length).toFixed(3)}%</small></summary><p>${list.map(g => g.name).join(', ')}</p></details>` })}`, {cls: 'mid'}))
on('recent', async () => {
  const {items} = await issue('recent'), day = new Intl.DateTimeFormat('ko-KR', {timeZone: 'Asia/Seoul', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit'})
  pop('최근에 만난 장수', html`<div class="rows">${app.S.history.map((c, i) => button('officer', html`${face(c)}<b>${unit(c).name} ${stars(unit(c).tier)}</b><small>${items[i]?.code === c ? day.format(items[i].at) : ''}</small>`, {v: c, cls: 'line'}))}</div>`, {cls: 'mid'})
})

// ── 도감과 인연 ──
const view = {tab: 'all', group: '', tier: 0, q: '', page: 0}, PAGE = 24
const bondReady = ([, codes], i) => !(app.S.bonds || []).includes(i) && codes.every(mine)
function codex(){
  const all = Object.values(app.R.roster), ready = app.R.bonds.filter(bondReady).length, count = list => list.filter(g => mine(g.code)).length
  put(host, html`<div class="tools"><div class="tabs">${button('codexTab', '모든 장수', {v: 'all', pressed: view.tab === 'all'})}${button('codexTab', '아직 못 만난 장수', {v: 'left', pressed: view.tab === 'left'})}${button('codexTab', html`인연${ready ? html`<em>${ready}</em>` : ''}`, {v: 'bonds', pressed: view.tab === 'bonds'})}</div>
      ${view.tab === 'bonds' ? '' : html`<select data-set="tier" aria-label="별">${[0, 4, 3, 2, 1].map(t => html`<option value="${t}"${t === view.tier ? html` selected` : ''}>${t ? `타고난 ${t}성` : '모든 별'}</option>`)}</select><input type="search" data-set="q" placeholder="이름 찾기" value="${view.q}" aria-label="이름 찾기" maxlength="8">`}</div>
    ${view.tab === 'bonds' ? html`<ul class="bonds">${app.R.bonds.map((b, i) => [b, i]).sort((a, b) => bondReady(...b)-bondReady(...a)).map(([[name, codes, reward], i]) => { const done = (app.S.bonds || []).includes(i), n = codes.filter(mine).length
        return html`<li class="sheetbox"><h3>${name} <span>${n} / ${codes.length}</span></h3><div class="faces">${codes.map(c => html`<button type="button" class="who${mine(c) ? '' : ' away'}" data-do="officer" data-v="${c}">${face(c)}<small>${unit(c).name}</small></button>`)}</div>${done ? html`<small>영입점 ${reward}점을 받았어요</small>` : button('bond', `영입점 ${reward}점 받기`, {v: i, cls: n === codes.length ? 'gold' : '', off: n < codes.length})}</li>` })}</ul>`
      : html`<div class="nations">${[['', '모두', all], ...Object.entries(GROUP).map(([k, t]) => [k, t, all.filter(g => g.group === k)])].map(([k, t, list]) => button('nation', html`<b>${t}</b><small>${count(list)} / ${list.length}</small>${bar(count(list)/list.length)}`, {v: k, pressed: view.group === k, cls: k ? 'g-'+k : ''}))}</div><div class="album"></div><div class="pager"></div>`}`)
  if (view.tab === 'bonds') return
  for (const input of host.querySelectorAll('[data-set]')) input.oninput = () => { view[input.dataset.set] = input.dataset.set === 'tier' ? +input.value : input.value.trim(); view.page = 0; album() }
  album()
}
function album(){
  const rows = Object.values(app.R.roster).filter(g => (!view.group || g.group === view.group) && (!view.tier || g.tier === view.tier) && (!view.q || g.name.includes(view.q)) && (view.tab === 'all' || !mine(g.code))).sort((a, b) => mine(b.code)-mine(a.code) || b.tier-a.tier || a.no-b.no)
  const pages = Math.max(1, Math.ceil(rows.length/PAGE))
  view.page = Math.min(view.page, pages-1)
  put($('.album', host), rows.length ? rows.slice(view.page*PAGE, (view.page+1)*PAGE).map(g => button('officer', html`${face(g.code)}<b>${g.name}</b>${stars(g.tier)}${mine(g.code) ? '' : html`<small>${g.hidden ? '열전' : '객잔'}</small>`}`, {v: g.code, cls: (mine(g.code) ? 'g-' : 'away g-')+g.group})) : html`<p class="empty">찾는 장수가 없어요.</p>`)
  put($('.pager', host), html`${button('codexPage', icon('left'), {v: -1, off: !view.page, title: '앞 쪽'})}<b>${view.page+1} / ${pages}</b>${button('codexPage', icon('right'), {v: 1, off: view.page >= pages-1, title: '다음 쪽'})}`)
}
screen('codex', {title: '도감', back: 'officers', open(el){ host = el; codex() }, update(){ codex() }})
on('codexTab', tab => { view.tab = tab; view.page = 0; codex() })
on('nation', k => { view.group = view.group === k ? '' : k; view.page = 0; codex() })
on('codexPage', d => { view.page += d; album() })
on('bond', async i => { const r = await issue('bond', i); sfx('impact2', .25); toast(`${r.bond} 인연으로 영입점 ${r.reward}점을 받았어요.`) })
