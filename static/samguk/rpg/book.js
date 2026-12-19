// Original lines written for the collection screen.
const legends={
 caocao:['난세의 주인','내게 인재를 데려오게. 가문은 묻지 않겠네.'],
 simayi:['긴 기다림','바둑판 위에서 가장 어려운 수는 한 수 쉬는 것이지.'],
 zhangliao:['합비의 울림','내가 먼저 문을 나서겠소. 뒤에 남은 이들의 이름도 기록해 주시오.'],
 guojia:['먼 길의 벗','천 리 길이라도 주공과 이야기하며 걸으면 짧겠지요.'],
 xunyu:['왕좌의 재목','조정의 등불은 누군가 지켜야 합니다.'],
 liubei:['백성의 곁','길이 멀면 어떻겠나. 모두 함께 도착하면 그만이지.'],
 guanyu:['긴 수염의 맹세','옛 은혜를 잊는다면 오늘의 약속도 가벼워지는 법이오.'],
 zhangfei:['장판교의 우레','내 목소리가 들리는 동안은 형님도 안심하실 거요.'],
 zhaoyun:['백마의 귀환','돌아오겠다고 했습니다. 이제 약속을 지켰군요.'],
 zhugeliang:['초당의 별빛','등불을 더 밝혀 주십시오. 아직 읽지 못한 상소가 남았습니다.'],
 machao:['서량의 비단','비단보다 더 그리운 것은 서량의 모래바람이오.'],
 huangzhong:['늦게 핀 공훈','세월이 지난 만큼 더 멀리 보는 눈을 얻었소.'],
 sunjian:['강동의 호랑이','고향의 젊은이들이 나를 믿고 이곳까지 왔네.'],
 sunce:['강동의 새벽','강을 건너면 우리 손으로 새 고향을 만들자꾸나.'],
 sunquan:['장강의 주인','형님이 내게 남긴 것은 강동의 사람들이다.'],
 zhouyu:['강 위의 가락','강바람이 고요하니 멀리서 틀린 음 하나도 들리는군.'],
 luxun:['서생의 기개','나이가 궁금하시면 일이 끝난 뒤에 말씀드리지요.'],
 lubu:['적토의 그림자','세상이 나를 뭐라 부르든 너는 내 발걸음을 알아듣는구나.'],
 yuanshao:['사세삼공','가문의 이름만으로 천하를 품을 수 있을까.']
}
const chapters=[]
const loads=new Map()
async function loadChapter(n){
 if(!loads.has(n)){
  const url=new URL('./story/ch'+String(n+1).padStart(2,'0')+'.json?v=20261219b',import.meta.url)
  loads.set(n,fetch(url).then(r=>{
   if(!r.ok)throw Error()
   return r.json()
  }).then(data=>{
   data.episodes.forEach((e,i)=>{chapters[n*10+i]=[e.title,e.setting,e.narration,e.before,e.win,e.loss]})
  }).catch(error=>{loads.delete(n);throw error}))
 }
 return loads.get(n)
}

