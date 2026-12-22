import {fanUser} from './mounts.js?v=1'
import {fighters,women} from './fighters.js?v=1'
// Cut in 384-unit illustration coordinates. Each piece pivots around its own
// joint. The reins, fingers and the weapon are rendered separately.
const anatomy={
 guanyu:{
  waist:[200,181],neck:[197,101],shoulder:[149,133],elbow:[127,184],hand:[140,224],
  head:[0,0,253,0,243,98,238,123,207,116,186,101,152,97,59,141,0,143],
  chest:[144,106,202,95,229,100,257,121,259,150,249,178,275,230,236,265,157,260,147,201,168,154,146,142],
  cape:[145,141,121,167,48,199,0,238,0,337,93,339,152,268,158,248,115,251,100,193],
  upper:[150,93,182,113,173,144,151,189,121,208,99,191,91,151,136,94],
  sleeve:[112,188,125,182,138,186,144,218,154,226,139,241,126,236],
  beard:[185,92,215,84,238,129,253,219,246,245,224,211,207,157],
  shade:'#125439',edge:'#70bc6b'
 },
 lubu:{
  waist:[212,182],neck:[199,105],shoulder:[151,133],elbow:[132,179],hand:[146,227],
  head:[0,0,261,0,245,108,217,114,178,102,169,88,103,66,60,191,0,196],
  chest:[136,112,178,98,216,109,243,104,266,124,248,163,255,208,281,247,197,269,152,208,174,163],
  cape:[156,121,86,169,0,216,0,340,86,334,125,255,116,218,96,176],
  upper:[113,116,144,96,170,91,188,105,181,128,157,167,161,194,114,200,100,167],
  sleeve:[111,186,137,177,154,211,163,234,136,247,127,216],
  shade:'#7a1d29',edge:'#e55c42'
 },
 zhangfei:{
  waist:[209,186],neck:[193,110],shoulder:[138,144],elbow:[104,189],hand:[116,225],
  head:[50,39,258,38,260,119,232,134,198,123,180,108,155,110,61,139],
  chest:[145,125,185,105,237,119,266,134,245,178,277,237,221,258,113,270,150,183,130,149],
  cape:[155,197,81,243,65,329,131,275,191,252],
  upper:[140,105,170,124,159,160,118,193,83,189,88,150,101,114],
  sleeve:[78,190,102,175,118,184,133,222,130,243,95,244],
  shade:'#932517',edge:'#fdba60'
 },
 zhaoyun:{
  waist:[212,181],neck:[202,106],shoulder:[157,131],elbow:[135,181],hand:[143,226],
  head:[24,0,265,0,257,105,224,116,184,101,177,94,135,88,66,135,18,121],
  chest:[153,112,200,97,248,117,253,145,242,175,276,235,220,257,165,228,173,162,150,147],
  cape:[140,110,90,140,0,147,0,337,114,269,119,222,101,172,191,119],
  upper:[128,97,187,107,181,143,161,190,119,198,108,179,118,137],
  sleeve:[125,182,150,180,154,216,158,241,127,247,128,214],
  shade:'#2d4d91',edge:'#d8f0ff'
 },
 liubei:{
  waist:[204,180],neck:[190,104],shoulder:[150,131],elbow:[141,182],hand:[143,224],
  head:[143,19,250,19,242,107,204,115,168,101,139,89],
  chest:[144,113,183,97,229,110,247,136,235,173,267,233,229,253,161,216,180,148],
  cape:[154,109,98,147,0,147,0,328,100,320,113,249,107,208,137,168],
  upper:[116,135,144,99,188,108,171,154,171,190,144,205,106,188],
  sleeve:[125,187,143,178,159,191,154,211,160,225,149,241,128,234],
  shade:'#883025',edge:'#ffdd94'
 },
 caocao:{
  waist:[212,181],neck:[199,108],shoulder:[155,135],elbow:[147,192],hand:[164,238],
  head:[144,0,260,0,252,114,223,124,184,104,173,98,138,99],
  chest:[133,111,178,92,218,107,263,126,252,144,261,211,241,223,202,249,161,214,166,167],
  cape:[136,138,97,167,0,159,0,333,100,290,99,204],
  upper:[104,145,123,104,186,116,175,147,171,201,126,222,108,190],
  sleeve:[121,185,158,179,174,224,181,242,162,257,151,241,102,253],
  shade:'#40245c',edge:'#b488d4'
 }
}

