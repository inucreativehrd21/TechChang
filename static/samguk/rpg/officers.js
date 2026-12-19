import {regalia,badge,whiskers,headpiece} from './regalia.js?v=1'
// Each world unit spans three hand-placed sprite pixels. Keep animation anchors
// in battlefield coordinates so the same art works on foot and in the saddle.
export const detail=3
const round=Math.round, sin=Math.sin
const ink='#211b32', dark='#3c2739', bronze='#a45132', gold='#f2ae44', shine='#ffe89b'
const skin='#f7b576',lit='#ffda9e',tan='#ca704b',deep='#874039'
const colors=[
 ['#17274f','#20448a','#3275bf','#77c5f0'],
 ['#342150','#51378c','#8053be','#c3a4ff'],
 ['#123349','#176073','#28959c','#8ee2d5'],
 ['#581c36','#922836','#d94c36','#ff8d45']
]
function brush(c){
 function block(x,y,w,h,color){c.fillStyle=color;c.fillRect(round(x),round(y),w,h)}
 function stroke(x,y,u,v,color,size=1){
  const n=Math.max(1,Math.abs(u-x),Math.abs(v-y))
  for(let i=0;i<=n;i++)block(x+(u-x)*i/n,y+(v-y)*i/n,size,size,color)
 }
 function shape(color,...xy){
  const ys=xy.filter((_,i)=>i%2)
  c.fillStyle=color
  for(let y=Math.min(...ys);y<Math.max(...ys);y++){
   const cross=[]
   for(let j=0;j<xy.length;j+=2){
    const x=xy[j],v=xy[j+1],u=xy[(j+2)%xy.length],w=xy[(j+3)%xy.length]
    if((v<=y&&w>y)||(v>y&&w<=y))cross.push(round(x+(u-x)*(y-v)/(w-v)))
   }
   cross.sort((a,b)=>a-b)
   for(let i=0;i<cross.length;i+=2)c.fillRect(cross[i],y,cross[i+1]-cross[i]+1,1)
  }
 }
 return {block,stroke,shape}
}
// Two sprite pixels per stitch. Side, front and rear views share the same
// garment, hairstyle and ornaments. The moving ribbons are separate layers.
const ladies={
 // knot, hair shadow/mid/light, robe shadow/mid/light, iris
 wangyi:['comet','#76778d','#d5d5e4','#ffffff','#16294c','#2860a9','#83dfff','#288dc6'],
 sunshangxiang:['rider','#311d29','#66323a','#bb6a4c','#631734','#cf263c','#ff9551','#af4924'],
 zhenji:['crown','#251e40','#493c71','#9284b4','#42226a','#8857be','#dfbaff','#8852b2'],
 xinxianying:['jade','#142637','#244455','#5f8791','#0b484a','#188774','#99f1c7','#248779'],
 caiyan:['comb','#282037','#594258','#b58283','#2c3865','#607ab1','#beddf7','#4663a5'],
 daqiao:['peony','#3a2226','#754137','#cb8161','#823247','#dc6654','#ffcc91','#98543a'],
 xiaoqiao:['twins','#3d2136','#753953','#c66a88','#922750','#e64f7d','#ffbad5','#bd395b'],
 diaochan:['orchid','#281937','#602f64','#b36099','#68205e','#b83e88','#ff9bd2','#b74390']
}
const pearl='#fff8e5',night='#181422',blush='#ff9e96',cream='#ffe6cf'
function ladyTile(g,view,foe){
 const key='silk/'+g.code+'/'+view+'/'+foe
 if(layers.has(key))return layers.get(key)
 const tile=document.createElement('canvas');tile.width=80;tile.height=71
 const c=tile.getContext('2d');c.translate(40,70)
 const {shape:p,stroke:l,block:b}=brush(c)
 const [style,d,h,light,a,m,t,iris]=ladies[g.code]||ladies.zhenji
 const back=view==='back',side=view==='side',high=style==='comet'||style==='rider'
 const team=foe?'#f34032':'#429ffa'
 function oval(x,y,w,r,k){
  for(let j=-r;j<=r;j++){
   const dx=round(w*Math.sqrt(1-j*j/(r*r)))
   b(x-dx,y+j,dx*2+1,1,k)
  }
 }
 function bud(x,y,k){
  oval(x,y,3,3,night);oval(x,y,2,2,k);b(x-1,y-1,2,2,pearl)
 }
 function flower(x,y,k){
  for(const [u,v] of [[0,-3],[-3,-1],[3,-1],[-2,2],[2,2]]){
   oval(x+u,y+v,2,2,a);b(x+u-1,y+v-1,3,3,k);b(x+u-1,y+v-1,2,1,pearl)
  }
  b(x-1,y-1,3,3,gold);b(x-1,y-1,2,2,shine)
 }
 function knot(x,y,w){
  oval(x,y,w,6,night);oval(x,y,w-2,5,d);oval(x,y-1,w-3,3,h)
  l(x-3,y-2,x,y-4,light,2);b(x+2,y-3,2,1,light)
  b(x-w+1,y+3,2*w-1,3,m);b(x-w+2,y+3,2*w-3,1,t)
 }
 // Wind-swept high ponytails, twin loops and long court hair.
 if(high){
  const k=side?-4:0
  p(night,k,-55,k-5,-68,k-14,-69,k-22,-65,k-26,-59,k-22,-60,k-29,-51,k-23,-52,k-28,-44,k-20,-46,k-23,-37,k-15,-43,k-10,-56)
  p(d,k-3,-57,k-6,-66,k-14,-67,k-22,-62,k-17,-62,k-25,-54,k-18,-56,k-25,-47,k-17,-50,k-20,-42,k-14,-48,k-10,-58)
  p(h,k-4,-60,k-10,-67,k-17,-65,k-21,-62,k-16,-63,k-23,-56,k-16,-59,k-20,-53,k-10,-60)
  l(k-17,-64,k-10,-65,light,2);l(k-20,-58,k-16,-61,light)
  knot(k,-61,6)
 }else if(style==='twins'){
  for(const x of [-12,12])knot(x,-57,7)
 }else if(style==='crown'||style==='jade')knot(0,-62,style==='jade'?6:9)
 else if(style==='orchid'){knot(-6,-60,8);knot(5,-59,6)}
 else knot(-11,-54,8)
 if(!high){
  const end=style==='twins'?-18:style==='comb'?-8:-12
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   p(night,3,-45,16,-48,18,-37,17,-28,22,end-4,18,end-6,19,end,7,end-5,2,-18)
   p(d,5,-44,14,-46,16,-36,15,-28,19,end-7,14,end-11,16,end-4,7,end-8)
   l(13,-39,12,-26,h,2);l(12,-26,15,end-9,h,2)
   c.restore()
  }
 }
 // Bell sleeves, crossed lapels and split brocade skirt.
 const hem=high?-9:style==='twins'?-10:-5
 for(const sign of [-1,1]){
  c.save();c.scale(sign,1)
  p(night,0,-31,9,-32,15,-27,18,-16,10,-13,8,-19,15,hem,3,hem+2,0,-9)
  p(a,1,-29,9,-30,13,-26,16,-17,11,-16,8,-24,6,-19,12,hem-1,4,hem,0,-12)
  p(m,2,-27,8,-29,12,-25,13,-20,9,-23,6,-21,3,-22)
  p(m,3,-18,7,-18,11,hem-3,6,hem-2)
  l(5,hem-2,11,hem-4,t,2);l(11,-18,15,-20,gold)
  if(high){
   p(night,5,-30,11,-32,16,-26,12,-23,6,-24)
   p(h,7,-29,11,-30,14,-26,8,-26)
   l(8,-29,11,-30,pearl);l(8,-25,13,-26,gold)
  }
  c.restore()
 }
 p(night,-7,-31,8,-31,7,-19,5,-10,0,-7,-6,-11,-8,-23)
 p(m,-6,-30,6,-30,5,-19,3,-12,0,-10,-4,-12)
 l(-6,-30,2,-23,t,2);l(6,-30,-3,-22,pearl,2)
 b(-8,-22,17,4,night);b(-7,-21,15,2,gold);bud(1,-20,team)
 if(!high){b(-1,-16,2,5,shine);b(-2,-13,4,2,t)}
 // Hair mass and stepped bangs. Eyes stay separated on a 68px board tile.
 oval(0,-44,18,16,night);oval(0,-45,16,14,d)
 p(h,-15,-46,-13,-53,-6,-57,4,-58,12,-54,15,-47,5,-51,-5,-49)
 l(-12,-52,-6,-56,light,2);b(-3,-56,5,2,light)
 if(!back){
  const dx=side?4:0
  c.save();c.translate(dx,0)
  p(night,-14,-46,13,-48,14,-36,10,-30,4,-27,-3,-27,-12,-32)
  p('#ed987e',-13,-46,12,-46,13,-36,9,-31,4,-29,-3,-29,-11,-33)
  p(cream,-11,-44,11,-45,12,-36,8,-31,4,-29,-2,-29,-10,-34)
  b(-11,-35,5,2,blush);b(8,-35,4,2,blush)
  b(0,-32,3,1,'#983f53')
  if(!['comb','jade','comet'].includes(style))b(3,-33,1,1,'#983f53')
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   const x=side&&sign===1?4:3
   const soft=['twins','peony','jade'].includes(style)
   b(x,-41,8,6,pearl);b(x,-41,6,6,night);b(x+1,-38,4,3,iris)
   b(x+2,-40,3,4,night);b(x+1,-36,2,1,t)
   l(x-1,-42,x+6,high?-44:-43,night,2)
   b(x+7,soft?-43:-45,2,2,night)
   if(soft)b(x,-43,5,2,night)
   b(x+1,-41,2,2,'white')
   c.restore()
  }
  c.restore()
  p(night,-17,-48,-9,-54,7,-56,16,-49,17,-41,12,-46,10,-44,6,-49,5,-43,0,-45,-3,-43,-4,-48,-10,-42,-11,-35,-7,-27,-15,-31,-18,-40)
  p(d,-16,-49,-8,-54,7,-55,15,-49,15,-45,10,-50,10,-47,5,-52,4,-46,0,-48,-2,-46,-3,-51,-12,-43,-13,-36,-11,-31,-15,-35)
  p(h,-14,-48,-8,-54,6,-55,13,-50,8,-51,6,-53,2,-48,-1,-53,-8,-47,-7,-51)
  l(-12,-48,-9,-50,light,2);b(-5,-52,3,2,light);b(3,-53,3,2,light)
  if(style==='peony'||style==='comb'){
   p(d,-12,-45,-2,-54,10,-53,4,-48,-5,-44,-2,-48)
   l(-8,-47,5,-53,h,2);l(-8,-48,-3,-51,light)
  }else if(style==='twins'||style==='jade'){
   p(d,-11,-50,10,-52,12,-45,5,-45,4,-48,3,-44,-5,-44,-5,-48,-7,-45,-11,-45)
   for(const x of [-9,-3,3,7])b(x,-50,2,3,h)
  }else if(style==='orchid'||style==='crown'){
   p(h,-12,-49,-1,-55,9,-51,12,-45,3,-49,0,-53,-4,-48,-12,-44)
   l(-9,-49,-4,-52,light);b(0,-45,2,2,gold)
  }
  if(style==='comet')p(light,-10,-48,-7,-53,4,-55,11,-51,12,-48,6,-51,4,-47,1,-51,-3,-48,-3,-51)
  l(-13,-40,-12,-35,h,2);b(-12,-33,2,6,gold);b(-13,-29,4,3,t)
 }else{
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   l(2,-55,13,-48,h,3);l(13,-48,6,-38,h,2);l(3,-54,10,-50,light)
   l(0,-38,15,-45,gold,2)
   c.restore()
  }
  if(high){
   p(night,-6,-59,6,-59,10,-43,4,-30,-9,-18,-7,-26,-18,-21,-11,-36,-11,-48)
   p(d,-4,-58,4,-58,8,-43,2,-31,-6,-23,-3,-31,-14,-25,-8,-39,-9,-47)
   p(h,-3,-55,3,-54,5,-44,-3,-32,-2,-40,-8,-32,-5,-45)
   l(1,-49,-2,-39,light,2)
  }else{
   p(night,-10,-39,10,-39,10,-24,15,-13,3,-18,-5,-11,-13,-15,-9,-26)
   p(d,-8,-38,8,-38,8,-24,11,-17,3,-21,-5,-14,-10,-16,-7,-26)
   l(-5,-34,-6,-19,h,2);l(3,-33,5,-23,h,2)
  }
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   p(a,0,-39,13,-44,11,-34,4,-36,12,-19,5,-22)
   l(2,-39,10,-41,t,2);l(3,-36,9,-24,m,2);c.restore()
  }
  bud(0,-38,team)
 }
 // Individual hairpins sit above the fringe in every view.
 if(high){
  l(-13,-52,3,-59,night,4);l(-12,-51,4,-58,m,2);l(-10,-52,4,-58,t)
  if(style==='comet'){
   p(night,-9,-55,-19,-65,-18,-58,-23,-59,-17,-52)
   p(pearl,-10,-54,-17,-62,-16,-56,-20,-57,-16,-54)
  }else{
   p(gold,-12,-52,-20,-63,-13,-59,-11,-62,-8,-54)
   l(-16,-58,-12,-54,shine,2)
  }
  bud(-12,-54,t)
 }else if(style==='crown'){
  for(const x of [-9,-4,1,6,11]){
   const y=-58+round(Math.abs(x)/2)
   l(x,y,x,y-4,gold,2);bud(x,y-4,t)
  }
  l(-11,-53,1,-49,gold);l(1,-49,12,-53,gold);bud(1,-49,t)
 }else if(style==='comb'||style==='jade'){
  if(style==='comb')for(let i=0;i<4;i++)l(-14+i*2,-50-i,-20+i*2,-55-i,pearl,2)
  else l(-21,-56,-7,-48,gold,2)
  bud(-15,-50,t);l(-17,-49,-17,-37,gold);bud(-17,-37,t)
 }else if(style==='twins'){
  for(const x of [-14,14])flower(x,-52,t)
 }else if(style==='peony'){
  flower(-14,-49,t);flower(-8,-55,shine);l(-17,-45,-17,-34,gold);bud(-17,-34,t)
 }else{
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   p(gold,3,-57,18,-66,15,-59,20,-60,13,-54)
   l(6,-57,15,-62,t,2);c.restore()
  }
  flower(-12,-54,t);bud(1,-54,shine)
 }
 layers.set(key,tile)
 return tile
}

