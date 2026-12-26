// 이야기: 전투 앞뒤의 대사를 불러오고, 지나온 장을 책처럼 다시 읽어요.
import {$, app, button, face, html, icon, on, put, screen, stageNo, unit} from './core.js'

const books = new Map()
export function chapter(n){
  if (!books.has(n)) books.set(n, fetch(`${app.assets.rpg}story/ch${String(n+1).padStart(2, '0')}.json?v=${app.assets.v}`).then(r => { if (!r.ok) throw Error(); return r.json() }).catch(error => { books.delete(n); throw error }))
  return books.get(n)
}
// 한 전투의 이야기. 불러오지 못해도 전투는 그대로 볼 수 있어요.
export async function scene(stage){
  try { return (await chapter(Math.floor(stage/10))).episodes[stage%10] } catch { return null }
}

const read = (n, part) => app.S.scenes.includes(`${n}-${part}`)
const line = ([code, text, tag]) => html`<li class="g-${unit(code).group}">${face(code)}<div><b>${unit(code).name}${tag ? html` <em>${tag}</em>` : ''}</b><p>${text}</p></div></li>`
let at = 0, host = null
async function draw(){
  const last = Math.min(app.R.chapters.length-1, Math.floor(Math.min(app.S.level, app.R.stages.length-1)/10)), here = at, S = app.S
  at = Math.min(at, last)
  put(host, html`<div class="book"><nav class="chapters" aria-label="장">${app.R.chapters.map((t, n) => button('storyAt', html`<small>${n+1}장</small><b>${n <= last ? t : '아직 열리지 않았어요'}</b>`, {v: n, off: n > last, pressed: n === at}))}</nav><div class="pages"><p class="empty">책장을 넘기는 중이에요.</p></div></div>`)
  $('.chapters [aria-pressed=true]', host).scrollIntoView({block: 'nearest', inline: 'center'})
  const data = await chapter(at)
  if (here !== at && !host.isConnected) return
  const pages = data.episodes.map((ep, i) => [ep, at*10+i]).filter(([, n]) => read(n, 3) || n < S.level)
  put($('.pages', host), html`<h2>${at+1}장 ${data.title}</h2>${pages.length ? pages.map(([ep, n]) => html`<details${n === Math.min(S.level, at*10+9) || pages.length === 1 ? html` open` : ''}><summary><b>${stageNo(n)} ${ep.title}</b><small>${ep.setting}</small></summary>
    <p class="told">${ep.narration}</p><ul class="script">${ep.before.map(line)}</ul>${read(n, 4) ? html`<p class="mark">이긴 뒤</p><ul class="script">${ep.win.map(line)}</ul>` : ''}${read(n, 5) ? html`<p class="mark">물러난 뒤</p><ul class="script">${ep.loss.map(line)}</ul>` : ''}
    ${n%10 === 9 && S.finals?.[at+1] ? button('replay', html`${icon('play')}이 장의 마지막 전투 다시 보기`, {v: S.finals[at+1], cls: 'soft'}) : ''}</details>`) : html`<p class="empty">이 장의 첫 전투에 나서면 이야기가 적혀요.</p>`}`)
}
on('storyAt', n => { at = n; draw() })
screen('story', {title: '이야기', open(el){ host = el; at = Math.min(19, Math.floor(app.S.level/10)); return draw() }})
