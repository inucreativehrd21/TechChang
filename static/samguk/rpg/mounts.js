// Atlas coordinates use a 560-unit reference width. The saddle is the origin.
const atlas={}
function load(name){
 return new Promise(resolve=>{
  const img=new Image()
  img.onload=()=>{atlas[name]=img;resolve()}
  img.onerror=()=>resolve()
  img.src=new URL('./'+name+'.webp?v=1',import.meta.url).href
 })
}
let ready
export const prepareMounts=()=>ready??=Promise.all(['idle','steeds','blades','boot','swords'].map(load))
const mounts={zhaoyun:0,machao:0,liubei:0,guanyu:1,lubu:1,zhangfei:2,caocao:2,huangzhong:3}
const index=code=>mounts[code]??[...code].reduce((v,ch)=>(v*31+ch.charCodeAt(0))%4,0)
// Isolate the two pairs of legs at their joints. Keep the saddle and
// breastplate above both hinges so the cut lines stay inside the tack.
const strides=new Map()
function gallop(c,sheet,i,left,top,u,phase){
 let parts=strides.get(i)
 if(!parts){
  const hind=[[0,187],[44,171],[58,138],[109,144],[102,248],[0,248]]
  const fore=[[183,130],[217,114],[235,122],[280,117],[280,232],[179,232]]
  const outline=(p,points)=>{
   p.moveTo(...points[0])
   for(const xy of points.slice(1))p.lineTo(...xy)
   p.closePath()
  }
  parts=[hind,fore,null].map(shape=>{
   const tile=document.createElement('canvas')
   tile.width=560;tile.height=520
   const p=tile.getContext('2d')
   p.scale(2,2)
   p.beginPath()
   if(shape)outline(p,shape)
   else{
    p.rect(0,0,280,260)
    outline(p,hind);outline(p,fore)
   }
   p.clip('evenodd')
   p.drawImage(sheet,left*u,top*u,280*u,260*u,0,0,280,260)
   return tile
  })
  strides.set(i,parts)
 }
 function leg(tile,x,y,angle){
  c.save();c.translate(x,y);c.rotate(angle)
  c.drawImage(tile,-x,-y-4,280,264);c.restore()
 }
 leg(parts[0],79,149,-.22*(1+Math.sin(phase)))
 leg(parts[1],204,132,.18*(1+Math.sin(phase+.7)))
 c.drawImage(parts[2],0,0,280,260)
}
export function mount(c,code,time,run,bob,hurt){
 const running=run>.24&&atlas.steeds
 const sheet=running||atlas.idle
 if(!sheet)return null
 const i=index(code),u=sheet.width/560
 const left=i%2*280,top=i<2?0:273
 const seat=running?102:101
 const height=running?32:35
 const y=-height+bob*.5-hurt
 const phase=time*22
 const w=running?71:68
 const scale=w/280
 c.save()
 c.translate(0,y)
 c.imageSmoothingEnabled=true
 c.imageSmoothingQuality='high'
 // Keep planted hooves at the baseline as the saddle rises and falls.
 const sy=running?scale:-y/139
 c.scale(scale,sy)
 c.translate(i%2?-141:-144,-seat)
 if(running)gallop(c,sheet,i,left,top,u,phase)
 else c.drawImage(sheet,left*u,top*u,280*u,260*u,0,0,280,260)
 c.restore()
 return y
}

export function ridingBoot(c,seat,bend,time,run){
 const lift=Math.sin(time*22)*run
 if(atlas.boot){
  c.save()
  c.translate(-2,seat-4)
  c.rotate(.06*lift-.025*bend)
  c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high'
  c.drawImage(atlas.boot,-3,-2,17,22)
  c.restore()
  return
 }
 c.save()
 c.translate(0,seat)
 c.lineCap='round'
 function line(x,y,u,v,color,width){
  c.strokeStyle=color;c.lineWidth=width
  c.beginPath();c.moveTo(x,y);c.lineTo(u,v);c.stroke()
 }
 const k=7+bend*.5,b=1-lift
 const dark='#201728',leather='#603834',gold='#e7b561'
 line(-3,-3,b,16,dark,1.6)
 line(-3,-3,b,16,'#be864b',.65)
 line(-2,-3,k,4,dark,8)
 line(-2,-3,k,4,'#442d3e',6)
 line(-3,-4,k,3,'#865249',2)
 line(k,4,b,14,dark,5.8)
 line(k,4,b,14,leather,4)
 for(let j=0;j<4;j++){
  const x=k+(b-k)*j*.21
  line(x-1.7,3+j*2.1,x+1.8,5+j*2.1,dark,1.8)
  line(x-1.6,2.7+j*2.1,x+1.7,4.7+j*2.1,j?gold:'#ffdf8c',.9)
 }
 line(b,13,b+5,14,dark,4.4)
 line(b-.3,12.5,b+4.5,13.5,'#68413b',2)
 line(b-1,16,b+6,16,'#241a26',1.9)
 line(b,16,b+5,16,gold,.8)
 line(b+4,13,b+5,16,gold,.8)
 c.restore()
}

const tips=[[17,90,54,174],[100,176,137,174],[177,281,228,174],
 [287,341,312,174],[344,452,400,174],[451,560,504,145]]
export const fanUser=code=>['zhugeliang','simayi','pangtong','zhouyu','luxun','guojia','xunyu','diaochan'].includes(code)
export function weaponArt(c,code,kind,reach){
 const img=atlas.blades
 const fan=fanUser(code)
 if(!fan&&(kind==='sword'||code==='liubei'||code==='caocao')){
  if(!atlas.swords)return false
  const row=code==='liubei'?0:code==='caocao'?1:index(code)%3
  const span=(reach+2)/344
  c.save()
  c.scale(span,span)
  c.translate(-54,-22-row*44)
  const top=[0,45,89][row],base=[45,89,134][row]
  c.beginPath()
  c.moveTo(0,top);c.lineTo(335,top);c.lineTo(400,row===2?82:top)
  c.lineTo(400,row===1?82:base);c.lineTo(335,base);c.lineTo(0,base)
  c.closePath();c.clip()
  c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high'
  c.drawImage(atlas.swords,0,0,400,134)
  c.restore()
  return true
 }
 if(!img)return false
 const n=fan?5:code==='lubu'?2:code==='zhangfei'?3:code==='guanyu'||kind==='glaive'?1:kind==='axe'?4:0
 const [l,r,axis,h]=tips[n],u=img.width/560
 const size=Math.min(fan?22:n===0?18:21,reach*.87)
 const collar=reach-size+1
 const tail=fan?-3:-20
 const shaft=c.createLinearGradient(0,-1.55,0,1.55)
 ;['#160f20','#c39e6f',n===1?'#106358':n===2?'#a32629':'#334468','#1c1625'].forEach((t,i)=>shaft.addColorStop(i/3,t))
 c.fillStyle=shaft;c.fillRect(tail,-1.55,collar-tail+1,3.1)
 for(const x of [tail,tail+2,collar-1]){
  c.fillStyle='#9b512e';c.fillRect(x,-1.9,1.8,3.8)
  c.fillStyle='#ffdb7d';c.fillRect(x,-1.7,.85,2.8)
 }
 c.save()
 c.translate(reach,0);c.rotate(Math.PI/2)
 c.imageSmoothingEnabled=true;c.imageSmoothingQuality='high'
 const scale=size/(h-(fan?20:n===4?23:0))
 c.drawImage(img,l*u,0,(r-l)*u,h*u,(l-axis)*scale,size-h*scale,(r-l)*scale,h*scale)
 c.restore()
 return true
}
