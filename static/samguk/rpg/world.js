import {point,landscape,castle} from './world-map.js?v=1'

const b=(key,label,id='',cls='')=>`<button type="button" class="${cls}" data-w="${key}" data-id="${id}">${label}</button>`
const troops=['창병','방패병','궁병']
const armies=['청룡군','백호군','주작군']
const when=n=>new Date(n).toLocaleString('ko-KR',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Seoul'})
const option=(id,name,selected)=>`<option value="${id}" ${selected===id?'selected':''}>${name}</option>`
const copy=p=>({team:[...p.team],pos:[...p.pos],t:p.t,aim:[...p.aim],captain:p.captain||null})
const sign=n=>(n>0?'+':'')+n
const region=i=>['청하 평원','낙양 근교','남양 분지','형주 강변'][i%4]+'　'+(i+1)+'구역'

// Reuse the existing arena with the viewer's army always on the left.
function perspective(a){
 if(!a.defending)return a
 const swap=xs=>xs.slice(3).concat(xs.slice(0,3))
 const index=i=>(i+3)%6
 const flip=n=>n===null?null:1-n
 const duel=a.duel
 return {...a,win:!a.win,tactic:a.rival,rival:a.tactic,ids:swap(a.ids),layout:swap(a.layout),
  roles:swap(a.roles),ranged:swap(a.ranged),
  duel:{...duel,pair:duel.pair.map(index).reverse(),winner:flip(duel.winner),points:[...duel.points].reverse(),
   gear:duel.gear?.slice().reverse(),health:duel.health?.slice().reverse(),fallen:duel.fallen?.slice().reverse(),
   opening:duel.opening?.map(([s,k])=>[1-s,k]),shots:duel.shots?.map(([s,...rest])=>[1-s,...rest]),
   exchanges:duel.exchanges.map(e=>({...e,points:[...e.points].reverse(),values:[...e.values].reverse(),winner:flip(e.winner),
    health:e.health?.slice().reverse(),strikes:e.strikes?.map(h=>({...h,src:1-h.src}))}))},
  leaders:a.leaders?.map(index).reverse(),
  frames:a.frames.map(f=>({hp:swap(f.hp),energy:f.energy&&swap(f.energy),shield:f.shield&&swap(f.shield),
   events:f.events?.map(e=>({...e,src:index(e.src),dst:index(e.dst)})),
   hits:f.hits.map(h=>({...h,src:index(h.src),dst:index(h.dst)}))}))}
}

export function createWorld({soundEnabled,unlockAudio,account,app,pop,d,G,T,v8,v9,roleOf,formation,image,modal,toast,render,stop,start,navigate}){
 const headcount=(k,ranks)=>v8?(G[k].fortHp+40*(ranks?.[k]||0)).toLocaleString('ko-KR'):'1,200'
 let data,shown=false,busy=false,zoom=1,edit,picked,mode,focus,story,style,drag,pan
 let openRequested=false,arenaData,arenaMode=0,back=false,foe,prizeNote
 const now=account.now
 const fort=()=>account.fort()
 const me=()=>fort().id
 const tag=(title,body)=>{modal(title,body);pop.classList.add('world-panel')}
 const find=id=>data.cities.find(c=>c.id===id)
 const remaining=ms=>{
  const minutes=Math.ceil(Math.max(0,ms-now())/60000)
  return Math.floor(minutes/60)+'시간 '+minutes%60+'분'
 }
 const ref=item=>({id:item.id,target:item.target})
 async function send(action,values={},next){
  if(busy)return
  busy=true
  try{
   const response=await account.issue('world',{zone:data?.zone??fort().zone,action,...values})
   if(action.startsWith('arena'))arenaData=response
   else if(action!=='recall')data=response
   const prize=response.battle?.prize
   if(prize)prizeNote=+prize.season.slice(5)+'월 시즌 50판 달성 · 영웅패 '+prize.heroes+'개와 현인초빙서 '+prize.scrolls+'장을 받았어요.'
   if(response.battle?.bouts){pop.close();return duel(response.battle)}
   if(response.battle){
    back=action.startsWith('arena')
    shown=false;pop.close();stop()
    const a=perspective(response.battle)
    if(values.first){
     const turn=a.frames.findIndex(f=>f.hp.slice(0,3).includes(0))
     start(a,Math.max(0,turn))
    }else start(a)
   }else if(next)next(response)
  }catch(e){
   if(e.world&&action==='name'&&pop.open&&pop.querySelector('#fort-name')){
    pop.querySelector('#name-error').textContent=e.message
    pop.querySelector('#fort-name').focus()
    return
   }
   if(e.world)tag('영지 소식','<p class="tip"></p>'+(action.startsWith('arena')?b('arena','결투장 새로고침','','primary wide'):b('refresh','천하도 새로고침','','primary wide')))
   if(e.world)pop.querySelector('.tip').textContent=e.message
   else console.error(e)
  }finally{
   busy=false
   if(openRequested){
    openRequested=false
    if(!data?.fort.pending&&!pop.open)open()
   }
  }
 }
 function showMap(id){
  pop.close();shown=true;stop();draw(id)
 }
 function open(zone=data?.zone??fort().zone,id){
  if(busy){openRequested=true;return}
  return send('map',{zone},()=>{showMap(id);if(back){back=false;queueMicrotask(()=>send('arena',{},arena))}else notify()})
 }
 function notify(){
  const item=data.inbox.find(entry=>entry.pending)
  if(item&&!pop.open)queueMicrotask(()=>read(item))
 }
 function checkMail(initial=false){
  if(initial===true&&!fort().pending)return
  const prompt=document.querySelector('dialog[open]:not(#pop)')
  if(prompt){prompt.addEventListener('close',checkMail,{once:true});return}
  if(!busy&&!pop.open)return send('map',{},()=>{if(shown)draw();notify()})
 }
 function availability(){
  const f=data.fort
  if(f.truce>now())return '휴전 중 · '+remaining(f.truce)+' 후 수비대를 다시 등록할 수 있어요.'
  if(!f.active)return d.level<3?'전역 1-3을 마치면 수비대 등록과 교전이 열려요.':'수비대를 등록하면 다른 성에 출정할 수 있어요.'
  if(f.shield>now())return '보호 중에는 일반 출정을 쉬어요. 전서에서 복수할 수 있어요.'
  if(f.used)return '오늘의 출정권을 사용했어요. 오전 6시에 다시 출정할 수 있어요.'
  return ''
 }
 function unlock(){
  if(data.fort.active||data.fort.truce>now())return ''
  return d.level<3?b('campaign','전역 이어하기','','wide primary'):b('own','내 수비대 등록하기','','wide primary')
 }
 function status(){
  const f=data.fort
  if(f.shield>now())return '보호 '+remaining(f.shield)
  if(f.truce>now())return '휴전 '+remaining(f.truce)
  if(!f.active)return d.level<3?'중립 · 1-3 완료 후 교전':'중립 · 수비대 등록 가능'
  return '출정권 '+f.tickets+' / '+f.ticketMax
 }
 function draw(center){
  const f=data.fort,zone=data.zone
  const previous=app.querySelector('.terrain')
  const origin=previous&&[previous.scrollLeft,previous.scrollTop]
  const cities=data.cities.map(c=>{
   const [x,y]=point(c.id)
   const badge=c.id===me()?'내 성':c.protected?'보호':!c.status?'정찰':c.relation==='friend'?'친구':c.captain?'수비':'중립'
   return `<button class="settlement ${c.id===me()?'my-city':''}" data-w="city" data-id="${c.id}" style="left:${x/5.2}%;top:${y/3.32}%">
    <canvas width="61" height="51" aria-hidden="true"></canvas><span>${c.name}</span><small>${badge}</small></button>`
  }).join('')
  app.innerHTML=`<section class="game atlas" aria-label="천하도">
   <div class="terrain" tabindex="0" aria-label="지역 지도"><div class="province">
    <canvas width="520" height="332" class="landscape" aria-hidden="true"></canvas>${cities}
   ${b('gate','<span>關</span> '+(armies[data.owner]||'관문전'),'','passgate')}
   </div></div>
   <div class="map-head">${b('exit','‹ 영지','','glass')}${b('regions','천하도　'+region(zone)+' ▾','','glass')}${b('mail',data.inbox.some(i=>i.pending)?'새 전서':'전서','','glass')}</div>
   <div class="map-tools">${b('home','내 성','','glass')}${b('zoom','확대',1,'glass')}${b('zoom','축소',-1,'glass')}</div>
   <div class="map-foot"><div><span data-world-status>${status()}</span>　·　명예 ${f.honor}</div>
    <nav>${b('own','수비대','','launch')}${b('list','정찰','','glass')}${b('training','훈련','','glass')}${b('friends','이웃','','glass')}${b('arena','결투장','','glass')}</nav>
   </div></section>`
  const terrain=app.querySelector('.terrain'),land=app.querySelector('.province')
  const scale=Math.max(2.15,terrain.clientWidth/520,terrain.clientHeight/332)*zoom
  land.style.width=Math.round(520*scale)+'px';land.style.height=Math.round(332*scale)+'px'
  landscape(land.querySelector('canvas'),zone)
  for(const el of land.querySelectorAll('.settlement')){
   const c=find(+el.dataset.id)
   castle(el.querySelector('canvas'),c.level,c.id===me(),c.flag,c.protected)
  }
  const target=land.querySelector('[data-id="'+(center||me())+'"]')||land.querySelector('.settlement')
  if(origin&&!center)terrain.scrollTo(...origin)
  else terrain.scrollTo((target?.offsetLeft||land.offsetWidth/2)+land.clientLeft-terrain.clientWidth/2,
   (target?.offsetTop||land.offsetHeight/2)+land.clientTop-terrain.clientHeight/2)
  terrain.onpointerdown=e=>{
   if(e.pointerType!=='mouse'||e.target.closest('button'))return
   terrain.setPointerCapture(e.pointerId)
   pan=[e.clientX+terrain.scrollLeft,e.clientY+terrain.scrollTop]
  }
  terrain.onpointermove=e=>{if(pan&&terrain.hasPointerCapture(e.pointerId))terrain.scrollTo(pan[0]-e.clientX,pan[1]-e.clientY)}
  terrain.onlostpointercapture=()=>pan=null
 }
 function own(){
  const f=data.fort
  const guard=f.active?data.defense:null
  tag(f.name,`<p class="tip">${f.shield>now()?'보호 종료 '+when(f.shield):f.truce>now()?'휴전 종료 '+when(f.truce):f.active?'수비 중 · 성문을 지키고 있어요.':'중립 · 아직 공격받지 않아요.'}</p>
   ${guard?'<div class="war-party">'+guard.team.map((k,i)=>'<span>'+image(k)+G[k].name+'<small>'+roleOf(k,guard.pos[i])+' '+headcount(k,guard.ranks)+'</small></span>').join('')+'</div>':''}
   <p>주간 명예 ${f.honor}점 · 5점부터 황금 군기를 달아요. 매주 월요일 오전 6시에 새로 시작해요.</p>
   ${d.level<3?'<p>'+availability()+'</p>'+unlock():f.truce>now()?'':b('station',guard?'수비대 변경':'수비대 등록','','wide primary')}
   ${guard?b('drill','모의 방어','','wide soft')+b('retire','주둔 해제 및 휴전','','wide'):''}
   <label>성 이름<input id="fort-name" type="text" autocomplete="off" maxlength="8" aria-describedby="name-note name-error" value="${f.name.split(' · ')[0]}"></label>
   <small id="name-note">한글 2~8자 · 번호는 그대로예요. 모두에게 보이는 이름이니 개인정보나 욕설·비하 표현은 쓰지 마세요.</small>
   <div id="name-error" role="alert"></div>${b('rename','성 이름 저장','','wide soft')}`)
 }
 function scout(c){
  if(c.id===me())return own()
  const status=c.protected?'보호 중':c.status
  const why=availability()||({'중립':'수비대가 없는 이웃이에요. 친구 신청은 가능해요.','보호 중':'보호가 끝날 때까지 이 성에 출정할 수 없어요.','수비 휴식':'최근 공격을 받은 성이에요. 다른 성을 정찰해 보세요.','재대결 대기':'최근 맞붙은 상대예요. 다른 성을 정찰해 보세요.','전력 차이':'내 전력과 20% 이내인 상대에게 출정할 수 있어요.'})[status]
  tag(c.name,`<p class="tip">${!data.fort.active&&c.captain?'내 성 중립':status||'일반 출정 가능'}　·　${c.captain?'전력 '+c.power+'대':'교전 미참여'}</p>
   ${c.captain?'<div class="war-party"><span>'+image(c.captain)+'대표 '+G[c.captain].name+'</span><div>'+c.troops.map((n,i)=>troops[i]+' '+(n*100).toLocaleString('ko-KR')+'명').join('<br>')+'</div></div>':''}
   ${!status?b('attack','출정 준비',c.id,'wide primary'):(why?'<p>'+why+'</p>':'')+unlock()}
   ${c.relation==='friend'?(c.captain?b('spar','친선전 · 보상 없음',c.id,'wide soft'):''):c.relation==='sent'?'<p>친구 신청을 보냈어요.</p>':b('friend',c.relation==='received'?'친구 수락':'친구 신청',c.id,'wide soft')}
   ${b('block','상대 차단',c.id,'wide')}`)
 }
 function mail(){
  tag('영지 전서',data.inbox.map(i=>b('letter',(i.defend?'수비':'출정')+' · '+(i.won?'승리':'패배')+'　'+i.name+
   '<small>'+when(i.time)+(i.pending?' · 새 전서':'')+(i.reply?' · 화답 도착':'')+'</small>',i.id,'wide soft')).join('')||'<p>첫 영지전이 끝나면 이곳에 기록이 남아요.</p>')
 }
 function read(item){
  if(item.pending)return send('read',ref(item),r=>{if(r.firstOpen)read(data.inbox.find(i=>i.id===item.id))})
  const lost=item.defend&&!item.won
  const live=item.expires>now()&&item.result==null
  const shield=data.fort.shield
  story=item
  tag(lost?'성문이 뚫렸어요':item.defend?'방어 성공':item.won?'공격 성공':'원정 실패',`
   <p>${when(item.time)}　${item.name}</p>
   ${item.letter?'<blockquote>“'+item.letter+'”</blockquote>':''}
   ${lost?'<p class="tip">병력과 재화 손실 없음'+(shield>now()?'<br>보호 종료 '+when(shield):'')+(live?'<br>복수 기한 '+when(item.expires):'')+'</p>':''}
   ${item.result!=null?'<p>수비 측 복수 '+(item.result?'성공':'실패')+'</p>':lost&&!live?'<p>복수 기회가 끝났어요. 기록으로 다시 연습할 수 있어요.</p>':''}
   ${lost?b(live?'revenge':'retry',live?'복수 준비 · 1회':'다시 연습','','wide primary')+b('first','첫 부대 이탈 보기','','wide soft'):''}
   ${b('watch','전체 다시보기','','wide soft')}
   ${item.reply?'<p>화답　'+item.reply+'</p>':item.letter?b('replies','인사로 화답하기','','wide'):''}
   ${item.letter?b('hide','전서 숨기기'):''}
   ${item.target&&!item.hidden?b('block','차단',item.target)+(item.reported?'신고 접수':b('report','신고')):''}
   ${b('mail','전서 목록','','wide soft')}${b('later','닫기','','wide')}`)
 }

 let officerSpec=-1
 function prepare(op,city,original,duel){
  officerSpec=-1
  mode=op;focus=city;style=duel||data.style
  picked=0
  edit=copy(original||(op==='station'&&data.defense.team?data.defense:d))
  editor()
 }
 function move(pos){
  const old=edit.pos.indexOf(pos)
  if(old>=0)edit.pos[old]=edit.pos[picked]
  edit.pos[picked]=pos
  editor()
 }
 function update(){
  const label=app.querySelector('[data-world-status]')
  if(label&&label.textContent!==status())label.textContent=status()
  const line=pop.open&&pop.querySelector('.war-stock')
  if(!line)return
  const count=(plan,type)=>12*(plan.team||[]).filter((k,i)=>roleOf(k,plan.pos[i])===type).length
  let enough=true
  const html=troops.map((type,i)=>{
   const need=Math.max(0,count(edit,type)-(mode==='station'?count(data.defense,type):0))
   const have=d.estate.stock[i],short=need>have
   if(short)enough=false
   return '<span class="'+(short?'short':'')+'">'+type+'<b>'+need*100+' / '+have*100+'</b>'+(short?(need-have)*100+'명 부족':'')+'</span>'
  }).join('')
  if(line.innerHTML!==html)line.innerHTML=html
  const button=pop.querySelector('[data-w=commit]')
  button.disabled=!enough
  button.textContent=enough?button.dataset.label:'충원 중 · 편성을 바꿀 수 있어요'
 }
 function editor(){
  const candidates=formation.bySpecialty(G,d.owned,officerSpec)
  const placeholder=candidates.includes(edit.team[picked])?'':'<option disabled selected value="">'+(candidates.length?'장수 선택':'보유 장수 없음')+'</option>'
  const titles={station:'수비대 편성',attack:'출정 준비',revenge:'복수 준비',retry:'패전 연습',spar:'친선전',training:'훈련 거점',gate:'관문전',drill:'모의 방어',arenaStation:'결투장 수비대',arenaAttack:'전투 결투'}
  const labels={station:'수비 등록 및 교전 참여',attack:'출정하기',revenge:'복수 1회 사용',retry:'연습 시작',spar:'친선전 시작',training:'훈련 시작',gate:'관문 도전',drill:'내 수비대에 도전',arenaStation:'수비대 등록',arenaAttack:'결투 시작'}
  const text={station:'병사 3,600명을 주둔시켜요. 부대를 등록하면 다른 성주가 공격할 수 있어요.',attack:'출정권 '+data.fort.tickets+' / '+data.fort.ticketMax+' · 승리하면 유지되고 패배할 때만 1회 차감돼요. 매일 오전 6시에 충전돼요.',revenge:'당시 원정군을 10합 동안 막아내세요. 보호 시간은 유지돼요.',gate:'하루 한 번 피해량만큼 소속 연합의 점수를 올려요.',arenaStation:'병력은 쓰지 않아요. 등록하면 다른 성주가 레이팅을 걸고 도전해요.',arenaAttack:'이기면 '+sign(focus?.gain)+', 지면 '+sign(focus?.risk)+' · 병력은 쓰지 않아요.'}
  const grid=Array.from({length:6},(_,p)=>{
   const i=edit.pos.indexOf(p)
   return b('slot',i===-1?(p<3?'전열':'후열'):image(edit.team[i])+'<span>'+G[edit.team[i]].name+'<small>'+roleOf(edit.team[i],p)+' '+headcount(edit.team[i],d.ranks)+'</small></span>',p,'war-slot '+(picked===i?'chosen':''))
  }).join('')
  const note=pop.querySelector('#war-letter')?.value||'0'
  const previous=pop.classList.contains('war-editor')?pop.scrollTop:0
  const compareOpen=pop.querySelector('.war-compare')?.open
  const position=edit.pos[picked], officer=G[edit.team[picked]]
  tag(titles[mode],`<p class="tip">${focus?focus.name+' · ':''}${text[mode]||'전적과 보상에 반영하지 않아요.'}</p>
   <div class="war-grid">${grid}</div>
   ${v8?'<details><summary>영지전 보정과 상성</summary><p>영지전에서는 통솔·무력·지력 격차를 줄이고 정치로 보급을 강화해요. 최고 능력이 장수의 유형을 정하고 최고와 최저 차가 15 미만이면 균형형이에요.</p><p>통솔 → 무력 → 지력 → 정치 → 균형 → 통솔 순으로 다음 유형에 강해요. 유리하면 피해 ×1.09, 불리하면 ×0.92예요.</p></details>':''}
   <p class="war-guide">장수를 끌거나 선택 후 빈칸을 눌러요. ${b('copy','전역 복사')}</p>
   <div class="war-form">
   <label>장수 특화${formation.specialtySelect(T,officerSpec,'war-spec')}</label>
   <label>${G[edit.team[picked]].name} 교체<select id="war-officer" ${candidates.length?'':'disabled'}>${placeholder+candidates.map(k=>option(k,G[k].name+' · '+T[G[k].spec],edit.team[picked])).join('')}</select></label>
   <label>공격 지시<select id="war-aim">${[-1,0,2].map((n,i)=>option(n,['자동','왼쪽','오른쪽'][i],edit.aim[picked])).join('')}</select></label>
   <label>대표 · ${style}<select id="war-captain">${option('','자동 · 무력순',edit.captain||'')+edit.team.map(k=>option(k,G[k].name+' '+G[k].war,edit.captain)).join('')}</select></label>
   <label>전술<select id="war-tactic">${T.map((t,i)=>option(i,t+' · '+T[(i+1)%3]+'에 강함',edit.t)).join('')}</select></label>
   </div>
   <small>${v9?'액티브 담당 · '+((d.leader??-1)<0?'자동':(d.leader+1)+'번 슬롯'):'전법 발동 · '+(d.cast||2)+'합'} (전역 지시에서 설정) · 수비대는 등록 시점 기준</small><p class="war-current"><b>${officer.name} · ${roleOf(officer.code,position)}</b>${formation.abilityLine(officer)}</p>
   <details class="war-compare" ${compareOpen?'open':''}><summary>보유 장수 능력 비교</summary>${formation.comparison(G,candidates,edit,position)}</details>
   ${mode==='attack'?'<label>승리 전서<select id="war-letter">'+data.letters.map((n,i)=>option(i,n,+note)).join('')+'</select></label>':''}
   <small>10합 안에 수비대를 전멸시키면 공격 승리예요. 통솔과 지력 합이 높은 쪽부터 매 합 선공을 교대해요. 동점이면 전술 상성, 상성도 같으면 당일 영지 순서를 따라요.</small>
   ${mode==='station'||mode==='attack'?'<small>'+(mode==='station'?'추가 필요 / 병영 보유 · 주둔 병력 재사용':'필요 병력 / 병영 보유')+'</small><div class="war-stock" aria-live="polite"></div>':''}
   ${b('commit',labels[mode],'','primary wide')}
   ${mode.startsWith('arena')?b('arena','결투장으로','','wide'):mode==='station'?b('own','수비대로','','wide'):focus?b('city','상대 정보로',focus.id,'wide'):mode==='revenge'||mode==='retry'?b('letter','전서로',story.id,'wide'):''}`)
  pop.classList.add('war-editor')
  pop.querySelector('[data-w=commit]').dataset.label=labels[mode]
  update()
  pop.scrollTop=previous
 }
 pop.addEventListener('change',e=>{
  if(!pop.classList.contains('war-editor'))return
  const v=e.target.value
  switch(e.target.id){
   case 'war-spec':officerSpec=+v;editor();pop.querySelector('#war-spec').focus({preventScroll:true});return
   case 'war-officer':{
    const old=edit.team.indexOf(v)
    if(old!==-1)edit.team[old]=edit.team[picked]
    edit.team[picked]=v
    if(!edit.team.includes(edit.captain))edit.captain=null
    break
   }
   case 'war-aim':edit.aim[picked]=+v;break
   case 'war-tactic':edit.t=+v;break
   case 'war-captain':edit.captain=v||null;break
   default:return
  }
  editor()
 })
 pop.addEventListener('pointerdown',e=>{
  const slot=e.target.closest('.war-slot')
  if(!slot||e.button||!e.isPrimary)return
  const i=edit.pos.indexOf(+slot.dataset.id)
  if(i<0)return
  slot.setPointerCapture(e.pointerId)
  drag={slot,i,x:e.clientX,y:e.clientY,id:e.pointerId}
 })
 pop.addEventListener('pointermove',e=>{
  if(!drag||drag.id!==e.pointerId)return
  const x=e.clientX-drag.x,y=e.clientY-drag.y
  if(Math.hypot(x,y)<6&&!drag.moved)return
  drag.moved=true
  drag.slot.style.cssText='position:relative;z-index:5;pointer-events:none;transform:translate('+x+'px,'+y+'px)'
 })
 function release(e){
  if(!drag||drag.id!==e.pointerId)return
  const {slot,i,moved}=drag
  drag=null
  const end=document.elementFromPoint(e.clientX,e.clientY)?.closest('.war-slot')
  slot.style.cssText=''
  if(moved&&end&&e.type==='pointerup'){picked=i;move(+end.dataset.id)}
 }
 for(const event of ['pointerup','pointercancel','lostpointercapture'])pop.addEventListener(event,release)
 pop.addEventListener('dragstart',e=>{if(e.target.closest('.war-slot'))e.preventDefault()})
 function submit(){
  const v={plan:edit}
  if(mode==='station')v.version=data.fort.version
  if(focus)Object.assign(v,{target:focus.id,version:focus.version})
  if(mode==='attack')Object.assign(v,{letter:+pop.querySelector('#war-letter').value,nonce:crypto.randomUUID()})
  if(mode==='revenge'||mode==='retry')Object.assign(v,ref(story))
  if(mode==='arenaStation')v.version=arenaData.modes[0].version
  if(mode==='arenaAttack')v.nonce=crypto.randomUUID()
  if(mode.startsWith('arena'))return send(mode,{...v,mode:0},()=>{arena();toast('결투장 수비대를 등록했어요.')})
  return send(mode,v,()=>{showMap(me());toast('수비대를 등록했어요.')})
 }
 async function duel(result){
  const {showdown}=await import('./showdown.js?v=5')
  showdown(app.closest('#campaign-root'),result,{G,sound:soundEnabled(),rankWar:arenaData.rankWar,onClose:()=>send('arena',{},arena)})
 }
 const md=s=>+s.slice(5,7)+'월 '+(+s.slice(8))+'일'
 const starred=(team,ranks={})=>team.map(k=>G[k].name+(ranks[k]?'★'+ranks[k]:'')).join(' · ')
 function season(){
  const s=arenaData.season
  if(s.key==='pre')return `<div class="arena-season"><b>프리시즌</b><span>${md(s.first)} 오전 6시에 첫 정식 시즌이 열려요. 그때 레이팅이 ${arenaData.start}점으로 돌아가고, 프리시즌에는 보상이 없어요.</span></div>`
  const done=Math.min(s.games,s.goal)
  return `<div class="arena-season"><b>${s.key.slice(0,4)}년 ${+s.key.slice(5)}월 시즌 · ${md(s.last)}까지</b>
   <span>${s.paid?'시즌 보상을 받았어요.':'두 방식 합쳐 '+s.goal+'판을 도전하면 영웅패 '+s.reward.heroes+'개와 현인초빙서 '+s.reward.scrolls+'장을 드려요.'}</span>
   <div class="arena-meter" role="meter" aria-label="시즌 도전 판수" aria-valuemin="0" aria-valuemax="${s.goal}" aria-valuenow="${done}"><i style="width:${done/s.goal*100}%"></i><small>${done} / ${s.goal}판</small></div></div>`
 }
 function arena(){
  if(prizeNote){toast(prizeNote);prizeNote=null}
  const m=arenaData.modes[arenaMode]
  const ready=m.defense&&m.left>0
  const tabs=arenaData.modes.map((x,i)=>b('arenaMode',x.name,i,i===arenaMode?'primary':'soft')).join('')
  const rivalRow=r=>b('arenaRival',`<span><b>${r.name}</b><small>${starred(r.team,r.ranks)}</small></span>
   <span class="odds"><b>${r.rating}</b><small>${r.done?'오늘 겨룸':'<em>승 '+sign(r.gain)+'</em> · 패 '+sign(r.risk)}</small></span>`,r.id,'wide soft arena-row').replace('<button',ready&&!r.done?'<button':'<button disabled')
  tag('결투장',`<div class="arena-tabs">${tabs}</div>
   ${season()}
   <div class="arena-me"><b>${m.rating}</b><span>${m.rank?m.rank+'위':'순위 없음'} · ${m.wins}승 ${m.losses}패<br>오늘 도전 ${m.left} / ${arenaData.daily}</span></div>
   <p class="tip">${arenaMode?'선봉·중견·대장이 차례로 일기토만 겨뤄요. 먼저 2승하면 이기고, 승수가 같으면 수비가 지켜요. 돌파 1단계마다 무력 +'+arenaData.rankWar+', 체력 +'+arenaData.rankHp+'.':'영지전 규칙으로 10합 안에 상대 수비대를 격파해요. 돌파는 영지전처럼 병력으로 반영돼요.'}</p>
   <p>${m.defense?'내 수비대　'+starred(m.defense.team,m.defense.ranks):'수비대를 등록해야 도전할 수 있어요.'}</p>
   ${d.level<3?'<p>전역 1-3을 마치면 결투장에 참가할 수 있어요.</p>'+b('campaign','전역 이어하기','','wide primary'):b('arenaDefend',m.defense?'수비대 변경':'수비대 등록','','wide '+(m.defense?'soft':'primary'))}
   <h3>도전 상대 <small>레이팅이 가까운 순</small></h3>
   ${m.rivals.map(rivalRow).join('')||'<p>아직 수비대를 등록한 상대가 없어요.</p>'}
   <h3>순위</h3><ol class="arena-top">${m.top.map(r=>'<li class="'+(r.me?'me':'')+'"><span>'+r.name+'<small>'+r.wins+'승 '+r.losses+'패</small></span><b>'+r.rating+'</b></li>').join('')||'<li>이번 시즌 첫 결투를 기다리고 있어요.</li>'}</ol>
   <h3>최근 결투</h3>
   ${m.log.map(x=>b('arenaWatch',`<span><b>${x.defend?'수비':'도전'} ${x.won?'승리':'패배'}</b><small>${x.name} · ${when(x.time)}</small></span><span class="odds ${x.won?'up':''}"><b>${sign(x.delta)}</b><small>다시보기</small></span>`,x.id,'wide soft arena-row')).join('')||'<p>첫 결투가 끝나면 기록이 남아요.</p>'}`)
 }
 function lineup(rival){
  const m=arenaData.modes[1]
  const team=(m.defense?.team||d.team).filter(k=>d.owned.includes(k))
  const owned=[...d.owned].sort((x,y)=>G[y].war-G[x].war)
  for(const k of owned)if(team.length<3&&!team.includes(k))team.push(k)
  const lv=(k,ranks)=>ranks?.[k]?' · 돌파 '+ranks[k]:''
  const choices=pick=>owned.map(k=>option(k,G[k].name+' · 무력 '+G[k].war+lv(k,d.ranks)+(v9&&d.duelGear?.[k]?' · '+d.duelGear[k]:''),pick)).join('')
  foe=rival
  tag(rival?'대장전':'대장전 수비대',`<p class="tip">${rival?rival.name+' · 이기면 '+sign(rival.gain)+', 지면 '+sign(rival.risk):'병력은 쓰지 않아요. 등록하면 다른 성주가 레이팅을 걸고 도전해요.'}</p>
   <div class="duel-order ${rival?'versus':''}">${['선봉','중견','대장'].map((t,i)=>'<label>'+t+'<select id="duel-'+i+'">'+choices(team[i])+'</select></label>'+
    (rival?'<span>'+image(rival.team[i])+G[rival.team[i]].name+'<small>무력 '+G[rival.team[i]].war+lv(rival.team[i],rival.ranks)+'</small></span>':'')).join('')}</div>
   <small>같은 순서끼리 맞붙어요. 무력이 승부의 중심이고${v9?', 장착한 일기토 스킬도 발동해요':''}. 돌파 1단계마다 무력 +${arenaData.rankWar}, 체력 +${arenaData.rankHp}이 붙어요.</small>
   ${b('duelCommit',rival?'결투 시작':'수비대 등록','','primary wide')}${b('arena','결투장으로','','wide')}`)
 }
 function act(action,id){
  const change=(op,v,msg)=>send(op,v,()=>{showMap();toast(msg)})
  const target=()=>open(Math.floor((id-1)/24),id)
  switch(action){
   case 'campaign':case 'league':
    shown=false;pop.close();return navigate(action)
   case 'exit':shown=false;pop.close();return render()
   case 'refresh':return open()
   case 'regions':return tag('지역 이동',Array.from({length:data.zones},(_,i)=>b('zone',region(i),i,'wide soft')).join(''))
   case 'zone':return open(id,id*24+1)
   case 'home':return open(fort().zone,me())
   case 'zoom':zoom=Math.max(1,Math.min(1.9,zoom+id*.3));return draw(me())
   case 'city':return scout(find(id))
   case 'own':return own()
   case 'list':return tag('정찰할 이웃',data.picks.map(n=>b('city',find(n).name+'　·　대표 '+G[find(n).captain].name,n,'wide soft')).join('')||
    '<p>'+(availability()||'이 구역에는 지금 출정할 상대가 없어요.')+'</p>'+unlock()+(data.zones>1?b('regions','지역 이동','','wide soft'):'')+b('training','훈련 거점 · 보상 없음','','wide soft'))
   case 'friends':return tag('이웃 성주',data.friends.map(c=>b('locate',c.name+' · '+({friend:'친구',sent:'신청 중',received:'수락 대기'})[c.relation],c.id,'wide soft')).join('')+
    data.blocked.map(c=>b('unblock',c.name+' · 차단 해제',c.id,'wide')).join('')+'<p>지도에서 성을 눌러 친구를 신청해요. 친구가 되면 영지의 친구 메뉴에서 지원 장수를 보낼 수 있어요.</p>')
   case 'locate':return target()
   case 'friend':return change(action,{target:id},'친구 목록을 갱신했어요.')
   case 'block':return tag('이 성주를 차단할까요?','<p>친구 관계가 끊어지고 서로 공격하거나 전서를 보낼 수 없어요.</p>'+b('confirmBlock','차단하기',id,'primary wide'))
   case 'confirmBlock':return change('block',{target:id},'상대를 차단했어요.')
   case 'unblock':return change('unblock',{target:id},'차단을 해제했어요.')
   case 'rename':return change('name',{version:data.fort.version,name:pop.querySelector('#fort-name').value},'성 이름을 바꿨어요.')
   case 'retire':return tag('24시간 휴전할까요?','<p>주둔 병력을 돌려보내고 하루 동안 일반 교전을 쉬어요. 기존 복수 기회는 유지돼요.</p>'+b('confirmTruce','휴전 시작','','primary wide'))
   case 'confirmTruce':return change('retire',{version:data.fort.version},'수비대를 해제했어요.')
   case 'gate':{
    const high=Math.max(...data.scores)
    const leader=high&&data.scores.filter(n=>n===high).length===1?armies[data.scores.indexOf(high)]+' 선두':'경합 중'
    return tag(region(data.zone)+' 관문','<p>점령군　'+(armies[data.owner]||'중립')+' · 매주 월요일 오전 6시, 단독 1위가 점령해요.</p><p>이번 주 · '+leader+'</p>'+armies.map((n,i)=>'<p class="tip">'+n+'　'+data.scores[i]+'점</p>').join('')+
      (d.army==null?'<p>연합에 합류하면 관문에 도전할 수 있어요.</p>'+b('league','연합 선택하기','','primary wide'):data.gate?'오늘의 도전을 마쳤어요.':b('assault','관문 도전 준비','','primary wide')))
   }
   case 'assault':return prepare('gate')
   case 'station':case 'drill':case 'training':return prepare(action)
   case 'attack':case 'spar':return prepare(action,find(id))
   case 'mail':return mail()
   case 'letter':return read(data.inbox.find(item=>item.id===id))
   case 'later':return pop.close()
   case 'hide':case 'report':return change(action,ref(story),action==='hide'?'전서를 숨겼어요.':'신고를 접수했어요.')
   case 'replies':return tag('인사 보내기',data.replies.map((n,i)=>b('reply',n,i,'wide soft')).join(''))
   case 'reply':return change('reply',{...ref(story),reply:id},'화답을 보냈어요.')
   case 'first':case 'watch':return send('watch',{...ref(story),first:action==='first'})
   case 'revenge':case 'retry':return send('recall',{id:story.id},r=>prepare(action,null,r.plan,r.style))
   case 'copy':edit=copy(d);return editor()
   case 'slot':{
    const i=edit.pos.indexOf(id)
    if(i===-1)return move(id)
    picked=i;return editor()
   }
   case 'commit':return submit()
   case 'arena':return send('arena',{},arena)
   case 'arenaMode':arenaMode=id;return arena()
   case 'arenaDefend':return arenaMode?lineup(null):prepare('arenaStation',null,arenaData.modes[0].defense)
   case 'arenaRival':{
    const rival=arenaData.modes[arenaMode].rivals.find(r=>r.id===id)
    return arenaMode?lineup(rival):prepare('arenaAttack',rival)
   }
   case 'arenaWatch':return send('arenaWatch',{mode:arenaMode,id})
   case 'duelCommit':{
    const team=[0,1,2].map(i=>pop.querySelector('#duel-'+i).value)
    if(new Set(team).size<3)return toast('서로 다른 장수 셋을 골라 주세요.')
    if(!foe)return send('arenaStation',{mode:1,version:arenaData.modes[1].version,plan:team},()=>{arena();toast('대장전 수비대를 등록했어요.')})
    return send('arenaAttack',{mode:1,target:foe.id,version:foe.version,plan:team,nonce:crypto.randomUUID()})
   }
  }
 }
 document.addEventListener('click',e=>{
  const el=e.target.closest('[data-w]')
  if(!el||busy||!el.closest('#campaign-root'))return
  if(['arenaWatch','duelCommit'].includes(el.dataset.w)&&soundEnabled())unlockAudio()
  act(el.dataset.w,+el.dataset.id)
 })
 return {open,draw,update,checkMail,active:()=>shown}
}
