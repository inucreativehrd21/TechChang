const cfg=JSON.parse(document.querySelector('#game').textContent)
const {roster:G,stages:S,tactics:T}=cfg
for(const [code,g] of Object.entries(cfg.foes))Object.defineProperty(G,code,{value:g})
const limit=cfg.chapterLimit*10
const published=S.slice(0,limit)
const v8=cfg.engine>=8,v9=cfg.engine===9
const enemyAt=n=>S[n][1].map(k=>d.team.includes(k)?'npc_sub_'+k:k)
const formationStage=()=>raidSetup?cfg.raidStage:d.stage
const rivalAt=team=>team[cfg.duelists[formationStage()]]??strongest(team)
const contest=()=>cfg.contests[cfg.styles[formationStage()]]
const $=q=>document.querySelector(q), app=$('#app'), pop=$('#pop')
let slots=[],book,afterBattle=false,skillText
let account,formation,world,ui,rally
const assetBase=new URL('.',document.currentScript.src)
const profile=cfg.account?0:Number(localStorage.getItem('sr-profile'))||0
const key='tc-samguk-preview-1'+(profile?'-'+profile:'')
let d=cfg.account?{}:JSON.parse(localStorage.getItem(key)||'null')||{team:cfg.team.slice(),owned:cfg.team.slice(),points:0,
  level:0,stage:0,t:2,logs:[],first:true,count:0,target:'guanyu',stamps:0,history:[],boss:null}
