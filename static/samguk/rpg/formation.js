import {strength} from './soldiers.js?v=6'

// Round the displayed troops on either side of each hit, never the damage itself.
// Keep the saved report untouched so a replay can start or seek at any round.
export function troopFrames(frames){
 const maximum=frames[0].hp
 return frames.map((frame,i)=>{
  if(!i)return frame
  const hp=frames[i-1].hp.slice()
  const hits=frame.hits.map(hit=>{
   const j=hit.dst,before=hp[j]
   hp[j]=Math.max(0,before-hit.damage)
   const fallen=100*(strength(before,maximum[j])-strength(hp[j],maximum[j]))
   return {...hit,fallen}
  })
  return {...frame,hits}
 })
}

const abilities=[['lead','통솔'],['war','무력'],['intl','지력'],['pol','정치']]
const startingPositions=[0,2,4]

export function roleOf(officer,position){
 return position>=3||officer.skill==='archery'?'궁병':officer.spec===2?'방패병':'창병'
}

export function replayRoles(record,roster){
 return record.ids.map((code,i)=>{
  if(!code)return null
  const stored=record.roles?.[i]
  if(stored)return stored
  const g=roster[code],ranged=record.ranged?.[i]
  if(ranged!==undefined)return ranged?'궁병':g.spec===2?'방패병':'창병'
  return roleOf(g,record.layout?.[i]??startingPositions[i%3])
 })
}

export function abilityLine(officer){
 return `<span class="plan-abilities">${abilities.map(([key,label])=>`<span>${label} <b>${officer[key]}</b></span>`).join('')}</span>`
}

export function comparison(roster,owned,plan,position){
 const {team,pos}=plan
 const inOrder=[...team,...owned.filter(code=>!team.includes(code))]
 const highest=abilities.map(([key])=>Math.max(...inOrder.map(code=>roster[code][key])))
 return `<table class="plan-compare">
 <caption>${position<3?'앞줄':'후열'}에 배치할 때의 병과예요. 능력치별 최고값을 강조했어요.</caption>
 <thead><tr><th scope="col">장수</th><th scope="col">병과</th>${abilities.map(([,label])=>`<th scope="col">${label}</th>`).join('')}</tr></thead>
 <tbody>${inOrder.map(code=>{
  const g=roster[code]
  const slot=team.indexOf(code),projected=roleOf(g,position)
  const current=slot<0?null:roleOf(g,pos[slot])
  return `<tr><th scope="row">${g.name}<small>${current?'편성 중':'대기'}</small></th><td>${projected}${current&&current!==projected?`<small>현재 ${current}</small>`:''}</td>${abilities.map(([key],i)=>`<td>${g[key]===highest[i]?`<strong>${g[key]}<span class="visually-hidden"> (최고)</span></strong>`:g[key]}</td>`).join('')}</tr>`
 }).join('')}</tbody></table>`
}
