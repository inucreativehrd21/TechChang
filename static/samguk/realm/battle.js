// 전투 보기: 이야기 → 재생 → 결과. 승부는 서버가 이미 정했고 여기서는 보여 주기만 해요.
import {Player, ground, officer, troops} from '../field/player.js'
import {$, $$, app, bar, button, face, growth, html, icon, mine, mute, num, on, pop, put, sfx, sound, sprite, toast, tune, unit, unpop} from './core.js'

const box = $('.rl-battle'), TYPE = ['창병', '방패병', '궁병'], TACTIC = ['돌파', '교란', '수비']
let player = null, now = null, stay = false, step = null

function show(on){
  box.hidden = !on
  for (const el of $$('#realm > :not(.rl-battle,dialog,#rl-toast,script,input)')) el.inert = on
}
export const showing = () => !box.hidden
// 수비하는 전투에서는 우리가 오른쪽이라 승패를 뒤집어 읽어요.
export const won = a => a.defending ? !a.win : a.win
export const place = name => `${app.assets.field}maps/${name}.webp?v=${app.assets.v}`
export function close(){
  if (!showing()) return
  player?.close()
  player = now = step = null
  show(false)
  box.replaceChildren()
}

// 편성하는 동안 곧 나올 장수와 전장을 미리 받아 둬요. 전투를 훑어볼 때는 마지막에 멈춘 것만 받아요.
let soon = 0
export function prime(map, codes, men = true){
  clearTimeout(soon)
  soon = setTimeout(() => {
    const {field, v} = app.assets
    tune()
    Promise.all([ground(field, v, map), men && troops(field, v), ...codes.map(c => officer(field, v, unit(c).rig || c))]).catch(() => {})   // 못 받은 것은 전투를 열 때 다시 받아요
  }, 400)
}

// ── 대사 ── 말하는 장수가 크게 나오고, 아무 데나 누르면 다음 말로 넘어가요.
export function talk(lines, {title = '', setting = '', narration = ''} = {}, ground = now?.a.rec.map){
  if (!lines.length && !narration) return Promise.resolve()
  show(true)
  return new Promise(done => {
    const all = [...narration ? [[null, narration]] : [], ...lines], el = document.createElement('div')
    let i = -1
    el.className = 'rl-talk'
    if (ground) el.style.setProperty('--at', `url(${place(ground)})`)
    box.append(el)
    const end = () => { step = null; el.remove(); done() }
    step = skip => {
      if (skip || ++i >= all.length) return end()
      const [code, text, tag] = all[i], left = i%2 === 0
      put(el, html`<header><b>${title}</b><small>${setting}</small>${button('talkSkip', '건너뛰기')}</header>
        <div class="who ${left ? 'l' : 'r'} ${code ? 'g-'+unit(code).group : ''}">${code ? sprite(code, 3) : ''}</div>
        <button type="button" class="words${code ? '' : ' told'}" data-do="talkNext">${code ? html`<b>${unit(code).name}${tag ? html` <em>${tag}</em>` : ''}</b>` : ''}<span>${text}</span><i aria-hidden="true"></i></button>`)
      $('.words', el).focus({preventScroll: true})
    }
    step()
  })
}
on('talkNext', () => step?.())
on('talkSkip', () => step?.(true))

// ── 재생 ── opts: before·after 대사, story 제목들, reward 영입점, acts 결과 창 단추, kept 병사가 그대로인 까닭, title
export async function play(a, opts = {}){
  close()
  show(true)
  now = {a, opts}
  put(box, html`<div class="stage"><header><b>${opts.title || a.title}</b><small>${opts.note || a.objective || ''}</small>${button('battleMute', icon(sound.off ? 'mute' : 'sound'), {cls: 'x', title: '소리 켜고 끄기'})}${button('battleOut', icon('close'), {cls: 'x', title: '전투 닫기'})}</header><div class="view"></div></div>`)
  const mark = now, me = player = new Player($('.view', box), {base: app.assets.field, v: app.assets.v, sound: sfx, onEnd: () => setTimeout(() => now === mark && finish(), 500)})
  tune()
  const ready = me.open(a.rec, {auto: false, right: !!a.defending, verdict: a.score === undefined})
  if (opts.before?.length || opts.story?.narration) await talk(opts.before, opts.story)
  await ready
  if (now === mark) { sfx('hoof0', .25); me.setPlay(true) }
}
on('battleOut', () => { unpop(); close() })
on('battleMute', (v, el) => { mute(); put(el, icon(sound.off ? 'mute' : 'sound')); tune() })
on('battleAgain', () => { stay = true; unpop() })