let tab='전역', battle=null, frame=0, speed=1, play=false, timer, message, waiting=false, replay=false, reward=0
const save=()=>cfg.account?account?.save():localStorage.setItem(key,JSON.stringify(d))
const clock=()=>account?account.now():Date.now()
const all=Object.keys(G)
const art=(k,thumbnail=false)=>new URL('../officer/'+(thumbnail?'160/':'')+(k?G[k].art:'_unknown')+'.webp',assetBase).href
const image=(k,thumbnail=true)=>'<img alt="" src="'+art(k,thumbnail)+'">'
const btn=(a,s,v='',cl='')=>'<button class="'+cl+'" data-a="'+a+'" data-v="'+v+'">'+s+'</button>'
const plus=n=>n>0?'+'+n:String(n)
const mod=(k,t)=>t<0?0:G[k].spec===t?cfg.match:cfg.miss
const badge=(k,t)=>'<small class="'+(mod(k,t)>0?'fit':'')+'">'+T[G[k].spec]+(t<0?' 특화':' '+plus(mod(k,t))+'%')+'</small>'
const tactic=t=>T[t]||'훈련'
const rules=v8?['첫 합은 무력에 따라, 두 번째 합은 5% 강해져요.','2·4합에 후열을 노리고 지력 차에 따라 다음 합 공격을 약화해요.','첫 두 합 전열 방어가 오르고 전열은 매 합 첫 타격에 반격해요.']:['첫 합에 피해를 10 더 줘요.','2·4합에 후열을 먼저 노리고 후열 피해가 6 늘어요.','첫 두 합 동안 앞줄 피해를 12씩 줄여요. 교란은 통과해요.']
function toast(s){
 $('#notice').textContent=''
 const target=pop.open?pop:document
 let status=target.querySelector(pop.open?'.panel-feedback':'#notice')
 if(!status){
  status=document.createElement('div')
  status.className='panel-feedback';status.setAttribute('role','status')
  pop.querySelector('.rowline')?.after(status)
  if(!status.isConnected)pop.prepend(status)
 }
 status.textContent=s
 clearTimeout(message)
 message=setTimeout(()=>{status.textContent=''},3000)
}
function modal(title,body){
 pop.setAttribute('aria-label',title.replace(/<[^>]*>/g,''))
 stopVisit?.();stopVisit=null
 pop.className=''
 pop.innerHTML='<div class="rowline"><h2>'+title+'</h2>'+btn('close','닫기')+'</div>'+body
 if(!pop.open)pop.showModal()
 pop.scrollTop=0
 pop.querySelector('button')?.focus({preventScroll:true})
}
const labels=['왼쪽 앞줄','중앙 앞줄','오른쪽 앞줄','왼쪽 후열','중앙 후열','오른쪽 후열']
const basePos=[0,2,4]
function strongest(team){
 return team.filter(Boolean).reduce((a,b)=>G[a].war>=G[b].war?a:b)
}
function captain(){
 if(d.team.includes(d.captain))return d.captain
 const foe=G[rivalAt(enemyAt(formationStage()))]
 const value=(g,w)=>g.war*w[0]+g.lead*w[1]+g.intl*w[2]
 const score=k=>contest()[1].reduce((sum,w)=>{
  const delta=value(G[k],w)-value(foe,w)
  return sum+Math.sign(delta)*10000+delta
 },0)
 return d.team.reduce((a,b)=>score(a)>=score(b)?a:b)
}
d.pos??=basePos.slice()
d.aim??=[-1,-1,-1]
let tray=true,pending='',scrollPos=0
const roleOf=(k,p)=>formation.roleOf(G[k],p)
function growth(k){
 const g=G[k],level=d.ranks?.[k]||0,cost=g.tier+level
 const spent=level*(2*g.tier+level-1)/2
 const copies=Math.max(0,(d.recruits?.[k]||1)-1-spent)
 return {level,cost,copies,stars:Math.min(cost,5),ready:cost<=5&&copies>=cost}
}
function rankLabel(k){
 const {stars,level}=growth(k)
 return '★'.repeat(stars)+(level?' · 돌파 '+level:'')
}
let officerList
const inOfficerPanel=()=>pop.open&&!!pop.querySelector('[data-a="officerBack"]')
function officers(restore=false){
 if(!restore)officerList={query:'',filter:'all',spec:'all',scroll:0}
 const state=officerList
 const filters=[['all','전체'],['team','출전 중']]
 if(v9&&account)filters.push(['empty','미장착'],['trained','스킬 보유'])
 const specialties=[['all','특화 전체'],...T.map((name,i)=>[String(i),name])]
 const group=(field,label,items)=>'<div class="officer-filters" role="group" aria-label="'+label+'">'+
  items.map(([key,name])=>'<button type="button" data-field="'+field+'" data-filter="'+key+'">'+name+'</button>').join('')+'</div>'
 const team=k=>d.team.includes(k),gear=k=>d.duelGear?.[k]
 const owned=[...d.owned].sort((a,b)=>team(b)-team(a)||growth(b).stars-growth(a).stars||G[a].name.localeCompare(G[b].name,'ko'))
 modal('보유 장수 · '+owned.length+'명',
  '<input class="officer-search" type="search" aria-label="장수 이름 검색" placeholder="장수 이름 검색">'+
  group('spec','전술 특화',specialties)+group('filter','출전 및 스킬 상태',filters)+
  '<div class="rowline sub"><span role="status"></span><b>영입점 '+d.points+'점</b></div><div class="officer-list"></div>')
 pop.classList.add('officer-panel')
 const search=pop.querySelector('input'),list=pop.querySelector('.officer-list')
 function refresh(){
  const matches=owned.filter(k=>(state.spec==='all'||G[k].spec===Number(state.spec))&&G[k].name.includes(state.query.trim())&&
   ({all:true,team:team(k),empty:!gear(k),trained:d.duelBook?.[k]?.length})[state.filter])
  for(const b of pop.querySelectorAll('[data-filter]'))b.setAttribute('aria-pressed',String(b.dataset.filter===state[b.dataset.field]))
  pop.querySelector('[role=status]').textContent=matches.length+'명 표시'
  list.innerHTML=matches.map(k=>{
   const g=G[k],kit=cfg.kits?.[k]
   const skill=v9?(kit?kit[2]+' · '+g.artName:'공용 전법 · 분전'):''
   return btn('manageOfficer','<img alt="" loading="lazy" src="'+art(k,true)+'"><span><b>'+g.name+'</b> '+(team(k)?'<em>출전 중</em>':'')+
    '<small>'+T[g.spec]+' 특화 · '+rankLabel(k)+'</small>'+(skill?'<small>'+skill+'</small>':'')+'</span>'+
    (v9&&account?'<span class="officer-slot'+(gear(k)?' equipped':'')+'">일기토<b>'+(gear(k)||'미장착')+'</b></span>':'')+ui.icon('next'),k,'person')
  }).join('')||'<p class="tip">조건에 맞는 장수가 없어요.</p>'
 }
 search.value=state.query
 search.oninput=()=>{state.query=search.value;refresh()}
 for(const b of pop.querySelectorAll('[data-filter]'))b.onclick=()=>{state[b.dataset.field]=b.dataset.filter;refresh()}
 refresh()
 if(restore){
  list.querySelector('[data-v="'+state.selected+'"]')?.focus({preventScroll:true})
  pop.scrollTop=state.scroll
 }
}
function duelTraining(k,notice='',managed=false){
 const known=d.duelBook?.[k]||[],equipped=d.duelGear?.[k],cost=cfg.duelCost
 const pool=Object.keys(cfg.duelSkills).filter(name=>!known.includes(name))
 const action=!pool.length?'<p>모든 스킬을 배웠어요.</p>':!d.lessons&&d.points<cost?'<p>영입점이 '+(cost-d.points)+'점 부족해요.</p>':
  btn('duelRoll',d.lessons?'무료 수련권 1장 사용 · '+d.lessons+'장 보유':'새 스킬 리롤 · '+cost+'점 사용',k,'wide primary')
 const profile=managed?btn('officerBack','‹ 장수 목록','','soft')+
  '<div class="person officer-summary">'+image(k)+'<span><b>'+rankLabel(k)+'</b><br>'+T[G[k].spec]+' 특화 · '+(d.team.includes(k)?'출전 중':'대기 중')+'</span></div>'+
  '<div class="tip">'+skillText(cfg.kits[k],G[k].artName)+'</div><h3>일기토 수련</h3>':''
 modal(G[k].name+(managed?' · 스킬 관리':' · 일기토 수련'),profile+
  (notice?'<p class="tip">'+notice+'</p>':'')+
  '<div class="rowline"><b>영입점 '+d.points+'점</b>'+btn('duelinfo','일기토 규칙')+'</div>'+
  '<p>대표로 출전할 때만 적용돼요. 한 번 배운 스킬은 이 장수에게 남고 무료로 교체할 수 있어요.</p>'+
  '<p class="tip">장착 중　'+(equipped||'없음')+(equipped?'<br>'+cfg.duelSkills[equipped]:'')+'</p>'+
  (equipped?btn('duelEquip','장착 해제',k+',','wide soft'):'')+
  '<h3>배운 스킬 '+known.length+' / 13</h3>'+known.filter(n=>n!==equipped).map(n=>
    btn('duelEquip','<b>'+n+' · 장착</b><br><small>'+cfg.duelSkills[n]+'</small>',k+','+n,'wide soft')).join('')+
  (pool.length?'<p class="sub">남은 '+pool.length+'종 중 하나를 같은 확률로 배워요. 빈 슬롯이면 자동 장착해요.</p>':'')+
  action+'<details><summary>남은 스킬과 효과</summary>'+pool.map(n=>'<p><b>'+n+'</b> · '+cfg.duelSkills[n]+'</p>').join('')+'</details>'+
  btn('detail','장수 상세',k,'wide soft')+(managed?btn('officerBack','장수 목록으로','','wide soft'):''))
}
function training(k){
 const g=G[k],{cost,stars,copies,ready}=growth(k)
 const skill=v9?skillText(cfg.kits[k],g.artName):stars>=3?(g.artName||g.name+'의 결단'):'3성에서 전법 개방'
 const effect=!v9&&stars>=3?' · 추가 피해 '+(5+Math.floor(Math.max(g.war,g.intl)/12)+stars):''
 const action=cost>5?'최종 돌파 완료':(cost===5?'최종 돌파':(cost+1)+'성 승급')+' · 중복 '+copies+'/'+cost+'장'
 return '<p class="tip">'+rankLabel(k)+'<br>'+skill+effect+'</p>'+
  (v9&&account?btn('duelTraining','일기토 수련 · '+(d.duelGear?.[k]||'미장착'),k,'wide soft'):'')+
  (ready?btn('breakthrough',action,k,'wide primary'):'<p class="sub">'+action+'</p>')
}
let benchSpec=-1
const candidates=()=>formation.bySpecialty(G,d.owned,benchSpec)
function roster(){
 const available=candidates()
 return `<div class="subs">
 <div class="bench-head">${formation.specialtySelect(T,benchSpec,'bench-spec')}<b>${pending?G[pending].name+' · '+(d.team.includes(pending)?'이동할 칸 선택':'빈칸은 '+G[d.team[selected]].name+' 교체'):'끌거나 눌러서 배치해요'}</b>${undo?btn('undo','↶ 복원'):''}${btn('compare','능력 비교')}${btn('catalog','도감')}${btn('tray','접기')}</div>
 <div class="cards">${available.map(k=>{
 const i=d.team.indexOf(k)
 const role=i<0?'대기 · '+(d.pos[selected]<3?'앞줄 ':'후열 ')+roleOf(k,d.pos[selected]):roleOf(k,d.pos[i])
 return `<button class="bench tier-${G[k].tier} ${pending===k?'marked':''}" data-unit="${k}" data-a="reserve" data-v="${k}" aria-pressed="${pending===k}">${image(k)}<span><b>${G[k].name} ${G[k].tier>=3?'<i>★'+G[k].tier+'</i>':''}</b><small>${T[G[k].spec]} · ${role}</small>${formation.abilityLine(G[k])}</span></button>`
 }).join('')||'<small>해당 특화의 보유 장수가 없어요.</small>'}</div></div>`
}
function place(k,p){
 const i=d.team.indexOf(k),j=d.pos.indexOf(p)
 pending=''
 if(i>=0){
  if(d.pos[i]===p){selected=i;render()}else moveTo(i,p)
  return
 }
 if(!d.owned.includes(k))return
 remember()
 if(j>=0)selected=j
 const old=d.team[selected]
 if(d.captain===old)d.captain=k
 d.team[selected]=k;d.pos[selected]=p;d.aim[selected]=-1
 render()
 toast(G[k].name+' 배치 · '+G[old].name+' 대기')
}
let selected=0, undo=null, drag=null, suppress=false
function snapshot(){
 return {captain:d.captain,pos:d.pos.slice(),team:d.team.slice(),aim:d.aim.slice(),t:d.t,cast:d.cast}
}
function remember(){
 undo=snapshot()
}
const recommendationsLeft=()=>d.day===today()?3-(d.recommendations||0):3
function moveTo(i,p){
 if(p===d.pos[i])return
 remember()
 const j=d.pos.indexOf(p)
 if(j>=0)d.pos[j]=d.pos[i]
 d.pos[i]=p;selected=i
 render()
 toast(G[d.team[i]].name+' · '+labels[p])
}
function target(i,pos=d.pos){
 const lane=d.aim[i]===-1?pos[i]%3:d.aim[i]
 const enemy=S[formationStage()][1]
 return [0,1,2].filter(j=>enemy[j]).sort((a,b)=>(a===2)-(b===2)||Math.abs(basePos[a]%3-lane)-Math.abs(basePos[b]%3-lane))[0]
}
function speaker(){
 return '<svg width="21" height="21" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"><path d="M3 9h4l6-5v16l-6-5H3z"/><path d="'+(muted?'M17 9l5 6m0-6-5 6':'M16 8q4 4 0 8m3-11q7 7 0 14')+'"/></svg><span class="visually-hidden">'+(muted?'소리 켜기':'소리 끄기')+'</span>'
}
function board(enemies){
 function piece(k,i,foe){
  const slot=foe?basePos[i]:d.pos[i],crown=(foe?rivalAt(enemies):captain())===k
  const role=roleOf(k,slot)
  return `<button class="piece ${foe?'rival':i===selected?'selected':''}" aria-label="${G[k].name} ${role} ${crown?'대표':''} ${foe?'상세':'지시'}" data-a="${foe?'detail':'select'}" data-v="${foe?k:i}" ${foe?'':'data-unit="'+i+'"'}>
  <canvas width="204" height="156" data-person="${k}" data-role="${role}"></canvas>
  <span>${crown?'<b>♛</b> ':''}${G[k].name} <em>${role}</em></span></button>`
 }
 const cells=labels.map((s,p)=>{
  const i=d.pos.indexOf(p)
  return `<div class="cell" data-cell="${p}" style="--r:${p%3+1};--c:${p<3?2:1}">${i>=0?piece(d.team[i],i,false):btn('move','＋<span class="visually-hidden">'+s+'</span>',p,'vacant')}</div>`
 }).join('')
 const opponents=enemies.map((k,i)=>k?`<div class="cell" data-enemy="${i}" style="--r:${basePos[i]%3+1};--c:${i===2?2:1}">${piece(k,i,true)}</div>`:'').join('')
 return `<div class="pitch"><div class="team friend">${cells}</div><div class="team foe">${opponents}</div><svg class="routes" aria-hidden="true"></svg></div>`
}
function redraw(){
 const sky=$('.scenery')
 if(!sky||!scene)return
 scene.map(sky)
 dispose?.()
 const units=Array.from(app.querySelectorAll('canvas[data-person]'),canvas=>({
  canvas,g:G[canvas.dataset.person],enemy:canvas.parentNode.classList.contains('rival')
 }))
 for(const {canvas,g,enemy} of units)scene.portrait(canvas,g,enemy,canvas.dataset.role)
 dispose=scene.animateFormation(units)
 arrows()
}
const chapterName=i=>cfg.chapters[Math.floor(i/10)]
const stageNo=i=>Math.floor(i/10)+1+'-'+(i%10+1)
function combat(k){
 const g=G[k],rank=growth(k).level
 if(!v8)return '부대 내구 '+(g.hp+rank*6)+' · 공격 +'+(g.damage-20+rank*2)
 const slot=d.team.indexOf(k),role=roleOf(k,slot<0?0:d.pos[slot])
 const w=({'창병':.8,'방패병':.7,'궁병':.5})[role]-(d.t===1?.2:0)
 return '병력 '+(1000+g.lead*5+rank*40)+'명 · 공격치 '+Math.round(g.war*w+g.intl*(1-w))
}
function stages(chapter=Math.floor(d.stage/10)){
 modal('전역 지도','<div class="chapter-rail" role="group" aria-label="장 선택">'+cfg.chapters.map((title,n)=>{
  const reason=n>=cfg.chapterLimit?'준비 중':n*10>d.level?'잠김':''
  return reason?'<button disabled>'+(n+1)+'장 '+title+' · '+reason+'</button>':btn('chapter',(n+1)+'장 '+title,n,n===chapter?'chosen':'')
 }).join('')+'</div>'+
 S.map(([s],i)=>Math.floor(i/10)!==chapter?'':btn('stage',stageNo(i)+'　'+s+'<small>'+(i<d.level?'완료':i===d.level?'진행 중':'연습')+'</small>',i,'stage-line '+(d.stage===i?'chosen':''))).join('')+'<p class="sub">미개방 전투는 병력 소모와 보상 없이 연습할 수 있어요.</p>')
 const active=pop.querySelector('.chapter-rail .chosen')
 active?.setAttribute('aria-current','true')
 active?.scrollIntoView({block:'nearest',inline:'center'})
 active?.focus({preventScroll:true})
}
function feedbackButton(){
 if(!account||!cfg.feedbackReward)return ''
 return btn('feedback',d.feedbackRewarded?'삼국지 의견 보내기':'의견 보내기 · 영입점 +'+cfg.feedbackReward,'','wide soft')
}
function feedbackForm(){
 modal('삼국지 의견 보내기',
  '<p class="tip">'+(d.feedbackRewarded?'첫 의견 보상을 받았어요. 추가 의견도 남길 수 있어요.':'첫 의견을 보내면 영입점 '+cfg.feedbackReward+'점을 받아요. 계정당 한 번 지급해요.')+'</p>'+
  '<label for="sg-opinion">어떤 점이 좋았거나 불편했나요?</label>'+
  '<textarea id="sg-opinion" rows="2" maxlength="'+cfg.feedbackLimit+'" placeholder="두 줄 정도로 편하게 적어 주세요." aria-describedby="sg-hint sg-error"></textarea>'+
  '<small class="sub" id="sg-hint">글자나 숫자 2자 이상 · 최대 '+cfg.feedbackLimit+'자<br>운영진에게 계정과 함께 전달돼요. 개인정보는 적지 마세요.</small>'+
  '<p id="sg-error" role="alert"></p>'+btn('sendFeedback','의견 보내기','','wide primary'))
 $('#sg-opinion').oninput=()=>{$('#sg-error').textContent=''}
}
async function sendFeedback(){
 const input=$('#sg-opinion'),button=$('[data-a="sendFeedback"]'),error=$('#sg-error')
 const value=input.value.trim()
 if((value.match(/[\p{L}\p{N}]/gu)||[]).length<2){
  error.textContent='글자나 숫자를 2자 이상 적어 주세요.'
  input.focus()
  return
 }
 waiting=true
 input.readOnly=button.disabled=true
 button.textContent='보내는 중…'
 try{
  const result=await account.issue('feedback',value)
  render()
  if(pop.open)modal('의견을 보내 주셔서 고마워요',
   (result.reward?'<p class="tip">영입점 +'+result.reward+'점 · 보유 '+d.points+'점</p>':'<p>운영진에게 의견을 전달했어요.</p>')+
   btn('close','게임 계속하기','','wide primary'))
  else toast(result.reward?'의견 접수 · 영입점 +'+result.reward+'점':'의견을 전달했어요.')
 }catch(e){
  if(e.feedback){
   error.textContent=e.message
   input.readOnly=button.disabled=false
   button.textContent='의견 보내기'
  }
 }finally{waiting=false}
}
function menu(){
 const group=(title,links)=>'<h3>'+title+'</h3><div class="options">'+links.join('')+'</div>'
 modal('게임 메뉴',
  btn('guide',ui.icon('help')+'첫걸음 안내','','wide primary help-entry')+
  feedbackButton()+
  group('영지와 장수',[btn('office','내정 관리'),btn('earn','활동 보상'),btn('catalog','장수 도감'),btn('tab','객잔','객잔')])+
  group('전투와 교류',[btn('stages','전역 지도'),btn('tab','다시보기','다시보기'),btn('social','친구 영지'),btn('league','연합 토벌')])+
  group('도움말과 설정',[btn('info','전투 규칙'),btn('duelinfo','일기토 규칙'),btn('default','초기 위치로 복원'),btn('mute',muted?'소리 켜기':'소리 끄기')])+
  (account?'<a class="game-return" href="/games/">게임센터로</a>':'')+
  '<details><summary>효과음 출처</summary><p class="sub"><a href="https://opengameart.org/content/rpg-sound-package" target="_blank" rel="noopener">Tuomo Untinen, RPG Sound Package</a> · <a href="https://creativecommons.org/licenses/by/3.0/" target="_blank" rel="noopener">CC BY 3.0</a> · 발췌 및 재혼합</p></details>')
}
function briefing(){
 let routes=v8&&!raidSetup&&cfg.orders?.[d.stage]
 if(!routes?.length)return null
 if(v9)routes=routes.map(route=>route.filter(k=>!['early','middle','late'].includes(k)))
 const checks=orderChecks(d)
 const ready=routes.some(route=>route.every(k=>checks[k][0]))
 const html='<h2>두 작전 중 하나를 완성해 주세요</h2>'+routes.map((route,i)=>{
  const done=route.every(k=>checks[k][0])
  return '<div class="route'+(done?' done':'')+'"><p class="tip"><b>작전 '+(i+1)+'</b>　'+route.map(k=>(checks[k][0]?'✓ ':'○ ')+checks[k][1]).join(' · ')+'</p>'+
   (done?'':btn('fitRoute','작전 '+(i+1)+'로 맞추기',i,'soft fit'))+'</div>'}).join('')+
  '<p class="sub">맞추기는 지금 배치에서 가장 적게 움직이는 조합을 골라요. 마음에 안 들면 되돌리기를 눌러요.</p>'
 return {ready,html,routes}
}
// 작전 조건 판정 — 화면 확인표와 자동 맞추기가 같은 규칙을 쓴다(서버 검증은 samguk_strategy.permits)
function orderChecks(s){
 const front=s.pos.filter(p=>p<3).length,cast=s.cast||2
 const left=s.aim.filter(a=>a===0).length,right=s.aim.filter(a=>a===2).length
 return {
  counter:[(d.t+1)%3===S[d.stage][2],'전술 우위'],
  wings:[d.pos.includes(0)&&d.pos.includes(2),'전열 좌우 배치'],
  rear2:[front<=1,'후열 2명 이상'],front2:[front>=2,'전열 2명 이상'],
  guard:[d.pos.includes(4)&&front>=1,'후열 중앙과 전열에 각각 배치'],
  early:[cast===1,'1합 전법'],middle:[cast===2,'2합 전법'],late:[cast===3,'3합 전법'],
  left:[left>=2,'왼쪽 우선 2명 이상'],right:[right>=2,'오른쪽 우선 2명 이상'],
  allLeft:[left===3,'전원 왼쪽 우선'],split:[left>0&&right>0,'왼쪽·오른쪽 우선 각각 1명 이상']
 }
}
// 위치 120가지 × 방향 27가지를 모두 따져 조건을 채우는 조합 중 가장 적게 바꾸는 것(위치 이동 2, 방향 1)
function fitRoute(route){
 const t=route.includes('counter')?(S[d.stage][2]+2)%3:d.t
 const timing={early:1,middle:2,late:3}[route.find(k=>k==='early'||k==='middle'||k==='late')]
 const cast=timing||d.cast
 let best=null
 for(let a=0;a<6;a++)for(let b=0;b<6;b++)for(let c=0;c<6;c++){
  if(a===b||a===c||b===c)continue
  const pos=[a,b,c]
  for(let m=0;m<27;m++){
   const aim=[m%3,(m/3|0)%3,m/9|0].map(x=>[-1,0,2][x]),ok=orderChecks({pos,aim,t,cast})
   if(!route.every(k=>ok[k][0]))continue
   const cost=pos.reduce((n,p,i)=>n+(p!==d.pos[i])*2+(aim[i]!==d.aim[i]),0)
   if(!best||cost<best.cost)best={cost,pos,aim}
  }
 }
 if(!best)return false
 remember();d.pos=best.pos;d.aim=best.aim;d.t=t
 if(timing)d.cast=timing
 return true
}
const AIMS=[[-1,'자동'],[0,'왼쪽'],[2,'오른쪽']]
function aimRows(t){
 return '<h3>공격 방향</h3><div class="aim-rows">'+d.team.map((k,i)=>'<div class="aim-row">'+btn('select','<b>'+G[k].name+'</b><small>'+labels[d.pos[i]]+' '+badge(k,t)+'</small>',i,'who')+
  '<div class="seg" role="group" aria-label="'+G[k].name+' 공격 방향">'+AIMS.map(([v,s])=>'<button class="'+(d.aim[i]===v?'chosen':'')+'" data-a="aimSet" data-v="'+i+','+v+'" aria-pressed="'+(d.aim[i]===v)+'">'+s+'</button>').join('')+'</div></div>').join('')+
  '</div><div class="choices">'+AIMS.map(([v,s])=>btn('aimAll','전원 '+s,v)).join('')+'</div>'+
  '<p class="sub">이름을 누르면 '+(v9?'스킬 담당':'전법 시점')+'과 장수 교체를 열어요. 자동 공격은 방향 지시로 세지 않아요.</p>'
}
// 같은 창을 다시 그릴 때 보던 위치를 지킨다(조건을 여러 번 바꿔 보는 창)
function strategyHere(){const y=pop.scrollTop;strategy();pop.scrollTop=y}
function strategy(){
 const [,,e]=S[formationStage()],t=e<0?-1:d.t
 modal('전술 선택',`<p class="tip">목표　${raidSetup?'동탁군에 누적 피해':cfg.missions[d.stage][2]}</p><div class="rowline"><b>상대 전술　${tactic(e)}</b>${btn('info','규칙')}</div>
 ${briefing()?.html||''}
 ${e<0?'<p>훈련 전투예요. 1-3부터 전술이 적용돼요.</p>'+btn('stage','1-3 편성 보기',2,'wide soft'):
 T.map((v,i)=>btn('tactic','<b>'+v+'　'+((i+1)%3===e?'우위 +15%':i===e?'대등':'열세')+'</b><br><small>'+rules[i]+'</small>',i,'option '+(t===i?'chosen':''))).join('')}
 ${aimRows(t)}
 ${undo?btn('undoPlan','되돌리기','','wide soft'):''}
 ${btn('close','완료','','wide primary')}`)
 pop.classList.add('orders')
}
function command(){
 const e=enemyAt(formationStage()),t=formationStage()<2?-1:d.t
 modal('장수 지시',orders(t,e)+btn('pick','장수 교체',selected,'wide soft')+btn('compare','능력 비교','','wide soft')+btn('close','완료','','wide primary'))
}
function arrows(positions=d.pos,i=selected){
 const svg=$('.routes')
 if(!svg)return
 if(!drag?.ghost){svg.innerHTML='';return}
 const box=svg.getBoundingClientRect()
 const src=$('[data-cell="'+positions[i]+'"]').getBoundingClientRect(),end=$('[data-enemy="'+target(i,positions)+'"] .piece').getBoundingClientRect()
 const x=src.left+src.width/2-box.left,y=src.top+src.height/2-box.top,u=end.left+end.width/2-box.left,v=end.top+end.height/2-box.top
 svg.innerHTML=`<path d="M${x} ${y} L${u} ${v}"/>`
}
window.addEventListener('resize',()=>{if(battle)paint();else if(!home)redraw()})
function skillOrders(){
 const leader=d.leader??-1,policy=d.policy||'now'
 return '<h3>액티브 담당 슬롯</h3><p class="sub">기본 공격마다 기력 +50 · 100이 되면 다음 행동에 한 번 사용해요. 자동은 고유 전법 보유자 중 첫 장수를 골라요.</p>'+
 '<div class="choices">'+[-1,0,1,2].map(i=>btn('leader',i<0?'자동':G[d.team[i]].name,i,i===leader?'chosen':'')).join('')+'</div>'+
 '<div class="choices">'+btn('policy','즉시','now',policy==='now'?'chosen':'')+btn('policy','기회 포착','wait',policy==='wait'?'chosen':'')+'</div>'+
 '<p class="sub">기회 포착은 적 기력이나 남은 병력 등 기술별 조건을 기다려요. 마지막 합에는 바로 사용해요.</p>'
}
function orders(t,enemies){
 const k=d.team[selected],g=G[k]
 return `<div class="rowline"><h2>대표 장수 · ${contest()[0]}</h2>${btn('duelinfo','일기토 규칙')}</div>
 <label class="captains"><select aria-label="아군 대표 장수" id="captain"><option value="">자동 · ${G[captain()].name}</option>${d.team.map(k=>'<option value="'+k+'" '+(k===d.captain?'selected':'')+'>'+G[k].name+' · 무력 '+G[k].war+'</option>').join('')}</select><b>대</b> 적장 ${G[rivalAt(enemies)].name}</label>
 ${v9?'<p class="tip">대표 · '+(d.duelGear?.[captain()]||'미장착')+'　상대 · '+Object.keys(cfg.duelSkills)[formationStage()%13]+'</p>':''}
 <div class="rowline"><h2>개별 지시</h2>${btn('detail','능력치',k)}</div>
 <div class="picked">${image(k)}<div><b>${g.name}　${labels[d.pos[selected]]}</b><br>${badge(k,t)}　${roleOf(k,d.pos[selected])} ${combat(k)}${formation.abilityLine(g)}</div></div>
 ${training(k)}
 ${v9?skillOrders():'<p class="sub">아군 전법 발동 · 3성 이상 생존 장수가 한 번씩 사용해요.</p><div class="choices">'+[1,2,3].map(n=>btn('cast',n+'합',n,(d.cast||2)===n?'chosen':'')).join('')+'</div>'}
 <p class="sub">첫 공격 대상　<b>${G[enemies[target(selected)]].name}</b></p>
 <div class="choices">${['자동','왼쪽 우선','오른쪽 우선'].map((s,i)=>btn('aim',s,[-1,0,2][i],d.aim[selected]===[-1,0,2][i]?'chosen':'')).join('')}</div>`
}
app.addEventListener('pointerdown',ev=>{
 const el=ev.target.closest('[data-unit]')
 if(!el||ev.button!==0||drag||waiting)return
 suppress=false
 drag={el,id:ev.pointerId,x:ev.clientX,y:ev.clientY,key:el.dataset.unit}
 if(ev.pointerType==='touch'&&el.classList.contains('bench'))drag.pan=getComputedStyle(el).touchAction
 el.setPointerCapture(ev.pointerId)
})
// A native fling after dragging can swallow the next tap. Keep ordinary scrolling intact.
app.addEventListener('touchmove',ev=>{
 if(drag?.ghost&&ev.cancelable)ev.preventDefault()
},{passive:false})
app.addEventListener('pointermove',ev=>{
 if(!drag||ev.pointerId!==drag.id)return
 if(!drag.ghost){
  const dx=Math.abs(ev.clientX-drag.x),dy=Math.abs(ev.clientY-drag.y)
  if(Math.hypot(dx,dy)<6)return
  // The reserve list scrolls horizontally in portrait and vertically in landscape.
  if((drag.pan==='pan-x'&&dx>dy)||(drag.pan==='pan-y'&&dy>dx))return
  drag.ghost=drag.el.cloneNode(true)
  drag.ghost.classList.add('ghost');($('#campaign-root')||document.body).append(drag.ghost)
  if(drag.el.querySelector('canvas'))drag.ghost.querySelector('canvas').getContext('2d').drawImage(drag.el.querySelector('canvas'),0,0)
  drag.el.classList.add('dragging')
  pending=''
  if(!isNaN(+drag.key))selected=+drag.key
  else if(d.team.includes(drag.key))selected=d.team.indexOf(drag.key)
 }
 drag.ghost.style.left=ev.clientX+'px';drag.ghost.style.top=ev.clientY+'px'
 $('.over')?.classList.remove('over')
 let zone=document.elementFromPoint(ev.clientX,ev.clientY)?.closest('[data-cell]')
 const pos=d.pos.slice()
 let preview=selected
 if(zone){
  zone.classList.add('over')
  const p=+zone.dataset.cell,j=pos.indexOf(p)
  if(!isNaN(+drag.key)||d.team.includes(drag.key)){
   if(j>=0)pos[j]=pos[selected]
   pos[selected]=p
  }else{if(j>=0)preview=j;pos[preview]=p}
 }
 arrows(pos,preview)
})
function drop(ev){
 if(!drag||ev.pointerId!==drag.id)return
 const {ghost,el,key}=drag;drag=null
 if(!ghost)return
 suppress=true;setTimeout(()=>suppress=false,300)
 ghost.remove();el.classList.remove('dragging')
 $('.over')?.classList.remove('over')
 const zone=ev.type==='pointerup'&&document.elementFromPoint(ev.clientX,ev.clientY)?.closest('[data-cell]')
 if(zone){
  const p=+zone.dataset.cell
  return place(isNaN(+key)?key:d.team[+key],p)
 }
 render()
}
for(const e of ['pointerup','pointercancel','lostpointercapture'])app.addEventListener(e,drop)
app.addEventListener('dragstart',e=>e.preventDefault())

