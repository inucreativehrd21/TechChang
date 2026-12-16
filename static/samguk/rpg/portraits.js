// Original 96px busts. Stable appearance by officer code, independent of draw order.
const cache=new Map()
const colors={wei:['#273462','#416baf','#96c9e6'],shu:['#184b48','#267e70','#8ccea8'],
 wu:['#702339','#bf4033','#fc9559'],qun:['#4c2d58','#84466b','#d98b93'],yi:['#56332e','#a25933','#eac574']}
function digest(code){
 let n=2166136261
 for(const ch of code)n=Math.imul(n^ch.charCodeAt(0),16777619)
 return n>>>0
}
export function portrait(g){
 if(cache.has(g.code))return cache.get(g.code)
 const s=document.createElement('canvas');s.width=s.height=96
 const c=s.getContext('2d'),r=Math.round
 let seed=digest(g.code)
 const pick=n=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return Math.floor(seed/4294967296*n)}
 const [shade,coat,edge]=colors[g.group],ink='#241a2b',gold='#d39345',bright='#ffe18e',metal='#5d5869'
 const [skin,mid,deep]=[['#f2bb82','#cc7950','#8c4436'],['#df9760','#b66743','#743736'],['#ffce99','#dd8e64','#98513a'],['#e4a977','#c27051','#884339']][pick(4)]
 const gray=pick(6)===0,hair=gray?'#5d5360':['#332334','#2a2331','#482c32'][pick(3)],glint=gray?'#b8b2ac':'#614147'
 function b(x,y,w,h,k){c.fillStyle=k;c.fillRect(r(x),r(y),w,h)}
 function l(x,y,u,v,k,z=1){
  const n=Math.max(1,Math.abs(u-x),Math.abs(v-y))
  for(let j=0;j<=n;j++)b(x+(u-x)*j/n,y+(v-y)*j/n,z,z,k)
 }
 function poly(k,...p){
  const ys=p.filter((_,i)=>i%2)
  for(let y=Math.min(...ys);y<Math.max(...ys);y++){
   const a=[]
   for(let i=0;i<p.length;i+=2){
    const x=p[i],v=p[i+1],u=p[(i+2)%p.length],w=p[(i+3)%p.length]
    if((y>=v&&y<w)||(y>=w&&y<v))a.push(r(x+(y-v)*(u-x)/(w-v)))
   }
   a.sort((a,b)=>a-b)
   for(let i=0;i<a.length;i+=2)b(a[i],y,a[i+1]-a[i]+1,1,k)
  }
 }
 function oval(x,y,w,h,k){
  for(let j=-h;j<=h;j++){
   const q=r(w*Math.sqrt(1-j*j/(h*h)));b(x-q,y+j,2*q+1,1,k)
  }
 }
 b(0,0,96,96,shade);oval(48,49,44,44,coat);oval(48,49,43,43,shade)
 oval(48,47,37,37,coat);oval(48,47,36,36,'#26264060')
 for(let i=0;i<24;i++)b(pick(96),pick(94),2+pick(6),1,'#fff4b438')
 const martial=g.war>=g.intl,hat=pick(4),jaw=pick(5),beard=pick(6),eye=pick(3),plume=pick(4)
 const scarf=['#b93e32','#375786','#913258','#047578','#8e5938'][pick(5)]
 if(pick(2)){c.translate(96,0);c.scale(-1,1)}
 // Hair, shoulder and crossed collar
 oval(43,43,23,26,ink);poly(hair,21,38,33,38,43,76,9,82,19,66)
 poly(ink,0,97,5,79,32,64,63,63,89,76,98,97)
 poly(coat,2,97,8,80,34,66,64,66,86,78,96,97)
 poly(shade,14,96,32,66,65,66,78,96)
 poly(deep,34,54,58,56,61,77,54,83,33,68)
 poly(ink,22,68,32,60,56,78,65,65,73,72,52,100)
 poly(scarf,27,68,32,63,57,82,64,69,70,73,51,96)
 l(30,65,55,85,bright,2);l(52,88,66,71,gold,2)
 if(martial){
  for(const x of [7,70]){
   poly(ink,x-5,96,x-4,81,x+8,72,x+21,78,x+27,97)
   for(let y=0;y<3;y++){
    const u=x-3-y,v=81+y*6
    b(u,v,25,5,metal);b(u,v,24,1,edge);b(u,v+4,24,1,gold)
    for(let i=1;i<24;i+=6)b(u+i,v+2,2,1,bright)
   }
   l(x,79,x+8,74,bright,2);l(x+8,74,x+21,79,gold,2)
  }
 }else for(let j=0;j<3;j++){l(9+j*4,95,24+j*4,77,shade,2);l(80+j*5,95,73+j*4,75,edge)}
 // Individually stepped brow, ear, cheek, nose and jaw.
 poly(ink,30,33,63,27,71,44,70,59,64,70+jaw,52,73+jaw,29,58)
 poly(mid,33,34,63,29,69,44,68,58,62,69+jaw,52,70+jaw,32,57)
 poly(skin,38,37,62,32,67,41,66,57,59,67+jaw,49,63,40,54)
 poly(mid,58,44,65,54,57,56,54,53)
 l(58,50,59,53,skin,2);b(58,55,5,1,deep)
 oval(30,50,6,8,ink);oval(31,50,5,6,mid);b(29,48,4,5,deep);b(31,49,2,3,skin)
 for(const x of [40,59]){
  b(x,45,x===40?12:8,3,'#ffdfb6');b(x+4,44,3,5,ink);b(x+5,45,1,1,'#fff')
  l(x,44,x+(x===40?12:7),45,ink);l(x,49,x+7,50,mid)
 }
 l(38,39-eye,51,42,hair,2+eye);l(59,42,66,39-eye,hair,2+eye)
 b(51,60,13,2,deep);b(55,62,7,1,skin)
 if(beard){
  poly(hair,35,49,47,61,53,66,62,66,67,59,66,69,57,71+beard*4,43,68+beard,35,60)
  poly(hair,56,56,64,57,69,64,61,59,55,59,44,65,49,59)
  l(40,59,51,68+beard,glint);l(56,68,57,68+beard*3,glint)
 }else l(36,41,36,55,hair,2)
 if(martial){
  if(plume!==1){
   poly(ink,44,19,34,6,18,4,9,16,25,11,34,19)
   poly(scarf,42,16,32,8,19,6,12,13,27,9)
   l(16,10,28,6,bright)
  }
  poly(ink,18,35,24,22,37,13,51,11,64,18,72,33)
  poly(metal,21,34,26,23,38,15,51,13,62,19,69,32)
  poly(coat,24,32,30,21,44,15,57,17,66,30)
  poly(shade,25,31,35,20,46,16,36,31)
  l(30,22,40,16,edge,2);l(52,15,57,31,gold,3)
  b(41,10,11,6,ink);b(43,11,7,3,gold)
  poly(ink,17,33,68,29,75,36,36,38,34,61,20,58)
  for(let i=0;i<3;i++){b(22,39+i*6,11,5,coat);b(22,39+i*6,11,1,edge);b(24,41+i*6,2,2,gold)}
 }else{
  const h=hat*3
  poly(ink,21,35,25,10+h,55,4+h,64,15+h,68,34,35,39)
  poly(shade,24,34,27,12+h,54,6+h,62,17+h,65,31)
  l(27,12+h,53,7+h,coat,2);l(51,9+h,55,31,edge,2)
  if(plume%2===0){l(23,27,8,20,ink,3);l(62,22,79,15,ink,3)}
 }
 l(21,33,68,30,ink,6);l(23,34,67,31,gold,3);l(24,34,65,31,bright)
 poly(ink,48,32,55,23,63,32,56,40);poly(gold,50,32,55,25,61,32,56,38)
 b(54,29,4,6,scarf);b(54,29,2,2,bright)
 const url=s.toDataURL()
 cache.set(g.code,url)
 return url
}
