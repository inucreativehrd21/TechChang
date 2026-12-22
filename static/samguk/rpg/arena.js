import {prepareMounts,mount,ridingBoot,weaponArt,fanUser} from './mounts.js?v=1'
import {standing} from './standing.js?v=1'
import {fighters} from './fighters.js?v=1'
import {pose,articulated} from './duel-rig.js?v=4'
import {champion,horseman,championsReady,illustration,prepareOfficer} from './champions.js?v=3'
export {championsReady,prepareOfficer}
const spriteCode=g=>g.code.startsWith('npc_')?g.art:g.code
export const battleSprite=g=>illustration(spriteCode(g))
export function prepareBattle(roster,mounted=true){
 return Promise.all([mounted&&prepareMounts(),championsReady,...roster.map(g=>prepareOfficer(spriteCode(g)))])
}
import {battalion,strength} from './soldiers.js?v=13'
import {officer,detail,verticalOfficer} from './officers.js?v=13'
import {createContext,createProgram,drawFullscreen} from './pc/engine/gfx/gl.js'
import {rampFrom} from './pc/engine/gfx/palette.js'
import {valueNoise} from './pc/engine/core/rng.js'

import {createFrame,clearFrame,createFx,composite} from './fx/core/index.js'
import * as arrow from './fx/fx/projectiles/arrow.js'
import * as spark from './fx/fx/impacts/hit-spark.js'
import {hitStart,signature,choreography as plan} from './skill-show.js?v=1'
import {weaponHit,prepareSheets,pixelStrike} from './pixel-stage.js?v=2'
import {warFx,pick,seal} from './war-fx.js?v=1'
export {position} from './skill-show.js?v=1'
export function choreography(battle){
 const tracks=plan(battle)
 prepareSheets(battle)
 return tracks
}
const W=384
let H=216
function sheet(){
 const c=document.createElement('canvas');c.width=W;c.height=H;return c
}
const world=sheet(), stage=sheet(), effects=sheet(), screen=sheet()
let ctx=world.getContext('2d'),gl,program,tex,audio
let effectFrame=createFrame(W,H), pixels=new ImageData(W,H)
const c2=stage.getContext('2d')
// Draw the complete rider on an integer grid before applying camera and turn.
// This keeps scanlines flush even when a world unit projects to 5/3 pixels.
const riderTile=document.createElement('canvas')
riderTile.width=124*detail;riderTile.height=104*detail
const rider=riderTile.getContext('2d')
rider.setTransform(detail,0,0,detail,54*detail,90*detail)
const round=Math.round,sin=Math.sin
function rect(x,y,w,h,c){ctx.fillStyle=c;ctx.fillRect(round(x),round(y),round(w),round(h))}
function oval(x,y,w,h,c){
 if(ctx===c2||ctx===rider){
  ctx.fillStyle=c
  for(let i=-h*detail;i<=h*detail;i++){
   const r=round(w*detail*Math.sqrt(Math.max(0,1-(i/(h*detail))**2)))
   ctx.fillRect(x-r/detail,y+i/detail,(2*r+1)/detail,1/detail)
  }
  return
 }
 for(let j=-h;j<=h;j++){
  const r=round(w*Math.sqrt(1-j*j/(h*h)))
  rect(x-r,y+j,r*2+1,1,c)
 }
}
function line(x,y,u,v,c,w=1){
 const n=Math.max(1,Math.abs(x-u),Math.abs(y-v))
 if(ctx===c2||ctx===rider){
  ctx.fillStyle=c
  for(let i=0;i<=n*detail;i++)ctx.fillRect(round(x*detail+(u-x)*i/n)/detail,round(y*detail+(v-y)*i/n)/detail,w,w)
  return
 }
 for(let i=0;i<=n;i++)rect(x+(u-x)*i/n,y+(v-y)*i/n,w,w,c)
}
const ramp=(a,n)=>rampFrom(a,n).map(v=>'#'+v.toString(16).padStart(6,'0'))
let seed=184
const rnd=n=>Math.floor((seed=(seed*16807)%2147483647)/2147483647*n)
function landscape(){
 const sky=ramp([0x7588ad,0xf1a278,0xffdb94,0xffefd0],16)
 for(let j=0;j<16;j++)rect(0,j*5,W,5,sky[j])
 oval(243,36,20,20,'#fff1b4')
 for(let j=0;j<34;j++){
  const x=rnd(W),y=rnd(48)
  for(let i=0;i<3;i++)rect(x+rnd(12),y+i*2,rnd(46)+8,2,j%3?'#ffe5a549':'#af758444')
 }
 for(let a=0;a<3;a++){
  const cols=['#c88d85','#8b7282','#53617b']
  for(let x=0;x<W;x++){
   let y=round(27+a*16+14*sin(x*.036+a*2)+11*valueNoise(x/18,a,71)+3*sin(x*.33)+rnd(3))
   rect(x,y,1,100-y,cols[a])
   if(a===2&&x%3===0)rect(x,y-rnd(8),2,13,cols[a])
  }
 }
 for(let i=0;i<W;i+=6){
  rect(i,73,6,20,'#63576a');rect(i,69,4,5,'#504a61');rect(i,69,4,1,'#b28177')
  rect(i,76,5,2,'#786371')
 }
 function tower(x,y,r){
  rect(x-r+5,y,r*2-10,88-y,'#50394a')
  for(let i=-r+7;i<r-6;i+=6){rect(x+i,y,3,86-y,'#a45347');rect(x+i,y+2,1,9,'#ef975e')}
  for(let j=0;j<11;j++){
   const l=round(r*(.32+.068*j))
   rect(x-l,y-11+j,l*2,1,j%3===1?'#51485e':'#353548')
  }
  for(let k of [-1,1]){
   line(x,y-11,x+k*r,y-1,'#d98c57')
   line(x+k*(r-6),y-3,x+k*(r+3),y-6,'#38324a',2)
   rect(x+k*(r-5),y+2,3,3,'#ffd683')
  }
  rect(x-r,y-1,r*2,2,'#33293e')
 }
 for(const x of [30,192,354]){
  tower(x,64,27);tower(x,52,18)
  rect(x-29,75,58,18,'#554454')
  rect(x-9,77,18,16,'#2e293d');oval(x,77,9,4,'#2e293d')
  rect(x-27,74,54,2,'#a66e61')
 }
 const field=ramp([0x98815d,0xd9a967,0xf1c47d,0xc98d55,0x845c53],18)
 for(let y=91;y<H;y++)rect(0,y,W,1,field[Math.floor((y-91)*18/126)])
 for(let j=0;j<920;j++){
  const x=rnd(W),y=92+rnd(124)
  rect(x,y,2+rnd(11),1,j%3?'#86505132':'#fff0a449')
 }
 for(let j=0;j<550;j++){
  const x=rnd(W),y=j<290?90+rnd(9):205+rnd(13)
  const color=['#645044','#a88342','#554841','#dfb257'][j%4]
  line(x,y,x+3,y-2-rnd(6),color)
  rect(x-1,y,4,2,color)
 }
}
landscape()
try{
 gl=createContext(screen).gl
 program=createProgram(gl,`#version 300 es
 out vec2 uv;
 void main(){vec2 a=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=vec2(a.x,1.-a.y);gl_Position=vec4(a*2.-1.,0.,1.);}`,
 `#version 300 es
 precision highp float;in vec2 uv;out vec4 color;
 uniform sampler2D tex;uniform vec3 flash;
 void main(){
 vec3 s=texture(tex,uv).rgb;
 float fill=1.04-.19*dot(uv-.5,uv-.5);
 float light=max(0.,1.-length((uv-flash.xy)*vec2(6.,3.4)));
 color=vec4(floor(63.*(s*fill+vec3(.96,.55,.19)*light*light*flash.z)+.5)/63.,1.);
 }`,'dusk')
 tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex)
 for(let a of [gl.TEXTURE_MIN_FILTER,gl.TEXTURE_MAG_FILTER])gl.texParameteri(gl.TEXTURE_2D,a,gl.NEAREST)
}catch(err){gl=null}