// Estate and battlefield share the same local profile and saved battle reports.
let raidSetup=false,home=true,eco,town,dispose,movePlot=-1,detailId=-1
const homeNames=['청하성','운계성','도원성']
const planRoles=()=>d.team.map((k,i)=>roleOf(k,d.pos[i]))
function villageHud(){
 const e=d.estate
 return `<section class="game village ${movePlot>=0?'choosing-plot':''}">
 ${d.display&&d.owned.includes(d.display)?btn('catalog',image(d.display)+'<small class="visually-hidden">영지 대표 '+G[d.display].name+' · 도감 열기</small><span>'+G[d.display].name+'<small>'+['','의병','명장','영웅','전설'][G[d.display].tier]+' · 영지 대표</small></span>','','standard glass grade'+G[d.display].tier):''}
 ${d.honors?.length?'<div class="rally-honors">'+d.honors.map(name=>'<span>'+name+'</span>').join('')+'</div>':''}
 <canvas class="village-map" aria-label="개인 영지"></canvas>
 ${account?btn('events','<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10h16v10H4zM3 7h18v3H3zM12 7v13M12 7C10 3 6 4 8 7M12 7c2-4 6-3 4 0"/></svg><small>이벤트'+(welcomeReady()?'<i class="visually-hidden"> · 오늘 받을 수 있어요</i>':'')+'</small>','','glass welcome-gift'+(welcomeReady()?' ready':'')):''}
 <div class="top">
 ${btn('profiles','<small>'+eco.settlements[e.level[4]-1]+' · '+e.level[4]+'단계</small><strong>'+(account?.fort?.()?.name||homeNames[profile])+' ﹀</strong>','','glass title')}
 <div class="quick">${btn('site','군량 <b data-grain>'+e.grain+'</b>',3,'glass')}${btn('menu','☰<span class="visually-hidden">메뉴</span>','','glass ico')}</div></div>
 <div class="stockbar">${eco.kinds.map((k,i)=>btn('site',k+' <b data-stock="'+i+'"></b><b class="stock-cap">/'+(eco.capacity(e,i)*100).toLocaleString('ko-KR')+'</b>',i,'glass')).join('')}</div>
 ${eco.names.map((name,i)=>`<button class="plot ${movePlot===i?'relocate':''}" data-a="site" data-v="${i}"><span>${name} <small>${e.level[i]}단계</small></span><strong data-status="${i}"></strong></button>`).join('')}
 ${movePlot>=0?
  '<div class="village-nav relocating"><span>'+eco.names[movePlot]+' · 맞바꿀 건물을 눌러요.</span>'+btn('cancelPlot','취소','','glass')+'</div>':
  ui.navigation({d,btn,world,S:published,stageNo,account,cards:cardCount(),bonds:cfg.bonds||[]})}
 </section>`
}
function updateCamp(){
 const now=clock(),e=d.estate
 if(!eco||!e)return
 const gift=$('.welcome-gift')
 if(gift)gift.classList.toggle('ready',welcomeReady())
 const count=$('[data-recommend-count]')
 if(count)count.textContent=recommendationsLeft()+'/3'
 eco.grow(e,now)
 world?.update()
 for(let i=0;i<4;i++){
  const label=$('[data-status="'+i+'"]'),stock=$('[data-stock="'+i+'"]')
  const left=eco.remaining(e,i,now),scale=i===3?1:100,cap=eco.capacity(e,i)*scale
  if(stock){
   const amount=(e.stock[i]*scale).toLocaleString('ko-KR')
   if(stock.textContent!==amount){
    stock.textContent=amount
    stock.parentElement.style.setProperty('--stock-fill',100*e.stock[i]*scale/cap+'%')
    stock.parentElement.setAttribute('aria-label',eco.kinds[i]+' '+amount+'명, 정원 '+cap.toLocaleString('ko-KR')+'명')
   }
  }
  if(label){
   label.textContent=i===3?(e.stock[i]?'수확 +'+e.stock[i]:'생산 중'):left?'충원 '+left+'초':'정원 도달'
   label.style.setProperty('--fill',100*(left?1-left*1000/eco.period(e,i):1)+'%')
  }
  if(detailId===i&&pop.open&&$('#production')){
   $('#production').textContent=e.stock[i]*scale+' / '+cap+(left?'　다음 '+(i===3?'군량':'병사')+'까지 '+left+'초':'　가득 찼어요')
   if($('#harvest')){$('#harvest').disabled=!e.stock[3];$('#harvest').textContent='군량 '+e.stock[3]+' 수확'}
  }
 }
 if($('[data-status="4"]'))$('[data-status="4"]').textContent='영지 관리'
 if(pop.open&&$('#standby')){
  const left=eco.waitFor(e,planRoles(),now)
  $('#standby').textContent=left?'출전까지 약 '+left+'초':'충원이 끝났어요.'
  $('#ready').disabled=!!left
 }
 const supply=$('.supply')
 if(supply){
  const missing=eco.shortage(e,planRoles())
  supply.textContent=raidSetup||d.stage>d.level?'소모 없음':missing.length?missing.join(' · ')+' 부족':'병력 준비 완료'
 }
}
function buildingPanel(i){
 detailId=i
 const e=d.estate,lv=e.level[i],name=eco.names[i],cost=eco.cost(e,i)
 const desc=i===4?'대전을 올리면 병종마다 정원이 1,200명씩 늘어요.':i===3?'시간이 지나면 군량이 쌓여요. 수확한 군량으로 건물을 키울 수 있어요.':'한 부대가 예비 병력 1,200명을 사용해요. 전투가 끝나면 생존자는 바로 복귀하고, 빈자리는 자동으로 충원돼요.'
 const role=['앞줄에 수비 특화 외 장수를 두면 창병을 지휘해요.','앞줄에 수비 특화 장수를 두면 방패병을 지휘해요.','후열 장수와 궁술 특기 장수는 궁병을 지휘해요.']
 modal(name+'　'+lv+'단계',`
 <p>${desc}</p>${role[i]?'<p>'+role[i]+'</p>':''}
 ${i!==4?`<p class="tip"><b id="production"></b><br>${eco.period(e,i)/1000}초마다 ${i===3?'군량 1':'100명'} · 접속하지 않아도 상한까지 쌓여요.</p>`:eco.kinds.map((k,j)=>btn('site',k+'　'+e.stock[j]*100+' / '+eco.capacity(e,j)*100,j,'wide soft')).join('')}
 ${i===3?'<button class="primary wide" data-a="harvest" id="harvest">수확</button>':''}
 <h3>보유 군량　${e.grain}</h3>
 ${btn('office','내정 관리 · '+(e.governors||[]).filter(Boolean).length+'/2명','','wide soft')}
 ${lv===6?'<p>최고 단계에 도달했어요.</p>':'<p class="tip">'+(lv+1)+'단계 · '+(i===4?'병종별 정원 +1,200':i===3?'저장량·생산 속도 증가':'정원 +1,200 · 충원 가속')+'<br>필요 군량 '+cost+(cost>e.grain?' · '+(cost-e.grain)+' 더 필요해요':'')+'</p>'+(cost<=e.grain?btn('upgrade','군량 '+cost+'으로 강화',i,'primary wide'):'')}
 ${i!==3?btn('site','농장으로',3,'wide soft'):''}
 ${i!==4?btn('movePlot','건물 위치 바꾸기',i,'wide'):btn('profiles',account?'계정 안내':'개인 영지 전환','','wide')}`)
 updateCamp()
}
function today(){
 return new Date(clock()+3*3600000).toISOString().slice(0,10)
}
const armies=['청룡군','백호군','주작군']
function resetWeek(){
 if(account)return
 const date=new Date(today())
 date.setUTCDate(date.getUTCDate()-(date.getUTCDay()+6)%7)
 const season=date.toISOString().slice(0,10)
 if(d.season!==season){Object.assign(d,{season,army:null,contribution:0,prize:false,raidDay:null});save()}
}
function totalRaid(){
 if(account)return account.total()
 return homeNames.reduce((total,name,i)=>{
  const ally=profile===i?d:JSON.parse(localStorage.getItem('tc-samguk-preview-1'+(i?'-'+i:''))||'null')
  return total+(ally?.season===d.season&&ally.army===d.army?ally.contribution:0)
 },0)
}
function league(){
 resetWeek()
 const total=totalRaid()
 modal('연합군 · 장안 토벌','<p class="sub">'+d.season+' 시즌 · 매주 월요일 오전 6시 교체</p>'+
 '<p>'+(account?'같은 군을 선택한 회원':'같은 군을 선택한 체험판 영지')+'과 함께 누적 피해 1,500을 달성하세요. 참여자는 이번 주 안에 영입점 100점을 받을 수 있어요.</p>'+
 (d.army==null?'<p class="tip">시즌 중 연합군은 바꿀 수 없어요.</p>'+armies.map((n,i)=>btn('confirmJoin',n+' 합류',i,'wide soft')).join(''):
 '<h3>'+armies[d.army]+'　'+total+' / 1,500</h3><progress value="'+total+'" max="1500"></progress><p>나의 누적 피해　'+d.contribution+'</p>'+
 '<p class="tip">'+d.team.map(k=>G[k].name).join(' · ')+'<br>'+T[d.t]+' 대 '+T[S[cfg.raidStage][2]]+' · 동탁군<br>하루 한 번 · 병력 소모 없음 · 전역과 별도</p>'+
 (d.raidDay===today()?'<p>오늘의 토벌을 마쳤어요.</p>':btn('raid','현재 편성으로 토벌','','primary wide'))+
 (d.prize?'<p>이번 시즌 보상을 받았어요.</p>':total>=1500&&d.contribution?btn('prize','영입점 100점 받기','','primary wide'):'')+
 btn('raidPlan','토벌 편성 바꾸기','','wide soft')))
}
async function localRaid(){
 resetWeek()
 if(d.army==null||d.raidDay===today())return league()
 waiting=true
 try{
  const params=new URLSearchParams({stage:cfg.raidStage,captain:d.team.indexOf(d.captain),t:d.t,pos:d.pos,aim:d.aim})
  d.team.forEach(k=>params.append('unit',k))
  const res=await fetch('/fight/?'+params)
  if(!res.ok)throw Error()
  const a=await res.json(),health=f=>f.hp.slice(3).reduce((x,y)=>x+y,0)
  a.raid=health(a.frames[0])-health(a.frames.at(-1))
  delete a.review
  d.contribution+=a.raid;d.raidDay=today();d.logs=[a,...d.logs].slice(0,20)
  save();pop.close();reward=0;start(a,false)
 }catch{modal('출전 보류','<p>연결을 확인하고 다시 시도하세요.</p>')}
 finally{waiting=false}
}
function neighbours(){
 if(account)return account.cities()
 return homeNames.flatMap((name,id)=>{
  if(id===profile)return []
  const other=JSON.parse(localStorage.getItem('tc-samguk-preview-1'+(id?'-'+id:''))||'null')
  if(!other?.estate)return []
  return [{name,id,envoy:other.envoy||other.team[0],estate:other.estate}]
 })
}
const safeName=name=>{const span=document.createElement('span');span.textContent=name;return span.innerHTML}
function friends(){
 const cities=neighbours(),guest=cities.find(c=>c.id===d.guest)
 modal('친구 영지','<p>'+(account?'지원 장수를 저장하면 친구가 내 영지를 방문할 수 있어요. 친구의 장수는 하루 한 번 전역에서 도움을 줘요.':'체험판에서는 다른 저장 슬롯을 방문해요. 내 영지 이름을 눌러 두 번째 영지를 만들어 보세요.')+'</p>'+
 (guest?'<p class="tip">'+G[guest.envoy].name+' 지원 대기</p>'+btn('invite','지원 취소','','wide soft'):d.aided===today()?'<p>오늘의 지원을 사용했어요.</p>':'')+
 (cities.map(c=>btn('visit',image(c.envoy)+'<span>'+safeName(c.name)+' · '+eco.settlements[c.estate.level[4]-1]+'<br>지원 장수　'+G[c.envoy].name+'</span>',c.id,'person')).join('')||'<p class="tip">방문할 영지가 아직 없어요.</p>')+
 '<label class="appoint">내 지원 장수<select id="envoy"><option value="">'+(account?'공개하지 않기':'첫 번째 장수')+'</option>'+d.owned.map(k=>'<option '+(d.envoy===k?'selected':'')+' value="'+k+'">'+G[k].name+' · 통솔 '+G[k].lead+'</option>').join('')+'</select></label>'+btn('envoy','지원 장수 저장','','primary wide')+(world?btn('world','천하도에서 친구 찾기','','wide soft'):account?'<p>천하도가 열리면 친구를 신청할 수 있어요.</p>':''))
}
let stopVisit
function visit(id){
 const c=neighbours().find(c=>c.id===id)
 if(!c)return friends()
 const g=G[c.envoy]
 modal(safeName(c.name)+'의 영지','<div class="tour"><canvas></canvas>'+eco.names.map((n,i)=>'<small>'+n+' '+c.estate.level[i]+'</small>').join('')+'</div>'+
 '<div class="picked">'+image(c.envoy)+'<p>'+g.name+' · 통솔 '+g.lead+'<br>다음 정규전 첫 두 합에 받는 피해 −'+(v8?(3+g.lead/20)+'%':3+Math.floor(g.lead/20))+'<br>하루 한 번 · 연습 제외</p></div>'+
 (d.aided===today()?'<p>오늘의 지원을 사용했어요.</p>':btn('invite','지원 요청',id,'primary wide'))+btn('social','목록으로','','wide'))
 stopVisit=town.village(pop.querySelector('canvas'),{...c.estate,stock:[24,24,24]},pop.querySelectorAll('.tour small'),reduce.matches)
}
function office(){
 const e=d.estate,governors=e.governors||[null,null]
 modal('내정 관리','<p>정치 5마다 생산 시간이 1% 줄어요. 담당 장수도 출전할 수 있어요.</p>'+
 ['농장 · 군량','병영 세 곳 · 모병'].map((job,i)=>'<label class="appoint">'+job+' <output>'+(e.bonus?.[i]||0)+'% 단축</output><select data-job="'+i+'"><option value="">미배치</option>'+
 [...d.owned].sort((a,b)=>G[b].pol-G[a].pol).map(k=>'<option value="'+k+'" '+(governors[i]===k?'selected':'')+'>'+G[k].name+' · 정치 '+G[k].pol+' / '+Math.floor(G[k].pol/5)+'%</option>').join('')+'</select></label>').join('')+
 btn('appoint','임명하기','','primary wide')+btn('site','대전으로',4,'wide'))
 previewJobs()
}
function previewJobs(){
 const jobs=[...pop.querySelectorAll('[data-job]')]
 jobs.forEach((job,i)=>{
  job.previousElementSibling.textContent=Math.floor((G[job.value]?.pol||0)/5)+'% 단축'
  for(const option of job.options)option.disabled=!!option.value&&option.value===jobs[1-i].value
 })
}
function estateAction(a,i){
 if(account&&a==='profiles'){
  modal('내 영지','<p>로그인한 회원의 영지예요. 장수, 병력과 진행 상황이 계정에 저장돼요.</p><a href="/games/">게임센터로</a>')
 }else if(a==='profiles'){
  modal('개인 영지', '<p>이 브라우저의 독립된 영지예요. 장수, 병력과 전투 기록을 각각 저장해요.</p>'+homeNames.map((n,j)=>btn('profile',n+(profile===j?'　· 현재 영지':''),j,'wide '+(profile===j?'chosen':'soft'))).join(''))
 }else if(a==='profile'){
  save();localStorage.setItem('sr-profile',String(i));location.reload()
 }else if(a==='site'){
  if(movePlot>=0){
   if(i===4)return toast('대전의 위치는 고정이에요.')
   const slots=d.estate.plots,x=slots.indexOf(movePlot),y=slots.indexOf(i)
   ;[slots[x],slots[y]]=[slots[y],slots[x]]
   movePlot=-1;render()
   if(x!==y)toast('두 건물의 위치를 맞바꿨어요.')
  }else buildingPanel(i)
 }else if(a==='upgrade'||a==='harvest'){
  const id=a==='harvest'?3:i
  if(a==='harvest'){
   const amount=eco.harvest(d.estate,Date.now())
   if(!amount)return
   toast('군량 +'+amount)
  }else if(!eco.upgrade(d.estate,i,Date.now()))return modal('군량이 더 필요해요',btn('site','농장으로',3,'primary wide'))
  else toast(eco.names[i]+' '+d.estate.level[i]+'단계')
  render();buildingPanel(id)
 }else if(a==='movePlot'||a==='cancelPlot'){
  if(a==='movePlot'){home=true;raidSetup=false}
  movePlot=a==='movePlot'?i:-1;pop.close();render()
 }else if(a==='home'||a==='field'){
  movePlot=-1;home=a==='home';pop.close();exit();tab='전역';render()
  if(home)world?.checkMail()
 }else return false
 return true
}
function losses(a){
 if(!a.report)return ''
 if(a.report.practice)return '연습 · 병력 소모 없음'
 if(a.report.support)return '첫 승리 지원 · 전원 보충'
 const s=a.report.lost.map((n,i)=>n?eco.kinds[i]+' −'+(n*100).toLocaleString('ko-KR'):'').filter(Boolean)
 return s.length?s.join('　'):'전원 귀환'
}

