import {standing} from './standing.js?v=1'

const groups={start:'첫 출정',daily:'7일 출석',road:'군주의 길',oath:'도원결의',festival:'개막 축제',weekly:'주간 활동'}
const passes={selectors:'4성 명장 선택권',unseen:'미보유 4성 확정권',brothers:'의형제 선택권'}
const names={scrolls:'현인초빙서',heroes:'영웅패',lessons:'무료 수련권',...passes}
const brothers=['liubei','guanyu','zhangfei']
const gift=rewards=>Object.entries(rewards).filter(([k])=>k!=='day').map(([k,n])=>
 k==='title'?'칭호 「'+n+'」':k==='banner'?'영지 깃발 「'+n+'」':names[k]+' '+n+(k==='heroes'?'개':'장')).join(' · ')

export function createRally({enterInn,G,d,btn,modal,pop,image,scene,submit,reduce,roleOf,skill,growth,muted}){
 let data,tab='start',batch
 const stars=Object.keys(G).filter(k=>G[k].tier===4&&!G[k].hidden)
 const inn=()=>btn('tab','객잔으로','객잔','wide soft')
 function live(k){
  return `<canvas width="166" height="166" data-live="${k}" aria-label="${G[k].name}"></canvas>`
 }
 async function animate(){
  const sprites=[...pop.querySelectorAll('[data-live]')]
  const engine=await scene
  await engine.prepareBattle(sprites.map(el=>G[el.dataset.live]),false)
  const start=performance.now()
  function frame(){
   if(!pop.open||!sprites[0]?.isConnected)return
   const t=(performance.now()-start)/1000
   for(const el of sprites){
    const k=el.dataset.live,source=engine.battleSprite(G[k])
    if(!source){el.outerHTML=image(k,false);continue}
    const c=el.getContext('2d')
    c.clearRect(0,0,166,166)
    c.drawImage(standing(source,k,t,reduce.matches?0:Math.max(0,1-t)),0,0)
   }
   if(!reduce.matches)setTimeout(frame,67)
  }
  frame()
 }
 function passButtons(){
  return Object.entries(passes).filter(([key])=>d[key]>0).map(([key,label])=>
   btn('passPick',label+' '+d[key]+'장 사용',key,'wide primary')).join('')
 }
 function page(next,receipt){
  data=next
  const rows=data.rows
  if(tab==='festival'&&data.launched&&!rows.some(row=>row.group==='festival'))tab='start'
  const daily=tab==='daily'
  const section=rows.filter(x=>x.group===tab)
  const any=data.attendance||rows.some(x=>x.ready)
  const info={
   start:'전역에서 처음 승리한 기록을 인정해요. 노식은 영입 횟수를 쓰지 않고 합류해요.',
   road:'이미 보유한 장수와 배운 스킬도 포함해요. 결투장은 승패와 관계없이 도전하면 돼요.',
   oath:(d.rally?.brother?G[d.rally.brother].name+' 장수와 함께 출전해요.':'1장을 마치면 유비·관우·장비 중 한 명을 골라요.')+' 연습 전투는 제외해요.',
   festival:'1월 1일~14일 · 한국 시간 기준이에요. 기간 안에 보상을 받아 주세요. 연습 전투는 제외해요.',
   weekly:data.week?.join(' ~ ')+' · 금요일 0시에 새 임무가 열려요. 활동 후 새로고침해 주세요.'
  }
  const locked=!daily&&!section.length
  const preview=tab==='oath'?brothers:['zhaoyun','guanyu','lubu']
  const sums={}
  for(const reward of Object.values(receipt||{}))for(const [key,n] of Object.entries(reward)){
   sums[key]=typeof n==='number'?(sums[key]||0)+n:n
  }
  const received=gift(sums)
  modal('천하영웅 대집결',`
   <section class="rally-hero"><div><small>첫 출정 · 출석 · 군주의 길</small>
    <h3>초빙서 최대 100장</h3><progress max="100" value="${data.total}"></progress>
    <b>${data.total} / 100장 수령</b></div><div>${preview.map(live).join('')}</div></section>
   ${!data.launched?'<p class="sub">지금 최대 60장 · 2027년 1월 1일 0시에 나머지 40장과 새해 이벤트가 열려요.</p>':''}
   ${receipt?'<p class="tip" role="status">'+(received?'받았어요 · '+received:'출석을 기록했어요. 1월 1일부터 예약한 초빙서를 받아요.')+'</p>':''}
   <div class="rally-actions">${btn('events','새로고침','','soft')}${btn('tab','객잔','객잔','soft')}
   ${any?btn('eventClaim','전체 받기','all','primary'):'<small>수령 완료</small>'}</div>
   ${passButtons()}
   <div class="rally-tabs">${Object.entries(groups).filter(([k])=>k!=='festival'||!data.launched||rows.some(r=>r.group===k)).map(([k,title])=>{
    const hot=k==='daily'?data.attendance:rows.some(r=>r.group===k&&r.ready)
    return btn('rallyTab',title+(hot?' <i aria-label="받을 수 있어요">●</i>':''),k,k===tab?'chosen':'')
   }).join('')}</div>
   ${daily?calendar():locked?'<p class="tip">2027년 1월 1일 0시부터 참여할 수 있어요. 한국 시간 기준이에요.</p>':
     '<p class="sub">'+info[tab]+'</p>'+section.map(row=>`<div class="rally-row"><div><b>${row.label}</b>
      <small>${gift(row.reward)}</small></div>${row.done?'<span>받음</span>':row.ready?btn('eventClaim','받기',row.key,'primary'):'<span>'+row.have+' / '+row.goal+'</span>'}</div>`).join('')}
   ${d.honors?.length?'<p class="tip">내 영지 · '+d.honors.join(' · ')+'</p>':''}`)
  pop.className='rally'
  animate()
 }
 function calendar(){
  return '<p class="sub">매일 자정에 갱신해요. 쉬었다가 이어 받을 수 있어요. 이전 환영 보상은 받은 수량만큼 빼고 지급해요.</p>'+
   data.gifts.map((g,i)=>`<div class="rally-row"><div><b>${i+1}일차</b><small>${gift(g)}${i===5&&!data.launched?' · 1월 1일부터 지급':''}</small></div>
    <span>${i<data.days?(i===5&&!data.launched?'예약':'출석 완료'):i===data.days&&data.attendance?'오늘':'예정'}</span></div>`).join('')+
   (data.attendance?btn('eventClaim',gift(data.due)?gift(data.due)+' 받기':'6일차 출석 예약','daily','primary wide'):'')
 }
 function pick(kind){
  if(kind==='unseen'){
   const left=stars.filter(k=>!d.owned.includes(k))
   modal(passes[kind],left.length?'<p>미보유 4성 '+left.length+'명 중 한 명을 같은 확률로 영입해요.</p>'+btn('confirmPass','확정권 1장 사용',kind,'wide primary'):'<p>모든 4성 명장을 보유했어요. 확정권은 남아 있어요.</p>')
   return
  }
  const list=kind==='brothers'?brothers:stars
  modal(passes[kind],'<p class="sub">장수를 누르면 능력과 일기토를 미리 볼 수 있어요. 보유 장수를 고르면 중복 카드와 도장을 받아요.</p><div class="rally-grid">'+
   list.map(k=>btn('passPreview',image(k)+'<b>'+G[k].name+'</b><small>'+(d.owned.includes(k)?'보유':'미보유')+'</small>',kind+','+k)).join('')+'</div>')
  pop.className='rally'
 }
 async function preview(value){
  const [kind,k]=value.split(','),g=G[k],replay=kind==='batch'
  modal(g.name+' · ★★★★',`<canvas class="rally-show" aria-label="${g.name} 일기토 시연"></canvas>
   <p class="tip">무력 ${g.war} · 지력 ${g.intl} · 통솔 ${g.lead} · 앞줄 ${roleOf(k,0)}</p>
   <div>${skill(k)}</div>`+(replay?btn('batchBack','영입 결과로','','wide soft'):
   `<p>${d.owned.includes(k)?'이미 보유해 중복 카드와 도장을 받아요.':'새 장수가 합류해요.'} 지정 영입 횟수는 유지돼요.</p>`+
   btn('confirmPass',g.name+' 영입 · '+passes[kind]+' 1장',value,'primary wide')+btn('passPick','다른 장수 보기',kind,'soft wide')))
  pop.className='rally'
  const field=pop.querySelector('.rally-show'),engine=await scene,pair=[g,G[k==='lubu'?'guanyu':'lubu']]
  await engine.prepareBattle(pair)
  const start=performance.now()
  function show(){
   if(!pop.open||!field.isConnected)return
   const t=(performance.now()-start)/1000
   engine.ride(field,pair,1+t,{src:0,at:2.05,heavy:true},reduce.matches)
   if(!reduce.matches&&t<1.8)requestAnimationFrame(show)
  }
  show()
 }
 function arrival(k,sound=true){
  const el=pop.querySelector('.reveal')
  el.querySelector('img').outerHTML=live(k)
  el.insertAdjacentHTML('beforeend','<div class="rally-art">'+skill(k)+'</div>')
  animate()
  if(sound&&!muted())scene.then(m=>{m.sample('sweep',.3);m.sample('impact2',.32,.94,reduce.matches?0:1.25)})
 }
 function tenButtons(){
  return (d.scrolls>=10?btn('drawTen','10회 영입 · 초빙서 10장','scroll','wide primary'):'')+
   (d.points>=1000?btn('drawTen','10회 영입 · 영입점 1,000점','','wide soft'):'')
 }
 function results(result=batch,sound=true){
  batch=result
  const rare=result.cards.find(x=>G[x.code].tier===4)
  modal('10회 영입 결과',(rare?`<div class="reveal rank4"><div class="seal">전설</div>${image(rare.code)}<h2>${G[rare.code].name}　★★★★</h2></div>`:'')+
   (result.bonus?'<p class="tip">노식이 별도로 합류했어요. 초빙서와 지정 횟수를 쓰지 않았어요.</p>':'')+
   '<div class="rally-grid">'+result.cards.map(({code:k,dup})=>{
    const g=growth(k)
    return btn('batchCard',image(k)+'<b>'+G[k].name+'</b><small>'+('★'.repeat(G[k].tier))+'</small><em>'+
     (!dup?'신규':g.cost>5?'최종 돌파':'중복 '+g.copies+'/'+g.cost)+'</em>',k,'grade'+G[k].tier)
   }).join('')+'</div><p class="sub">'+G[d.target].name+' 확정까지 최대 '+(30-d.count)+'회 · 중복 도장 +'+result.cards.filter(x=>x.dup).length+'</p>'+tenButtons()+inn())
  pop.className='rally'
  if(rare){
   arrival(rare.code,sound)
   if(sound)enterInn(pop.querySelector('.reveal'),4)
  }
 }
 function action(a,v){
  if(a==='rallyTab'){tab=v;page(data)}
  else if(a==='passPick')pick(v)
  else if(a==='passPreview')preview(v)
  else if(a==='confirmPass'){
   const [kind,k]=v.split(',')
   submit('passUse',[kind,k||null])
  }else if(a==='batchBack')results(batch,false)
  else if(a==='batchCard'){
   modal(G[v].name,`<div class="reveal rank${G[v].tier}">${live(v)}<h2>${G[v].name}　${'★'.repeat(G[v].tier)}</h2><p>${G[v].note}</p></div>`+
    (G[v].tier===4?btn('passPreview','능력과 일기토 보기','batch,'+v,'wide soft'):'')+
    btn('detail','편성에 넣기',v,'wide primary')+btn('batchBack','영입 결과로','','wide soft'))
   animate()
  }else return false
  return true
 }
 return {page,action,passButtons,tenButtons,results,arrival}
}