// Local CC BY samples, mixed once per cue. See sounds/CREDITS.txt.
const bank=new Map(), active=new Set()
const clips=['clash0','clash1','clash2','impact0','impact1','impact2','hoof0','hoof1','hoof2','loose','sweep','drop']
const files=clips.map(k=>fetch(new URL('./sounds/'+k+'.wav',import.meta.url)).then(r=>r.arrayBuffer()).catch(()=>null))
export function unlock(){
 if(!window.AudioContext)return
 if(!audio){
  audio=new AudioContext()
  files.forEach(async(file,i)=>{
   const bytes=await file
   if(bytes)bank.set(clips[i],await audio.decodeAudioData(bytes))
  })
 }
 if(audio.state==='suspended')audio.resume()
}
export function silence(){
 for(const source of active)source.stop()
 active.clear()
}
let lastCue=-1
export function sample(id,level,rate=1,delay=0){
 if(!audio||!bank.has(id))return
 const s=audio.createBufferSource(),g=audio.createGain()
 s.buffer=bank.get(id);s.playbackRate.value=rate;g.gain.value=level
 s.connect(g).connect(audio.destination)
 active.add(s);s.onended=()=>active.delete(s)
 s.start(audio.currentTime+delay)
}

// Each skill mixes a transient, a pitched tail and (for chained blows) a second strike.
const voices={
 edge:['clash1',760,170],cross:['clash2',590,125],bolt:['impact2',410,48],
 tide:['sweep',210,68],rain:['loose',950,215],guard:['clash0',260,520],
 bloom:['sweep',392,784],seal:['drop',530,95],rush:['impact1',172,46],flame:['impact0',128,36]
}
let lastSweep
export function sweep(cue){
 if(!audio||lastSweep===cue)return
 lastSweep=cue
 sample('sweep',.3,.84+(cue.style.seed%31)/65)
}
export function strikeSound(style){
 if(!audio)return
 const {type,seed,key}=style
 const [clip,start,end]=voices[type]
 const pitch=.90+(seed%23)/100
 sample(clip,.39,pitch)
 if(type==='cross'||key==='쌍두혈')sample('clash1',.27,pitch*1.28,.102)
 if(type==='rain'||type==='bolt'||type==='flame')sample('impact2',.23,.78,.055)
 const tone=audio.createOscillator(),gain=audio.createGain(),now=audio.currentTime
 tone.type=type==='bolt'||type==='seal'?'triangle':'sine'
 tone.frequency.setValueAtTime(start*pitch,now)
 tone.frequency.exponentialRampToValueAtTime(end*pitch,now+.19)
 gain.gain.setValueAtTime(0,now)
 gain.gain.linearRampToValueAtTime(.115,now+.007)
 gain.gain.exponentialRampToValueAtTime(.0001,now+.32)
 tone.connect(gain).connect(audio.destination)
 active.add(tone);tone.onended=()=>active.delete(tone)
 tone.start(now);tone.stop(now+.33)
}
const impacts=new Set()
let audioRound
function enterRound(round){
 // A pause or speed change rebuilds the canvas host, but is still the same round.
 if(round===audioRound)return
 audioRound=round
 impacts.clear()
 lastSweep=null
 sounded='';lastRelease=''
}

// Scale scenery separately from sprites to fit a portrait or landscape viewport.
let fieldScale=1
const dusk=ramp([0x353659,0x515780,0x7588ad],18)
function backdrop(c,w,h,t,mode){
 const old=ctx
 ctx=c;c.imageSmoothingEnabled=false
 const wide=w>h
 const y=round(h*(mode==='board'?(wide?.27:.205):mode==='duel'?.44:.33))
 const castle=Math.min(y,round(w*91/384))
 const sky=y-castle
 if(sky>0){
  for(let i=0;i<dusk.length;i++)rect(0,Math.floor(i*sky/18),w,Math.ceil(sky/18)+1,dusk[i])
  for(let i=0;i<18;i++){
   const x=(i*167+47)%w,y=round(sky*((i*71)%97)/100)
   rect(x,y,10+i%5*12,2,'#ffbeb229')
   rect(x+9,y-2,7+i%4*6,2,'#ffa89724')
  }
 }
 c.drawImage(world,0,0,384,91,0,sky,w,castle)
 const bottom=Math.max(12,round(h*.095))
 const edge=Math.min(round(w/36),round((h-y-bottom)*.13))
 c.drawImage(world,0,91,384,9,0,y,w,edge)
 c.drawImage(world,0,100,384,100,0,y+edge,w,h-y-bottom-edge)
 c.drawImage(world,0,200,384,16,0,h-bottom,w,bottom)
 c.save();c.translate(0,sky);c.scale(w/384,castle/91)
 for(const x of [16,58,326,368])banner(x,42+x%11,x<190?1:-1,t,x>190)
 c.restore();ctx=old
 return y
}
export function map(canvas){
 const w=canvas.clientWidth,h=canvas.clientHeight
 if(!w||!h)return
 const ratio=Math.max(1,Math.floor(Math.min(w,h)/240))
 canvas.width=round(w/ratio);canvas.height=round(h/ratio)
 backdrop(canvas.getContext('2d'),canvas.width,canvas.height,0,'board')
}
const portraits=new WeakMap()
export function portrait(canvas,g,enemy,role){
 portraits.set(canvas,g.code)
 prepareOfficer(spriteCode(g))?.then(ok=>{
  if(ok&&portraits.get(canvas)===g.code&&canvas.isConnected)portrait(canvas,g,enemy,role)
 })
 const old=ctx;ctx=canvas.getContext('2d')
 ctx.setTransform(detail,0,0,detail,0,0)
 ctx.clearRect(0,0,68,52)
 if(champion(ctx,spriteCode(g),enemy)){ctx=old;return}
 if(matchMedia('(max-aspect-ratio: 1/1)').matches)verticalOfficer(ctx,g,enemy,role)
 else general(34,47,g,enemy,.5,0,0,0,false,role)
 ctx=old
}
const still=matchMedia('(prefers-reduced-motion: reduce)')
export function animateFormation(units){
 let frame,last=-1
 function draw(now){
  const tick=Math.floor(now*.015)
  if(last!==tick&&!document.hidden&&!document.querySelector('dialog[open]')){
   last=tick
   for(const unit of units){
    const {canvas,g,enemy}=unit
    const source=unit.source??=battleSprite(g)
    if(!source)continue
    const active=canvas.parentNode.matches('.selected,:hover,:focus-visible')
    if(active&&!unit.active)unit.since=now
    unit.active=active
    const pose=active ? .48+.52*Math.sin(Math.min(1,(now-unit.since)/660)*Math.PI) : 0
    unit.ready=(unit.ready||0)*.52+pose*.48
    const c=canvas.getContext('2d')
    c.setTransform(enemy?-1:1,0,0,1,102,144)
    c.clearRect(-102,-144,204,156)
    c.fillStyle='#29182e50';c.beginPath();c.ellipse(0,-3,45,6,0,0,Math.PI*2);c.fill()
    c.drawImage(standing(source,spriteCode(g),now/1000,unit.ready),-83,-154)
   }
  }
  if(!still.matches&&units[0]?.canvas.isConnected)frame=requestAnimationFrame(draw)
 }
 if(!still.matches&&units.length)frame=requestAnimationFrame(draw)
 return ()=>cancelAnimationFrame(frame)
}
let density=1
function camera(host,mode,time){
 const h=Math.min(920,Math.max(196,round(W*host.clientHeight/Math.max(1,host.clientWidth))))
 // Simulation and PixelFX retain their logical grid. The render target
 // tracks the display independently, capped to keep texture uploads bounded.
 const requested=host.clientWidth*(window.devicePixelRatio||1)/W
 const scale=Math.min(6,Math.max(2,Math.ceil(requested)),Math.floor(Math.sqrt(3200000/(W*h))))
 if(H!==h||density!==scale){
  density=scale
  if(H!==h){
   H=h;effects.height=H
   effectFrame=createFrame(W,H);pixels=new ImageData(W,H)
  }
  stage.width=screen.width=W*density
  stage.height=screen.height=H*density
  c2.setTransform(density,0,0,density,0,0)
  if(gl)gl.viewport(0,0,screen.width,screen.height)
 }
 backdrop(c2,W,H,time,mode)
 fieldScale=Math.min(1.55,Math.max(.79,Math.min(1,H/276),H/355))
}
const ink='#27233a',gold='#f4bd65'
function banner(x,y,dir,t,red){
 rect(x,y,2,89-y,'#462e36')
 for(let i=1;i<=20;i++){
  const q=round(2*sin(i*.28-t*6)+i*.13)
  rect(x+dir*i,y+q,1,16-(i>16?i%4:0),red?'#a84032':'#343c77')
  rect(x+dir*i,y+q,1,1,gold)
  if(i>6&&i<14)rect(x+dir*i,y+q+8-Math.abs(i-10),1,2+Math.abs(i-10)*2,'#ffcd67')
 }
}
function general(...args){officer(ctx,...args)}