function silkOfficer(c,g,view,foe,time=0,walk=0){
 const {shape:p,stroke:l}=brush(c)
 const [style,,,,a,m,t]=ladies[g.code]||ladies.zhenji
 const end=round(5*sin(time*6+g.no)*(1+walk))
 const y=(style==='comet'||style==='rider'?-42:-29)+end
 p(night,-10,-50,-37,-47,-54,y-4,-76,y-7,-64,y+4,-41,y+6,-19,-36)
 p(m,-16,-47,-36,-44,-55,y,-68,y-4,-60,y+1,-42,y+3,-19,-39)
 l(-55,y,-40,y+1,t,2)
 p(night,-12,-45,-36,-31,-58,y+18,-67,y+16,-56,y+24,-32,-23,-15,-33)
 l(-35,-29,-55,y+19,a,4);l(-35,-29,-55,y+19,t,2)
 c.save()
 if(view!=='side')c.imageSmoothingEnabled=false
 c.drawImage(ladyTile(g,view,foe),-80,-140,160,142)
 c.restore()
}

const layers=new Map()
function armor(g,foe,palette){
 const key=[foe,g.spec,g.code].join('/')
 if(layers.has(key))return layers.get(key)
 const tile=document.createElement('canvas');tile.width=116;tile.height=144
 const c=tile.getContext('2d');c.translate(58,141)
 const {block:b,stroke:l,shape:p}=brush(c)
 const [shadow,mid,base,hi]=palette
 // Tunic, overlapping lamellar rows, belt, brass buckle and shoulder scales.
 p(ink,-20,-67,17,-67,25,-56,22,-40,27,-19,4,-16,-3,-22,-27,-17,-23,-44)
 p(mid,-18,-64,16,-64,22,-54,18,-40,23,-22,7,-20,-2,-28,-23,-21,-19,-39)
 p(shadow,-15,-62,17,-60,17,-43,4,-37,-19,-44)
 for(let row=0;row<3;row++)for(let col=0;col<4;col++){
  const x=-12+col*8,y=-60+row*7
  b(x,y,7,6,ink);b(x,y,6,5,col>1?base:mid);b(x,y,6,1,col>1?hi:base);b(x+2,y+2,2,2,gold)
 }
 for(let i=-2;i<3;i++){
  const x=i*9
  b(x-3,-30,7,7,shadow);b(x-3,-30,7,2,base);b(x-2,-27,2,2,gold)
 }
 b(-20,-40,42,9,ink);b(-18,-38,39,5,bronze);b(-16,-38,36,1,gold)
 b(4,-40,12,10,ink);b(5,-39,10,8,gold);b(6,-39,8,2,shine);b(8,-37,4,4,mid)
 p(ink,-34,-55,-27,-67,-10,-68,1,-60,-4,-48,-14,-42,-34,-45)
 p(mid,-31,-55,-25,-64,-11,-65,-3,-59,-7,-50,-15,-46,-30,-48)
 p(base,-29,-56,-23,-63,-12,-63,-5,-58,-10,-55,-21,-53)
 l(-27,-59,-19,-63,hi,2);l(-19,-63,-10,-62,hi,2)
 l(-31,-51,-16,-48,gold,2);l(-16,-48,-6,-53,gold,2)
 b(-20,-57,4,4,gold);b(-19,-57,2,2,shine)
 p(ink,-31,-46,-13,-43,-11,-33,-17,-29,-27,-31)
 p(mid,-28,-44,-16,-42,-15,-34,-24,-34)
 l(-26,-39,-15,-37,gold,2)
 maleHead(c,regalia(g))
 badge(brush(c),regalia(g),-26,-62,3)
 layers.set(key,tile)
 return tile
}

