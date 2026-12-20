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

// Draw in the arena's world coordinates so sparks stay on the target in portrait mode.
const clamp=x=>Math.max(0,Math.min(1,x))
export function flourish(ctx,style,from,to,t,scale=1){
 if(t<=0||t>=1)return
 const {type,color,seed,key}=style
 const tau=Math.PI*2,cos=Math.cos,sin=Math.sin
 const q=clamp(t*2),burst=clamp(2*t-1),fade=sin(t*Math.PI)
 const dir=from[0]>to[0]?-1:1
 const x=(from[0]-to[0])*dir/scale,y=(from[1]-to[1])/scale
 ctx.save()
 ctx.translate(...to);ctx.scale(dir*scale,scale)
 ctx.globalCompositeOperation='lighter'
 ctx.globalAlpha=Math.min(1,fade*2)
 function line(points,width,c){
  ctx.beginPath();ctx.moveTo(...points[0])
  for(let i=1;i<points.length;i++)ctx.lineTo(...points[i])
  ctx.lineWidth=width;ctx.strokeStyle=c;ctx.stroke()
 }
 function ring(r,c,w=1,start=0,len=tau){
  ctx.beginPath();ctx.arc(0,0,r,start,start+len);ctx.lineWidth=w;ctx.strokeStyle=c;ctx.stroke()
 }
 const glow=ctx.createRadialGradient(0,0,0,0,0,49)
 glow.addColorStop(0,color+'59');glow.addColorStop(.5,color+'21');glow.addColorStop(1,color+'00')
 ctx.fillStyle=glow;ctx.fillRect(-50,-50,100,100)
 ctx.globalCompositeOperation='source-over'
 if(['guard','bloom','seal'].includes(type)){
  const r=12+24*q+burst*5
  const sides=type==='guard'?6:type==='seal'?8:5
  ring(r,color,2);ring(r-4,'#fff4ad',.7)
  const points=[]
  for(let i=0;i<=sides;i++){
   const a=i*tau/sides+t*1.5+seed
   points.push([r*cos(a),r*sin(a)])
   line([[cos(a)*r,sin(a)*r],[cos(a)*(r+6),sin(a)*(r+6)]],2,color)
   if(type==='bloom'){const h=22-56*((t+i*.37)%1),b=25*cos(a);line([[b-3,h],[b+3,h]],2,color);line([[b,h-3],[b,h+3]],2,'#fff9c8')}
  }
  line(points,1.6,color)
  if(type==='guard')line([[-15,-12],[0,-17],[15,-12],[12,5],[0,17],[-12,5],[-15,-12]],3,'#ffdc76')
  if(key==='폐월참'){
   ring(17,'#fff1fe',5,-1.2+t,4.1)
   ring(19,'#b995ff',2,-1.2+t,4.1)
  }else if(key==='강시대법'){
   for(let i=-2;i<=2;i++){
    const h=35*fade+9*cos(i*3)
    line([[i*10,22],[i*9,4],[i*10+4*sin(i+t*8),-h]],3,'#b15aff')
    line([[i*9,10],[i*10,-h*.8]],1.2,'#7dffdc')
   }
  }else if(type==='seal')for(const s of [-1,1])line([[-18,18*s],[18,-18*s]],2,color)
 }else if(type==='bolt'){
  for(let j=-1;j<=1;j++){
   const bolt=[[0,0]]
   for(let i=1;i<12;i++)bolt.push([j*i*3+sin(seed+i*19+Math.floor(t*12))*10,-i*13])
   line(bolt,5,color+'55');line(bolt,1.4,'#efeaff')
  }
 }else if(type==='flame'){
  if(key==='봉황술')for(const s of [-1,1])for(let j=0;j<6;j++){
   const w=(56-4*j)*q,h=14+j*5-36*fade
   line([[0,9],[s*w*.48,h-15],[s*w,h-22+j]],4,'#ff6924')
   line([[0,8],[s*w*.48,h-17],[s*w,h-22+j]],1.5,'#ffed89')
  }
  for(let i=0;i<21;i++){
   const b=(i*19+seed)%53-26,h=12+(i*7%38)*fade
   const a=(i*.27+t*1.4)%1
   line([[b,17-a*h],[b+4,6-a*h],[b-2,-6-a*h]],6*(1-a),'#fd4615')
   line([[b,15-a*h],[b+3,6-a*h]],3*(1-a),'#ffb32d')
  }
 }else if(type==='rain'||type==='rush'){
  const count=type==='rush'?1:key==='쌍두혈'?2:key==='유성전'?7:key==='기원궁'?3:3+seed%3
  for(let i=0;i<count;i++){
   const u=clamp(q*1.25-i*.23/count),trail=clamp(u-.36)
   const coord=p=>type==='rush'?[x*(1-p),y*(1-p)]:[-(48+seed%40)*(1-p)+(i-(count-1)/2)*7,-118*(1-p)]
   const ray=[coord(trail),coord(u)]
   line(ray,8,color+'69');line(ray,2.5,'#fff5c0')
   if(key==='유성전')line(ray,1.6,'#ff7d32')
  }
 }else{
  const count=key==='비도선격'||key==='비도'?3:type==='cross'?2:type==='tide'?4:1
  for(let i=0;i<count;i++){
   ctx.save();ctx.rotate((seed%9-4)*.09+(type==='cross'?i*1.55:i*.28))
   if(key==='쾌연환')ctx.rotate(t*i*2)
   if(key==='옥룡참'||key==='참격'){
    for(let j=0;j<22;j++){
     const a=t*5-j*.12,r=36-j*.63
     line([[r*cos(a),r*sin(a)],[r*cos(a+.14),r*sin(a+.14)]],6-j*.22,j%2?'#1da889':'#89ffe0')
    }
   }
   const a=-3.35+3*t+i*.18,r=30+burst*20+i*3
   ctx.scale(1.55,.64);ctx.rotate(-.55)
   ring(r,color+'65',9,a,2.55);ring(r,color,4,a+.3,2.25);ring(r+2,'#fffbe4',1.6,a+.7,1.85)
   ctx.restore()
  }
 }
 if(t>=.5){
  ctx.globalCompositeOperation='lighter'
  ring(4+burst*49,color,2.6*(1-burst))
  for(let i=0;i<24;i++){
   const a=i*2.4+seed,r=4+Math.sqrt(burst)*(19+i*23%43)
   line([[cos(a)*r,sin(a)*r],[cos(a)*(r+9*(1-burst)),sin(a)*(r+9*(1-burst))]],i%3?1:2,i%4?color:'#fff8ce')
  }
 }
 ctx.restore()
}