function render(){
 dispose?.();dispose=null
 if(eco)eco.grow(d.estate,clock())
 slots=d.pos.map(p=>labels[p])
 save()
 if(battle)return paint()
 if(world?.active())return world.draw()
 scrollPos=$('.cards')?.scrollLeft??scrollPos
 const n=formationStage(),[name,,e]=S[n], t=e<0?-1:d.t
 const practice=!raidSetup&&n>d.level
 const target=raidSetup?'동탁군에 누적 피해':cfg.missions[n][0]==='boss'?'적 전멸 · 마지막 적 공격 +10%':cfg.missions[n][2]
 const benefit=raidSetup?'연합 토벌 · 하루 한 번':practice?'연습 · 보상 없음':n<d.level?'완료 · 추가 보상 없음':'첫 승리 · 영입점 +'+(cfg.rewards[n===0||cfg.missions[n][0]==='boss'?1:0])
 if(home){
  app.innerHTML=villageHud()
  dispose=town.village($('.village-map'),d.estate,app.querySelectorAll('.plot'),reduce.matches)
  updateCamp()
 }else{
 app.innerHTML=`<section class="game plan ${tray?'with-tray':''}">
 <canvas class="scenery" aria-hidden="true"></canvas>
 <div class="top">
 ${btn(raidSetup?'league':'stages','<small>'+(raidSetup?'연합 토벌':chapterName(n)+'　'+stageNo(n))+'</small><strong>'+name+' ﹀</strong>','','glass title')}
 <div class="quick">${btn('presets','프리셋','','glass')}${account?btn('recommend','추천 배치 <small data-recommend-count>'+recommendationsLeft()+'/3</small>','','glass'):btn('earn','영입점 '+d.points+' ＋','','glass')}${btn('menu','☰<span class="visually-hidden">메뉴</span>','','glass ico')}</div>
 </div>
 <div class="side"><b>아군　${tactic(t)}<small class="supply"></small></b>
 ${btn('strategy',target+'<small>'+(briefing()?(briefing().ready?'✓ 작전 준비 완료':'작전 조건 확인 ›'):benefit)+'</small>','','goal-strip glass')}<b>적군　${tactic(e)}</b></div>
 ${board(enemyAt(n))}
 ${tray?roster():''}
 <div class="dock">
 ${btn('home','영지','','glass')}${btn('tray',tray?'장수 ▾':'장수 ▴','','glass')}${btn('strategy',e<0?'전술':'전술<small>'+T[(e+2)%3]+' 유리</small>','','glass')}
 ${btn(raidSetup?'league':'go',raidSetup?'토벌 확인':practice?'연습 출전':'출전','','launch')}
 </div>
 <div class="hint">${undo?btn('undo','↶ 되돌리기','','glass'):'장수를 끌어 배치하고 눌러서 지시해요'}</div>
 </section>`
 redraw()
 if($('.cards'))$('.cards').scrollLeft=scrollPos
 updateCamp()
 }
 if(tab==='장수')book.catalog()
 if(tab==='객잔')inn()
 if(tab==='다시보기')historyView()
 tab='전역'
}
function card(k,t=-1,position){
 const g=G[k]
 const detail=position===undefined?'':`<br>${roleOf(k,position)}${formation.abilityLine(g)}`
 return image(k)+`<span><b>${g.name}</b>　${badge(k,t)}${detail}<span class="plan-combat"><span>${combat(k)}</span></span></span>`
}
function filterPlan(show){
 const picker=pop.querySelector('#plan-spec')
 picker.onchange=()=>{setBenchSpec(picker);show();pop.querySelector('#plan-spec').focus({preventScroll:true})}
}
function setBenchSpec(picker){
 benchSpec=Number(picker.value)
 pending='';scrollPos=0
 if(app.querySelector('.subs'))app.querySelector('.subs').outerHTML=roster()
}
function comparePlan(){
 modal('보유 장수 능력 비교',formation.specialtySelect(T,benchSpec,'plan-spec')+formation.comparison(G,candidates(),d,d.pos[selected]))
 filterPlan(comparePlan)
}
function choose(i,swapOnly=false){
 const k=d.team[i]
 const t=formationStage()<2?-1:d.t, position=d.pos[i]
 modal(slots[i]+' · 장수 교체',`<div class="picked">${card(k,t,position)}<small class="ms-auto">현재</small></div>`+
 formation.specialtySelect(T,benchSpec,'plan-spec')+
 (formation.bySpecialty(G,swapOnly?d.team:d.owned,benchSpec).filter(j=>j!==k).map(j=>
   btn('assign',card(j,t,position)+'<small>'+(slots[d.team.indexOf(j)]||'대기')+'</small>',i+','+j,'person')
 ).join('')||'<p class="tip">교체할 수 있는 장수가 없어요.</p>')+btn('detail','현재 장수 상세 보기',k,'wide'))
 filterPlan(()=>choose(i,swapOnly))
}
function detail(k,managed=false){
 const g=G[k]
 modal(g.name+'　'+(d.owned.includes(k)?rankLabel(k):'★'.repeat(g.tier)),(managed?btn('officerBack','‹ 장수 목록','','soft'):'')+`<div class="bio">${image(k,false)}<div><h3>${T[g.spec]} 특화</h3>
 ${formation.abilityHelp(g)}${combat(k)}</div></div>
 <p class="sub">${book.entry(k)}</p><p>${g.note}</p><p class="tip">${T[g.spec]} 선택 시 +8%, 다른 전술은 −2%예요.</p>`+
 (d.owned.includes(k)&&!battle?training(k)+'<p>배치할 자리를 선택해요.</p><div class="choices">'+d.team.map((id,i)=>btn('assign',slots[i]+'<br>'+G[id].name,i+','+k)).join('')+'</div>':''))
}
function earn(){
 if(account){
  const names=['출석','칼럼 한 편','칼럼 두 편','댓글 또는 답변']
  modal('활동 영입점','<p>오전 6시에 갱신돼요. 보유 영입점 '+d.points+'점</p>'+
   feedbackButton()+
   names.map((name,i)=>d.claimed.includes(i)?'<p class="tip">'+name+' · 지급 완료</p>':account.ready()[i]?btn('claim',name+' +'+[60,40,40,20][i]+'점',i,'primary wide'):'<p class="tip">'+name+' · 활동 후 +'+[60,40,40,20][i]+'점</p>').join('')+
   btn('tab','객잔으로','객잔','wide soft'))
  return
 }
 const now=new Date(), day=new Date(+now+3*3600000).toISOString().slice(0,10)
 const date=new Date(+now+9*3600000).toISOString().slice(0,10)
 if(d.day!==day){d.day=day;d.claimed=[]}
 const rows=['출석','칼럼 읽기 1','칼럼 읽기 2','댓글 또는 답변']
 modal('활동 보상 체험','<p>로컬에서 홈페이지 활동을 모의로 처리해요. 실제 계정에는 반영되지 않아요.</p>'+
 rows.map((s,i)=>(i?d.claimed.includes(i):d.checkin===date)?'<p class="tip">'+s+'　지급 완료</p>':btn('claim',s+'　+'+[60,40,40,20][i]+'점',i,'wide soft')).join('')+
 '<p>현재 '+d.points+'점　/　100점으로 한 번 영입해요.</p>'+btn('tab','객잔으로','객잔','wide primary'))
}
const cardStages=cfg.cardStages||[]
const cardCount=()=>cardStages.filter(n=>n<=d.level).length-(d.cardClaims||0)
function cardPicker(){
 const codes=d.owned.filter(k=>G[k].tier<=2&&growth(k).cost<=5)
 const needed=k=>growth(k).cost-growth(k).copies
 codes.sort((a,b)=>Number(needed(b)===1)-Number(needed(a)===1)||needed(a)-needed(b))
 modal('돌파 카드 선택', '<p class="tip">남은 선택권 '+cardCount()+'장 · 보유한 기본 1·2성 장수 중 한 명에게 중복 카드 1장을 더해요.</p>'+
  codes.map(k=>btn('cardPick',G[k].name+'　'+(needed(k)===1?'받으면 바로 돌파 가능':needed(k)<=0?'이미 돌파 가능':'받은 뒤 '+(needed(k)-1)+'장 더 필요'),k,'wide soft')).join('')+
  btn('tab','객잔으로','객잔','wide'))
}
let questView
function requests(){
 questView({quests:cfg.quests,d,btn,modal,stageNo})
}
const presetDefaults=[[0,1,2],[0,4,5],[0,2,4]]
function presets(){
 modal('전술 프리셋','<p class="sub">장수 3명과 위치, 공격 방향, 대표 장수를 전술별로 저장해요.</p>'+
  [2,1,0].map(i=>{
   const plan=d.presets?.[i]
   const team=plan?.team||d.team,pos=plan?.pos||presetDefaults[i]
   const faces=team.map((k,n)=>'<span>'+image(k)+(plan?.captain===k?'♛ ':'')+G[k].name+'<small>'+labels[pos[n]]+'</small></span>').join('')
   return '<section class="preset"><div class="rowline"><b>'+T[i]+'</b><small>'+(plan?'저장한 배치':'기본 배치')+'</small>'+
    btn('savePreset',plan?'덮어쓰기':'현재 배치 저장',i,'soft')+btn('loadPreset','불러오기',i,'primary')+
    '</div><div class="preset-team">'+faces+'</div></section>'
  }).join(''))
}
function loadPreset(i){
 const plan=d.presets?.[i]||{team:d.team,pos:presetDefaults[i],aim:[-1,-1,-1],captain:d.captain}
 remember()
 Object.assign(d,{team:plan.team.slice(),pos:plan.pos.slice(),aim:plan.aim.slice(),captain:plan.captain,t:i})
 selected=0;pending=''
 pop.close();render();toast(T[i]+' 배치를 불러왔어요.')
}
function savePreset(i){
 if(account)return submit('savePreset',i)
 const {team,pos,aim,captain}=snapshot()
 d.presets??={}
 d.presets[i]={team,pos,aim,captain}
 save();presets()
}
const dateLabel=new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
function recent(items){
 const rows=d.history.map((k,i)=>{
  const stamp=items[i]?.code===k&&items[i].at
  return btn('detail',image(k)+'<span><b>'+G[k].name+'</b><small>'+('★'.repeat(G[k].tier))+'</small></span><time>'+(stamp?dateLabel.format(stamp):'시각 기록 없음')+'</time>',k,'recent-officer')
 })
 modal('최근 영입','<p class="sub">최근 20명 · 한국 시간 기준이에요.</p>'+rows.join('')+btn('tab','객잔으로','객잔','wide soft'))
}
function inn(){
 const guaranteed=d.first||d.count>=29,who=d.first?'luzhi':d.target
 const recruit=d.points>=100,bonus=ui.activityBonus(account,d)
 const activity=bonus?'활동 보상 '+bonus+'점 받으러 가기':'활동 보상 확인'
 // 영입 무대: 지정 장수 배너 → 보유 재화 → 영입 버튼. 돌파·도장·기록은 아래 칸으로 내린다.
 const pull=account&&d.first?btn('draw','<b>노식 영입</b><small>첫 영입 무료</small>','','pull'):recruit?btn('draw','<b>영입</b><small>영입점 100</small>','','pull')
  :!d.level?btn('stage','<b>1-1 첫 승리</b><small>영입점 100 받기</small>',0,'pull')
  :btn('earn','<b>영입점 모으기</b><small>'+(100-d.points)+'점 더 필요</small>','','pull')
 modal('객잔',`<section class="gacha">
 <div class="inn">${image(who)}<div><small>${guaranteed?'다음 영입 확정':'지정 장수'}</small><strong>${G[who].name} <i>${'★'.repeat(G[who].tier)}</i></strong><span>${account&&d.first?'무료로 합류해요.':guaranteed?'영입점 100이나 현인초빙서 1장으로 바로 만나요.':'최대 '+(30-d.count)+'회 안에 만나요.'}</span>
 ${d.first?'':'<progress aria-label="지정 장수 확정까지" value="'+d.count+'" max="29"></progress>'}</div></div>
 <ul class="purse"><li><small>영입점</small><b>${d.points}</b></li><li><small>현인초빙서</small><b>${d.scrolls||0}</b></li><li><small>영웅패</small><b>${d.heroes||0}</b></li></ul>
 <div class="pulls">${pull}${d.scrolls&&!d.first?btn('draw','<b>초빙서 영입</b><small>현인초빙서 1장</small>','scroll','pull scroll'):''}</div>
 ${account?rally.tenButtons()+rally.passButtons():''}
 ${account&&d.first&&(d.scrolls>=10||d.points>=1000)?'<p class="odds">10회 영입 시 노식은 별도로 합류해요.</p>':''}
 ${d.heroes?btn('hero','<b>영웅패 사용</b><small>아직 없는 3성 이상 장수 확정</small>','','pull hero'):''}
 <p class="odds">${d.first?'첫 영입은 노식으로 확정돼요. 지정 영입 횟수에는 포함되지 않아요.':guaranteed?'이번에는 지정 장수를 확정 영입해요.':'1성 50%　2성 35%　3성 12%　4성 3%'}${btn('rates','장수별 확률','','link')}</p>
 </section>
 ${account?btn('events','천하영웅 대집결 · 초빙서 받기','','wide soft'):''}
 ${cardCount()>0?btn('cardPicker','전역 보상 · 돌파 카드 선택 '+cardCount()+'장','','wide primary'):''}
 ${d.history.length?btn('recent','최근 영입 · '+d.history.length+'명　›','','wide soft'):''}
 <div class="recruit-grid"><div>
 <label class="appoint">4성 지정 장수<select id="target">${all.filter(k=>!G[k].hidden&&G[k].tier===4).map(k=>'<option value="'+k+'" '+(k===d.target?'selected':'')+'>'+G[k].name+'</option>').join('')}</select></label>
 <p class="sub">확정까지 최대 ${30-d.count}회 · 장수를 바꿔도 횟수는 유지돼요.</p>
 ${recruit||!d.level?btn('earn',activity,'','wide soft'):''}
 ${account?btn('requests','열전 의뢰 · 외전과 기연','','wide soft'):''}
 </div><div><h3>한계돌파</h3>
 ${cardStages.length?'<p class="tip">'+cardStages.map(n=>stageNo(n-1)).join(' · ')+' 첫 승리마다 돌파 카드 선택권 1장을 받아요.</p>':''}
 <p class="sub">현재 별 수만큼 같은 장수의 중복 카드를 써요. ${v8?'돌파마다 병력 +40명이에요.':'돌파마다 내구 +6, 공격 +2예요.'} 5성은 5장으로 최종 돌파해요.</p>
 ${d.owned.filter(k=>growth(k).ready).map(k=>btn('detail',G[k].name+' · 돌파 가능',k,'wide soft')).join('')}
 <h3>교환 도장　${d.stamps} / 5</h3><p>중복 영입마다 도장을 하나 받아요. 5개로 미보유 1·2성 장수 한 명을 골라요.</p>
 ${d.stamps>=5?btn('exchange','교환할 장수 선택','','wide soft'):'<progress aria-label="교환 도장" value="'+d.stamps+'" max="5"></progress>'}
 </div></div>`)
 pop.classList.add('tavern')
}
// 환영 보상: 서버가 자정(한국 시각) 기준으로 판정하고, 화면은 같은 기준으로 표시만 해요.
const kstDay=()=>new Date(clock()+9*3600000).toISOString().slice(0,10)
function welcomeReady(){
 const claimed=d.rally?.claimed||[]
 return !claimed.includes('arrival')||((d.welcome?.claimed||0)<7&&(d.welcome?.last||'')<kstDay())||
  [1,3,5,10].some(n=>d.level>=n&&!claimed.includes('stage'+n))||
  (kstDay()>='2027-01-01'&&kstDay()<'2027-01-15'&&!claimed.includes('newYear'))
}
function rates(){
 const details=[4,3,2,1].map(rank=>{
  const pool=all.filter(k=>!G[k].hidden&&G[k].tier===rank),pct=[0,50,35,12,3][rank]
  return '<details><summary>'+rank+'성 · '+pool.length+'명 · 총 '+pct+'%</summary><p>각 '+(pct/pool.length).toFixed(4)+'%</p><p>'+pool.map(k=>G[k].name).join(' · ')+'</p></details>'
 }).join('')
 modal('다음 영입 확률',(d.first?(account?'노식 무료 합류 100%<p>이후 일반 영입과 10회 영입의 기본 확률이에요.</p>'+details:'노식 100%'):d.count>=29?G[d.target].name+' 100%':details)+btn('tab','객잔으로','객잔','wide soft'))
}
function draw(){
 if(d.points<100)return
 const r=Math.random(), tier=r<.5?1:r<.85?2:r<.97?3:4
 const pool=all.filter(k=>!G[k].hidden&&G[k].tier===tier)
 const k=d.first?'luzhi':d.count>=29?d.target:pool[Math.floor(Math.random()*pool.length)]
 if(!d.first)d.count=k===d.target?0:d.count+1
 if(d.first&&d.stage===0&&d.level===1)d.stage=1
 d.first=false; d.points-=100; obtain(k)
}
function obtain(k){
 d.recruits[k]=(d.recruits[k]||0)+1
 const dup=d.owned.includes(k)
 if(dup)d.stamps++
 else d.owned.push(k)
 d.historyTimes=[{code:k,at:clock()},...(d.historyTimes||[])].slice(0,20)
 d.history=[k,...d.history].slice(0,20)
 render()
 reveal(k,dup,'draw')
}
// 방금 쓴 재화가 남았으면 같은 방법으로 바로 한 번 더(영입점·초빙서·영웅패)
function againButton(how){
 if(how==='draw'&&d.points>=100)return btn('draw','<b>한 번 더 영입</b><small>영입점 100 · '+d.points+'점 보유</small>','','pull')
 if(how==='scroll'&&d.scrolls>0)return btn('draw','<b>한 번 더 영입</b><small>현인초빙서 1장 · '+d.scrolls+'장 보유</small>','scroll','pull scroll')
 if(how==='hero'&&d.heroes>0)return btn('hero','<b>영웅패 한 번 더</b><small>'+d.heroes+'개 보유</small>','','pull hero')
 return ''
}
function reveal(k,dup,how){
 const tier=G[k].tier
 modal(dup?'재회 · 카드와 도장 +1':'새 장수가 합류했어요','<div class="reveal rank'+tier+'"><div class="seal">'+['','의병','명장','영웅','전설'][tier]+'</div>'+image(k,false)+'<h2>'+G[k].name+'　'+'★'.repeat(tier)+'</h2>'+badge(k,-1)+'<p>'+G[k].note+'</p></div>'+againButton(how)+btn('detail','편성에 넣기',k,'primary wide')+btn('relations','인연 확인','','wide soft'))
 pop.className='welcome'
 if(dup)pop.querySelector('.reveal').insertAdjacentHTML('afterend',training(k))
 if(tier>=3){
  const reveal=pop.querySelector('.reveal')
  if(tier===4&&rally)rally.arrival(k)
  reveal.insertAdjacentHTML('beforeend','<strong>'+G[k].artName+'</strong>')
  enterInn(reveal,tier)
 }
}
function enterInn(reveal,tier){
 if(!reduce.matches){
   reveal.classList.add('arrival')
   const entry=document.createElement('button')
   entry.className='inn-entry'
   entry.innerHTML='<span>'+('★'.repeat(tier))+'</span><b>객잔에 발소리가 들려요</b><small>건너뛰기</small>'
   entry.onclick=()=>{
    reveal.classList.remove('arrival')
    entry.remove()
   }
   reveal.prepend(entry)
   setTimeout(()=>entry.remove(),1600)
 }
}
function historyView(){
 const row=(a,i)=>btn('watch',(a.raid!==undefined?'연합 · ':a.report?.practice?'연습 · ':'')+(a.side?'외전　'+a.title:stageNo(a.stage)+'　'+S[a.stage][0])+'　'+tactic(a.tactic)+'　'+(a.win?'승리':'패배')+'　▶',i,'wide soft')
 modal('다시보기',(d.boss?'<h2>첫 장 최종전 승리</h2>'+row(d.boss,'boss'):'')+(d.finale?'<h2>동탁 토벌 최종전 승리</h2>'+row(d.finale,'finale'):'')+Object.keys(d.finals||{}).filter(n=>n>2).map(n=>btn('final',n+'장　'+cfg.chapters[n-1]+'　▶',n,'wide soft')).join('')+'<h2>최근 20전</h2>'+(d.logs.map(row).join('')||'<p>첫 전투를 마치면 여기에서 일기토와 각 합의 전투를 다시 볼 수 있어요.</p>'+btn('stage','전투 준비하기',Math.min(d.level,limit-1),'primary wide')))
}
async function fight(ready=false){
 if(waiting)return
 if(briefing()?.ready===false)return strategy()
 eco.grow(d.estate,clock())
 const missing=eco.shortage(d.estate,planRoles())
 if(missing.length&&d.stage<=d.level){
  modal('충원 대기 중','<p>출전할 때 '+missing.join(', ')+'이 부족했어요.</p><p id="standby" class="tip"></p><button class="primary wide" id="ready" data-a="ready">출전</button>'+btn('home','영지로','','wide soft'))
  updateCamp()
  return
 }
 if(!ready)return book.story(d.stage,3,()=>fight(true))
 if(account)return submit('fight')
 waiting=true
 const n=d.stage, params=new URLSearchParams({captain:d.team.indexOf(d.captain),stage:n,t:d.t,pos:d.pos.join(','),aim:d.aim.join(',')})
 const guest=n<=d.level&&d.guest!=null&&d.aided!==today()?neighbours().find(c=>c.id===d.guest):null
 if(guest)params.set('aid',3+Math.floor(G[guest.envoy].lead/20))
 d.team.forEach(k=>params.append('unit',k))
 try{
  const res=await fetch('/fight/?'+params)
  if(!res.ok)throw Error()
  const a=await res.json()
  if(guest){d.guest=null;d.aided=today();a.guest=guest.envoy}
  a.title=S[n][0]
  a.roles??=formation.replayRoles(a,G)
  eco.settle(d.estate,a,Date.now(),d.stage>d.level,a.win&&n===d.level&&n<4)
  reward=0
  if(a.win&&n===d.level){
    reward=cfg.rewards[n===0||cfg.missions[n][0]==='boss'?1:0]
    d.points+=reward;d.level++
    if(n===9)d.boss=a
    if(n===19)d.finale=a
  }
  book.record(a)
  d.logs=[a,...d.logs].slice(0,20)
  start(a,false)
 }catch{toast('전투를 시작할 수 없어요. 로컬 서버를 확인해 주세요.')}
 finally{waiting=false}
}
const arenaReady=import('./arena.js?v=40')
let scene, tick=0, elapsed=0, lastTime=0, muted=localStorage.getItem('sr-mute')==='yes'
arenaReady.then(m=>{scene=m;m.championsReady.then(ok=>{if(ok&&!battle)redraw()});if(!battle)redraw();else if(!play)paint()}).catch(()=>toast('전투 화면을 불러오지 못했어요. 새로고침해 주세요.'))
const reduce=matchMedia('(prefers-reduced-motion: reduce)')
reduce.addEventListener('change',redraw)
async function submit(op,value,destination){
 if(waiting)return
 waiting=true
 try{
  const grain=d.estate.grain,points=d.points
  const before=op==='recommend'?{...snapshot(),cast:d.cast||2,leader:d.leader??-1,policy:d.policy||'now'}:null
  const managed=inOfficerPanel()
  const result=await account.issue(op,value)
  if(op==='savePreset'){
   presets();toast(T[value]+' 프리셋에 저장했어요.')
  }else if(op==='recent'){
   recent(result.items)
  }else if(op==='events'||op==='eventClaim'){
   if(op==='eventClaim')render()
   rally.page(result.events,result.rewards)
  }else if(op==='drawTen'){
   render();rally.results(result)
  }else if(op==='passUse'){
   render();reveal(result.code,result.dup,op)
  }else if(op==='recommend'){
   if(result.changed){undo=before;pending='';selected=0}
   pop.close();render()
   const changes=[]
   if(v9&&(before.leader!==(d.leader??-1)||before.policy!==(d.policy||'now')))changes.push('액티브 '+(d.leader>=0?G[d.team[d.leader]].name:'자동')+' · '+(d.policy==='wait'?'기회 포착':'즉시'))
   if(before.cast!==(d.cast||2))changes.push('전법 '+d.cast+'합')
   if(result.changed){
    const added=d.team.filter(k=>!before.team.includes(k))
    if(added.length)changes.push(added.map(k=>G[k].name).join('·')+' 투입')
    if(before.t!==d.t)changes.push(T[d.t]+' 전술')
    if(String(before.pos)!==String(d.pos))changes.push('위치 변경')
    if(String(before.aim)!==String(d.aim))changes.push('공격 방향 변경')
    if(before.captain!==d.captain)changes.push('대표 변경')
   }
   toast(result.reason||((changes.join(' · ')||'현재 배치 유지')+'　'+(result.free?'무료':'1회 사용')+' · '+result.remaining+'회 남음'))
  }else if(op==='duelRoll'||op==='duelEquip'){
   render()
   duelTraining(result.code,op==='duelRoll'?result.skill+(points===d.points?' 습득 · 무료 수련권 1장 사용':' 습득 · 영입점 −'+cfg.duelCost):result.equipped?result.equipped+' 장착 완료':'장착을 해제했어요.',managed)
  }else if(op==='final'){
   pop.close();start(result.replay,true)
  }else if(op==='legend'||op==='rumor'){
   render();requests();toast(result.hint||result.codes.map(k=>G[k].name).join(' · ')+' 영입 완료')
  }else if(op==='raid'||op==='side'){
   pop.close();reward=0;start(d.logs[0],false)
  }else if(op==='fight'){
   reward=result.reward
   book.record(d.logs[0])
   start(d.logs[0],false)
  }else{
   render()
   if(destination==='league')league()
   else if(destination==='social')friends()
   else if(op==='claim'||op==='sync')earn()
   else if(op==='upgrade'||op==='harvest')buildingPanel(op==='harvest'?3:value)
   else if(op==='card'){detail(value);toast(G[value].name+' 돌파 카드 +1장')}
   else if(op==='breakthrough'){detail(value,managed);toast(G[value].name+(v8?' 한계돌파 · 병력 +40명':' 한계돌파 · 내구 +6, 공격 +2'))}
   else if(op==='cast'||op==='skill')command()
   else if(op==='draw'||op==='redeem'||op==='hero')reveal(result.code,result.dup,op==='draw'&&value==='scroll'?'scroll':op)
   else if(op==='bond')book.relations()
   else if(op==='appoint')buildingPanel(4)
   else if(op==='showcase')pop.close()
   const feedback={envoy:'지원 장수를 저장했어요.',invite:value==null?'지원을 취소했어요.':'다음 정규전에 지원을 받아요.',appoint:'내정 배치를 저장했어요.',harvest:'군량 +'+(d.estate.grain-grain),upgrade:'건물을 강화했어요.',showcase:'영지 대표를 변경했어요.'}
   if(feedback[op])toast(feedback[op])
   else if(d.points>points)toast('영입점 +'+(d.points-points))
  }
 }catch(error){if(error.side||error.rally)toast(error.message)}
 finally{waiting=false}
}
function start(a,again){
 dispose?.();dispose=null
 clearTimeout(message);$('#notice').textContent=''
 afterBattle=!a.side&&!again&&!a.siege&&a.raid===undefined
 if(!muted)scene?.unlock()
 battle={...a,frames:formation.troopFrames(a.frames,a.version),roles:formation.replayRoles(a,G)};frame=a.duel?-1:0;elapsed=0;play=true;replay=again;tab=again?'다시보기':'전역'
 const current=battle
 current.loading=true
 arenaReady.then(m=>m.prepareBattle(a.ids.filter(Boolean).map(k=>G[k]))).catch(()=>toast('장수 그림을 불러오지 못했어요.')).finally(()=>{
  current.loading=false
  if(battle===current)paint()
 })
 window.scrollTo(0,0);render()
}
const casts=turn=>battle.frames[turn]?.hits.filter(h=>h.skill)||[]
const cries={
 caocao:'천하의 기세를 내 손에!',
 simayi:'기다린 보람이 있군.',
 zhangliao:'합비의 이름을 새겨라!',
 guojia:'열 가지 승산이 보이는군.',
 xunyu:'왕좌로 가는 길을 열겠소.',
 xiahoudun:'한 눈이면 충분하다!',
 xiahouyuan:'천 리를 한숨에 달려라!',
 caoren:'번성은 무너지지 않는다!',
 xuhuang:'도끼로 길을 연다!',
 zhanghe:'진을 바꿔 허를 찔러라!',
 dianwei:'두 자루면 충분하다!',
 xuchu:'호랑이 앞을 막겠느냐!',
 xunyou:'열두 계책 중 첫 수요.',
 jiaxu:'살길은 하나뿐이오.',
 dengai:'험한 산도 길이 된다!',
 zhonghui:'검각을 넘어라!',
 chengyu:'연주를 지켜라!',
 pangde:'관은 이미 준비했다!',
 caopi:'붓을 놓고 검을 들겠다.',
 simashi:'흔들림 없이 전진하라!',
 haozhao:'진창의 문은 굳게 닫혔다!',
 liubei:'도원의 맹세를 걸고!',
 guanyu:'청룡이여, 하늘을 갈라라!',
 zhangfei:'연인 장비가 여기 있다!',
 zhaoyun:'상산 조자룡이 간다!',
 zhugeliang:'바람마저 우리 편이군요.',
 machao:'서량의 말발굽을 보아라!',
 huangzhong:'노장의 시위는 떨리지 않는다!',
 pangtong:'사슬의 끝을 당길 때군.',
 fazheng:'한중의 길이 보이는군.',
 jiangwei:'승상의 뜻을 잇겠다!',
 weiyan:'자오곡을 단숨에 넘어라!',
 xushu:'진의 허점이 보이는군.',
 madai:'서량의 모래처럼 숨어라!',
 guanping:'아버지의 뒤를 잇겠다!',
 yanyan:'이 목은 꺾이지 않는다!',
 wangping:'한 걸음도 물러서지 마라!',
 sunjian:'강동의 범이 눈을 떴다!',
 sunce:'강동은 내가 연다!',
 sunquan:'강동의 물결을 타라!',
 zhouyu:'동풍이여, 불길을 실어라!',
 luxun:'숲 전체가 불길이 되리라!',
 lumeng:'흰옷에 칼을 감춰라!',
 ganning:'방울 소리가 들리느냐!',
 taishici:'이 화살은 빗나가지 않는다!',
 lusu:'두 강의 힘을 하나로!',
 huanggai:'이 몸을 불씨로 삼아라!',
 lukang:'서릉의 강을 지켜라!',
 zhoutai:'상처 하나 더 늘겠군!',
 chengpu:'내가 선봉에 서겠다!',
 xusheng:'허상도 성벽이 되리라!',
 dingfeng:'눈발을 뚫고 파고들어라!',
 zhugeke:'동흥의 둑을 열어라!',
 lubu:'천하에 날 막을 자가 있느냐!',
 yuanshao:'명문의 깃발을 높여라!',
 dongzhuo:'천하가 내 발아래다!',
 zhangjiao:'황천의 시대가 왔다!',
 diaochan:'그 마음을 흔들어 드리죠.',
 chengong:'하비의 포위망을 찢어라!',
 yanliang:'백마의 길을 열어라!',
 wenchou:'황하를 등지고 싸워라!',
 gongsunzan:'백마의 기수여, 달려라!',
 gaoshun:'함진영, 적진을 뚫어라!',
 mateng:'양주의 바람처럼 달려라!',
 tianfeng:'조급한 쪽이 먼저 진다오.',
 jushou:'하북의 뿌리는 깊소.',
 huaxiong:'관문을 넘을 자 누구냐!',
 xurong:'변수에 그물을 펼쳐라!',
 zhangren:'낙봉파에 활을 숨겨라!',
 huangfusong:'불길로 포위를 풀어라!',
 sunshangxiang:'내 활이 길을 열겠다!'
}