function maleHead(c,r){
 const [skin,lit]=r.beard==='river'?['#dc603d','#ff9460']:['#f7b576','#ffda9e']
 const {block:b,stroke:l,shape:p}=brush(c)
 // Face, ear, cheek planes, brow and hair.
 p(ink,-23,-100,-12,-109,15,-109,25,-98,25,-82,28,-78,25,-76,23,-65,9,-61,-16,-68,-25,-82)
 p(tan,-9,-95,21,-96,22,-81,25,-78,22,-77,20,-67,9,-65,-6,-69,-13,-84)
 p(skin,0,-91,21,-91,22,-81,24,-79,20,-77,19,-70,6,-68,-3,-74)
 p(lit,6,-90,20,-91,20,-81,23,-79,16,-78,12,-74,4,-77)
 b(18,-80,5,2,lit);b(18,-77,4,1,deep)
 p(dark,-20,-94,-2,-95,0,-85,-6,-76,-4,-69,-18,-74)
 b(-8,-84,8,10,ink);b(-7,-83,6,7,skin);b(-5,-81,4,4,tan)
 l(3,-90,17,-86,ink,3);b(15,-87,7,3,ink)
 b(8,-84,11,5,'#fff4cf');b(13,-85,6,7,ink);b(15,-84,2,2,'#ffffff')
 b(8,-79,11,1,deep);b(11,-76,4,1,tan)
 b(12,-72,10,2,deep)
 whiskers(brush(c),r,false)
 headpiece(c,brush(c),r,true,false)
}

