// Replay-time cues. Do not roll chances or change the saved combat record.
const themes=[
 ['flame','#ff6934','화공 연소 고육 역화 풍화 봉황술'],
 ['bolt','#b789ff','낙뢰 이간 포효 파진 공성 마비산 파편'],
 ['tide','#38caff','파도 급류 반전 배수 해위 강탈 퇴로'],
 ['guard','#ffcf55','성벽 보급 요새 방진 제방 호위 가성 성수 장계 목우 방호술'],
 ['bloom','#43edaf','의형 구출 동맹 정화타 군기 천거 예고 진대 율령 신탁 합동 불굴 경기공'],
 ['seal','#ee83ff','후열봉쇄 양면책 복제 함정 팔진 매복 함진 직언 포박 반사 부적 잠입 폐월참 강시대법'],
 ['rain','#83dcff','사수응징 원격돌파 저격 쌍시 교차사격 학익 차단 기원궁 쌍두혈 유성전'],
 ['rush','#ff9945','지휘관돌격 반대진 대표복수 후열침투 북벌 측습 대표협공 선봉 철기 대표격 추격 매복타 양주 정복 돌격 일격참'],
 ['cross','#ff557b','쌍극 포위 군율 연환 연격 무쌍 비도 이도 차륜 혼전참 쾌연환 비도선격'],
 ['edge','#49edd9','참격 관통 양도 결단 단병 결전 옥룡참 기본 분전 결정타']
]
const crests={
 flame:'M32 4Q49 22 42 31L51 23Q64 48 34 59Q47 44 32 33Q31 45 26 41L23 36Q18 46 28 59Q3 52 10 29L17 35Q16 24 32 4Z',
 bolt:'M34 3L9 36H27L20 61L55 23H35L45 3Z',
 tide:'M3 43Q16 44 25 25Q38 1 56 21Q39 16 38 35Q42 50 60 42Q44 62 22 48L11 53M17 25Q28 4 47 10M8 34L14 29',
 guard:'M32 5L55 14L52 39L32 59L12 39L9 14ZM32 13L47 19L45 36L32 49L19 36L17 19ZM32 13V49M17 26H47',
 bloom:'M32 55Q8 54 5 28Q26 28 32 55Q58 54 59 28Q38 28 32 55ZM19 30Q19 16 32 5Q45 16 45 30M32 22V46',
 seal:'M32 4L60 32L32 60L4 32ZM14 14H50V50H14ZM32 20L44 32L32 44L20 32Z',
 rain:'M8 53L52 9L48 22M52 9L39 13M21 9Q53 13 55 45L21 9ZM10 39L18 43L22 53',
 rush:'M5 17L24 32L5 47L36 32ZM25 8L44 32L25 56L59 32Z',
 cross:'M8 8L19 12L49 45L45 49L12 19ZM37 52L52 37M47 47L56 56M8 56L17 47M12 37L27 52M14 45L25 34M19 49L30 39M34 25L45 12L56 8L52 19L39 30',
 edge:'M55 5Q39 18 19 38L26 45Q50 23 55 5ZM11 34L30 53M22 42L8 56M6 53L11 58'
}
const catalog=new Map()
for(const [type,color,names] of themes)for(const key of names.split(' '))catalog.set(key,{type,color})
export function signature(pattern,name){
 const key=(pattern||name).split(' ')[0]
 const theme=catalog.get(key)||catalog.get('분전')
 let seed=17
 for(const c of key+name)seed=(seed*31+c.charCodeAt(0))%997
 return {...theme,key,seed,crest:crests[theme.type]}
}
// Reserve time for a skill to land before another cut-in can cover the impact.
const starts=new WeakMap()
export function hitStart(i,hits){
 if(!starts.has(hits)){
  const slots=Math.max(1,hits.length-1)
  const skills=hits.slice(0,-1).filter(h=>h.skill).length
  const extra=Math.min(.155,.45/Math.max(1,skills))
  const step=(.63-skills*extra)/slots
  let t=.12
  starts.set(hits,hits.map(h=>{
   const at=t
   t+=step+(h.skill?extra:0)
   return at
  }))
 }
 return starts.get(hits)[i]
}
function track(length,cues){
 let duration=length
 for(const c of cues){
  c.begin=c.at+duration-length
  duration+=c.span
 }
 return {length,duration,cues}
}
export function choreography(a){
 const rounds=a.frames.map(f=>{
  const cues=[]
  if(a.version===9)f.hits?.forEach((h,i)=>{
   if(h.skill)cues.push({at:3050*hitStart(i,f.hits),span:970,slot:h.src,title:h.skill,style:signature(h.pattern,h.skill)})
  })
  return track(3050,cues)
 })
 const d=a.duel
 if(d?.health){
  const cues=[],revived=new Set()
  const add=(side,title,at,contact,defense=false)=>{
   cues.push({slot:d.pair[side],side,title,at,contact,defense,span:at<1000?800:720,style:signature('',title)})
  }
  for(const [side,name] of d.opening||[])add(side,name,470,850)
  d.exchanges.forEach((row,i)=>{
   const at=1200+i*1350+115,contact=at+245
   const seen=new Set()
   for(const h of row.strikes||[])for(const name of h.tags){
    const defense=name==='방호술'||name==='경기공'
    const side=defense?1-h.src:h.src
    if(!seen.has(side+name))add(side,name,at,contact,defense)
    seen.add(side+name)
   }
   // 강시대법 has no strike tag. Show only the first survival at zero HP.
   for(const s of [0,1])if(row.health[s]===0&&d.gear[s]==='강시대법'&&!revived.has(s)&&
    !row.strikes.some(h=>h.src!==s&&h.fall)&&!d.opening?.some(([caster,k])=>caster!==s&&k==='폐월참')){
    revived.add(s)
    add(s,'강시대법',contact+210,contact+350,true)
   }
   if(i===d.exchanges.length-1&&d.winner!==null&&!seen.size&&!cues.some(c=>c.at>=at))
    add(d.winner,'결정타',at,contact)
  })
  rounds[-1]=track(2850+1350*d.exchanges.length,cues)
 }
 return rounds
}
export function position(track,p){
 const t=p*track.duration
 let time=t
 for(const cue of track.cues){
  if(t<cue.begin)break
  if(t<cue.begin+cue.span)return {phase:cue.at/track.length,cue,progress:(t-cue.begin)/cue.span}
  time-=cue.span
 }
 return {phase:time/track.length}
}

