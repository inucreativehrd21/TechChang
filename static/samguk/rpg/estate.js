// Local campaign state. Each production clock keeps its fractional progress.
// Time spent full never becomes credit for later withdrawals.
export const kinds=['창병','방패병','궁병']
export const names=['창병영','방패병영','궁병영','농장','대전']
export const capacity=(e,i)=>i===3?[120,180,900,3000,7500,16000][e.level[3]-1]:36+12*e.level[4]+12*(e.level[i]-1)
export const period=(e,i)=>Math.floor((i===3?[4000,3000,2000,1750,1500,1250]:[5000,4000,3000,2700,2400,2100])[e.level[i]-1]*(100-(e.bonus?.[i===3?0:1]||0))/100)
export const settlements=['의병촌','마을','현성','군성','대도시','주성']
export function appoint(e,ids,G,now){
 grow(e,now)
 const old=e.clock.map((_,i)=>period(e,i))
 e.governors=ids
 e.bonus=ids.map(k=>k?Math.floor(G[k].pol/5):0)
 e.clock=e.clock.map((v,i)=>now-Math.floor((now-v)*period(e,i)/old[i]))
}
export function found(now){
 return {level:[1,1,1,1,1],stock:[36,36,36,30],clock:Array(4).fill(now),grain:120,plots:[0,1,2,3,4]}
}
export function grow(e,now){
 for(let i=0;i<4;i++){
  const max=capacity(e,i),ms=period(e,i)
  if(i<3&&e.returning){
   const back=Math.min(max-e.stock[i],e.returning[i])
   e.stock[i]+=back;e.returning[i]-=back
  }
  const made=Math.max(0,Math.floor((now-e.clock[i])/ms))
  e.stock[i]=Math.min(max,e.stock[i]+made)
  e.clock[i]=e.stock[i]===max?Math.max(e.clock[i],now):e.clock[i]+made*ms
 }
}
export function remaining(e,i,now){
 return e.stock[i]>=capacity(e,i)?0:Math.max(1,Math.ceil((e.clock[i]+period(e,i)-now)/1000))
}
export function harvest(e,now){
 grow(e,now)
 const n=e.stock[3]
 e.grain+=n;e.stock[3]=0
 return n
}
export const cost=(e,i)=>(i===4?100:60)*[1,2,12,45,120,0][e.level[i]-1]
export function upgrade(e,i,now){
 grow(e,now)
 const price=cost(e,i)
 if(e.level[i]>=6||price>e.grain)return false
 e.grain-=price
 const old=i===4?0:period(e,i)
 e.level[i]++
 if(old)e.clock[i]=now-Math.floor((now-e.clock[i])*period(e,i)/old)
 return true
}
export function need(roles){
 return kinds.map(type=>12*roles.slice(0,3).filter(r=>r===type).length)
}
export function shortage(e,roles){
 return need(roles).map((n,i)=>n>e.stock[i]?kinds[i]+' '+((n-e.stock[i])*100).toLocaleString('ko-KR')+'명':'').filter(Boolean)
}
export function settle(e,a,now,practice,support=false){
 if(a.report)return
 grow(e,now)
 const lost=[0,0,0],last=a.frames.at(-1).hp
 if(!practice&&shortage(e,a.roles).length)throw Error('Insufficient troops')
 for(let i=0;i<3;i++){
  const k=kinds.indexOf(a.roles[i])
  lost[k]+=12-Math.ceil(12*last[i]/a.frames[0].hp[i])
 }
 if(!practice&&!support)lost.forEach((n,i)=>e.stock[i]-=n)
 a.report={practice,lost,support}
}
// Barracks produce in parallel. A partially trained unit retains elapsed time.
export function waitFor(e,roles,now){
 return Math.max(...need(roles).map((n,i)=>{
  const gap=n-e.stock[i]
  return gap<=0?0:Math.ceil((e.clock[i]+gap*period(e,i)-now)/1000)
 }))
}
