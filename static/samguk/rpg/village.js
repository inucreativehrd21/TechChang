const density=2
import {kinds} from './estate.js?v=5'
const round=Math.round,sin=Math.sin
const ink='#392e42',beam='#743836',brick='#b85236',lit='#ed8e47',cream='#ffe6a3',gold='#ffc44d'
const roofs=[
 ['#602b38','#9c3b35','#d35a38','#ff994e'],
 ['#272b4a','#354468','#516fa1','#84b1d7'],
 ['#213548','#27606c','#418982','#82c4a3'],
 ['#78452e','#be7237','#eda643','#ffda6c'],
 ['#242540','#303957','#405a83','#759ece']
]
export function village(canvas,e,buttons,reduce){
 let c,W,H,plots,ground,frame,seed=724,t=0,last=0
 const random=n=>Math.floor(((seed=seed*16807%2147483647)/2147483647)*n)
 const b=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(round(x),round(y),round(w),round(h))}
 function line(x,y,u,v,color,width=1){
  const n=Math.max(1,Math.abs(x-u),Math.abs(y-v))
  for(let i=0;i<=n;i++)b(x+(u-x)*i/n,y+(v-y)*i/n,width,width,color)
 }
 function ellipse(x,y,w,h,color){
  for(let i=-h;i<=h;i++){
   const r=round(w*Math.sqrt(1-i*i/(h*h)))
   b(x-r,y+i,1+2*r,1,color)
  }
 }
 // Draw directly on the half-unit grid. Downsampling a battle tile used
 // to discard a different set of facial pixels at each walking pose.
 function villager(x,y,role,facing,step,drill=0){
  const night='#1e2037',blue='#305898',sky='#79cef1',skin='#ffd292'
  c.save()
  c.setTransform(facing,0,0,1,round(x*density),round(y*density))
  b(-7,-1,15,2,'#36233866')
  b(-4,-3,3,3,night);b(1,-3,3,3,night)
  b(-4-step,-1,4,1,night);b(1+step,-1,4,1,night)
  c.translate(0,step===1?-1:0)
  // Tunic, contrasting sash, shoulder and hands.
  b(-5,-10,10,8,night);b(-4,-9,8,6,blue)
  b(-4,-6,8,1,gold);b(1,-6,2,1,cream)
  b(-6,-9,4,4,night);b(-5,-9,3,2,sky);b(-5,-6,2,2,skin)
  b(3,-9,4,3,night);b(4,-9,2,2,skin)
  // One unbroken dark rim, a lit cheek and a two-pixel eye.
  b(-5,-15,10,6,night);b(-1,-14,6,4,'#c97750')
  b(0,-14,5,3,skin);b(3,-14,1,2,night)
  b(-4,-14,2,4,blue);b(-4,-13,1,2,sky)
  b(-3,-19,7,2,night);b(-5,-17,10,3,night)
  b(-2,-18,5,1,sky);b(-4,-17,8,2,blue)
  b(-6,-16,12,2,night);b(-5,-16,10,1,sky);b(0,-17,2,2,gold)
  if(role==='방패병'){
   b(2+drill,-10,7,9,night);b(3+drill,-9,5,7,gold)
   b(4+drill,-8,3,5,blue);b(5+drill,-6,1,2,cream)
  }else if(role==='궁병'){
   for(const d of [-1,1]){
    line(8,-8,6,-8+6*d,night)
    line(7,-8,5,-8+6*d,gold)
   }
   b(5,-13,1,11,cream);b(5,-8,6,1,night)
  }else{
   line(3,-5,9+drill,-16+drill,night)
   b(8+drill,-15+drill,3,2,'#ce4237');b(9+drill,-17+drill,2,2,night)
   b(10+drill,-17+drill,1,1,cream)
  }
  c.restore()
 }
 function tree(x,y,pink=false){
  const [deep,mid,top,edge]=pink?['#913e5a','#d65d76','#ff9b95','#ffd8b1']:['#23504a','#347050','#67a74f','#acd85e']
  ellipse(x+1,y,13,4,'#1d464654')
  b(x-2,y-16,5,17,ink);b(x-1,y-12,2,11,'#975038')
  line(x,y-4,x+7,y-14,beam,2)
  for(const [dx,dy,r] of [[-6,-14,8],[6,-14,8],[-2,-21,10],[5,-23,6],[0,-27,6]]){
   ellipse(x+dx,y+dy,r,r-1,deep)
   ellipse(x+dx-1,y+dy-2,r-1,r-2,mid)
   ellipse(x+dx-2,y+dy-4,r-3,r-4,top)
   for(let i=0;i<4;i++)b(x+dx-4+random(8),y+dy-r+random(4),2,2,edge)
  }
 }
 const water=y=>W*.5+Math.min(W*.44,220)+16*sin(y*.038)+9*sin(y*.082)
 function terrain(){
  seed=724
  const sky=round(H*.21)
  b(0,0,W,H,'#93c560')
  for(let i=0;i<14;i++)b(0,i*sky/14,W,Math.ceil(sky/14)+1,['#5799c2','#65aace','#79b8d6','#8bc8db','#a4d6db','#b2dcd9','#c6e6d6','#f3ecba'][Math.min(7,i)])
  for(let i=0;i<W;i++){
   for(let layer=0;layer<3;layer++){
    const top=sky*(.36+.21*layer+.14*sin(i*.027+layer*6)+.06*sin(i*.095+layer*4)) + random(3)
    b(i,top,1,sky-top+10,['#79adab','#548b81','#42735c'][layer])
   }
  }
  for(let i=0;i<2200;i++){
   const x=random(W),y=sky+random(H-sky)
   b(x,y,2+random(10),random(3)+1,i%2?'#c1d85c80':'#518d4859')
   if(i%5===0){b(x,y,2,3,'#548f4e');b(x+3,y-1,1,3,'#649a47')}
  }
  for(let y=sky;y<H;y++){
   const x=water(y)
   for(const [r,col] of [[24,'#67884c'],[21,'#b39259'],[18,'#497273'],[16,'#3299ab'],[12,'#4ebbc0']])b(x-r,y,r*2,1,col)
   if(y%3===0)b(x-15+random(30),y,4,1,'#99eee0')
  }
  // Branching walkways and a bridge across the eastern stream.
  const join=[W/2,H*.55],paths=plots.map(q=>[join,q])
  const ford=round(H*.71)
  paths.push([join,[W/2,H]],[join,[0,H*.7]],[join,[W,ford]])
  for(const [r,col] of [[11,'#7a9f4c'],[9,'#cd9d58'],[8,'#edc57e']])
   for(const [[x,y],[u,v]] of paths)line(x-r,y-r,u-r,v-r,col,2*r)
  for(const [[x,y],[u,v]] of paths)for(let j=0;j<60;j++){
   const p=random(100)/100
   b(x+(u-x)*p+random(14)-7,y+(v-y)*p+random(14)-7,3+random(4),1,j%2?'#dcaf6c':'#ffe198')
  }
  const fy=round(join[1]+(ford-join[1])*Math.min(W*.44,220)*2/W),fx=water(fy)
  for(let i=-31;i<32;i+=4){
   const y=fy-3+round(i*i/170)
   b(fx+i,y-10,4,24,beam);b(fx+i,y-10,3,21,'#c6743c');b(fx+i,y-9,1,17,'#f5b961')
   if((i+31)%12===0)for(const k of [-10,10]){b(fx+i,y+k-5,4,9,ink);b(fx+i,y+k-5,4,2,gold)}
  }
  for(let i=0;i<130;i++){
   const x=random(W),y=sky+random(H-sky)
   if(Math.abs(x-water(y))<24)continue
   if(y<sky+20||y>H*.87||Math.abs(x-W/2)>Math.min(210,W*.45))tree(x,y,i%6===0)
   else for(let j=0;j<4;j++)b(x+random(9),y+random(4),2,2,j===1?'#ff825d':'#fff8ba')
  }
  for(let x=1;x<W;x+=12)tree(x,sky+random(14),random(8)===1)
  // Back wall and gate towers.
  const wall=round(Math.min(sky+24,plots[4][1]-26))
  for(let x=0;x<W;x+=12){
   b(x,wall-10,12,15,'#626275');b(x,wall-10,11,6,'#9b9391')
   b(x+1,wall-3,11,5,'#827d80');b(x,wall-15,8,5,ink);b(x+1,wall-15,7,4,'#b8aba0')
   b(x,wall-10,12,1,'#dfc59a')
  }
  for(const side of [-1,1]){
   const x=round(W/2+side*Math.min(W*.34,165))
   b(x-15,wall-24,30,31,ink);b(x-13,wall-23,26,26,beam)
   for(let i=-11;i<=11;i+=5)b(x+i,wall-24,3,25,brick)
   b(x-7,wall-10,14,15,ink);roof(x,wall-21,23,11,4)
  }
  for(let x=6;x<W;x+=22)if(Math.abs(x-W*.5)>W*.33)tree(x,wall+10,x%3===0)
  for(let i=0;i<6;i++)tree(W/2+(i%2?-1:1)*Math.min(W*.395,188),H*(.4+.18*Math.floor(i/2)),i%3===0)
 }
 function roof(x,y,r,h,id){
  const [shade,mid,base,bright]=roofs[id]
  b(x-r+3,y-2,r*2-6,5,ink)
  for(let i=0;i<h;i++){
   const w=round(r*(.33+.67*i/h))
   b(x-w,y-h+i,w*2,2,shade);b(x-w+2,y-h+i,w*2-4,1,i%4===0?mid:base)
   b(x+w*.43,y-h+i,w*.5,1,mid)
   if(i%3===1)b(x-w+3,y-h+i,w,1,bright)
  }
  for(let q=-4;q<=4;q++)line(x+q*r*.067,y-h,x+q*r*.2,y-1,q>0?shade:mid)
  b(x-r*.34,y-h-2,r*.68,3,shade);b(x-r*.34,y-h-2,r*.68,1,bright)
  for(let j=-r;j<=r;j++){
   const lift=round(6*(Math.abs(j)/r)**6)
   b(x+j,y-lift,1,4,shade);b(x+j,y-lift,1,1,bright)
   if(j%4===0)b(x+j,y+2-lift,1,1,gold)
  }
  for(const dir of [-1,1]){
   line(x+dir*(r-3),y-2,x+dir*(r+2),y-9,shade,2)
   b(x+dir*r,y-10,3,3,gold)
  }
 }
 function hall(x,y,r,id){
  b(x-r-2,y-22,r*2+4,23,ink);b(x-r,y-20,r*2,18,beam)
  for(let i=-r+1;i<r-4;i+=7){
   b(x+i,y-17,5,10,'#ec9852');b(x+i+2,y-17,1,10,beam)
   b(x+i,y-12,5,1,beam)
  }
  b(x-7,y-17,14,17,ink);b(x-5,y-16,10,16,'#532f35')
  for(const j of [-r,-9,8,r-2]){
   b(x+j,y-20,3,19,brick);b(x+j,y-18,1,16,lit);b(x+j-1,y-3,5,3,'#cec2a1')
  }
  b(x-r-3,y-1,r*2+6,4,'#686277');b(x-r-3,y-1,r*2+6,2,'#c9b29a')
  for(let k=0;k<3;k++){b(x-9-k,y+2*k,18+2*k,2,'#8c7880');b(x-9-k,y+2*k,18+2*k,1,'#e7ceb0')}
  roof(x,y-21,r+8,id===4?19:15,id)
  for(const dir of [-1,1]){
   const u=x+dir*(r-4)
   b(u,y-20,1,12,ink);b(u-2,y-18,5,7,'#dc3a29');b(u-1,y-17,2,5,'#ffbf42');b(u,y-10,1,3,gold)
  }
 }

 function building(x,y,id){
  const level=e.level[id],hq=id===4,r=hq?33:24
  ellipse(x,y+3,r+16,13,'#3c563f66')
  ellipse(x,y+1,r+11,10,'#c39c56')
  if(level>=2){
   for(const side of [-1,1]){
    const u=x+side*(r+7)
    b(u-3,y-15,7,17,ink);b(u-2,y-14,5,13,beam)
    b(u-3,y-15,7,3,gold)
    if(level>=3){
     b(u-6,y-23,13,9,brick);b(u-4,y-21,9,5,lit)
     roof(u,y-22,10,8,id)
    }
   }
  }
  if(level>=4){
   hall(x,y-(hq?41:20),hq?16:15,id)
   for(const side of [-1,1]){
    const u=x+side*(r+7)
    b(u,y-42,1,19,ink);b(u-2,y-42,5,3,gold)
    b(u-3,y-39,7,12,level===6?gold:brick)
    b(u-1,y-37,3,6,cream)
    if(level>=5)roof(u,y-15,13,9,id)
   }
  }
  if(level===6){
   b(x-16,y-(hq?80:56),32,3,gold)
   for(const dir of [-1,1])b(x+dir*16,y-(hq?83:59),3,4,cream)
  }
  if(hq){
   hall(x,y-25,21,4)
   for(const side of [-1,1]){
    const u=x+side*43
    b(u-3,y-2,7,5,ink);b(u-1,y-36,2,36,beam)
    b(u-2,y-37,4,3,gold)
    for(let i=0;i<12;i++){
     const q=round(2*sin(t*4+i*.4))
     b(u+side*i,y-34+q,1,19,'#a62232')
     b(u+side*i,y-18+q,1,2,gold)
     if(i>2&&i<10)b(u+side*i,y-30+q+Math.abs(6-i),1,10-2*Math.abs(6-i),gold)
    }
    for(let i=0;i<level;i++)b(u-2,y-6-i*3,4,1,cream)
   }
  }
  if(id===3){
   for(let i=0;i<10;i++)for(let j=0;j<4;j++){
    b(x-46+i*4,y-12+j*5,3,5,'#a4612e');b(x-45+i*4,y-16+j*5,3,5,'#e19325')
    b(x-45+i*4,y-17+j*5,2,3,'#ffe576')
   }
  }
  hall(x,y,r,id)
  if(level>=5)for(const side of [-1,1]){
   b(x+r*side-2,y-20,4,20,gold);b(x+r*side-1,y-20,1,20,cream)
  }
  for(let i=0;i<level;i++)b(x-2-(level-1)*4+i*8,y-26,4,4,cream)
  for(let i=-3;i<=3;i++){
   if(Math.abs(i)>1){b(x+i*9,y+1,3,9,beam);b(x+i*9,y+1,3,2,lit)}
  }
  b(x-27,y+4,20,2,'#aa6036');b(x+10,y+4,20,2,'#aa6036')
  if(id===0){
   for(let i=0;i<3;i++){
    const u=x+24+i*5,top=y-30-(i%2)*6
    b(u,top,2,y-top,beam);b(u-1,top,4,6,ink);b(u,top-1,2,6,cream)
    b(u+1,top+6,5,3,brick);b(u+1,top+6,5,1,gold)
   }
   b(x+21,y-9,18,3,beam);b(x+21,y-9,18,1,lit)
  }else if(id===1){
   for(let i=0;i<3;i++){
    const u=x+15+i*7
    b(u-1,y-13,9,12,ink);b(u,y-12,7,10,gold);b(u+1,y-11,5,8,'#345482')
    b(u+2,y-9,3,3,cream)
   }
  }else if(id===2){
   for(let i=0;i<2;i++){
    const u=x+25+i*12,v=y-9-i*6
    b(u-1,v,3,15,beam);ellipse(u,v,7,8,ink);ellipse(u,v,6,7,cream)
    ellipse(u,v,4,5,brick);ellipse(u,v,3,3,cream);ellipse(u,v,1,2,brick)
   }
  }
  if(id<3){
   const flagX=x-34
   b(flagX,y-36,2,39,beam);b(flagX-1,y-38,4,3,gold)
   for(let i=0;i<13;i++){
    const w=round(1.5*sin(i*.5-t*5))
    b(flagX-i,y-33+w,1,15,roofs[id][1]);b(flagX-i,y-33+w,1,2,gold)
    if(i>3&&i<10)b(flagX-i,y-29+w+Math.abs(i-7),1,7-2*Math.abs(i-7),cream)
   }
   for(let j=0;j<Math.min(3,Math.ceil(e.stock[id]/12));j++){
    villager(x+25+j*8,y+11,kinds[id],1,0,round(1+sin(t*2+j)))
   }
  }else if(id===3){
   const u=x+30,v=y-24
   b(u-3,v,6,29,beam);b(u-2,v,2,28,lit)
   for(let i=0;i<4;i++){
    const a=t*.85+i*Math.PI/2
    line(u,v,u+16*Math.cos(a),v+16*sin(a),ink,2)
    line(u+6*Math.cos(a),v+6*sin(a),u+15*Math.cos(a),v+15*sin(a),cream,4)
   }
   b(u-1,v-1,4,4,brick)
  }
 }
 function draw(now){
  if(!canvas.isConnected)return
  frame=requestAnimationFrame(draw)
  if(last&&now-last<65)return
  last=now;t=reduce?0:now/1000
  c.drawImage(ground,0,0)
  for(let i=0;i<16;i++){
   const y=round((i*27+t*9)%(H*.36)+H*.35)
   b(water(y)+sin(i*4)*11,y,5,1,'#ddffeb')
  }
  for(let id of [4,0,1,2,3]){
   const [x,y]=plots[id]
   building(x,y,e.plots[id])
  }
  for(let i=0;i<6;i++){
   const [x,y]=plots[i%4]
   const f=.5-.46*Math.cos(t*.55+i*2)
   const dir=(W/2-x)*sin(t*.55+i*2)<0?-1:1
   villager(x+(W/2-x)*f,y+14+(H*.55-y-14)*f,kinds[i%3],dir,round(sin(t*11+i)))
  }
  for(let i=0;i<26;i++){
   const y=(t*8+i*67)%H
   b((i*137+sin(y/21)*9+t*5)%W,y,2,1,i%3?'#ffefba':'#ffaab0')
  }
  if(reduce)cancelAnimationFrame(frame)
 }
 function size(){
  const w=canvas.clientWidth,h=canvas.clientHeight
  if(!w||!h)return
  const scale=Math.min(w/282,h/345)
  W=round(w/scale);H=round(h/scale)
  canvas.width=W*density;canvas.height=H*density
  const x=W/2,y=H/2,dx=Math.min(W*.25,127)
  const lower=canvas.classList.contains('village-map')&&h<=680&&w<=800?Math.min(y+H*.225,H-(h>520?170:108)/scale):y+H*.225
  plots=[[x-dx,y-9],[x+dx,y-9],[x-dx*.75,lower],[x+dx*.75,lower],[x,y-H*.19]]
  if(W<385)plots[4][1]+=10
  plots=plots.map(p=>p.map(round))
  e.plots.forEach((id,i)=>{
   const label=buttons[id]
   label.style.left=plots[i][0]*100/W+'%'
   label.style.top=(plots[i][1]+6)*100/H+'%'
   // The lower building's enlarged roof target must not cover an upper label.
   label.style.zIndex=i===4?'5':i<2?'4':'3'
   label.style.setProperty('--building',round(scale*57)+'px')
  })
  ground=document.createElement('canvas');ground.width=W;ground.height=H
  c=ground.getContext('2d');terrain()
  c=canvas.getContext('2d');c.imageSmoothingEnabled=false
  c.setTransform(density,0,0,density,0,0)
  cancelAnimationFrame(frame);last=0;draw(performance.now())
 }
 size()
 window.addEventListener('resize',size)
 return ()=>{window.removeEventListener('resize',size);cancelAnimationFrame(frame)}
}