// Match the neck, shoulder and belt to each new sprite. The standing
// weapon stays outside the masks so the hands can take a moving grip.
function joints(code){
 if(anatomy[code])return anatomy[code]
 const [x,margin,shade]=fighters[code]
 const y=Math.round(93+margin*.65)
 const point=(dx,dy)=>[x+dx,y+dy]
 const shape=(...coords)=>coords.map((v,i)=>v+(i%2?y:x))
 const a={
  waist:point(2,96),neck:point(0,0),shoulder:point(-49,36),
  elbow:point(-66,86),hand:point(-57,137),shade,edge:'#daa765',
  head:shape(-139,-133,82,-133,73,-52,68,-31,66,6,23,20,-19,3,-37,-10,-82,-15,-157,18),
  chest:shape(-52,16,-21,-8,24,0,46,15,49,49,37,76,46,139,15,160,-35,143,-26,103,-32,66),
  cape:shape(-69,31,-109,66,-242,119,-255,223,-129,219,-112,167,-112,74),
  upper:shape(-88,31,-69,9,-40,0,-23,20,-33,57,-47,94,-88,99,-97,67),
  sleeve:shape(-86,75,-52,74,-42,131,-55,144,-78,141,-87,91)
 }
 if(women[code]){
  // The silk sleeves hang closer to the waist than the armoured sleeves.
  a.shoulder=point(-42,39)
  a.elbow=point(-54,83)
  a.hand=point(-49,133)
  a.head=shape(-168,-124,79,-124,72,-23,61,17,7,25,-19,15,-46,1,-149,42)
  a.upper=shape(-66,32,-41,6,-19,22,-23,61,-36,90,-71,95,-80,72)
  a.sleeve=shape(-83,70,-41,72,-30,131,-55,149,-89,135)
  a.cape=shape(-62,17,-87,44,-183,62,-190,210,-120,221,-90,158,-80,85)
 }
 anatomy[code]=a
 return a
}

const cache=new Map()
const unit=.157
function part(code,source,name){
 const key=code+name
 if(cache.has(key))return cache.get(key)
 const outline=joints(code)[name]
 const c=document.createElement('canvas')
 c.width=c.height=384
 const pen=c.getContext('2d')

 pen.beginPath()
 for(let i=0;i<outline.length;i+=2)pen.lineTo(outline[i],outline[i+1])
 pen.closePath();pen.clip()
 pen.imageSmoothingQuality='high'
 pen.drawImage(source,0,0,384,384)
 if(cache.size>=96)cache.delete(cache.keys().next().value)
 cache.set(key,c)
 return c
}

const mix=(a,b,t)=>a+(b-a)*t
const clamp=x=>Math.min(1,Math.max(0,x))
const ease=x=>clamp(x)**2*(3-2*clamp(x))
const rotate=([x,y],a)=>[x*Math.cos(a)-y*Math.sin(a),x*Math.sin(a)+y*Math.cos(a)]
const length=([x,y])=>Math.hypot(x,y)
const sub=([x,y],[u,v])=>[x-u,y-v]
const add=([x,y],[u,v])=>[x+u,y+v]
const angle=([x,y])=>Math.atan2(y,x)
const polar=(a,r)=>[r*Math.cos(a),r*Math.sin(a)]

// Draw the elbow on the lower side of the shoulder-to-wrist line.
// Clamp reach instead of scaling the arm to fit an unreachable target.
function arm(s,target,a,b){
 const delta=sub(target,s)
 const dist=Math.max(Math.abs(a-b)+.02,Math.min(a+b-.02,length(delta)))
 const dir=angle(delta)
 const bend=Math.acos(Math.min(1,Math.max(-1,(dist*dist+a*a-b*b)/(2*dist*a))))
 const elbow=add(s,polar(dir+bend,a))
 return {elbow,hand:add(s,polar(dir,dist))}
}

