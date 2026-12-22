import {signature} from './skill-show.js?v=1'
import {ride,strikeSound,sample,silence,prepareBattle} from './arena.js?v=39'
// 대장전 연출. 서버가 정한 일기토 기록(합·타격·피해)을 격투 게임처럼 체력바로 재생만 해요.
const ORDER=['선봉','중견','대장']

export function showdown(root,battle,{G,sound=false,rankWar=0,onClose}){
 const assets=prepareBattle(battle.bouts.flatMap(b=>b.codes.map(code=>G[code])))
 const flip=!!battle.defending
 const view=s=>flip?1-s:s
 let fast=false,closing=false,skip
 const skipped=new Promise(resolve=>{skip=resolve})
 const box=document.createElement('dialog')
 box.className='sd'
 box.setAttribute('aria-label','대장전')
 box.innerHTML=`<div class="sd-hud">${[0,1].map(i=>`<div class="sd-side sd-${i}">
   <div class="sd-bar"><i class="lag"></i><i class="hp"></i></div>
   <div class="sd-meta"><b class="sd-name"></b><span class="sd-wins" aria-hidden="true"><i></i><i></i></span></div>
   <small class="sd-gear"></small></div>`).join('')}<div class="sd-round"></div></div>
  <canvas class="sd-field" aria-hidden="true"></canvas><div class="sd-ring">${[0,1].map(i=>`<figure class="sd-f sd-${i}"></figure>`).join('')}</div>
  <div class="sd-call" aria-hidden="true"></div>
  <p class="sd-log" role="status"></p>
  <div class="sd-foot"><button type="button" class="glass" data-sd="skip">건너뛰기</button></div>`
 root.append(box)
 box.showModal()
 const $=(s,i)=>box.querySelector(i===undefined?s:'.sd-'+i+' '+s)
 const wait=ms=>fast?Promise.resolve():Promise.race([skipped,new Promise(r=>setTimeout(r,ms))])
 const playSound=(clip,delay=0)=>{if(sound&&!fast)sample(clip,.38,1,delay)}
 const hp=[100,100],max=[100,100]
 function bar(i){
  const w=Math.max(0,hp[i])/max[i]*100+'%'
  $('.hp',i).style.width=w;$('.lag',i).style.width=w
  $('.sd-bar',i).classList.toggle('low',hp[i]<=max[i]*.3)
 }
 async function call(text,ms=800,cls=''){
  const el=$('.sd-call')
  el.className='sd-call show '+cls;el.textContent=text
  await wait(ms)
  el.className='sd-call'
 }
 const say=text=>{$('.sd-log').textContent=text}
 function pop(i,text,cls='dmg'){
  if(fast)return
  const n=document.createElement('span')
  n.className='sd-pop '+cls;n.textContent=text
  $('.sd-f.sd-'+i).append(n)
  setTimeout(()=>n.remove(),900)
 }
 const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
 let frame,start,action,pair
 const clock=()=>reduced?0:(performance.now()-start)/1000
 function draw(){
  ride($('.sd-field'),pair,clock(),action,reduced)
  if(!fast&&!closing&&!reduced)frame=requestAnimationFrame(draw)
 }
 function move(src,delay,props={}){
  action={src,at:clock()+delay,...props}
 }
 function skill(side,name,defense=false){
  return {side,name,defense,style:signature('',name)}
 }
 function trigger(skills){
  if(fast)return
  for(const cue of skills){
   pop(cue.side,cue.name,'skill')
   if(sound)strikeSound(cue.style)
  }
 }
 async function bout(b,n,wins){
  const codes=flip?[...b.codes].reverse():b.codes
  pair=codes.map(code=>G[code])
  start=performance.now()
  action={at:-1}
  cancelAnimationFrame(frame)
  draw()
  for(let j=0;j<5;j++)playSound('hoof'+j%3,j*.16)
  const side=xs=>flip?[...xs].reverse():xs
  const gear=side(b.gear),ranks=side(b.ranks||[0,0])
  max.splice(0,2,...side(b.max||[100,100]))
  hp.splice(0,2,...max)
  for(const i of [0,1]){
   const g=G[codes[i]]
   $('.sd-name',i).textContent=g.name+'　무력 '+(g.war+rankWar*ranks[i])+(ranks[i]?' · 돌파 '+ranks[i]:'')
   $('.sd-gear',i).textContent=gear[i]||'일기토 스킬 없음'
   $('.sd-f.sd-'+i).replaceChildren()
   bar(i)
  }
  $('.sd-round').textContent=ORDER[n]
  await call((n+1)+'번째 판 · '+ORDER[n],900)
  await call('결투!',600,'go')
  const sealed=new Set()
  for(const [s,label] of b.opening){
   const a=view(s),t=1-a,name=label.split(' ')[0]
   if(name==='폐월참')sealed.add(t)
   const shot=b.shots.find(row=>row[0]===s)
   const skills=[skill(a,name)]
   say(G[codes[a]].name+' · '+label)
   move(shot?a:undefined,.34,{shot:!!shot,skills})
   await wait(340)
   trigger(skills)
   if(shot){
    const cut=Math.min(hp[t]-1,Math.round(max[t]*shot[1]))
    hp[t]-=cut;bar(t);pop(t,'-'+cut)
   }
   await wait(510)
  }
  let variant=0
  for(const e of b.exchanges){
   say(e.title+(e.strikes.some(h=>h.tags.length)?' · '+e.strikes.flatMap(h=>h.tags).join(' · '):''))
   for(const h of e.strikes){
    const a=view(h.src),t=1-a
    const skills=h.tags.map(name=>{
     const defense=name==='방호술'||name==='경기공'
     return skill(defense?t:a,name,defense)
    })
    if(hp[t]>0&&h.damage>=hp[t]&&!h.fall&&gear[t]==='강시대법'&&!sealed.has(t)){
     skills.push(skill(t,'강시대법',true))
    }
    playSound('sweep')
    move(a,.34,{skills,variant:variant++,guard:!h.damage,heavy:h.damage>=45})
    await wait(340)
    playSound(!h.damage?'clash0':h.damage>=45?'impact2':'clash1')
    hp[t]=Math.max(0,hp[t]-h.damage)
    bar(t)
    pop(t,h.damage?'-'+h.damage:'막음',h.damage>=45?'dmg big':'dmg')
    trigger(skills)
    if(h.damage>=45&&!fast&&!reduced){box.classList.add('quake');setTimeout(()=>box.classList.remove('quake'),300)}
    await wait(h.fall?590:510)
   }
   const health=flip?[...e.health].reverse():e.health
   for(const i of [0,1]){hp[i]=health[i];bar(i)}
   await wait(300)
  }
  const w=b.winner===null?null:view(b.winner)
  const fell=w!==null&&b.fallen[flip?w:1-w]
  if(w!==null){
   wins[w]++
   $('.sd-wins',w).children[wins[w]-1]?.classList.add('on')
   if(fell){move(undefined,0,{down:1-w});playSound('drop',.69)}
  }
  say(w===null?'두 장수 모두 버텨 무승부예요.':G[codes[w]].name+(fell?' 승리 · 상대가 낙마했어요.':' 판정승 · 남은 체력이 더 많아요.'))
  await call(w===null?'무승부':fell?'K.O.':'판정승',1300,'end')
 }
 async function play(){
  const wins=[0,0]
  for(const [n,b] of battle.bouts.entries())await bout(b,n,wins)
  cancelAnimationFrame(frame)
  if(fast)ride($('.sd-field'),pair,1.5,{at:-1},reduced)
  const won=flip?!battle.win:battle.win
  const d=battle.delta??0
  box.querySelector('.sd-foot').innerHTML=`<div class="sd-result ${won?'won':''}"><strong>${won?(flip?'방어 성공':'공략 성공'):(flip?'방어 실패':'공략 실패')}</strong>
   <span>${wins[0]} : ${wins[1]}　·　레이팅 ${d>0?'+':''}${d}</span></div>
   <button type="button" class="primary" data-sd="close">결투장으로</button>`
  box.querySelector('[data-sd=close]').focus()
 }
 function close(){
  if(closing)return
  cancelAnimationFrame(frame);closing=true;box.close();box.remove();onClose?.()
 }
 box.addEventListener('click',e=>{
  const a=e.target.closest('[data-sd]')?.dataset.sd
  if(a==='skip'){fast=true;skip();if(sound)silence();box.classList.add('sd-fast');e.target.disabled=true}
  if(a==='close')close()
 })
 box.addEventListener('cancel',e=>{
  e.preventDefault()
  if(box.querySelector('[data-sd=close]'))close()
  else{fast=true;skip();if(sound)silence();box.classList.add('sd-fast')}
 })
 box.querySelector('[data-sd=skip]').focus()
 // A slow image request must never trap the skip button.
 Promise.race([assets,skipped]).then(play)
}