// On the stacked formation board the camera looks over our officers' shoulders.
export function verticalOfficer(c,g,foe,role){
 const [shadow,mid,base,hi]=colors[foe?3:g.spec]
 const {block:b,stroke:l,shape:p}=brush(c)
 const trim=foe?gold:hi
 c.save()
 c.setTransform(1,0,0,1,102,141)
 p('#37223766',-47,0,-25,-8,27,-8,47,0,27,8,-27,8)
 for(const side of [-1,1]){
  c.save();c.scale(side,1)
  b(4,-30,21,30,ink);b(7,-23,15,14,mid);b(7,-17,15,3,gold)
  b(5,-9,foe?25:21,9,ink);b(9,-7,foe?18:14,3,dark)
  c.restore()
 }
 if(g.female){
  silkOfficer(c,g,foe?'front':'back',foe)
 }else{
 p(ink,-25,-68,25,-68,32,-20,5,-16,0,-21,-5,-16,-32,-20)
 p(mid,-22,-65,22,-65,28,-23,6,-20,0,-26,-6,-20,-28,-23)
 for(let y=-57;y<=-25;y+=8){
  b(-23,y,46,3,shadow)
  for(let x=-21;x<22;x+=9)b(x,y-4,6,3,base)
 }
 b(-26,-42,52,9,ink);b(-25,-40,50,4,bronze);b(-6,-42,12,8,gold)
 for(const side of [-1,1]){
  c.save();c.scale(side,1)
  b(23,-59,20,29,ink);b(26,-53,14,18,mid);b(26,-44,14,4,gold)
  p(ink,12,-62,26,-71,39,-66,46,-49,24,-45)
  p(base,16,-61,26,-67,36,-63,42,-52,25,-49)
  l(22,-62,30,-65,trim,3);l(26,-54,40,-57,gold,3)
  c.restore()
 }
 if(!foe){
  // Folded mantle and embroidered rank badge, seen from behind.
  p(ink,-20,-66,18,-66,22,-43,36,-16,0,-10,-35,-17,-24,-42)
  p(shadow,-17,-62,15,-62,19,-39,30,-19,0,-14,-30,-19,-21,-41)
  p(mid,-16,-61,12,-61,21,-20,2,-17,-10,-37,-14,-20,-24,-21)
  p(base,-16,-61,-5,-57,-14,-28,-14,-41,-21,-25)
  const [,edge,glint]=regalia(g).sash
  l(-28,-26,0,-21,edge,5);l(0,-21,26,-26,edge,5)
  l(-28,-22,0,-17,glint,2);l(0,-17,28,-22,glint,2)
  badge(brush(c),regalia(g),-10,-54,4)
 }else{
  l(-17,-65,3,-49,ink,6);l(15,-65,-4,-49,shine,4)
 }
 }
 // The weapon stays outside the silhouette in both views.
 c.save()
 if(foe)c.scale(-1,1)
 if(role==='창병'){
  l(34,-10,53,-110,ink,8);l(36,-10,55,-110,bronze,4);l(36,-10,55,-110,shine,2)
  p(ink,46,-106,62,-138,67,-104,55,-96)
  p('#a6cced',50,-107,61,-128,63,-106,55,-101)
  l(55,-105,60,-124,'#fff',2)
  p(ink,51,-99,61,-98,73,-77,57,-84,48,-78)
  p('#ec4938',53,-97,59,-96,68,-82,57,-89,51,-83)
 }else if(role==='궁병'){
  for(const sign of [-1,1]){
   l(47,-50,61,-50+sign*24,ink,7);l(61,-50+sign*24,44,-50+sign*47,ink,7)
   l(49,-48,63,-48+sign*24,gold,3);l(63,-48+sign*24,46,-48+sign*47,gold,3)
   l(46,-48+sign*47,34,-48,ink,3);l(47,-48+sign*47,35,-48,shine,1)
  }
  l(34,-48,73,-48,ink,4);l(36,-47,73,-47,shine,2)
  p(ink,70,-53,81,-46,70,-40)
 }else{
  p(ink,21,-62,42,-75,64,-62,62,-31,42,-12,22,-31)
  p(gold,25,-60,42,-70,60,-60,58,-33,42,-17,26,-33)
  p(mid,29,-58,42,-65,56,-58,54,-35,42,-22,30,-35)
  p(base,42,-65,56,-58,54,-35,42,-22)
  p(gold,42,-57,52,-45,42,-32,32,-45);b(39,-49,7,8,shine)
 }
 if(role!=='방패병'){
  b(33,-54,17,15,ink);b(36,-51,11,9,tan);b(36,-51,11,5,lit)
 }
 c.restore()
 if(g.female){c.restore();return}
 p(ink,-30,-99,-19,-114,18,-114,30,-99,26,-72,11,-61,-11,-61,-27,-73)
 if(foe){
  p(skin,-21,-96,21,-96,18,-74,9,-65,-9,-65,-18,-74)
  b(-15,-92,30,16,lit)
  for(const side of [-1,1]){
   c.save();c.scale(side,1)
   b(4,-85,12,6,'#fff4da');b(5,-86,6,7,ink);b(6,-85,2,2,'white')
   l(2,-88,15,-92,ink,3);c.restore()
  }
  b(-3,-77,6,2,tan);b(-5,-71,10,2,deep)
  whiskers(brush(c),regalia(g),true)
 }
 headpiece(c,brush(c),regalia(g),false,!foe)
 c.restore()
}