// Contact is t = 0. A short stop keeps both weapons together on the impact frame.
export function pose(code,time,age,attack,action,run){
 const {heavy,guard,shot,down,src,variant=0}=action
 const spear=code==='zhaoyun'||code==='zhangfei'||fighters[code]?.[3]==='spear'
 const sword=fanUser(code)||code==='caocao'||code==='liubei'||fighters[code]?.[3]==='sword'
 const thrust=spear?variant%3!==2:sword&&variant%3===1
 const active=src!==undefined
 const charge=active?ease((age+.34)/.18)*(1-ease((age+.16)/.16)):0
 const hit=active?ease((age+.16)/.16)*(1-ease((age-.065)/.19)):0
 const follow=active?ease((age-.06)/.16)*(1-ease((age-.22)/.28)):0
 const lift=active?ease((age+.31)/.22)*(1-ease((age-.08)/.32)):0
 const hurt=active&&!attack?ease((age-.025)/.1)*(1-ease((age-.13)/.32)):0
 const breath=Math.sin(time*4+.8)
 let lean=.025*breath+.11*run,reach=0,raise=0,blade=-.79+.045*breath,drop=0
 if(fanUser(code))blade+=.16
 if(down!==undefined){
  lean+=.43*run
  blade=-1.17
 }else if(attack){
  const strength=heavy?1.18:1
  lean+=strength*(-.32*charge+.39*hit+.32*follow)
  drop=charge+hit*2+follow*3
  reach=(thrust?-7:2)*charge+hit*(thrust?6:4)+4*follow
  raise=(thrust?-3:7)*charge-hit*2-6*follow
  blade+=(thrust?.69:-.75)*charge+.54*hit+(thrust?.51:1.1)*follow
  if(shot){lean=.18*lift;reach=lift*5;raise=3*lift;blade=-.14}
 }else{
  lean+=.18*lift-hurt*(guard?.22:heavy?.81:.57)
  drop=lift*3-hurt*3
  raise=lift*(guard?6:2)-hurt*4
  reach=3*lift-7*hurt
  blade+=lift*(guard?-.46:.35)-hurt*.65
 }
 return {lean,reach,raise,blade,drop,hurt,hit:shot?0:hit,charge,follow,sword,thrust,attack,guard}
}