// The front advances once, and takes the next line only when it is clear.
function formation(a,n,phase,roles){
 const layout=a.layout||[0,2,4,0,2,4]
 const frontStart=118
 const before=a.frames[Math.max(0,n-1)].hp
 const melee=i=>a.ids[i]&&roles[i]!=='궁병'
 const cleared=(side,hp)=>![0,1,2].some(k=>melee(k+side)&&hp[k+side]>0)
 const result=a.ids.map((k,i)=>{
  const foe=i>=3, opposite=foe?0:3
  const p=layout[i],lane=p%3
  const startY=round(H*(.45+lane*.17))
  let y=startY
  let x=p<3?frontStart:51
  const still=x
  let walk=0
  if(melee(i)){
   // No return to the initial spot after the opening approach.
   const gap=round(26*fieldScale)
   const front=W/2-gap
   function lineAt(hp){
    // Keep two allied melee units in the same lane a rank apart.
    const side=foe?3:0
    const behind=p>=3&&[side,side+1,side+2].some(j=>layout[j]===lane&&melee(j)&&hp[j]>0)
    const offset=behind?round(49*fieldScale):0
    if(!cleared(opposite,hp))return front-offset
    const rangedFront=[0,1,2].some(j=>hp[opposite+j]&&layout[opposite+j]<3)
    return W-(rangedFront?frontStart:51)-gap*2-offset
   }
   // Close empty lanes around the remaining opponents. Absolute time and
   // recorded strength keep the ranks identical when scrubbing a replay.
   function rankAt(hp){
    const ranks=side=>[side,side+1,side+2].filter(j=>melee(j)&&hp[j]).sort((a,b)=>layout[a]%3-layout[b]%3)
    const group=ranks(foe?3:0),targets=ranks(opposite)
    const index=group.indexOf(i)
    if(index<0)return startY
    const paired=targets.length===group.length&&group.length===2
    const delta=Math.min((paired?.29:.18)*H,(paired?128:80)*fieldScale)
    if(!targets.length){
     const remaining=[opposite,opposite+1,opposite+2].filter(j=>hp[j])
     const anchor=remaining.length===1?.45+layout[remaining[0]]%3*.17:.62
     const radius=delta*(group.length-1)/2
     const center=Math.max(H*.45+radius,Math.min(H*.79-radius,H*anchor))
     return round(center+delta*(index-(group.length-1)/2))
    }
    return round(H*.62+delta*(index-(group.length-1)/2))
   }
   const from=n<=1?still:lineAt(a.frames[n-2].hp)
   const to=n===0?still:lineAt(before)
   const move=smooth(phase/.22)
   const fromY=n<=1?startY:rankAt(a.frames[n-2].hp)
   const toY=n===0?startY:rankAt(before)
   x=from+(to-from)*move
   y=fromY+(toY-fromY)*move
   walk=(from!==to||fromY!==toY)&&phase<.22?1:0
  }
  return {x:foe?W-x:x,y,walk}
 })
 return result
}
let sounded='',lastRelease=''
export function show(host,a,G,n,phase,sound){
 const v=gl?screen:stage
 if(v.parentNode!==host){host.prepend(v);v.dataset.mode=gl?'webgl2':'canvas'}
 enterRound(a.frames[n])
 const f=a.frames[n],prev=a.frames[Math.max(n-1,0)],time=Math.floor((n+phase)*180)/60
 ctx=c2;camera(host,'battle',time)
 fieldScale=Math.min(1.24,fieldScale)
 const roles=a.roles
 const formationNow=formation(a,n,phase,roles)
 const pos=(_,i)=>[formationNow[i].x,formationNow[i].y]
 let flash=[0,0,0]
 const paths=f.hits.map((h,index)=>{
  // Older reports used alternating attacker/defender slots before perspective swaps.
  const src=a.defending?(h.src+3)%6:h.src
  const turn=a.version>=7?index:(src%3)*2+(src>=3?1:0)
  const t=a.version===9?(phase-hitStart(index,f.hits))/.245:(phase-.20-turn*.115)/.24
  return {...h,t}
 })
 const actors=[]
 const hp=prev.hp.slice()
 for(const hit of paths)if(hit.t>=.5)hp[hit.dst]=Math.max(0,hp[hit.dst]-hit.damage)
 for(const [i,k] of a.ids.entries()){
  if(!k)continue
  const [x,y]=pos(a,i),h=paths.find(h=>h.src===i)
  let dx=x,dy=y,attack=0,walk=formationNow[i].walk
  if(roles[i]==='궁병'){
   if(h&&h.t>0&&h.t<.16)attack=sin(Math.PI*h.t/.16)
  }else if(h&&h.t>0&&h.t<1){
   const sign=i<3?1:-1
   attack=smooth((h.t-.17)/.31)*(1-smooth((h.t-.56)/.36))
   dx=x+sign*round(4*attack)
   dy=y+Math.sign(pos(a,h.dst)[1]-y)*round(4*attack)
  }
  const stunned=paths.some(h=>h.dst===i&&h.damage&&!h.parry&&h.t>=.5&&h.t<.74)
  actors.push({x:dx,y:dy,i,k,walk,attack,stunned,down:!prev.hp[i]||(!hp[i]&&phase>.94)})
 }
 actors.sort((a,b)=>a.y-b.y||a.attack-b.attack)
 for(const o of actors){
  ctx.save();ctx.translate(round(o.x),round(o.y));ctx.scale(fieldScale,fieldScale)
  const count=strength(hp[o.i],a.frames[0].hp[o.i])
  const type=roles[o.i]
  const g=G[o.k],source=battleSprite(g)
  const live=source&&!still.matches?standing(source,spriteCode(g),time):null
  battalion(ctx,g,o.i>=3,type,count,time,o,live||source,!!live)
  ctx.restore()
  const x=o.x,y=o.y
  const label=host.querySelector('[data-label="'+o.i+'"]')
  if(label){
   label.style.left=x/W*100+'%';label.style.top=(y+1)/H*100+'%'
   label.style.zIndex=o.walk||o.attack?2:1
   label.hidden=!hp[o.i];label.classList.toggle('fallen',!hp[o.i])
   const energy=(paths.some(h=>h.src===o.i&&h.t>=.5)||phase===1?f:prev).energy?.[o.i]
   const meter=a.leaders?.includes(o.i)?(energy<0?' ✓':energy===100?' ◆◆':energy===50?' ◆◇':' ◇◇'):''
   label.querySelector('b').textContent=type+' '+(a.version>=8?hp[o.i]:count*100).toLocaleString('ko-KR')+meter
   label.querySelector('i').style.width=100*hp[o.i]/a.frames[0].hp[o.i]+'%'
  }
 }
 clearFrame(effectFrame)
 let effectsOn=false
 for(const h of paths){
  const special=a.version===9&&(h.skill||h.pattern&&h.effect||h.duelShot)
  if(special&&h.t>0&&h.t<1){
   const style=signature(h.pattern,h.skill||h.effect)
   const center=i=>[pos(a,i)[0],pos(a,i)[1]-19*fieldScale]
   const g=G[a.ids[h.src]],size=fieldScale*(h.skill?1:.76)
   // 지원은 받는 부대 앞(적 쪽)에 세운다.
   warFx(ctx,style,g,center(h.src),center(h.dst),h.t,size,{dir:h.aid?(h.dst<3?1:-1):undefined,ground:19*fieldScale})
   if(h.skill)skillFx(h,pos(a,h.src),pos(a,h.dst),pick(style,g).seal)
   const cue=h.src+':'+(h.skill||h.effect)
   if((h.skill||h.duelShot)&&sound&&h.t>=.5&&!impacts.has(cue)){
    impacts.add(cue);strikeSound(style)
   }
  }
  if(h.aid||h.effect)continue
  if(roles[h.src]==='궁병'&&h.t>=.12&&h.t<.5){
   const [x,y]=pos(a,h.src),[u,v]=pos(a,h.dst),p=(h.t-.12)/.38
   const sign=h.src<3?1:-1,dx=u-x-sign*32,dy=v-y
   const volley=Math.min(5,strength(prev.hp[h.src],a.frames[0].hp[h.src]))
   for(let j=0;j<volley;j++){
   const bow=createFx(arrow,{x:x+sign*32+dx*p-j*3*sign,y:y-(9+j*4)*fieldScale+dy*p-(20+j*3)*sin(p*Math.PI),
     angle:Math.atan2(dy-26*Math.PI*Math.cos(p*Math.PI),dx),seed:h.src+1})
   bow.update(.35*p)
   bow.draw(effectFrame,'front');effectsOn=true
   }
  }
  if(roles[h.src]==='궁병'&&sound&&h.t>.06&&h.t<.22&&lastRelease!==n+':'+h.src){
   lastRelease=n+':'+h.src;sample('loose',.24)
  }
  if(h.t<.34||h.t>=.96)continue
  const [x,feet]=pos(a,h.dst),y=feet-18*(fieldScale-1)
  const pixel=!special&&a.version===9&&pixelStrike(ctx,weaponHit(h,roles[h.src]),x,y-18,h.src>=3,
    (h.t-.5)/(h.t<.5?.16:.46),fieldScale*.72,.94)
  if(h.t<.5)continue
  const age=(h.t-.5)*.9
  if(age<.15)flash=[x/W,(y-18)/H,(.35-age*2.3)*(special ? .54 : 1)]
  if(!pixel&&!special){
   const fx=createFx(spark,{x,y:y-18,flip:h.src>=3,seed:h.src+97*n})
   for(let i=0;i<Math.round(age*60);i++)fx.update(1/60)
   fx.draw(effectFrame,'front');effectsOn=true
  }
  if(sound&&audio&&!(a.version===9&&h.skill)&&age<.12&&sounded!==n+':'+h.src){
   sounded=n+':'+h.src
   if(audio.currentTime-lastCue>.21){
    const variant=(h.src+n)%3
    sample(h.block?'clash'+variant:'impact'+variant,h.block?.22:.33,.94+.04*variant)
    lastCue=audio.currentTime
   }
  }
 }
 if(effectsOn){
  composite(effectFrame,pixels.data,null);effects.getContext('2d').putImageData(pixels,0,0);ctx.drawImage(effects,0,0)
 }
 for(const h of paths)if(h.fallen>0&&h.t>=.5&&h.t<1.07){
  const [x,feet]=pos(a,h.dst)
  const label='-'+h.fallen.toLocaleString('ko-KR')
  const y=Math.max(16,round(feet-38*fieldScale-18*(h.t-.5)))
  brushLoss(label,x,y,h.block)
 }
 present(flash)
}
function skillFx(hit,[x,y],[u,v],mark){
 const p=hit.t,sign=hit.src<3?1:-1
 const q=Math.min(1,p*2),wave=sin(Math.PI*p)
 ctx.save()
 ctx.globalAlpha=Math.min(1,wave*3)
 const dot=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(round(x),round(y),round(w),round(h))}
 if(hit.aid&&hit.pattern==='목우'){
  const dx=x+(u-x)*q,dy=y+(v-y)*q
  dot(dx-9,dy-12,18,9,'#b67e39');dot(dx+sign*7,dy-16,6,8,'#e7b967')
  for(const n of [-6,5])dot(dx+n,dy-5,4,5,'#553421')
 }
 ctx.font='bold 11px sans-serif';ctx.textAlign='center'
 const half=ctx.measureText(hit.skill).width/2
 const tx=Math.max(half+24,Math.min(W-half-4,x)),ty=Math.max(17,y-50)
 ctx.lineWidth=3;ctx.strokeStyle='#111829';ctx.strokeText(hit.skill,tx,ty)
 ctx.fillStyle='#ffe6a0';ctx.fillText(hit.skill,tx,ty)
 ctx.restore()
 seal(ctx,mark,tx-half-21,ty-13,p)
}
// Original tapered brush numerals, in a 10 × 14 em. Paint the outline
// beneath the whole run so adjacent strokes share a single dark contour.
const numerals={
 0:'M5 0Q11 -1 9 7Q8 14 3 14Q-1 14 1 6Q2 1 5 0ZM6 2Q4 3 3 9Q3 15 6 10Q9 1 6 2Z',
 1:'M0 5L6 0L8 1L6 11L9 13L0 14L3 11L5 4Z',
 2:'M0 5Q5 -3 9 1Q12 5 4 11L10 10L8 14L0 14L1 11Q11 1 5 3L2 6Z',
 3:'M1 2Q14 -4 7 6Q12 9 5 14L0 13L0 10Q6 13 6 8L2 7L7 3L1 5Z',
 4:'M6 0L3 8L6 8L8 3L9 4L9 8L11 8L10 10L8 10L7 14L4 14L5 10L0 11L0 8Z',
 5:'M2 1L10 0L8 3L4 4L3 6Q13 4 8 11Q5 16 0 13L0 10Q6 13 6 8L0 9Z',
 6:'M10 0Q6 3 4 6Q12 3 8 11Q3 17 0 12Q-1 4 10 0ZM4 8Q1 13 5 11Q9 6 4 8Z',
 7:'M0 1L10 0L9 3L4 14L1 13L7 3L1 5Z',
 8:'M3 7Q-1 2 6 0Q13 0 7 7Q12 12 5 14Q-3 14 3 7ZM5 5Q9 1 5 3L4 4ZM5 8Q0 12 5 12L6 10Z',
 9:'M0 14L6 8Q-2 11 2 3Q7 -3 10 3Q10 12 0 14ZM6 6Q9 0 5 3Q1 8 6 6Z',
 '-':'M0 7L9 5L8 8L1 10Z',',':'M1 11L5 10L4 14L0 17Z'
}
const glyphs=Object.fromEntries(Object.entries(numerals).map(([k,d])=>[k,new Path2D(d)]))
const lossSize=.62
function brushLoss(label,x,y,blocked){
 const width=Array.from(label,ch=>ch===','?6:11).reduce((a,b)=>a+b,0)*lossSize
 const margin=width/2+3
 ctx.save()
 ctx.translate(round(Math.max(margin,Math.min(W-margin,x))-width/2),y-14*lossSize)
 ctx.scale(lossSize,lossSize)
 ctx.lineWidth=3.4;ctx.lineJoin='round';ctx.strokeStyle='#231524'
 ctx.fillStyle=blocked?'#baffff':'#fff1a5'
 for(const outline of [true,false]){
  ctx.save()
  for(const ch of label){
   if(outline)ctx.stroke(glyphs[ch])
   else ctx.fill(glyphs[ch],'evenodd')
   ctx.translate(ch===','?6:11,0)
  }
  ctx.restore()
 }
 ctx.restore()
}
function present(flash){
 if(gl){
  gl.bindTexture(gl.TEXTURE_2D,tex);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,stage)
  program.use();program.set({tex:0,flash});drawFullscreen(gl)
 }
}




