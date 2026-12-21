import {strength} from './soldiers.js?v=11'

// Round the displayed troops on either side of each hit, never the damage itself.
// Keep the saved report untouched so a replay can start or seek at any round.
export function troopFrames(frames,version){
 const maximum=frames[0].hp
 return frames.map((frame,i)=>{
  if(!i)return frame
  const hp=frames[i-1].hp.slice()
  const hits=frame.hits.map(hit=>{
   const j=hit.dst,before=hp[j]
   hp[j]=Math.max(0,before-hit.damage)
   const fallen=version>=8?before-hp[j]:100*(strength(before,maximum[j])-strength(hp[j],maximum[j]))
   return {...hit,fallen}
  })
  return {...frame,hits}
 })
}

const abilities=[['lead','통솔'],['war','무력'],['intl','지력'],['pol','정치']]
// 원정 전투 규칙(samguk_campaign_battle.py)과 같은 내용이어야 해요.
const abilityTips=JSON.parse(document.querySelector('#game')?.textContent||'{}').engine>=8?{
 lead:'통솔 1마다 병력이 5명 늘고 지휘 배율과 방어력, 반격 피해가 올라요.',
 war:'무력이 높으면 창병과 방패병 공격이 강해지고 돌파 첫 합 피해도 늘어요.',
 intl:'궁병과 교란 공격을 강화하고 지력 차에 따라 적 방어를 최대 절반까지 무시해요.',
 pol:'방어력이 오르고 병력이 줄어도 공격력을 더 잘 유지해요. 태수의 생산 속도도 높여요.'
}:{
 lead:'부대 내구가 100 + 통솔이에요. 영지전 선공(통솔+지력)과 지원 장수 피해 감소에도 쓰여요.',
 war:'공격 피해가 무력 4마다 1 올라요. 일기토 대표 장수를 고를 때도 봐요.',
 intl:'공격 피해가 지력 10마다 1 오르고, 20마다 적의 방어를 1 무시해요.',
 pol:'받는 피해를 정치 25마다 1 줄여요. 태수로 두면 영지 생산 시간이 정치 5마다 1% 줄어요.'
}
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

// 버튼 안에 넣지 않는 상세 화면용: 능력치마다 ? 설명을 붙여요.
export function abilityHelp(officer){
 return `<span class="plan-abilities stat-help">${abilities.map(([key,label])=>`<span>${label} <b>${officer[key]}</b><button type="button" class="stat-tip" data-tip="${abilityTips[key]}" aria-label="${label} 설명: ${abilityTips[key]}">?</button></span>`).join('')}</span>`
}

export function abilityLine(officer){
 return `<span class="plan-abilities">${abilities.map(([key,label])=>`<span>${label} <b>${officer[key]}</b></span>`).join('')}</span>`
}

export function specialtySelect(tactics,spec,id){
 return `<select id="${id}" aria-label="장수 특화 필터">${['특화 전체',...tactics].map((name,i)=>
  `<option value="${i-1}" ${spec===i-1?'selected':''}>${name}</option>`).join('')}</select>`
}
export function bySpecialty(roster,owned,spec){
 return spec<0?owned:owned.filter(k=>roster[k].spec===spec)
}
export function comparison(roster,owned,plan,position){
 const {team,pos}=plan
 if(!owned.length)return '<p class="tip">해당 특화의 보유 장수가 없어요.</p>'
 const inOrder=[...team.filter(code=>owned.includes(code)),...owned.filter(code=>!team.includes(code))]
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