export function articulated(c,source,code,y,time,run,motion,contact,disarmed,weapon){
 const a=joints(code)
 const {lean,reach,raise,blade,drop,hurt,hit,charge,follow,sword}=motion
 const hip=[0,y-12+drop]
 const local=(p,q)=>sub(p,q).map(v=>v*unit)
 const at=p=>add(hip,rotate(local(p,a.waist),lean))
 const s=at(a.shoulder), neck=at(a.neck)
 const len1=length(local(a.elbow,a.shoulder)),len2=length(local(a.hand,a.elbow))
 const aim=[s[0]+(fanUser(code)?14:9)+reach,s[1]+6-raise]
 const {elbow,hand}=arm(s,aim,len1,len2)
 const dir=mix(blade,angle(sub(contact,hand)),hit)
 const front=add(hand,polar(dir,8.5))
 function piece(name,origin,target,angle){
  c.save();c.translate(...target);c.rotate(angle)
  c.drawImage(part(code,source,name),-origin[0]*unit,-origin[1]*unit,384*unit,384*unit)
  c.restore()
 }
 function stroke(from,to,width,color){
  c.strokeStyle=color;c.lineWidth=width;c.lineCap='round'
  c.beginPath();c.moveTo(...from);c.lineTo(...to);c.stroke()
 }
 const outline='#201621',gold='#e4a649'
 c.save()
 c.imageSmoothingEnabled=true
 c.imageSmoothingQuality='high'
 // The inside fold connects the trailing edge with the moving shoulder.
 const capeAngle=Math.max(-.22,lean*.46)+.24*run+.09*Math.sin(time*8)-.09*follow
 if(code!=='zhangfei'){
  const trailing=offset=>add(s,rotate(offset,capeAngle))
  c.beginPath()
  c.moveTo(...s)
  c.lineTo(...trailing([-10,8]))
  c.lineTo(...trailing([-12,18]))
  c.lineTo(...add(hip,[0,7]))
  c.lineTo(...neck)
  c.closePath()
  c.fillStyle=a.shade;c.fill()
  stroke(trailing([-11,17]),add(hip,[-1,6]),.6,gold)
 }
 piece('cape',a.shoulder,s,capeAngle)
 if(code!=='zhangfei'){
  c.save()
  c.translate(...s);c.rotate(capeAngle)
  for(let i=0;i<3;i++){
   const tail=-12-i*1.8,edge=6+i*4
   c.beginPath();c.moveTo(1,1)
   c.quadraticCurveTo(-6,edge-4,tail,edge)
   c.quadraticCurveTo(-6,edge+1,3,5)
   c.fillStyle=a.shade;c.fill()
   c.beginPath();c.moveTo(1,2)
   c.quadraticCurveTo(-7,edge,tail,edge)
   c.quadraticCurveTo(-6,edge+2,1,2)
   c.fillStyle=i%2?'#180f2b75':'#fff2cf40';c.fill()
  }
  c.restore()
 }
 const farShoulder=at([a.waist[0]+35,a.shoulder[1]])
 const farHand=sword?[13+lean*9,y-15+raise*.36]:front
 const farElbow=arm(farShoulder,farHand,9,10).elbow
 for(const [width,tint] of [[5,outline],[4.1,a.shade],[.8,a.edge]]){
  stroke(farShoulder,farElbow,width,tint)
  stroke(farElbow,farHand,width*.79,tint)
 }
 if((code==='liubei'||code==='musashi')&&!disarmed){
  const tip=add(farHand,polar(-.36-.9*charge+.76*follow,17))
  weapon(farHand,tip)
 }
 // Overlapping jacket and collar close the gaps under the rotating joints.
 stroke(add(hip,[-4,8]),add(s,[-1,2]),9,a.shade)
 stroke(hip,neck,10,a.shade)
 stroke(s,hip,7,a.shade)
 piece('chest',a.waist,hip,lean)
 const nod=.44*lean+.14*charge+.22*follow-.17*hurt+.03*Math.sin(time*5)
 piece('head',a.neck,neck,nod)
 if(a.beard)piece('beard',a.neck,neck,nod*.36+.15*run+.06*Math.sin(time*7))
 if(!disarmed){
  const span=mix(sword?26:39,Math.max(sword?16:24,length(sub(contact,hand))),hit)
  const start=sword?hand:front
  if(motion.attack&&hit>.08){
   c.save()
   c.globalAlpha=hit*.68
   for(let i=1;i<=4;i++){
    const arc=dir-(motion.thrust?0:i*.10)
    const tip=add(hand,polar(arc,span-(motion.thrust?i*2:1)))
    const tail=add(hand,polar(arc,span-7-i*2))
    stroke(tail,tip,1.5-i*.24,i===1?'#fffdcd':'#ffbf51')
   }
   c.restore()
  }
  weapon(start,add(hand,polar(dir,span)))
  if(!sword){
   stroke(hand,front,2.2,outline)
   stroke(hand,front,1.1,'#526276')
  }
 }
 function fist([x,y]){
  c.fillStyle=outline;c.beginPath();c.arc(x,y,2.2,0,Math.PI*2);c.fill()
  c.fillStyle='#ae6b42';c.beginPath();c.arc(x,y,1.85,0,Math.PI*2);c.fill()
  c.fillStyle='#ffdda5';c.fillRect(x-1.3,y-1.4,2.5,1)
 }
 fist(farHand)
 stroke(s,elbow,5,a.shade)
 stroke(elbow,hand,3.4,outline)
 stroke(elbow,hand,2.6,a.shade)
 stroke(add(elbow,[.6,0]),add(hand,[.6,0]),.6,a.edge)
 piece('upper',a.shoulder,s,angle(sub(elbow,s))-angle(sub(a.elbow,a.shoulder)))
 piece('sleeve',a.elbow,elbow,angle(sub(hand,elbow))-angle(sub(a.hand,a.elbow)))
 const cuff=add(hand,polar(angle(sub(elbow,hand)),3))
 stroke(cuff,add(cuff,polar(angle(sub(elbow,hand)),.5)),3.1,gold)
 fist(hand)
 c.restore()
}