async function finish(){
  const {a, opts} = now, mark = now, good = won(a)
  if (a.final) return                                            // 장마다 남겨 둔 마지막 전투는 장면만 남아 있어요
  sfx(good ? 'impact2' : 'sweep', .25)
  if (opts.after?.length && !opts.told) { opts.told = true; await talk(opts.after, {title: opts.story?.title}) }
  if (now !== mark) return
  pop(a.score !== undefined ? `${opts.title || a.title} 결과` : good ? '승리' : '패배', result(a, opts), {cls: 'mid result '+(good ? 'won' : 'lost'), done: () => {
    if (stay) { stay = false; player?.setPlay(true) } else if (now === mark) { close(); opts.closed?.() }
  }})
}

const chip = (label, value, cls = '') => html`<li class="${cls}"><small>${label}</small><b>${value}</b></li>`
function result(a, {reward = 0, acts = '', kept = '연습이라 병사와 보상은 그대로예요.'}){
  const r = a.report || {}, men = a.kind === 'war', n = a.kind === 'duel' ? 1 : 3, us = a.defending ? 1 : 0, [ours, theirs] = us ? [a.rival, a.tactic] : [a.tactic, a.rival]
  const row = (code, i) => html`<li class="g-${unit(code).group}${a.left[i] ? '' : ' down'}">${face(code)}<div><b>${unit(code).name}</b>${men ? html`<small>${TYPE[a.types[i]]} ${num(a.left[i])} / ${num(a.men[i])}</small>` : html`<small>체력 ${a.left[i]}%</small>`}${bar(men ? a.left[i]/a.men[i] : a.left[i]/100)}${
    i < n && r.exp && !a.defending && mine(code) ? html`<small class="exp">경험치 +${num(r.exp)}${growth(code).ready ? html` <strong>승급 가능</strong>` : ''}</small>` : ''}</div></li>`
  const chips = [reward && chip('영입점', '+'+num(reward), 'good'), r.grain && chip('군량', '+'+num(r.grain), 'good'), r.lost && chip('쓰러진 병사', num(r.lost)), r.back && chip('돌아온 병사', '+'+num(r.back), 'good'),
    a.score !== undefined && chip('점수', a.score+' / 500'), a.delta !== undefined && chip('레이팅', (a.delta > 0 ? '+' : '')+a.delta, a.delta > 0 ? 'good' : ''), a.robbed && a.defending && chip('빼앗긴 군량', num(a.robbed)), a.back && chip('되찾은 군량', '+'+num(a.back), 'good'),
    a.prize && chip('시즌 보상', `영웅패 ${a.prize.heroes}장, 초빙서 ${a.prize.scrolls}장`, 'good')].filter(Boolean)
  return html`${chips.length ? html`<ul class="chips">${chips}</ul>` : ''}<div class="sides">${[0, 1].map(k => html`<div><h4>${k === us ? '우리' : '상대'}</h4><ul>${a.ids.slice(k*n, k*n+n).map((c, i) => row(c, i+k*n))}</ul></div>`)}</div>
    ${a.kind !== 'relay' ? html`<p class="note">${a.kind === 'duel' ? '' : html`우리 전술 ${TACTIC[ours] || '자유'}, 상대 전술 ${TACTIC[theirs] || '자유'}. `}${[0, 1].includes(a.open) && a.kind !== 'duel' ? `개전 일합은 ${a.open === us ? '우리' : '상대'}가 이겼어요.` : ''}${a.guest ? ` 친구가 보낸 지원군(${unit(a.guest).name})이 함께 싸웠어요.` : ''}${r.practice && a.kind === 'war' && a.score === undefined ? ' '+kept : ''}</p>` : ''}
    ${a.advice && !us ? html`<p class="advice">${a.advice}</p>` : ''}
    <div class="split end">${button('battleAgain', '다시 보기')}${acts}${button('unpop', '확인', {cls: won(a) ? 'gold' : ''})}</div>`
}

// 저장해 둔 전투를 불러와 보여 줘요.
export async function rerun(load){
  try { await play(await load()) } catch (error) { toast(error.message) }
}
addEventListener('hashchange', () => { if (showing()) { if ($('#rl-pop').open) unpop(); close() } })
export {TYPE, TACTIC}
