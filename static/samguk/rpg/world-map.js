// A region is six columns of four castles. Fill the central valley first.
const sites=[8,9,14,15,7,13,10,16,2,3,20,21,1,4,19,22,6,12,11,17,0,5,18,23]
export function point(id){
 const slot=sites[(id-1)%24],col=slot%6,row=Math.floor(slot/6)
 return [48+col*82+(row%2?10:0),56+row*70+(col%2?5:0)]
}
const fields=['#98b868','#9dbd6c','#a7c370','#b4ca74','#adca73']
function painter(canvas){
 const c=canvas.getContext('2d')
 const rect=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(Math.round(x),Math.round(y),w,h)}
 function oval(x,y,w,h,color){
  for(let i=-h;i<=h;i++){
   const half=Math.round(Math.sqrt(1-(i/h)**2)*w)
   rect(x-half,y+i,half*2+1,1,color)
  }
 }
 return {c,rect,oval}
}
export function landscape(canvas,zone){
 const {rect,oval}=painter(canvas)
 let seed=1586+zone
 const rnd=n=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return Math.floor(seed/4294967296*n)}
 rect(0,0,520,332,fields[1])
 for(let i=0;i<500;i++)oval(rnd(520),rnd(332),5+rnd(26),3+rnd(12),fields[rnd(5)])
 for(let i=0;i<4100;i++)rect(rnd(520),rnd(332),1+rnd(3),1,rnd(3)?'#8fb261':'#c6d77e')
 const river=x=>Math.round(163+8*Math.sin(x/46)+3*Math.sin(x/14))
 for(let x=0;x<520;x++){
  let y=river(x)
  rect(x,y-14,1,29,'#789e64')
  rect(x,y-13,1,26,'#e7cf83')
  rect(x,y-10,1,21,'#96decc')
  rect(x,y-8,1,17,'#65b8bf')
  rect(x,y-6,1,12,'#539fb4')
  if(!rnd(5))rect(x,y+rnd(15)-7,rnd(6)+2,1,'#b1e6d4')
 }
 function road(a,b){
  for(let i=0;i<=100;i++){
   const x=a[0]+(b[0]-a[0])*i/100,y=a[1]+(b[1]-a[1])*i/100+2*Math.sin(i/100*Math.PI*2)
   oval(x,y,2,1,'#e6cd89')
   if(!rnd(6))rect(x,y,1,1,'#c39f68')
  }
 }
 const bySlot=i=>point(sites.indexOf(i)+1)
 for(let i=0;i<24;i++){
  let a=bySlot(i)
  if(i%6!==5)road(a,bySlot(i+1))
  if(i<18&&(i<6||i>11||[7,10].includes(i)))road(a,bySlot(i+6))
 }
 for(const x of [136,382]){
  for(let j=-14;j<=14;j+=2){
   rect(x-5,river(x)+j,11,2,'#785038');rect(x-4,river(x)+j,9,1,'#e0ae67')
   if((j+14)%6===0)for(let k of [-5,5])rect(x+k,river(x)+j-2,2,4,'#614638')
  }
 }
 function pine(x,y){
  oval(x+1,y,4,1,'#749856');rect(x,y-6,1,6,'#71543a')
  for(let i=0;i<3;i++){
   oval(x,y-4-i*2,4-i,2,'#386c53');oval(x-1,y-5-i*2,3-i,1,'#57904e')
   rect(x-1,y-7-i*2,2,2,'#76a755')
  }
 }
 function peak(x,y,h){
  oval(x,y,h,3,'#719464')
  for(let i=0;i<h;i++){
   const w=Math.round((h-i)*.86),v=i>h*.72
   rect(x-w,y-i,2*w+1,1,v?'#eae8bf':'#7a806a')
   rect(x-w,y-i,w,1,v?'#fff7d1':'#a6a378')
   if(i%4===1)rect(x+w,y-i,2,1,'#636f63')
  }
 }
 for(let i=0;i<90;i++){
  const x=rnd(520),y=rnd(2)?327:21
  if(!rnd(3))peak(x,y+rnd(8),10+rnd(15))
  else pine(x,y+rnd(10))
 }
 for(let row=0;row<4;row++)for(let col=0;col<7;col++){
  let x=9+col*82+(row%2?10:0),y=50+row*70+rnd(12)
  if(!rnd(3))peak(x,y,12+rnd(7))
  else if(!rnd(2)){
   rect(x-8,y-6,16,12,'#d2b362')
   for(let j=-6;j<6;j+=3)rect(x-8,y+j,16,1,'#ede392')
  }
  for(let j=0;j<6;j++)pine(x-11+rnd(23),y+rnd(13))
 }
}
export function castle(canvas,level,mine,flag,protectedCity){
 const {rect,oval}=painter(canvas)
 const tile=mine?'#4f46e5':protectedCity?'#5c8290':level>3?'#385d60':'#943e32'
 function tower(x,y,w){
  rect(x-w+2,y-6,w*2-3,7,'#673d33')
  rect(x-w+3,y-5,2*w-5,5,'#ebbb76')
  for(let i=-w+4;i<w-2;i+=3)rect(x+i,y-5,1,5,'#8d4431')
  rect(x-w-1,y-7,2*w+3,2,'#422f39')
  for(let i=0;i<4;i++){
   rect(x-w+i,y-8-i,2*(w-i)+1,1,tile)
   rect(x-w+i,y-8-i,2,1,'#ffcd78')
  }
  rect(x-w-1,y-9,2,2,'#513340');rect(x+w,y-9,2,2,'#513340')
  rect(x-w+3,y-12,2*w-5,1,'#ffdd90')
 }
 oval(30,43,27,6,'#789658')
 if(mine)oval(30,42,26,5,'#ffe17b')
 rect(10,29,41,14,'#4e4042');rect(11,29,39,12,'#b6a780')
 for(let i=11;i<50;i+=4)rect(i,27,3,3,'#e1cb97')
 if(level>=4)tower(30,20,9)
 tower(30,28,13)
 for(const x of [11,49]){
  rect(x-5,30,11,13,'#64565a');rect(x-4,30,8,11,'#dcc291')
  tower(x,32,level>=3?9:7)
 }
 rect(23,34,15,10,'#673f35');rect(25,36,11,8,'#392e39');tower(30,36,10)
 rect(42,4,1,21,'#513340')
 rect(43,4,10,7,flag?'#dca129':tile);rect(43,4,11,1,'#fff4c1')
 rect(46,6,3,3,'#ffedac')
 if(protectedCity){
  oval(12,15,6,6,'#fff7d5');oval(12,15,5,5,'#425681')
  rect(9,12,7,4,'#d4edff');rect(10,16,5,2,'#d4edff');rect(12,18,1,1,'#d4edff')
 }
}