const cutMs=1450
function skillTrack(turn){
 if(!scene||battle.version!==9||reduce.matches)return
 battle.tracks??=scene.choreography(battle)
 return battle.tracks[turn]
}
function cutIllustration(cut,code){
 const source=scene.battleSprite(G[code])
 const old=cut.querySelector('img,canvas')
 if(!source){
  const img=new Image()
  img.alt='';img.src=art(code);old.replaceWith(img)
  return
 }
 const canvas=document.createElement('canvas')
 canvas.width=source.width;canvas.height=source.height
 canvas.getContext('2d').drawImage(source,0,0)
 old.replaceWith(canvas)
}
function sweepPortrait(cut,cue,p,solo){
 const code=battle.ids[cue.slot]
 if(cut.dataset.key!==String(cue.begin)){
  cut.dataset.key=cue.begin
  cut.classList.add('skill-sweep')
  cut.classList.toggle('hostile',cue.slot>=3)
  cut.style.setProperty('--flare',cue.style.color)
  cut.querySelector('.skill-crest path').setAttribute('d',cue.style.crest)
  cutIllustration(cut,code)
  cut.querySelector('b').textContent=G[code].name
  cut.querySelector('small').textContent=(cue.slot>=3?'적군':'아군')+' · '+(solo?'일기토':'액티브')
  cut.querySelector('q').textContent=cue.title
 }
 // Drive the whole wipe from the replay clock, including pause and double speed.
 const enter=1-(1-Math.min(1,p/.28))**3,leave=Math.max(0,(p-.72)/.28)**2
 cut.style.transform='translate3d('+(-104*(1-enter)+105*leave)+'%,-50%,0)'
 cut.style.setProperty('--drift',(-8+14*p)+'%')
 cut.style.setProperty('--wind',Math.round(430*p)+'px')
 cut.hidden=false
 if(play&&!muted)scene.sweep(cue)
}
function showPortrait(cut,slot,title){
 const code=battle.ids[slot],g=G[code],key=slot+'-'+title
 if(cut.dataset.key!==key){
  cut.dataset.key=key
  cut.classList.toggle('hostile',slot>=3)
  cutIllustration(cut,code)
  cut.querySelector('b').textContent=g.name+' · '+title
  cut.querySelector('q').textContent=cries[code]||[ '선봉은 내게 맡겨라!', '이 수를 기다렸다!', '끝까지 진을 지켜라!' ][g.spec]
 }
 cut.hidden=false
}
function duelPhase(host,p){
 const {winner,pair,exchanges}=battle.duel,cut=host.querySelector('.art-cut')
 const length=2850+1350*exchanges.length
 cut.hidden=true
 if(reduce.matches)return 1
 if(winner===null)return p
 // Pause before contact, then resume the original combat clock and sound cues.
 const ms=p*(length+cutMs),pause=length-2750
 if(ms>=pause&&ms<pause+cutMs)showPortrait(cut,pair[winner],'결정타')
 return (ms-Math.min(cutMs,Math.max(0,ms-pause)))/length
}
function duration(){
 const track=skillTrack(frame<0?-1:frame+1)
 if(track)return track.duration
 if(frame<0)return reduce.matches?2100:2850+1350*battle.duel.exchanges.length+(battle.duel.winner===null?0:cutMs)
 return reduce.matches?1300:3050+casts(frame+1).length*cutMs
}
function duelResult(a){
 const u=a.duel
 if(!u)return ''
 const msg=u.winner===null?'무승부 · 사기 보정 없음':(u.winner?'적군':'아군')+' 전체 피해 +'+u.buff+'%'
 const victor=u.winner===null?'일기토':G[a.ids[u.pair[u.winner]]].name+' 승리'
 const score=u.health?'체력 '+u.health.join(' : ')+(u.fallen.some(Boolean)?' · 낙마':''):u.points.join(' : ')
 return '<div class="morale">'+victor+'　'+score+'　'+msg+'</div>'
}
function screenAt(n,p){
 const host=$('.arena')
 if(!host||!scene||battle.loading)return
 const solo=frame<0,track=skillTrack(solo?-1:n)
 if(track){
  const {cue,progress,phase}=scene.position(track,p)
  const panel=host.querySelector('.art-cut')
  if(cue)sweepPortrait(panel,cue,progress,solo)
  else panel.hidden=true
  const sound=!muted&&play&&!cue
  if(solo){
   const shown=scene.duel(host,battle,G,phase,sound,track.cues)
   for(const el of document.querySelectorAll('[data-exchange]'))el.hidden=Number(el.dataset.exchange)>shown
  }else scene.show(host,battle,G,n,phase,sound)
  return
 }
 if(frame<0){
  const shown=scene.duel(host,battle,G,duelPhase(host,p),!muted&&play&&!reduce.matches)
  for(const el of document.querySelectorAll('[data-exchange]'))el.hidden=Number(el.dataset.exchange)>shown
  return
 }
 const skills=casts(n)
 const ms=p*(3050+skills.length*cutMs)
 const index=Math.floor(ms/cutMs)
 const cut=host.querySelector('.art-cut')
 const showCut=!reduce.matches&&index<skills.length
 if(cut){
  cut.hidden=!showCut
  if(showCut){
   const hit=skills[index]
   showPortrait(cut,hit.src,hit.skill+(battle.version===8?' ×'+hit.factors.전법:' +'+hit.skillPower))
  }
 }
 const progress=Math.max(0,(ms-skills.length*cutMs)/3050)
 scene.show(host,battle,G,n,reduce.matches?1:progress,!muted&&play&&!reduce.matches&&!showCut)
}
function animate(now){
 if(!battle||!play)return
 if(!scene||battle.loading){tick=requestAnimationFrame(animate);return}
 if(lastTime)elapsed+=Math.min(100,now-lastTime)*speed
 lastTime=now
 const ms=duration()
 if(elapsed>=ms){
   frame++;elapsed=0
   paint();return
 }
 screenAt(frame+1,elapsed/ms)
 tick=requestAnimationFrame(animate)
}
function paint(){
 cancelAnimationFrame(tick)
 const a=battle,solo=frame===-1,last=a.frames.length-1,done=frame===last
 if(done)play=false
 const name=i=>G[a.ids[i]].name
 const phase=solo?'일기토':done?(a.win?'승리':'패배'):(play||elapsed>0?(frame+1)+'합':frame?frame+'합 종료':'준비')
 const action=a.side?btn('returnQuest','열전으로','','launch'):a.raid!==undefined?btn('raidReturn','연합으로','','launch'):a.report?.practice?btn('stage','진행 전투로',Math.min(d.level,limit-1),'launch'):a.win&&a.stage===0&&d.first&&d.points>=100?btn('tab','노식 영입','객잔','launch'):
 a.win&&d.level<limit?btn('stage','다음 전투',d.level,'launch'):btn('leave','편성으로','','launch')
 const outcome=a.siege?a.title:a.raid!==undefined?'연합 피해 +'+a.raid:replay?'다시보기':reward?'영입점 +'+reward:a.win?'전투 완료':a.review?'패인과 조언을 확인해요':'배치를 바꿔 다시 도전해요'
 app.innerHTML=`<section class="game fight">
 <div class="arena ${solo?'solo':''}"><div hidden class="art-cut"><img alt=""><div><small></small><b></b><q></q></div>
 <svg class="skill-crest" viewBox="-12 -12 88 88" fill="none" stroke="currentColor" aria-hidden="true">
 <circle cx="32" cy="32" r="40" stroke-dasharray="28 3.42"/><circle cx="32" cy="32" r="36"/><path stroke-width="3" stroke-linejoin="round"/></svg></div>${solo?'<span class="solo-score"></span><span class="solo-caption"></span>':
 a.ids.map((k,i)=>k?'<span class="tag '+(i>=3?'enemy-tag':'')+'" data-label="'+i+'">'+name(i)+' <b></b><i></i></span>':'').join('')}</div>
 <div class="top">
 ${btn('leave',a.siege?'‹ 천하도':replay?'‹ 목록':a.raid!==undefined?'‹ 연합':'‹ 편성','','glass')}
 <div class="versus"><span>${solo?name(a.duel.pair[0]):'아군 '+tactic(a.tactic)}</span><b>${phase}</b><span>${solo?name(a.duel.pair[1]):'적군 '+tactic(a.rival)}</span></div>
 ${btn('mute',speaker(),'','glass ico')}
 </div>
 ${!solo&&a.duel?duelResult(a):''}
 ${done?'<div class="outcome"><strong>'+phase+'</strong><span>'+outcome+'</span><small>'+(replay&&a.report?'기록 당시 · ':'')+losses(a)+'</small>'+(!replay&&!d.feedbackRewarded?feedbackButton():'')+'</div>':''}
 <div class="dock fightkeys">
 ${btn('pause',play?'Ⅱ<span class="visually-hidden">일시정지</span>':done?'다시 재생':'▶<span class="visually-hidden">재생</span>','','glass')}
 ${done&&a.review?btn('advice',a.win?'복기':'패인','','glass'):btn('speed',speed+'배','','glass')}
 ${btn('timeline','합별 기록','','glass')}
 ${done?(a.siege?btn('leave','천하도로','','launch'):replay?btn('leave','목록으로','','launch'):action):solo?btn('begin','건너뛰기','','glass'):btn('seek','결과',last,'glass')}
 </div></section>`
 lastTime=0
 if((solo||elapsed>0)&&!done)screenAt(frame+1,elapsed/duration())
 else screenAt(frame,1)
 if(done&&afterBattle&&!pop.open){afterBattle=false;book.story(a.stage,a.win?4:5,()=>{})}
 if(play&&!battle.loading)tick=requestAnimationFrame(animate)
}
let continueAfterClose=false
function advice(){
 const a=battle,r=a.review
 const name=i=>G[a.ids[i]].name
 const focus=r.focus==null?'':r.turn+'합에 '+name(r.focus)+' 부대가 공격을 '+r.hits+'회 받았어요.'
 let tip=''
 if(r.key==='t')tip='전술을 '+T[r.value]+'로 바꿔 보세요.'
 if(r.key==='captain')tip='이번 일기토 대표로 '+G[r.value].name+'를 세워 보세요.'
 if(r.key==='pos'||r.key==='aim'){
  const from=r.key==='pos'?a.layout:a.aims
  const i=r.value.findIndex((v,i)=>v!==from[i])
  tip=name(i)+'에게 '+(r.key==='pos'?labels[r.value[i]]+' 이동':['자동','왼쪽 우선','오른쪽 우선'][[-1,0,2].indexOf(r.value[i])])+' 지시를 내려 보세요.'
 }
 modal('군사의 복기', '<p class="tip">목표　'+a.objective+'</p><p>'+focus+'</p><p>'+ (a.win?'종료 시 아군 부대 내구 합계는 '+a.frames.at(-1).hp.slice(0,3).reduce((x,y)=>x+y,0)+'이에요.':tip?tip+' 기록 당시 판정으로 이 변경을 시험해 승리했어요.'+(a.duel?.health?' 다음 일기토의 발동 결과는 달라질 수 있어요.':'')+'':'한 가지 지시만 바꿔서는 승리하지 못했어요. 병종과 장수 조합도 바꿔 보세요.')+'</p>'+
 btn('reviewTurn',r.turn+'합 확인',r.turn,'wide soft')+(tip&&!replay?btn('adopt','조언대로 편성 변경','','wide primary'):''))
}
function duelLog(u,name){
 const who=s=>name(u.pair[s])
 return '<p class="tip">'+u.gear.map((k,s)=>who(s)+' · '+(k||'미장착')).join('<br>')+'</p>'+
  u.opening.map(([s,k])=>'<p>'+who(s)+' · '+k+' 발동</p>').join('')+
  u.exchanges.map((r,i)=>'<div class="hit"><b>'+(i+1)+'합 · 체력 '+r.health.join(' : ')+'</b><br>'+
   r.strikes.map(h=>who(h.src)+' → '+who(1-h.src)+' · '+h.damage+' 피해 '+(h.guarded?'(수비로 '+h.guarded+' 감소) ':'')+h.tags.join(' · ')+(h.fall?' · 낙마':'')).join('<br>')+'</div>').join('')
}
function timeline(){
 if(!pop.open)continueAfterClose=play
 play=false;scene?.silence();paint()
 const a=battle,f=a.frames[Math.max(0,frame)],name=i=>G[a.ids[i]].name
 const lost=a.frames.findIndex(row=>row.hp.slice(0,3).includes(0))
 const u=a.duel
 modal(a.siege?a.title:(a.side?'외전　'+a.title:stageNo(a.stage)+'　'+S[a.stage][0]),`
 ${a.siege?'<p>10합 안에 수비대 전멸 시 공격 승리 · '+(a.version>=7?'통솔과 지력 합이 높은 진영이 먼저 공격하고 매 합 선공을 교대해요.':'이전 규칙 · 공격 측 타격당 +1')+'</p>':''}
 <div class="scrub">${u?btn('seek','일기토',-1,frame<0?'chosen':''):''}${a.frames.map((_,i)=>btn('seek',i?i+'합':'처음',i,i===frame?'chosen':'')).join('')}</div>
 ${a.guest?'<p>지원 장수　'+G[a.guest].name+' · 첫 두 합 피해 −'+a.support+(a.version>=8?'%':'')+'</p>':''}
 ${u?duelResult(a):''}
 ${(f?.events||[]).map(e=>'<div class="hit">'+name(e.src)+' · '+(e.passive||'보호막 '+e.wall)+' → '+name(e.dst)+'</div>').join('')}
 ${frame<0&&u.health?duelLog(u,name):frame<0?u.exchanges.map(r=>'<div class="hit">'+r.title+'　'+r.values.map(x=>(x/10).toFixed(1)).join(' 대 ')+'<strong>'+(r.winner===null?'무승부':name(u.pair[r.winner])+' 승')+'</strong></div>').join(''):
 f.hits.map(h=>`<div class="hit"><b>${name(h.src)} ${a.roles?.[h.src]||(a.ranged?.[h.src]?'궁병':'')} → ${name(h.dst)}</b> <strong>병력 손실 ${h.fallen.toLocaleString('ko-KR')}명</strong><br>${a.version>=8?(h.retaliation?'반격 '+h.damage:(h.skill||h.effect||'공격')+' 기본 '+h.base+' · '+Object.entries(h.factors).map(([k,v])=>k+' ×'+v).join(' · ')+' → '+h.damage):`내구 피해 ${h.damage} · ${h.skill?'<strong>'+h.skill+' +'+h.skillPower+'</strong><br>':''}기본 20　${h.war==null?'지휘 +'+(h.base-20):'무력 +'+h.war+'　지력 +'+h.strategy+'　돌파 +'+(h.base-20-h.war-h.strategy)+'　보급 −'+h.supply+'　간파 +'+h.pierce}${h.counter?'　상성 +'+h.counter:''}${h.pct?'　특화 '+plus(h.pct)+'% ('+plus(h.spec)+')':''}${h.bonus?'　전술 +'+h.bonus:''}${h.block?'　수비 −12':''}${h.corps?'　병종 +'+h.corps:''}${h.guard?'　방패 −'+h.guard:''}${h.aid?'　지원 −'+h.aid:''}${h.fury?'　결전 +'+h.fury:''}${h.morale?'　사기 +'+h.morale:''}`}</div>`).join('')||'<p>확인할 합을 선택해요.</p>'}
 ${lost>0?btn('seek',lost+'합 · 첫 퇴장 보기',lost,'wide soft'):''}
 ${btn('resume','이 장면부터 재생','','primary wide')}`)
}
function exit(){
 scene?.silence()
 cancelAnimationFrame(tick);battle=null;play=false
}
document.addEventListener('change',e=>{
 if(e.target.id==='bench-spec'){setBenchSpec(e.target);app.querySelector('#bench-spec').focus({preventScroll:true});return}
 if(e.target.hasAttribute('data-job')){previewJobs();pop.querySelector('select')?.setCustomValidity('')}
 if(e.target.id==='captain'){remember();d.captain=e.target.value||null;render();command()}
 if(e.target.id==='target'){
  d.target=e.target.value;save()
  if(!d.first){$('.inn img').src=art(d.target);$('.inn strong').textContent=G[d.target].name}
 }
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!pop.open&&(movePlot>=0||pending)){movePlot=-1;pending='';render()}
})
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-a]')
 if(!b||waiting)return
 if(suppress&&b.closest('.pitch,.subs')&&e.detail)return
 const {a,v}=b.dataset,i=Number(v)
 $('#notice').textContent=''
 if(account){
  if(!muted&&['draw','drawTen','confirmPass','hero'].includes(a))scene?.unlock()
  if(rally.action(a,v))return
 }
 if(a==='presets')return presets()
 if(a==='loadPreset')return loadPreset(i)
 if(a==='savePreset'&&d.presets?.[i])return modal(T[i]+' 프리셋 변경','<p>기존 배치를 현재 장수와 위치로 교체할까요?</p>'+btn('confirmPreset','현재 배치로 저장',i,'primary wide')+btn('presets','취소','','soft wide'))
 if(a==='savePreset'||a==='confirmPreset')return savePreset(i)
 if(a==='recent')return account?submit('recent'):recent(d.historyTimes||[])
 if(a==='officers')return officers()
 if(a==='officerBack')return officers(true)
 if(a==='manageOfficer'&&d.owned.includes(v)){
  officerList.scroll=pop.scrollTop
  officerList.selected=v
  return v9&&account?duelTraining(v,'',true):detail(v,true)
 }
 if(a==='duelTraining')return duelTraining(v,'',inOfficerPanel())
 if(a==='duelRoll')return submit(a,[v,d.duelBook?.[v]?.length||0])
 if(a==='duelEquip'){
  const [code,key]=v.split(',')
  return submit(a,[code,key||null])
 }
 if(a==='requests')return requests()
 if(['legend','side','rumor','final'].includes(a)&&account)return submit(a,v)
 if(a==='feedback'&&account)return feedbackForm()
 if(a==='sendFeedback'&&account)return sendFeedback()
 if(a==='recommend'&&account){
  const left=recommendationsLeft()
  return modal('추천 배치', '<p>보유 장수와 전술을 조합해 '+(raidSetup?'누적 피해가 큰':'임무 달성에 유리한')+' 배치를 찾아요. 출전은 직접 결정해요.</p>'+
   '<p class="tip">오늘 '+left+'회 남았어요 · 매일 오전 6시 충전</p>'+
   '<p class="sub">새 배치를 적용할 때만 1회를 써요. 배치 유지와 같은 조건의 재적용은 무료예요.</p>'+
   (left||d.suggestions?.[raidSetup?'raid':d.stage]?btn('applyRecommend',left?'추천 적용하기':'이전 추천 다시 적용','','wide primary'):''))
 }
 if(a==='cardPicker'&&account)return cardPicker()
 if(a==='cardPick'&&account)return modal('돌파 카드 받기','<p>'+G[v].name+'의 중복 카드 1장을 받을까요? 선택권 1장을 사용해요.</p>'+btn('card','받기',v,'wide primary')+btn('cardPicker','다시 선택','','wide'))
 if(a==='card'&&account)return submit(a,v)
 if(a==='applyRecommend'&&account)return submit('recommend',raidSetup?'raid':'stage')
 if(movePlot>=0&&(!b.matches('.plot')&&a!=='cancelPlot')){movePlot=-1;render()}
 if(a==='world'&&world){raidSetup=false;home=true;pop.close();return world.open()}
 if(a==='guide')return modal('첫걸음 안내',ui.guide({d,world,btn,stageNo,S:published}))
 if(a==='raidPlan'||a==='stage'||a==='field'||a==='home')raidSetup=a==='raidPlan'
 if(a==='field'&&v!==''){
  if(d.level>=limit)return stages(cfg.chapterLimit-1)
  if(i!==d.stage){undo=null;d.stage=i}
 }
 if(a==='confirmJoin')return modal(armies[i]+' 합류','<p>이번 시즌에는 다른 연합으로 바꿀 수 없어요. 매주 월요일 오전 6시에 다시 선택할 수 있어요.</p>'+btn('join','합류 확정',i,'primary wide')+btn('league','다시 선택','','wide soft'))
 if(a==='leave'&&battle?.siege){exit();tab='전역';home=true;return world.open()}
 if(a==='showcase'){
  const k=v||null
  if(account)return submit('showcase',k)
  d.display=k;pop.close();return render()
 }
 if(account){
  if(a==='claim'||(a==='upgrade'&&d.estate.grain>=eco.cost(d.estate,i)))return submit(a,i)
  if(a==='draw')return submit(a,v||undefined)
  if(a==='harvest'||a==='hero')return submit(a)
  if(a==='events'||a==='eventClaim'||a==='drawTen')return submit(a,v||undefined)
  if(a==='redeem')return submit(a,v)
  if(a==='earn')return submit('sync')
  if(a==='profile')return
 }
 if(a==='league')return account?submit('sync',undefined,'league'):league()
 if(['join','prize','raid'].includes(a)){
  if(account)return submit(a,i,'league')
  resetWeek()
  if(a==='raid')return localRaid()
  if(a==='join'&&d.army==null)d.army=i
  if(a==='prize'&&!d.prize&&d.contribution>0&&totalRaid()>=1500){d.prize=true;d.points+=100}
  save();render();return league()
 }
 if(a==='social')return account?submit('sync',undefined,'social'):friends()
 if(a==='visit')return visit(i)
 if(a==='invite'||a==='envoy'){
  const value=a==='invite'?(v===''?null:i):$('#envoy').value||null
  if(account)return submit(a,value,'social')
  d[a==='invite'?'guest':'envoy']=value;save()
  return friends()
 }
 if(a==='relations')return book.relations()
 if(a==='bond'){
  if(account)return submit('bond',i)
  d.bonds??=[]
  if(!d.bonds.includes(i)&&cfg.bonds[i][1].every(k=>d.owned.includes(k))){
   d.bonds.push(i);d.points+=cfg.bonds[i][2];render()
  }
  return book.relations()
 }
 if(a==='office')return office()
 if(a==='appoint'){
  const ids=[...pop.querySelectorAll('[data-job]')].map(el=>el.value||null)
  if(ids[0]&&ids[0]===ids[1]){pop.querySelector('select').setCustomValidity('한 명에게 두 역할을 맡길 수 없어요.');pop.querySelector('select').reportValidity();return}
  if(account)return submit('appoint',ids)
  eco.appoint(d.estate,ids,G,clock());render();return buildingPanel(4)
 }
 if(a==='upgrade'&&d.estate.grain<eco.cost(d.estate,i))return buildingPanel(i)
 if(estateAction(a,i))return
 if(!muted&&(a==='go'||a==='watch'||a==='pause'||a==='resume'))scene?.unlock()
 if(a==='chapter')return stages(i)
 if(a==='stages')return v===''?stages():stages(i)
 if(a==='menu')return menu()
 if(a==='breakthrough'&&d.owned.includes(v)&&growth(v).ready){
  if(account)return submit(a,v)
  d.ranks??={}
  d.ranks[v]=growth(v).level+1
  render();return detail(v)
 }
 if(a==='leader'||a==='policy')return submit('skill',[a==='leader'?i:d.leader??-1,a==='policy'?v:d.policy||'now'])
 if(a==='cast'){
  if(account)return submit(a,i)
  d.cast=i;render();return command()
 }
 if(a==='strategy')return strategy()
 if(a==='compare')return comparePlan()
 if(a==='adopt'&&battle?.review?.key&&!replay){
  const r=battle.review
  remember();d[r.key]=Array.isArray(r.value)?r.value.slice():r.value
  exit();pop.close();home=false;render();return toast('지시를 바꿨어요. 병력과 전술을 확인해 주세요.')
 }
 if(a==='reviewTurn'){frame=i;play=false;paint();return timeline()}
 if(a==='advice')return advice()
 if(a==='timeline')return timeline()
 if(a==='resume'){continueAfterClose=false;pop.close();if(frame===battle.frames.length-1){frame=battle.duel?-1:0;elapsed=0}play=true}
 if(a==='mute'){muted=!muted;localStorage.setItem('sr-mute',muted?'yes':'no');if(!muted)scene?.unlock();else scene?.silence();if(!battle)return menu()}
 if(a==='tray'){tray=!tray;pending='';return render()}
 if(a==='catalog'){pending='';return book.catalog()}
 if(a==='reserve'){pending=pending===v?'':v;return render()}
 if(pending&&(a==='select'||a==='move'))return place(pending,a==='move'?i:d.pos[i])
 pending=''
 if(a==='select'){selected=i;render();command();return}
 if(a==='move'){moveTo(selected,i);return}
 if(a==='aim'){remember();d.aim[selected]=i;render();return command()}
 if(a==='aimSet'){const [s,x]=v.split(',').map(Number);if(d.aim[s]!==x){remember();d.aim[s]=x;render()}return strategyHere()}
 if(a==='aimAll'){remember();d.aim=d.aim.map(()=>i);render();return strategyHere()}
 if(a==='fitRoute'){
  const route=briefing()?.routes[i]
  if(route&&fitRoute(route)){render();strategyHere();return toast('작전 '+(i+1)+' 조건에 맞췄어요. 배치를 확인해 주세요.')}
  return toast('이 작전은 지금 장수로 맞출 수 없어요.')
 }
 if(a==='undoPlan'){if(undo){Object.assign(d,undo);undo=null;render()}return strategyHere()}
 if(a==='default'){home=false;pop.close();remember();d.pos=basePos.slice();d.aim=[-1,-1,-1];toast('위치와 공격 지시를 초기화했어요.')}
 if(a==='undo'){if(!undo)return;Object.assign(d,undo);undo=null}
 if(a==='close')return pop.close()
 if(a==='detail'&&v.startsWith('npc_'))return modal(G[v].name,'<div class="bio">'+image(v)+'<p>'+G[v].note+'<br>무력 '+G[v].war+' · 통솔 '+G[v].lead+' · 지력 '+G[v].intl+'</p></div>')
 if(a==='detail'){if(b.classList.contains('rival')){book.meet(v);save()}if(battle){play=false;clearTimeout(timer);paint()}return detail(v,inOfficerPanel())}
 if(a==='earn'){if(battle){play=false;clearTimeout(timer);paint()}return earn()}
 if(a==='duelinfo'&&v9)return modal('일기토 · '+contest()[0],'<p>장수 지시나 상세에서 일기토 수련을 열어요. 대표 장수의 스킬만 사용해요. 전역 적장은 아군의 장착 여부와 관계없이 전투별로 정해진 스킬을 사용해요.</p><p>스토리 3장부터 적장은 첫 두 합 동안 수비해요. 한 합에 받은 피해 중 42를 넘는 부분을 일반전은 45%, 각 장 마지막 전투는 65% 줄여요. 연타는 합산해요.</p><p>스킬 대결은 체력 100으로 시작해요. 선공은 첫 합에 추첨하고 합마다 교대해요. 체력이 0이면 낙마를 판정하고, 강시대법이 없으면 패배해요. 3합 뒤에는 남은 체력으로 승부해요. 강시대법으로 버티면 최대 8합까지 연장해요.</p><p>대표 부대 사격과 비도선격은 본전투 시작 시 적용돼요. 승리하면 전군 피해가 '+cfg.morale+'% 올라요.</p>'+contest()[1].map((w,n)=>'<p>'+(n+1)+'합 무력·통솔·지력　'+w.map(v=>v*10+'%').join(' / ')+'</p>').join(''))
 if(a==='duelinfo')return modal('일기토 · '+contest()[0],'<p>자동 대표는 적장과 세 합을 비교해 우세한 합이 많은 장수를 골라요. 무력 · 통솔 · 지력 비중이에요.</p>'+contest()[1].map((w,n)=>'<p>'+(n+1)+'합　'+w.map(v=>v*10+'%').join(' / ')+'</p>').join('')+'<p>동점인 합은 득점이 없어요. 두 점을 먼저 얻거나 세 합 뒤 앞선 쪽의 전군 피해가 '+cfg.morale+'% 올라요.</p>')
 if(a==='begin'){scene?.silence();frame=0;elapsed=0;play=true}
 if(a==='info'&&v8)return modal('전투 규칙','<p>병력은 1,000 + 통솔 × 5 + 돌파 단계 × 40이에요. 통솔은 지휘와 방어, 정치는 방어와 병력 손실 뒤의 전투력을 높여요.</p><p>공격치에서 무력 비중은 창병 80%, 방패병 70%, 궁병 50%예요. 나머지는 지력이에요. 교란은 지력 비중을 20%p 늘리고 2·4합에 후열을 노려요. 전법은 더 높은 능력을 써요.</p><p>상성은 유리하면 ×1.15, 불리하면 ×0.92예요. 돌파는 첫 두 합에 강하고 수비는 전열 방어를 높여 매 합 첫 타격에 반격해요. 버티기에서는 적 공세 배율도 적용돼요.</p>')
 if(a==='info')return modal('전투 규칙','<p>장수 한 명이 병사 1,200명을 지휘해요. 후열과 궁술 특기는 궁병, 앞줄 수비 특화는 방패병, 나머지는 창병이에요. 창병은 첫 두 합 피해 +5, 방패병은 매 타격 피해 −5, 궁병은 제자리를 지키며 3합부터 피해 +6이에요.</p><p>부대 내구는 100 + 통솔이에요. 기본 피해 20에 무력 4마다 1, 지력 10마다 1을 더해요. 정치는 25마다 받는 피해를 1 줄이고 지력은 20마다 적의 방어를 1 무시해요. 3성부터 지시에서 선택한 합에 고유 전법을 써요. 전법 이름은 일화와 별칭에서 따와 각색했어요. 특화 전술과 일치하면 +8%, 불일치하면 −2%예요.</p><p> 장수를 빈칸으로 끌면 이동하고 다른 장수 위에 놓으면 교대해요. 자동은 자기 열에서 가장 가까운 앞줄을, 좌우 지시는 그쪽 앞줄을 먼저 노려요. 거리가 같으면 왼쪽부터 공격해요. 교란은 2·4합에 후열이 우선이에요. 일반전은 8합 안에 아군이 생존하고 적을 전멸시키면 이겨요. 전투마다 별도 목표도 확인하세요.</p>'+T.map((s,j)=>'<h3>'+s+'　→　'+T[(j+1)%3]+'에 강해요</h3><p>'+rules[j]+'</p>').join('')+'<p>피해는 기본값에 상성 15%를 적용한 뒤 소수점을 버려요. 특화 보정 후 반올림하고 전술 효과를 더해요. 아군과 적군 모두 같은 규칙을 써요.</p><p>아직 열리지 않은 전투는 보상 없이 연습해요.</p>')
 if(a==='claim'){
   if(i===0){const day=new Date(Date.now()+9*3600000).toISOString().slice(0,10);if(d.checkin===day)return;d.checkin=day}
   else{if(d.claimed.includes(i))return;d.claimed.push(i)}
   d.points+=[60,40,40,20][i];save();render();return earn()
 }
 if(a==='pick')return choose(i)
 if(a==='swap')return modal('어느 자리부터 바꿀까요?',d.team.map((k,j)=>btn('pick',card(k)+'<small>'+slots[j]+'</small>',j,'person')).join(''))
 if(a==='assign'){
   home=false
   remember()
   const [s,k]=v.split(','),old=d.team.indexOf(k)
   if(old>=0){
    d.team[old]=d.team[s]
    ;[d.aim[old],d.aim[s]]=[d.aim[s],d.aim[old]]
   }else d.aim[s]=-1
   if(old<0&&d.captain===d.team[s])d.captain=k
   d.team[s]=k;selected=Number(s);pending='';pop.close();tab='전역'
 }
 if(a==='tab'){
   if(battle&&!replay&&reward){d.stage=Math.min(d.level,limit-1);undo=null}
   exit();pop.close();tab=v;window.scrollTo(0,0)}
 if(a==='stage'||a==='raidPlan'){home=false;pop.close();exit();undo=null;if(!raidSetup)d.stage=i;tab='전역';window.scrollTo(0,0)}
 if(a==='tactic'){remember();d.t=i;render();return strategyHere()}
 if(a==='ready'){pop.close();return fight()}
 if(a==='go')return fight()
 if(a==='draw')return draw()
 if(a==='rates')return rates()
 if(a==='exchange'){
   if(d.stamps<5)return toast('중복 영입 시 도장을 하나씩 받아요.')
   return modal('미보유 장수 선택',btn('tab','객잔으로','객잔','wide soft')+(all.filter(k=>!G[k].hidden&&G[k].tier<=2&&!d.owned.includes(k)).map(k=>btn('redeem',card(k),k,'person')).join('')||'모두 보유하고 있어요.'))
 }
 if(a==='redeem'&&d.stamps>=5){d.stamps-=5;return obtain(v)}
 if(a==='watch'){pop.close();return start(v==='boss'?d.boss:v==='finale'?d.finale:d.logs[i],true)}
 if(a==='returnQuest'){exit();render();return requests()}
 if(a==='raidReturn'||(a==='leave'&&!replay&&battle?.raid!==undefined)){raidSetup=false;exit();home=true;tab='전역';render();return league()}
 if(a==='leave'){exit();tab=replay?'다시보기':'전역'}
 if(a==='pause'){if(play)scene?.silence();if(frame===battle.frames.length-1){frame=battle.duel?-1:0;elapsed=0}play=!play}
 if(a==='speed')speed=speed===1?2:1
 if(a==='seek'){scene?.silence();elapsed=0;frame=Math.max(battle.duel?-1:0,Math.min(battle.frames.length-1,i));play=false;if(pop.open){continueAfterClose=false;return timeline()}}
 render()
})
pop.addEventListener('close',()=>{
 stopVisit?.();stopVisit=null
 if(continueAfterClose&&battle&&!pop.open){play=true;paint()}
 continueAfterClose=false
})
pop.addEventListener('click',e=>{if(e.target===pop){const r=pop.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)pop.close()}})
Promise.all([import('./estate.js?v=7'),import('./village.js?v=7'),import('./book.js?v=10'),
 fetch(new URL('catalog.json?v=2',assetBase)).then(r=>r.json()),import('./formation.js?v=11'),
 cfg.account?import('./account.js?v=9').then(m=>m.connect(cfg.account,d)):null,
 cfg.world?import('./world.js?v=17'):null,import('./guide.js?v=5'),import('./requests.js?v=1'),
 v9?import('./skill-text.js?v=2'):null,import('./rally.js?v=2')]).then(([economy,map,library,meta,planner,remote,atlas,guide,quests,skills,events])=>{
 skillText=skills?.skillText
 questView=quests.requests
 ui=guide
 formation=planner;account=remote
 rally=events.createRally({enterInn,G,d,btn,modal,pop,image,scene:arenaReady,submit,reduce,roleOf,growth,muted:()=>muted,
  skill:k=>v9?skillText(cfg.kits[k],G[k].artName):G[k].artName})
 book=library.createBook({cfg,G,T,S,d,pop,art,btn,save,roleOf,abilityHelp:formation.abilityHelp,meta,bonds:cfg.bonds,missions:cfg.missions})
 eco=economy;town=map
 d.estate??=eco.found(Date.now())
 if(atlas)world=atlas.createWorld({soundEnabled:()=>!muted,unlockAudio:()=>scene?.unlock(),account,app,pop,d,G,T,v8,v9,roleOf,formation,image,modal,toast,render,
  navigate:destination=>{
    home=destination!=='campaign';raidSetup=false;undo=null
    if(!home)d.stage=Math.min(d.level,limit-1)
    render()
    if(destination==='league')submit('sync',undefined,'league')
   },
   stop:()=>{dispose?.();dispose=null},start:(a,turn)=>{
   start(a,true)
   if(turn!==undefined){frame=turn;play=false;paint()}
  }})
 render()
 world?.checkMail(true)
 if(world)document.addEventListener('visibilitychange',()=>{
   if(!document.hidden&&home&&!battle&&!pop.open&&!waiting)world.checkMail()
 })
 setInterval(updateCamp,500)
}).catch(err=>{console.error(err);toast('영지 화면을 불러오지 못했어요. 새로고침해 주세요.')})