// Mounted duel. Coordinates are in a rider's local frame, facing right.
// Scan-convert the silhouette so even the moving contours stay on the pixel grid.
function mass(points,color){
 points=points.map(([x,y])=>[x*detail,y*detail])
 const ys=points.map(p=>p[1])
 ctx.fillStyle=color
 for(let y=Math.min(...ys);y<Math.max(...ys);y++){
  const edges=[]
  for(let k=0;k<points.length;k++){
   const [x0,y0]=points[k], [x1,y1]=points[(k+1)%points.length]
   if((y0<=y&&y1>y)||(y1<=y&&y0>y))
    edges.push(round(x0+(x1-x0)*(y-y0)/(y1-y0)))
  }
  edges.sort((a,b)=>a-b)
  for(let i=0;i+1<edges.length;i+=2)ctx.fillRect(edges[i]/detail,y/detail,(edges[i+1]-edges[i]+1)/detail,1/detail)
 }
}
function steed(foe,time,run,bob,flinch){
 const [deep,base,light,mane]=foe?['#562f36','#9c4934','#d58046','#3f2330']:['#736179','#c6bcc0','#fff1d1','#46415d']
 const cloth=foe?'#84232a':'#203964'
 const trim=foe?'#d94a32':'#426db2'
 const brass='#ad682c', glint='#fff0ac'
 const phase=round(time*24)/24*17
 // Separate near and far legs. Hooves sweep forward through the airborne half.
 for(const far of [true,false]){
  for(const front of [false,true]){
   const q=phase+(front?2.85:0)+(far?1.5:0)
   const x=(front?13:-14)+(far?-4:2)
   const knee=x+(front?2:-3)+round(run*6*sin(q+.5))
   const hoof=x+(front?1:-2)+round(run*12*sin(q))
   const y=-2-round(run*(Math.max(0,sin(q-1.55))*6))
   const h=-12-round(run*3*sin(q-1))
   const col=far?deep:base
   line(x-2,-24+bob,knee-2,h,ink,5);line(knee-2,h,hoof-2,y-2,ink,4)
   line(x-1,-24+bob,knee-1,h,col,3);line(knee-1,h,hoof-1,y-2,far?deep:light,2)
   rect(hoof-2,y,5,2,ink)
  }
 }
 ctx.save();ctx.translate(0,bob)
 for(let j=0;j<23;j++){
  const x=-18-j,y=-31+round(j*(.8-run*.5)+sin(j*.28-time*6)*2)
  rect(x,y,2,Math.max(1,7-j*.26),mane)
  if(j<17)rect(x,y+2,2,1,deep)
 }
 oval(-2,-26,23,10,ink);oval(-2,-27,22,9,deep)
 oval(-15,-28,10,10,ink);oval(-15,-28,9,9,base)
 oval(-15,-32,6,3,light);oval(0,-27,16,7,base)
 oval(13,-28,10,11,ink);oval(13,-28,9,10,base)
 oval(17,-28,3,6,light)
 // Saddle cloth, woven border, and breast band
 mass([[-15,-35],[11,-35],[9,-19],[-3,-17],[-15,-20]],ink)
 rect(-14,-35,23,15,cloth);rect(-14,-22,23,2,brass);rect(-14,-36,24,4,ink)
 line(-14,-22,8,-22,gold,.7)
 for(let i=-13;i<9;i+=3){
  rect(i,-20,1,2,trim);rect(i,-20,1,.7,glint)
 }
 for(let i=-11;i<=7;i+=4){
  line(i,-25,i+1,-27,gold);line(i+1,-27,i+2,-25,gold)
  line(i+2,-25,i+1,-23,gold);line(i+1,-23,i,-25,gold)
 }
 line(-12,-31,7,-31,trim)
 line(-12,-30,-12,-23,gold)
 line(10,-34,20,-25,ink,3);line(10,-34,20,-25,gold)
 oval(18,-28,3,3,ink);oval(18,-28,2,2,brass)
 rect(17,-30,2,1,glint);rect(18,-29,1,2,gold)
 line(18,-26,17,-22,cloth,1.5);rect(17,-25,1,1,gold)
 ctx.translate(-round(flinch*2),round(sin(time*5)-flinch*2))
 mass([[4,-33],[9,-43],[17,-51],[24,-51],[24,-41],[19,-28],[11,-25]],mane)
 for(let i=0;i<6;i++)line(17-i,-49+2*i,10-2*i,-47+2*i+sin(time*7+i),mane,2)
 mass([[9,-32],[14,-43],[21,-51],[27,-47],[22,-39],[19,-30],[15,-27]],base)
 mass([[15,-35],[20,-46],[23,-46],[20,-35],[17,-32]],light)
 mass([[18,-50],[18,-55],[23,-51],[26,-55],[27,-49],[34,-40],[32,-36],[27,-36],[19,-43]],ink)
 mass([[20,-49],[26,-49],[33,-40],[31,-37],[28,-37],[20,-43]],base)
 line(26,-48,32,-40,light,2)
 rect(24,-46,3,2,ink);rect(26,-46,1,1,'#fff')
 rect(30,-40,2,2,ink)
 line(22,-49,22,-42,cloth,2);line(27,-37,32,-42,cloth,2)
 line(28,-38,12,-34,ink);line(12,-34,3,-40,ink);rect(26,-39,3,2,gold)
 line(21,-48,27,-39,brass,.9)
 line(23,-50,28,-46,ink,1.6);line(23,-50,28,-46,gold,.7)
 oval(22,-45,2,2,brass);rect(21,-46,2,1,glint)
 line(28,-38,15,-32,brass,.7);line(15,-32,4,-36,brass,.7)
 rect(27,-39,1,1,glint)
 ctx.restore()
}
function mounted(x,dir,g,role,side,time,run,lean,recoil,contact,angle,turn,disarmed,motion){
 const foe=side===1
 const bob=round(run*sin(time*34)*1.5+(1-run)*sin(time*5+side))
 ctx.save();ctx.translate(round(x),169)
 oval(0,0,53,6,'#4c2b3655')
 ctx.scale(dir*2*turn,2)
 const target=ctx
 ctx=rider
 ctx.clearRect(-54,-90,124,104)
 const seat=mount(ctx,spriteCode(g),time,run,bob,recoil)
 if(seat===null)steed(foe,time,run,bob,recoil)
 // The same officer portrait and coat as in the formation, seated in the saddle.
 const cx=round(lean*4-recoil*3),cy=seat===null?-25+bob:seat+5
 const code=spriteCode(g),sprite=illustration(code)
 if(!motion&&sprite){
  motion={lean:lean*.3-recoil*.45,reach:lean*4,raise:-angle*4,blade:angle,
          hit:lean,drop:0,hurt:recoil,charge:0,follow:0,sword:fanUser(code)||fighters[code]?.[3]==='sword'||code==='liubei'||code==='caocao'}
 }
 let grip
 if(sprite){
  const target=[Math.min(50,Math.abs(W/2-x)/2),(contact-169)/2]
  articulated(ctx,sprite,code,cy,time,run,motion,target,disarmed,
   ([hx,hy],[tx,ty])=>duelProp(role,hx,hy,tx,ty,code))
 }else{
  grip=horseman(ctx,code,cx,cy)
  if(!grip)general(cx,cy,g,foe,time,0,0,0,false,role,true)
 }
 ridingBoot(ctx,seat??cy-5,cx,time,run)
 if(!sprite){
  const [hx,hy]=grip||[cx+11,cy-19]
  const reach=Math.min(40,Math.abs(W/2-x)/2)
  const length=reach-hx
  const tangent=(contact-169)/2-hy
  const ax=Math.cos(angle),ay=Math.sin(angle)
  const tx=round(hx+length*ax-tangent*ay),ty=round(hy+tangent*ax+length*ay)
  if(!disarmed)duelProp(role,hx,hy,tx,ty,code)
  oval(hx,hy,2,2,ink);oval(hx,hy,1.6,1.5,'#c27848')
  rect(hx-1,hy-1,2,1,'#ffda98')
 }
 ctx=target
 ctx.imageSmoothingEnabled=false
 ctx.drawImage(riderTile,-54,-90,124,104)
 ctx.restore()
}
function duelProp(role,hx,hy,tx,ty,code){
 ctx.save();ctx.translate(hx,hy);ctx.rotate(Math.atan2(ty-hy,tx-hx))
 const reach=Math.max(8,Math.hypot(tx-hx,ty-hy))
 const kind=fighters[code]?.[3]
 if(weaponArt(ctx,code,kind,reach)){ctx.restore();return}
 const sword=kind==='sword'||code==='caocao'||code==='liubei'
 const steel='#829cb1',edge='#edffff',bronze='#ac622b',light='#fff2af'
 // A lacquered shaft, gilt ferrules and split horsehair tassel. The
 // socket follows the blade when a thrust shortens the visible pole.
 if(!sword){
  const collar=round(reach)-(kind==='axe'?11:code==='lubu'?15:13)
  const lacquer=code==='guanyu'?'#126051':code==='lubu'?'#a42d36':'#374462'
  rect(-18,-2,collar+21,4,ink)
  rect(-17,-1,collar+20,2,lacquer)
  rect(-17,-1,collar+19,1,steel)
  mass([[-23,0],[-17,-2],[-17,2]],edge)
  for(let x=-14;x<Math.min(collar-3,3);x+=3)line(x,-1,x+1,1,bronze,.8)
  for(const x of [-18,-10,collar-2,collar]){
   rect(x,-2,2,4,bronze);rect(x,-2,1,3,gold);rect(x,-2,1,1,light)
  }
  mass([[collar,1],[collar-6,6],[collar-15,5],[collar-10,3],[collar-12,2],[collar-5,2]],'#821d34')
  mass([[collar-1,1],[collar-6,5],[collar-11,4],[collar-7,3]],'#ef4932')
  line(collar-2,1,collar-7,3,'#ff9551',.7)
 }
 if(kind==='axe'){
  const tip=round(reach)+1
  for(const d of [-1,1]){
   mass([[tip-13,d*10],[tip-10,d*2],[tip-6,0],[tip,9*d],[tip-5,d*11]],ink)
   mass([[tip-12,d*9],[tip-9,d*3],[tip-6,d*2],[tip-2,8*d],[tip-6,d*10]],'#879cab')
   line(tip-11,8*d,tip-5,9*d,'#e5ffff',1)
  }
  mass([[tip-11,0],[tip-5,-3],[tip+3,0],[tip-5,3]],ink)
  mass([[tip-10,0],[tip-5,-2],[tip+2,0],[tip-5,2]],gold)
  rect(tip-7,-1,3,2,'#a92e34')
 }else if(code==='zhangfei'){
  const tip=round(reach)+5
  for(let i=0;i<19;i++){
   const y=round(2*sin(i*.58)),w=i>15?1:3
   rect(tip-18+i,y-w,2,w*2,ink)
   rect(tip-18+i,y-w+1,1,w,steel)
   rect(tip-18+i,y,1,1,edge)
  }
 }else if(code==='guanyu'||code==='lubu'||kind==='glaive'){
  const tip=round(reach)+5
  if(code==='lubu'){
   for(const d of [-1,1]){
    const wing=(pts,color)=>mass(pts.map(([x,y])=>[tip+x,d*y]),color)
    wing([[-18,0],[-16,7],[-13,7],[-15,0]],gold)
    wing([[-23,5],[-15,8],[-5,4],[-10,10],[-16,11],[-21,9]],ink)
    wing([[-22,6],[-15,8],[-6,5],[-11,9],[-16,10],[-20,8]],edge)
    wing([[-20,7],[-15,8],[-9,7],[-15,9]],steel)
   }
   mass([[tip-20,-2],[tip-12,-3],[tip,0],[tip-12,3],[tip-20,2]],ink)
   mass([[tip-19,0],[tip-12,-2],[tip,0],[tip-12,2]],steel)
   mass([[tip-19,0],[tip-12,-2],[tip,0]],edge)
   rect(tip-18,-2,3,4,gold);rect(tip-17,-1,2,2,'#cb262e')
  }else{
   const jade=code==='guanyu'?'#24796c':steel
   mass([[tip-19,-2],[tip-14,-7],[tip-12,-5],[tip-6,-6],[tip+1,-11],[tip-1,-2],[tip-8,5],[tip-16,5],[tip-20,2]],ink)
   mass([[tip-18,-1],[tip-14,-5],[tip-12,-3],[tip-5,-5],[tip,-9],[tip-2,-2],[tip-8,4],[tip-16,4]],jade)
   mass([[tip-18,2],[tip-10,2],[tip-4,-2],[tip,-9],[tip-2,-2],[tip-8,4],[tip-16,4]],edge)
   line(tip-18,0,tip-12,-2,gold);line(tip-12,-2,tip-10,0,gold)
   rect(tip-15,-1,2,2,light);rect(tip-19,-3,2,6,gold)
  }
 }else if(sword){
  // 기마 일기토에서는 활을 내려놓고 환두도를 뽑아요.
  const tip=round(reach)+2
  rect(-7,-2,12,4,ink);rect(-6,-1,10,2,'#af4133')
  rect(-10,-3,6,6,gold);rect(-9,-2,4,4,ink)
  for(let x=-5;x<=1;x+=2)line(x,-1,x+1,1,gold,.7)
  mass([[-9,2],[-12,6],[-18,7],[-14,4]],'#d94131')
  mass([[3,-3],[tip-6,-3],[tip+1,-4],[tip-3,1],[tip-8,3],[3,3]],ink)
  mass([[4,-2],[tip-6,-2],[tip-1,-3],[tip-4,0],[tip-8,2],[4,2]],'#8ba9c0')
  mass([[4,0],[tip-7,0],[tip-1,-3],[tip-4,0],[tip-8,2],[4,2]],'#f6ffff')
  rect(2,-5,4,10,ink);rect(3,-4,2,8,gold);rect(3,-2,1,4,'#fff0b8')
 }else if(!kind&&role==='방패병'&&code!=='zhaoyun'){
  mass([[0,-9],[8,-10],[13,-7],[13,6],[8,10],[0,7]],ink)
  mass([[1,-7],[8,-8],[11,-6],[11,5],[8,8],[1,6]],gold)
  mass([[3,-6],[8,-7],[10,-5],[10,4],[7,6],[3,5]],'#6d4e59')
  rect(6,-1,3,3,'#f9d99d')
 }else{
  const tip=round(reach)+5
  mass([[tip-19,0],[tip-13,-5],[tip-6,-2],[tip+1,0],[tip-13,5]],ink)
  mass([[tip-18,0],[tip-13,-4],[tip,0],[tip-13,4]],steel)
  mass([[tip-18,0],[tip-13,-4],[tip,0]],edge)
  line(tip-17,0,tip-6,0,'#38628b',.8)
  rect(tip-19,-2,2,4,gold);rect(tip-18,-1,3,2,light)
 }
 ctx.restore()
}
function fallenProp(role,side,age,code){
 const flight=clamp01(age/.69)
 const bounce=clamp01((age-.69)/.23)
 const dir=side?-1:1
 const x=round(W/2-dir*(27-15*flight-4*bounce))
 const y=round(72-20*flight+115*flight*flight-7*sin(bounce*Math.PI))
 const tilt=-.38+flight*(Math.PI*2+.44)+.11*sin(bounce*Math.PI)
 const dx=round(13*Math.cos(tilt)),dy=round(13*Math.sin(tilt))
 ctx.save();ctx.translate(x,y);ctx.scale(dir*2,2)
 oval(0,round((169-y)/2),round(7+10*flight),1,'#522a3499')
 duelProp(role,-dx,-dy,dx,dy,code)
 ctx.restore()
 const dust=(age-.69)/.42
 if(dust>=0&&dust<=1&&!pixelStrike(ctx,'heavy-landing',x,168,side===1,dust,1.02)){
  for(let i=0;i<22;i++){
   const u=(i%2?1:-1)*(7+(i*7)%13+38*dust)
   const h=(5+(i*17)%14)*4*dust*(1-dust)
   const r=round((1-dust)*(2+i%4))
   if(r)oval(round(x+u),round(168-h),r,r,i%3?'#ffdf9da8':'#8c553965')
  }
  const shine=round(8*(1-dust))
  rect(x+dir*22-shine,163,shine*2,2,'#fff6bd')
  rect(x+dir*22,163-shine,2,shine*2,'#fff6bd')
 }
}
const clamp01=x=>Math.max(0,Math.min(1,x))
const smooth=x=>clamp01(x)**2*(3-2*clamp01(x))
function trail(x,dir,time,weight){
 for(let k=0;k<16;k++){
  const age=(time*1.7+k*.317)%1
  const size=round((1-age)*weight*(3+k%4))
  if(size>0)oval(round(x-dir*(25+age*56)),round(168-age*(6+k%10)),size,Math.ceil(size*.6),'#ffdb9688')
 }
}
// One continuous ride, then a single shared contact point per scored exchange.
export function duel(host,a,G,phase,sound,cues=[]){
 const {pair,exchanges,winner}=a.duel
 const roles=a.roles
 const v=gl?screen:stage
 if(v.parentNode!==host){host.prepend(v);v.dataset.mode=gl?'webgl2':'canvas'}
 enterRound(a.duel)
 const end=1.2+1.35*exchanges.length
 const time=round(phase*(end+1.65)*60)/60
 const i=Math.min(exchanges.length-1,Math.max(0,Math.floor((time-1.2)/1.35)))
 const beat=time-1.2-i*1.35
 const age=beat-.36
 const finish=time-end
 const arrived=smooth(time/1.2)
 const scored=exchanges[i].winner
 const settled=age>=.08?i:i-1
 const points=exchanges[settled]?.points||[0,0]
 const impact=age>=0&&age<.17
 const shake=impact?round(3*sin(age*86)*(1-age/.17)):0
 const heights=[58,74,62,58,74,62,58,74]
 const contact=round(heights[i]+((heights[i+1]??heights[i])-heights[i])*smooth((beat-.91)/.44))
 ctx=c2;camera(host,'duel',time);ctx.save()
 const offset=round(H*.54-114)
 ctx.translate(shake,offset)
 // Only a decided final exchange releases a prop. Tied duels stay mounted.
 const fallAge=finish+.79
 const loser=winner===null?null:1-winner
 const pack=[]
 for(let side=0;side<2;side++){
  const lost=winner!==null&&winner!==side
  const away=lost?smooth((finish-.36)/1.15):0
  const pivot=lost?smooth((finish-.09)/.4):0
  const dir=(side? -1:1)*(pivot>.5?-1:1)
  const running=Math.max(1-smooth((time-.85)/.38),lost?smooth((finish-.32)/.21):0)
  const recoil=scored!==null&&scored!==side?Math.max(0,1-Math.abs(age-.29)/.23):0
  const press=smooth((beat-.15)/.21)*(1-smooth((beat-.62)/.6))
  const x=24+89*arrived+press*3-recoil*2-away*210
  const fieldX=side?W-x:x
  const wind=smooth(beat/.16)*(1-smooth((beat-.16)/.2))
  const angle=finish>=0?(winner===side?-.67:.39)*smooth(finish/.32):
    -.62*wind-.34*(1-arrived)+.18*recoil
  if(running>0)trail(fieldX,dir,time,running)
  const officer=pair[side]
  pack.push([fieldX,dir,G[a.ids[officer]],roles[officer],side,time,running,press,recoil,contact,angle,1-.65*sin(pivot*Math.PI),lost&&fallAge>=0])
 }
 for(const args of pack)mounted(...args)
 for(const cue of cues){
  const t=.5+(time*1000-cue.contact)/680
  if(t<=0||t>=1)continue
  const rider=s=>[pack[s][0],82]
  const target=cue.defense?rider(cue.side):cue.at<1000?rider(1-cue.side):[W/2,contact]
  const incoming=cue.defense?1-cue.side:cue.side
  const g=G[a.ids[cue.slot]]
  warFx(ctx,cue.style,g,rider(cue.side),target,t,1.1,{dir:incoming===1?-1:1,ground:160-target[1]})
  seal(ctx,pick(cue.style,g).seal,rider(cue.side)[0]-8,12,t)
  if(sound&&t>=.5&&!impacts.has(cue)){
   impacts.add(cue);strikeSound(cue.style)
  }
 }
 if(loser!==null&&fallAge>=0)fallenProp(roles[pair[loser]],loser,fallAge,spriteCode(G[a.ids[pair[loser]]]))
 let flash=[0,0,0]
 if(age>=0&&age<.45){
  const skill=cues.some(c=>Math.abs(c.contact-(1560+1350*i))<1)
  if(a.version===9&&pixelStrike(ctx,'parry',W/2,contact,scored===1,age/.45,skill ? .63 : 1.02,skill ? .48 : 1)){
   flash=[.5,(contact+offset)/H,Math.max(0,.43-age*3)]
  }else{
   clearFrame(effectFrame)
   for(const flip of [false,true]){
    const effect=createFx(spark,{x:W/2,y:contact,flip,seed:11+i+(flip?7:0)})
    for(let step=0;step<round(age*60);step++)effect.update(1/60)
    effect.draw(effectFrame,'front')
   }
   composite(effectFrame,pixels.data,null)
   effects.getContext('2d').putImageData(pixels,0,0);ctx.drawImage(effects,0,0)
   flash=[.5,(contact+offset)/H,Math.max(0,1-age*6)]
  }
 }
 if(sound&&audio){
  const hoof=time<1.15||winner!==null&&finish>.44&&finish<1.38
  const landing=loser!==null&&fallAge>=.69&&fallAge<.88
  const hoofStep=Math.floor(time*5.6)
  const cue=landing?'drop':hoof?'hoof'+hoofStep:impact?'clash'+i:''
  if(cue&&sounded!==cue){
   sounded=cue
   if(landing)sample('drop',.36)
   else if(hoof){
    sample('hoof'+hoofStep%3,.32,.86+.06*(hoofStep%3))
    if(hoofStep%2===0)sample('hoof'+(hoofStep+1)%3,.17,.95,.08)
   }else sample('clash'+(i%3),.47,.92+(i%3)*.045)
  }
 }
 ctx.restore();present(flash)
 const health=exchanges[settled]?.health||[100,100]
 host.querySelector('.solo-score').textContent=a.duel.health?'체력 '+health.join(' : '):points.join('  :  ')
 host.querySelector('.solo-caption').textContent=loser!==null&&fallAge>=0&&finish<.88?
   G[a.ids[pair[loser]]].name+'  “크윽… 물러나겠다!”':finish>=0?
   (winner===null?'무승부 · 사기 보정 없음':(winner?'적군 ':'아군 ')+G[a.ids[pair[winner]]].name+' 승리  ·  전군 피해 +'+a.duel.buff+'%'):
   time<1.2?'출진':(i+1)+'차전  ·  '+exchanges[i].title
 if(a.duel.health&&finish<0){
  const line=host.querySelector('.solo-caption')
  const tags=exchanges[i].strikes.flatMap(h=>h.tags)
  if(time<1.2)line.textContent=a.duel.gear.map(k=>k||'미장착').join(' · ')
  else if(tags.length)line.textContent=(i+1)+'합 · '+tags.join(' · ')
 }
 return settled
}

