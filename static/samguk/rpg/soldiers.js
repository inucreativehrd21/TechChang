import {officer} from './officers.js?v=13'
const ink='#242034',gold='#ffca66',cream='#ffe9b3'
const banners=['#284d99','#a93230']
const caches=new Map()
export const strength=(hp,max)=>max?Math.ceil(12*hp/max):0

// Small pixel tiles are shared by the regiments and the village drill yards.
function tile(role,red,step,swing){
 const key=[role,red,step,swing].join('/')
 if(caches.has(key))return caches.get(key)
 const s=document.createElement('canvas')
 s.width=56;s.height=44
 const c=s.getContext('2d')
 c.translate(18,40)
 const b=(x,y,w,h,col)=>{c.fillStyle=col;c.fillRect(x,y,w,h)}
 const l=(x,y,u,v,w,col)=>{
  const n=Math.max(1,Math.abs(x-u),Math.abs(y-v))
  for(let i=0;i<=n;i++)b(Math.round(x+(u-x)*i/n),Math.round(y+(v-y)*i/n),w,w,col)
 }
 const coat=banners[+red],edge=red?'#fb8050':'#61bbee'
 b(-9,-1,19,3,'#37223755');b(-6,-2,12,4,'#34213c42')
 for(const dir of [-1,1]){
  b(dir*(4+step)-2,-8,5,8,ink);b(dir*(4+step),-6,3,2,'#976047')
 }
 c.translate(swing,step===1?-1:0)
 b(-7,-17,15,12,ink);b(-6,-16,12,8,coat);b(-6,-10,12,2,gold)
 b(-8,-16,6,6,ink);b(-7,-15,6,4,edge);b(3,-16,9,5,ink);b(7,-15,4,3,'#ec9d66')
 b(-7,-27,14,12,ink);b(-2,-23,10,6,'#c96d44');b(0,-23,8,4,cream);b(4,-22,3,3,ink)
 b(-5,-30,10,4,ink);b(-8,-27,16,5,ink);b(-6,-27,12,3,coat)
 b(-4,-28,8,2,edge);b(-9,-25,19,2,red?gold:edge);b(-6,-22,3,5,coat)
 if(role==='궁병'){
  for(const d of [-1,1]){
   l(14,-14,10,-14+d*12,2,ink);l(14,-14,10,-14+d*11,1,gold)
   l(10,-14+d*11,6-swing,-14,1,cream)
  }
  l(5-swing,-14,19,-14,1,ink)
 }else if(role==='방패병'){
  b(2+swing,-18,12,15,ink);b(3+swing,-17,10,13,gold)
  b(4+swing,-16,8,11,coat);b(6+swing,-13,4,5,edge);b(7+swing,-12,2,2,cream)
 }else{
  const tip=22+3*swing,ty=-26+4*swing
  l(-5,-7,tip,ty,3,ink);l(-4,-6,tip,ty,1,gold)
  b(tip-3,ty,4,5,'#ef4735');b(tip,ty-1,6,3,ink);b(tip+1,ty-1,4,2,'#e6faff')
 }
 caches.set(key,s)
 return s
}
export function foot(c,x,y,role,red,step=0,swing=0){
 c.drawImage(tile(role,red,step,swing),x-9,y-20,28,22)
}
export function battalion(c,g,enemy,role,count,time,actor,sprite,live){
 if(!count)return
 const sign=enemy?-1:1
 c.save();c.scale(sign,1)
 const color=banners[+enemy]
 // Captain and fluttering standard stay just behind the ranks.
 c.fillStyle=ink;c.fillRect(-28,-34,1,29)
 c.fillStyle=gold;c.fillRect(-29,-35,3,2)
 for(let q=0;q<11;q++){
  const y=Math.round(Math.sin(time*6+q*.35))
  c.fillStyle=color;c.fillRect(-28-q,-32+y,1,10)
  c.fillStyle=gold;c.fillRect(-28-q,-32+y,1,1)
  if(q>2&&q<8)c.fillRect(-28-q,-29+y+Math.abs(q-5),1,2)
 }
 c.save();c.translate(-26,-5)
 if(sprite){
  const step=actor.walk?Math.round(Math.sin(time*18)):0
  c.translate(actor.attack*3,step)
  c.rotate(actor.stunned?-.18:actor.attack*.14)
  c.imageSmoothingEnabled=true
  c.imageSmoothingQuality='high'
  if(live)c.drawImage(sprite,-18,-33,36,36)
  else c.drawImage(sprite,-16,-31,32,32)
 }else{
  c.scale(.53*sign,.53)
  officer(c,0,0,g,enemy,time,actor.walk,actor.attack,actor.stunned,false,role,false)
 }
 c.restore()
 // Casualties open gaps at the back, leaving the line of contact intact.
 for(let row=0;row<3;row++)for(let col=3;col>=0;col--){
  const index=col*3+[1,0,2][row]
  if(index>=count)continue
  const sway=Math.sin(time*20+index*3)
  const step=actor.walk?Math.round(sway):0
  const x=16-col*10+(row%2)*2+(actor.stunned?-2:0)
  const y=-21+row*10+(step===1?-1:0)
  c.save();c.translate(x,y);c.scale(.84,.84)
  foot(c,0,0,role,enemy,step,Math.round(actor.attack*2))
  c.restore()
 }
 c.restore()
}