export function officer(c,x,y,g,foe,time,walk,attack,stun,down,role,mount){
 const palette=colors[foe?3:g.spec], [shadow,mid,base,hi]=palette
 const {block:b,stroke:l,shape:p}=brush(c)
 c.save()
 c.translate(x,y);c.scale((foe&&!mount?-1:1)/detail,1/detail)
 c.imageSmoothingEnabled=Math.abs(c.getTransform().a)<.96
 if(!mount){
  p('#49304166',-48,0,-29,-7,28,-7,47,0,30,8,-29,8)
  p('#40263f66',-34,0,-17,-4,24,-4,34,0,20,4,-25,4)
 }
 if(down){b(-27,-12,54,12,ink);b(-21,-18,24,9,gold);c.restore();return}
 const step=round(sin(time*23)*9*walk),bob=round(sin(time*5+g.no)*2)
 const ranged=role==='궁병'
 const strike=ranged?0:round(attack*13)
 if(!mount)for(const sign of [-1,1]){
  const x=sign*(12+step)
  b(x-9,-28,17,27,ink);b(x-6,-21,12,13,sign<0?shadow:mid)
  b(x-5,-17,10,2,base);b(x-6,-12,13,3,gold)
  b(x-8,-8,23,8,ink);b(x+7,-7,6,3,'#856052')
 }
 c.translate(strike-round(stun*11),bob)
 if(g.female)silkOfficer(c,g,'side',foe,time,walk)
 else{
  const [,base,hi]=regalia(g).sash
  const tail=round(5*sin(time*7))
  p(ink,-13,-64,-36,-66,-56,-63+tail,-41,-57+tail,-49,-50+tail,-32,-52,-15,-48)
  p(base,-16,-61,-36,-63,-50,-62+tail,-37,-58+tail,-44,-53+tail,-31,-55,-14,-53)
  l(-39,-60+tail,-22,-60,hi,2)
 }
 const silk=g.female&&(ladies[g.code]||ladies.zhenji)
 b(14,-61,20+strike,15,ink)
 b(17,-59,16+strike,10,silk?silk[4]:mid);b(21,-58,12+strike,4,silk?silk[5]:base)
 b(26+strike,-60,4,12,gold)
 if(!g.female)c.drawImage(armor(g,foe,palette),-58,-141)
 if(mount){c.restore();return}
 const hand=ranged?round(38-27*attack):34+strike
 if(ranged){
  for(const d of [-1,1]){
   l(50,-57,44,-57+d*24,ink,6);l(44,-57+d*24,32,-57+d*38,ink,6)
   l(52,-55,46,-55+d*24,bronze,3);l(46,-55+d*24,34,-55+d*38,gold,3)
   l(34,-55+d*38,hand,-55,'#fff5cb',2)
  }
  l(hand,-55,hand+45,-55,ink,4);l(hand,-54,hand+45,-54,shine,2)
  p(ink,hand+43,-60,hand+52,-53,hand+43,-48)
 }else if(role==='창병'){
  const x=round(65+18*attack),y=round(-83+23*attack)
  const backX=hand-round((x-hand)*.9),backY=-56-round((y+56)*.9)
  l(backX,backY,x,y,ink,7);l(backX+2,backY+1,x+2,y+1,bronze,4)
  l(backX+3,backY+1,x+2,y+1,shine,1)
  p(ink,x-4,y+2,x+6,y-13,x+23,y-17+round(8*attack),x+15,y+1,x+4,y+8)
  p('#a8c8db',x,y+1,x+8,y-11,x+20,y-15+round(8*attack),x+13,y,x+4,y+5)
  l(x+3,y+2,x+19,y-14+round(8*attack),'#f5fbff',2)
 }
 b(hand-4,-57,13,12,ink);b(hand-2,-55,9,8,tan);b(hand-2,-55,8,5,skin);b(hand,-55,5,2,lit)
 if(role==='방패병'){
  c.translate(strike,0)
  p(ink,27,-64,42,-74,57,-67,57,-30,43,-13,27,-25)
  p(gold,30,-62,42,-70,54,-65,54,-31,43,-17,30,-27)
  p(mid,33,-60,42,-66,51,-63,51,-32,43,-22,33,-29)
  p(shadow,42,-66,51,-63,51,-32,43,-22)
  p(gold,35,-45,42,-56,49,-45,42,-33);b(40,-48,5,7,shine)
  l(31,-62,41,-69,shine,2)
 }
 c.restore()
}