// 결투장 전용 캔버스. 캠페인의 기마 장수와 성벽을 같은 좌표계로 그려요.
export function ride(canvas, pair, time, action, reduced){
 const old=ctx
 ctx=canvas.getContext('2d')
 const h=Math.max(196,round(W*canvas.clientHeight/Math.max(1,canvas.clientWidth)))
 const scale=Math.min(6,Math.max(2,Math.ceil(devicePixelRatio*canvas.clientWidth/W)),
  Math.max(1,Math.floor(Math.sqrt(3200000/(W*h)))))
 if(canvas.width!==W*scale||canvas.height!==h*scale){
  canvas.width=W*scale;canvas.height=h*scale
 }
 ctx.setTransform(scale,0,0,scale,0,0)
 backdrop(ctx,W,h,time,'duel')
 const {src,at,shot,down,heavy,guard,skills=[]}=action
 const positions=[]
 const age=time-at
 const hit=age>=0&&age<.38&&src!==undefined
 const run=reduced?0:1-smooth(time/.85)
 const reach=reduced||shot||src===undefined?0:smooth((age+.24)/.24)*(1-smooth((age-.095)/.39))
 const contact=shot?76:75+round(6*sin(at*7))
 ctx.save()
 const zoom=Math.min(1.16,h/294)
 ctx.translate(192,h*.51)
 ctx.scale(zoom,zoom)
 ctx.translate(-192, -98)
 if(hit&&!reduced)ctx.translate(round((heavy?5:2)*sin(age*103)*(1-age/.38)),0)
 for(const side of [0,1]){
  const g=pair[side], dir=side?-1:1, attacker=src===side
  const retreat=down===side&&!reduced?smooth(age/.95):0
  const recoil=!reduced&&hit&&!attacker?smooth((age-.045)/.12)*(1-smooth((age-.17)/.21))*(guard?.35:1):0
  const x=192-dir*(100+run*105-reach*(attacker?28:21)+recoil*19+retreat*180)
  positions.push([x,79])
  const speed=Math.max(run,retreat,reach)
  if(speed)trail(x,dir,time,speed)
  const role=g.skill==='archery'||g.code==='liubei'?'궁병':'창병'
  const angle=down!==undefined?-.72:shot?-.38: -.49*(1-reach)+(attacker?-.33:0)*sin(reach*Math.PI)
  const motion=pose(g.code,time,age,attacker,reduced?{}:action,speed)
  mounted(x,retreat>.28?-dir:dir,g,role,side,time,speed,attacker?reach:0,recoil,contact,angle,
          1-.8*sin(retreat*Math.PI),down===side,motion)
 }
 if(down!==undefined&&!reduced)fallenProp('창병',down,age,pair[down].code)
 if(shot&&!skills.length&&age<0){
  const d=src?-1:1,x=192+d*(104+age*1040)
  line(x-d*25,contact,x,contact,ink,2);line(x-d*18,contact,x,contact,gold,1)
 }
 if(hit&&!skills.length){
  const d=src?-1:1,x=shot?192+d*100:192
  const t=age/.38,k=heavy?1.45:1
  const tint=guard?'#95e7ff':'#ffbc42'
  for(let j=0;j<22;j++){
   const a=j*2.4,r=(5+t*(32+j%5*11))*k
   const u=Math.cos(a),v=sin(a),len=(1-t)*(4+j%4*4)
   line(x+u*r,contact+v*r,x+u*(r+len),contact+v*(r+len),j%2?tint:'#fff8cb',1+j%2)
  }
  if(!shot&&!guard)for(let j=0;j<56;j++){
   const a=-2.3+j*.047+t*1.4
   const size=Math.ceil(sin(j/56*Math.PI)*6*(1-t))
   rect(x+d*(Math.cos(a)*52-42),contact+sin(a)*55,size,size,j<28?tint:'#fff5bd')
  }
 }
 if(!reduced&&Math.abs(age)<.34)for(const {side,style,defense} of skills){
  const t=.5+age/.68,g=pair[side],from=positions[side]
  const to=defense?from:positions[1-side]
  warFx(ctx,style,g,from,to,t,1.35,{dir:(defense?1-side:side)?-1:1,ground:164-to[1]})
  seal(ctx,pick(style,g).seal,from[0]+(side?28:-45),42,t)
 }
 ctx.restore()
 ctx=old
}