export function createBook({cfg,G,T,S,d,pop,art,btn,save,roleOf,abilityHelp,meta,bonds=[],missions=[]}){
 const {groups,tiers,eras,skills,duplicates}=meta
 const ids=Object.keys(G).sort((a,b)=>G[a].no-G[b].no)
 if(ids.length!==meta.codes.length||ids.some((k,i)=>k!==meta.codes[i]))console.warn('도감 목록과 장수 데이터가 달라요.')
 const hints={}
 for(const quest of Object.values(cfg.quests))for(const k of quest.codes)hints[k]=quest.steps[0].text
 const f={q:'',state:'all',group:'',tier:'',spec:'',role:'',era:''}
 const el=s=>pop.querySelector(s)
 const number=k=>String(G[k].no).padStart(3,'0')
 const owned=k=>d.owned.includes(k)
 const appeared=k=>d.scenes.some(key=>{const [i,p]=key.split('-');return chapters[i]?.[p]?.some(([code])=>code===k)})
 const state=k=>owned(k)?'got':G[k].hidden?'locked':d.seen.includes(k)||appeared(k)?'met':'locked'
 const names={got:'등용',met:'발견',locked:'미발견'}
 const known=k=>state(k)!=='locked'
 const label=k=>groups[G[k].group]+' · '+G[k].hanja
 const entry=k=>[label(k),tiers[G[k].tier],eras[G[k].era],skills[G[k].skill],roleOf(k,0)+' / 궁병'].join('　')
 let scroll=0
 d.seen??=[]
 d.scenes??=[]
 if(!d.recruits){
  d.recruits={}
  for(const k of d.history)d.recruits[k]=(d.recruits[k]||0)+1
  d.partialHistory=d.history.length===20
 }
 for(const k of d.owned)d.recruits[k]??=1
 for(const k of ids)if(duplicates.includes(G[k].name))G[k].name+='·'+groups[G[k].group]
 function meet(...keys){
  for(const k of keys)if(k&&G[k]&&!k.startsWith("npc_")&&!d.seen.includes(k))d.seen.push(k)
 }
 function record(a){
  if(a.side||a.raid!==undefined)return
  meet(...a.ids)
  for(const n of [3,a.win?4:5]){
   const key=a.stage+'-'+n
   if(!d.scenes.includes(key))d.scenes.push(key)
  }
 }
 for(const a of [...d.logs,d.boss,d.finale])if(a)record(a)
 for(let i=0;i<Math.min(d.level,S.length);i++)record({ids:S[i][1],stage:i,win:true})
 function open(mode,html){
  pop.className=mode
  pop.setAttribute('aria-label',mode==='chronicle'?'전장 이야기':'장수 도감')
  pop.innerHTML=html
  if(!pop.open)pop.showModal()
  pop.scrollTop=0
  el('button')?.focus({preventScroll:true})
 }
 const action=(a,label,cls='')=>'<button class="'+cls+'" data-book="'+a+'">'+label+'</button>'
 async function story(i,part,done){
  open('chronicle','<p role="status">이야기를 불러오고 있어요.</p>'+btn('close','닫기'))
  const loading=el('p')
  try{await loadChapter(Math.floor(i/10))}
  catch{
   if(pop.open&&loading.isConnected){
    open('chronicle','<p>이야기를 불러오지 못했어요.</p>'+action('retry','다시 시도')+btn('close','닫기'))
    el('[data-book=retry]').onclick=()=>story(i,part,done)
   }
   return
  }
  if(!pop.open||!loading.isConnected)return
  const chapter=chapters[i],lines=chapter[part]
  let index=0
  function page(){
   const [k,line,aside]=lines[index],last=index===lines.length-1
   meet(k);save()
   open('chronicle',`
    <div class="chapter-top"><b>${cfg.chapters[Math.floor(i/10)]}　${Math.floor(i/10)+1}-${i%10+1}　${['전투 전','승전','패전'][part-3]}</b>
    ${action('finish',done?(part===3?'바로 출전':'건너뛰기'):'목록')}</div>
    <div class="scene-main">
     <figure><img src="${art(k)}" alt="${G[k].name}"></figure>
     <div class="scene-copy">
      <small>${chapter[1]}</small><h2>${chapter[0]}</h2>
      <p>${chapter[2]}</p>${done&&part===3?'<small>사건·편성 각색 · 창작 대사</small>':''}
      ${part===3&&missions[i]?'<small>목표　'+missions[i][2]+'</small>':''}
      <div class="speaker">${G[k].name} <span>${G[k].hanja} ${aside||''}</span></div>
      <blockquote>${line}</blockquote>
     </div>
    </div>
    <div class="scene-actions">${done&&part===3?btn('close','편성으로'):'<small>사건·편성 각색 · 창작 대사</small>'}
    ${index?action('prev','이전'):''}
    ${action('next',last?(done?(part===3?'출전':'결과 보기'):'목록'):'다음　'+(index+1)+'/'+lines.length,'primary')}</div>`)
   const end=()=>{if(done){pop.close();done()}else archive()}
   el('[data-book=finish]').onclick=end
   if(index)el('[data-book=prev]').onclick=()=>{index--;page()}
   const next=el('[data-book=next]')
   next.onclick=()=>{if(last)end();else{index++;page()}}
   next.focus({preventScroll:true})
  }
  page()
 }
 const readyBond=([,keys],i)=>!d.bonds?.includes(i)&&keys.every(owned)
 function header(mode){
  const available=bonds.filter(readyBond).length
  return '<div class="rowline"><h2>장수 도감</h2>'+btn('close','닫기')+'</div><div class="booknav">'+
   action('list','수집 현황',mode==='list'?'chosen':'')+action('bonds',available?'인연 보상 '+available:'인연',mode==='bonds'?'chosen':'')+action('archive','전장 이야기',mode==='archive'?'chosen':'')+'</div>'
 }
 function tabs(){
  el('[data-book=list]').onclick=()=>catalog()
  el('[data-book=archive]').onclick=archive
  el('[data-book=bonds]').onclick=relations
 }
 function relations(){
  open('book',header('bonds')+'<p class="sub">장수를 모두 등용하면 인연마다 영입점을 한 번 받아요.</p>'+
   bonds.map((bond,i)=>({bond,i,ready:readyBond(bond,i)})).sort((a,b)=>Number(b.ready)-Number(a.ready)).map(({bond:[name,keys,reward],i})=>{
    const count=keys.filter(owned).length,done=d.bonds?.includes(i)
    return '<section class="bond"><h3>'+name+'　'+count+' / '+keys.length+'</h3><div>'+
     keys.map(k=>'<figure class="'+(owned(k)?'':'absent')+'"><img alt="" src="'+art(k)+'"><figcaption>'+G[k].name+'</figcaption></figure>').join('')+
     '</div>'+(done?'<strong>영입점 '+reward+'점 지급 완료</strong>':count===keys.length?btn('bond','영입점 '+reward+'점 받기',i,'wide primary'):'<small>완성 보상　영입점 '+reward+'점</small>')+'</section>'
   }).join(''))
  tabs()
 }
 function archive(){
  open('book',header('archive')+'<p class="sub">출전한 전투의 이야기를 다시 읽을 수 있어요. 전투 편성은 게임에 맞춰 각색했어요.</p>'+
   cfg.chapters.slice(0,cfg.chapterLimit).map((title,n)=>
    '<details class="story-list" '+(n===Math.floor(d.stage/10)?'open':'')+'><summary>'+(n+1)+'장　'+title+'</summary>'+
    S.slice(n*10,n*10+10).map(([name],j)=>{
     const i=n*10+j
     const links=[3,4,5].map(p=>d.scenes.includes(i+'-'+p)?action(i+'-'+p,['전투 전','승전','패전'][p-3],'soft'):'').join('')
     return '<section class="archive-row"><b>'+(j+1)+'　'+name+'</b><div>'+(links||'미개방')+'</div></section>'
    }).join('')+'</details>').join(''))
  tabs()
  for(const b of pop.querySelectorAll('.archive-row button'))b.onclick=()=>story(...b.dataset.book.split('-').map(Number))
 }
 const select=(key,title,options)=>`<select data-filter="${key}" aria-label="${title}"><option value="">${title}</option>${Object.entries(options).map(([val,text])=>`<option value="${val}" ${f[key]===val?'selected':''}>${text}</option>`).join('')}</select>`
 function catalog(restore=false){
  const counts={all:ids.length}
  for(const status in names)counts[status]=ids.filter(k=>state(k)===status).length
  const ratio=(100*counts.got/ids.length).toFixed(1)
  const groupsWithCount=Object.fromEntries(Object.entries(groups).map(([value,name])=>{
    const sub=ids.filter(k=>G[k].group===value)
    return [value,name+' '+sub.filter(owned).length+'/'+sub.length]
  }))
  open('book',header('list')+`
   <div class="book-meter"><div><b>${counts.got} / ${ids.length}명 등용</b><strong>${ratio}%</strong></div>
    <progress max="${ids.length}" value="${counts.got}" aria-label="등용률"></progress>
    <div class="factions">${Object.entries(groupsWithCount).map(([v,n])=>action(v,n,f.group===v?'chosen':'')).join('')}</div>
   </div>
   <div class="honor-count">${[3,4].map(t=>tiers[t]+' '+ids.filter(k=>G[k].tier===t&&owned(k)).length+'/'+ids.filter(k=>G[k].tier===t).length).join('　·　')}　영지 대표 ${d.display?G[d.display].name:'미지정'}</div>
   <div class="book-status">${Object.entries({all:'전체',...names}).map(([v,n])=>action(v,n+' '+counts[v],f.state===v?'chosen':'')).join('')}</div>
   <div class="lookup book-search"><input type="search" placeholder="발견한 이름 · 한자 · 번호" aria-label="장수 검색">${action('reset','초기화','soft')}</div>
   <details class="book-filters"><summary>상세 필터</summary><div class="lookup">
   ${select('tier','등급',tiers)}${select('spec','특화',T)}
   ${select('role','앞줄 병종',{'창병':'창병','궁병':'궁병','방패병':'방패병'})}${select('era','시대',eras)}
   </div></details>
   <div class="found-count" aria-live="polite"></div><div class="book-grid"></div>`)
  tabs()
  function refresh(){
   const q=f.q.trim().toLowerCase()
   const matches=ids.filter(k=>{
    const g=G[k]
    return (f.state==='all'||state(k)===f.state)&&(!f.group||g.group===f.group)&&
     (!f.tier||g.tier===+f.tier)&&(!f.spec||g.spec===+f.spec)&&(!f.role||roleOf(k,0)===f.role)&&
     (!f.era||g.era===f.era)&&(!q||number(k).includes(q)||known(k)&&(g.name+g.hanja).includes(q))
   }).sort((a,b)=>Number(owned(b))-Number(owned(a))||Number(known(b))-Number(known(a)))
   const count=[f.tier,f.spec,f.role,f.era].filter(Boolean).length
   el('.book-filters summary').textContent=count?'상세 필터 · '+count+'개 적용 중':'상세 필터 · 등급, 특화, 병종, 시대'
   el('.found-count').textContent=matches.length+'명 · 등용하면 능력치와 열전이 열려요.'
   el('.book-grid').innerHTML=matches.map(k=>{
    const g=G[k],s=state(k)
    return `<button class="officer-card ${s} ${s==='got'?'grade'+g.tier:''}" data-id="${k}" ${s==='locked'?'disabled':''}><img loading="lazy" alt="" src="${art(known(k)||g.hidden?k:null,true)}">
      <small>${groups[g.group]} · ${number(k)}</small><b>${known(k)?g.name:'???'}</b><span>${'★'.repeat(g.tier)}</span><small>${g.hidden&&!owned(k)?hints[k]:names[s]}</small></button>`
   }).join('')||'<p>조건에 맞는 장수가 없어요.</p>'
  }
  el('input').value=f.q
  el('input').oninput=e=>{f.q=e.target.value;refresh()}
  for(const s of pop.querySelectorAll('[data-filter]'))s.onchange=()=>{f[s.dataset.filter]=s.value;refresh()}
  for(const b of pop.querySelectorAll('.book-status button'))b.onclick=()=>{f.state=b.dataset.book;catalog()}
  for(const b of pop.querySelectorAll('.factions button'))b.onclick=()=>{f.group=f.group===b.dataset.book?'':b.dataset.book;catalog()}
  el('[data-book=reset]').onclick=()=>{for(const k of Object.keys(f))f[k]='';f.state='all';catalog()}
  el('.book-grid').onclick=e=>{
   const k=e.target.closest('[data-id]')?.dataset.id
   if(!k||!known(k))return
   scroll=pop.scrollTop
   const g=G[k]
   const highest=Math.max(g.lead,g.war,g.intl,g.pol)
   const seal=['통솔','무력','지력','정치'][[g.lead,g.war,g.intl,g.pol].indexOf(highest)]
   const special=g.tier===4?legends[k]:null
   open('book-record',`<div class="rowline">${action('return','‹ 도감')}${btn('close','닫기')}</div>
    <div class="bio"><img src="${art(k)}" alt="${g.name}"><div><small>No.${number(k)} · ${names[state(k)]}</small>
    <h2>${g.name}</h2>${label(k)}<br>${tiers[g.tier]} · ${'★'.repeat(g.tier)}<br>${eras[g.era]}</div></div>
    ${owned(k)?`<p class="tip">${skills[g.skill]} · ${T[g.spec]} 특화<br>앞줄 ${roleOf(k,0)}　후열 궁병</p>
    <p>${abilityHelp(g)}</p>
    <p>${g.note}</p><small>${g.source} · 등용 ${d.recruits[k]}회 · 돌파 ${d.ranks?.[k]||0}단계${d.partialHistory?' 이상':''}</small>
    ${g.tier>=3?`<div class="honor grade${g.tier}"><b>${special?'전설 · '+special[0]:'영웅 인장 · '+seal+' '+highest}</b>
     ${special?'<p>“'+special[1]+'”</p><small>수집 특전 · 창작 대사</small>':'<p>'+g.hanja+' · '+skills[g.skill]+'의 인장을 얻었어요.</p>'}
     ${btn('showcase',d.display===k?'영지 대표 해제':'영지 대표로 전시',d.display===k?'':k,'wide soft')}</div>`:''}
    ${btn('detail','한계돌파 · 편성에 넣기',k,'primary wide')}`:'<p class="tip">객잔에서 등용하면 능력치와 열전이 열려요.</p>'+btn('tab','객잔으로','객잔','primary wide')}
    ${g.art.startsWith('_common')?'<p class="sub">장수별 픽셀 초상</p>':''}`)
   el('[data-book=return]').onclick=()=>catalog(true)
  }
  refresh()
  if(restore)pop.scrollTop=scroll
 }
 return {story,catalog,record,entry,meet,relations}
}
