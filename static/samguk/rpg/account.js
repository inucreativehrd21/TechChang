// Server state is authoritative. Serialize edits to keep one revision per choice.
export async function connect(url,d){
 let total=0,cities=[],revision,ready,offset=0,previous,chain=Promise.resolve(),stale=false,fort
 const plan=()=>({team:d.team,stage:d.stage,t:d.t,pos:d.pos,aim:d.aim,
  captain:d.team.includes(d.captain)?d.captain:null,target:d.target,plots:d.estate.plots})
 async function send(op,value,snapshot){
  if(stale)throw Error('최신 기록을 다시 불러와 주세요.')
  const response=await fetch(url,{
   method:'POST',credentials:'same-origin',cache:'no-store',keepalive:op==='plan',
   headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('#campaign-root [name=csrfmiddlewaretoken]').value},
   body:JSON.stringify({op,revision,value,plan:snapshot})
  })
  if(response.redirected||!response.headers.get('content-type')?.includes('application/json'))throw Error('로그인을 다시 확인해 주세요.')
  const data=await response.json()
  if(['eventClaim','passUse','drawTen'].includes(op)&&response.status===400)throw Object.assign(Error(data.error),{rally:true})
  if(op==='feedback'&&[400,429].includes(response.status))throw Object.assign(Error(data.error),{feedback:true})
   if(op==='side'&&response.status===400)throw Object.assign(Error(data.error),{side:true})
   if(op==='world'&&response.status===400)throw Object.assign(Error(data.error),{world:true})
  if(!response.ok)throw Error(data.error||'새로고침해 주세요.')
  revision=data.revision
  offset=data.now-Date.now()
  ready=data.ready
  if(data.result.fort)fort=data.result.fort
  if(data.result.total!==undefined)total=data.result.total
  if(data.result.cities)cities=data.result.cities
  if(op!=='plan'){
   Object.assign(d,data.state)
   previous=JSON.stringify(plan())
  }
  return data.result
 }
 function issue(op,value){
  const snapshot=op==='sync'?undefined:JSON.parse(JSON.stringify(plan()))
  const next=chain.then(()=>send(op,value,snapshot))
  chain=next.catch(error=>{
   if(stale||error.world||error.feedback||error.rally||error.side)return
   stale=true
   const pop=document.querySelector('#pop')
   pop.className=''
   pop.innerHTML='<h2>저장 상태 확인</h2><p></p><button class="primary wide">기록 다시 불러오기</button>'
   pop.querySelector('p').textContent=error.message+' 요청을 중복 처리하지 않도록 기록을 다시 불러와요.'
   pop.querySelector('button').onclick=()=>location.reload()
   if(!pop.open)pop.showModal()
  })
  return next
 }
 await issue('sync')
 return {
  issue,fort:()=>fort,total:()=>total,cities:()=>cities,now:()=>Date.now()+offset,ready:()=>ready,
  save(){
   const next=JSON.stringify(plan())
   if(previous===next)return
   previous=next
   issue('plan').catch(()=>{})
  }
 }
}
