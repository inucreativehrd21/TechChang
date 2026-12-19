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
// Hair and pin silhouettes echo each officer's painted portrait. Keep the
// faction/tactic colours on the armour so allegiance stays visible at small sizes.
const designs={
 zhenji:       ['diadem', -9, '#6f58aa','#d8ccff','#faf3ff'],
 xinxianying:  ['jade',  -17, '#237c74','#8ae2c4','#e5ffe7'],
 caiyan:       ['comb',  -21, '#435582','#9eb9da','#e5f3ff'],
 wangyi:       ['crest',  -5, '#344384','#7faafa','#d9eeff'],
 daqiao:       ['peony', -16, '#b34c58','#ff9c85','#fff2c4'],
 xiaoqiao:     ['plum',  -10, '#ce435a','#ff8baf','#fff0eb'],
 sunshangxiang:['rider',  -6, '#a6213a','#ff5539','#ffcea1'],
 diaochan:     ['orchid', -19,'#93225b','#fa82ab','#ffe0de']
}
const design=g=>designs[g.code]||designs.zhenji
const hair='#302039',violet='#52344f',silk='#896078',pearl='#fff7ce'

function sweptHair(c,g,time,walk){
 const {shape:p,stroke:l}=brush(c)
 const [style,x,sash,accent]=design(g)
 const high=style==='rider'||style==='crest',long=style==='orchid'||style==='diadem'
 const swing=round(sin(time*5+g.no)*(3+walk*4))
 const tip=high?-44:long?-18:-32,dx=high?-54:-48
 const y=tip+swing
 p(ink,x,-119,-29,-113,-38,-104,-43,-91,-42,-72,dx+4,y-16,dx-4,y-8,dx+7,y-11,dx+1,y-3,dx+12,y-6,dx+10,y,-25,y-12,-16,-64,-11,-104)
 p(hair,x-3,-115,-29,-109,-36,-101,-40,-90,-39,-69,dx+5,y-14,dx+12,y-17,dx+6,y-8,-32,y-13,dx+14,y-5,-20,y-16,-16,-72)
 p(violet,-23,-108,-33,-96,-36,-78,dx+12,y-26,dx+7,y-16,-33,y-24,-28,-83)
 l(-33,-97,-36,-88,silk,2);l(-36,-85,-36,-81,silk)
 p(violet,-28,-67,-32,y-22,dx+14,y-11,-25,y-19)
 if(high||long||style==='plum'){
  const end=(high?-74:-56)+swing
  p(ink,-22,-113,-35,-107,-43,-96,-52,end-8,-65,end-3,-52,end,-62,end+8,-45,end+4,-38,end-7,-33,-91,-19,-102)
  p(sash,-23,-110,-33,-105,-41,-95,-50,end-6,-57,end-4,-48,end-2,-54,end+4,-46,end+1,-40,end-10,-36,-93,-22,-103)
  l(-36,-100,-45,end-10,accent,2);l(-45,end-10,-52,end-5,accent)
 }
}

function lady(c,g,palette){
 const {block:b,stroke:l,shape:p}=brush(c)
 const [style,x,sash,accent,light]=design(g)
 const [,,base,hi]=palette
 const warrior=style==='rider'||style==='crest'
 function oval(x,y,w,h,color){
  for(let i=-h;i<=h;i++){
   const r=round(w*Math.sqrt(1-i*i/(h*h)))
   b(x-r,y+i,2*r+1,1,color)
  }
 }
 function jewel(x,y,k){
  p(ink,x,y-6,x+5,y,x,y+6,x-5,y)
  p(gold,x,y-4,x+3,y,x,y+4,x-3,y)
  b(x-1,y-2,3,4,k);b(x-1,y-2,2,2,pearl)
 }
 function bloom(x,y,k){
  for(const [u,v] of [[0,-5],[5,-1],[3,4],[-3,4],[-5,-1]]){
   oval(x+u,y+v,4,4,sash);oval(x+u,y+v-1,3,3,k)
   b(x+u-1,y+v-3,3,2,pearl)
  }
  oval(x,y,3,3,bronze);b(x-2,y-2,4,4,gold);b(x-1,y-2,2,2,shine)
 }
 // Silk surcoat over the same scaled armour, with a crossed collar.
 p(ink,-14,-69,18,-66,23,-54,6,-39,-13,-56)
 p(sash,-11,-66,17,-64,20,-55,6,-43,-9,-57)
 l(-7,-64,8,-48,light,3);l(5,-45,18,-60,gold,3)
 l(7,-47,18,-60,shine)
 p(ink,-9,-32,12,-32,8,-14,-4,-10,-14,-14)
 p(sash,-7,-30,9,-30,6,-16,-4,-13,-11,-16)
 l(-8,-17,-3,-15,gold,2);l(-3,-15,4,-18,gold,2)
 jewel(1,-24,accent);jewel(9,-35,hi)
 // High knot and side comb.
 const ky=style==='comb'?-108:warrior?-122:-119
 oval(x,ky,warrior?14:16,14,ink);oval(x,ky-1,12,11,hair)
 p(violet,x-11,ky,x-8,ky-8,x,ky-10,x+8,ky-6,x-1,ky-7)
 l(x-8,ky-6,x-3,ky-9,silk,2)
 l(x-17,ky-5,x+13,ky+4,ink,5);l(x-16,ky-4,x+12,ky+5,gold,2)
 b(x-16,ky-5,6,2,shine)
 oval(x-16,ky-4,4,4,bronze);oval(x-16,ky-5,3,3,light)
 l(x-11,ky+3,x+10,ky+7,sash,5);l(x-9,ky+3,x+8,ky+6,accent,2)
 // Three-quarter view. Keep the two dark lashes separated at field scale.
 p(ink,-27,-99,-17,-113,4,-119,18,-114,27,-103,29,-87,26,-74,20,-66,11,-61,3,-61,-14,-68,-25,-81)
 p('#bf695e',-19,-93,2,-110,22,-101,26,-90,24,-76,18,-68,10,-64,4,-64,-10,-71,-18,-82)
 p('#ffc6a1',-13,-91,5,-106,22,-99,25,-88,23,-76,17,-69,10,-65,5,-65,-7,-72,-12,-81)
 p('#ffe5c6',-7,-92,6,-103,20,-98,24,-89,22,-77,16,-70,10,-66,6,-66,-3,-72,-8,-81)
 b(-7,-78,8,3,'#ffad95');b(18,-78,5,3,'#ffb096')
 b(-5,-78,4,1,'#ffd6b4');b(19,-78,2,1,'#ffdbc0')
 l(9,-81,10,-78,'#f7bc92',1);b(10,-77,2,1,'#d99379')
 l(6,-73,12,-73,'#a43d48',2);b(12,-74,2,2,'#a43d48');b(8,-71,4,1,'#ffa381')
 const iris=style==='jade'?'#328486':style==='diadem'?'#8861ab':'#a45441'
 function eye(x,w){
  b(x,-86,w,7,'#fffaf0')
  b(x+2,-86,w-3,8,ink)
  b(x+3,-81,w-5,3,iris)
  b(x+4,-80,2,1,shine)
  b(x+2,-86,3,3,'#fff')
  l(x,-87,x+w-2,-87,ink,2);b(x+1,-88,w-3,2,ink)
  b(x+w-2,-86,2,2,ink)
 }
 eye(-6,12);eye(14,9)
 p(ink,-10,-89,-5,-87,-4,-83,-8,-86)
 l(-7,-93,-2,-94,hair,2);l(-2,-94,5,warrior?-91:-92,hair,2)
 l(14,warrior?-91:-92,20,-94,hair,2)
 // Layered side fringe, warm reflected light and paired drop earrings.
 p(ink,-28,-84,-29,-103,-20,-114,-6,-120,9,-119,21,-113,28,-103,28,-89,22,-94,17,-102,12,-96,4,-92,8,-100,-5,-94,-11,-86,-12,-75,-6,-61,-17,-66,-22,-76)
 p(hair,-26,-87,-26,-102,-16,-112,-5,-117,9,-116,19,-111,25,-102,26,-95,17,-106,11,-99,13,-105,2,-100,-8,-95,-15,-85,-15,-73,-12,-67,-20,-74)
 p(violet,-24,-94,-20,-105,-8,-114,6,-115,15,-111,1,-109,-10,-104)
 l(-19,-105,-9,-111,silk,2);l(-6,-112,1,-113,'#be8891',2)
 l(-12,-97,8,-108,violet,3);l(18,-107,23,-101,silk,2)
 if(style==='orchid'||style==='plum'||style==='comb'){
  p(hair,6,-106,2,-97,-6,-90,-4,-96,-12,-90,-7,-100)
  l(-8,-97,1,-103,violet,2)
 }
 b(-17,-85,6,8,'#df826a');b(-15,-84,5,5,'#ffcfaa')
 l(-14,-77,-14,-67,gold,2);jewel(-14,-66,light)
 b(23,-74,2,7,gold);b(22,-68,4,4,light)
 if(warrior){
  p(ink,-30,-102,-5,-113,19,-110,24,-103,9,-104,-27,-93)
  p(sash,-27,-101,-5,-110,18,-108,21,-105,8,-106,-26,-96)
  l(-24,-101,1,-109,accent,2)
  p(ink,-27,-100,-37,-119,-26,-115,-20,-108,-14,-112,-17,-99)
  p(gold,-25,-100,-33,-115,-26,-111,-21,-103,-17,-107,-19,-100)
  jewel(-21,-99,accent)
 }else if(style==='diadem'||style==='comb'||style==='jade'){
  l(-27,-101,-3,-113,bronze,4);l(-26,-101,-2,-113,gold,2)
  l(-21,-101,3,-111,shine,2)
  if(style==='diadem'){
   for(const i of [-1,0,1])jewel(-9+i*9,-113-i*2+(i?3:0),light)
   l(0,-111,14,-104,gold,2);jewel(14,-103,accent)
  }else if(style==='jade'){
   l(-22,-101,-34,-111,gold,3);jewel(-23,-101,accent)
   b(-30,-97,3,13,gold);b(-31,-89,5,7,light)
  }else{
   for(let j=0;j<3;j++)l(-26+j*4,-98-j*2,-33+j*4,-103-j*2,light,2)
   oval(-21,-99,4,4,gold);oval(-21,-100,2,2,light)
  }
 }else{
  l(-26,-102,-26,-83,gold,2);jewel(-26,-83,light)
  if(style==='peony'){bloom(-27,-98,accent);l(-15,-110,-1,-115,gold,2)}
  if(style==='plum')bloom(-9,-112,accent)
  if(style==='orchid'){bloom(-27,-96,accent);l(-17,-113,3,-115,gold,2)}
  bloom(-18,-105,style==='peony'?shine:light)
 }
}

const layers=new Map()
function armor(g,foe,palette){
 const beard=g.code==='guanyu'?2:g.no%3,helm=g.spec
 const key=[foe,helm,g.female?'female:'+g.code:beard].join('/')
 if(layers.has(key))return layers.get(key)
 const tile=document.createElement('canvas');tile.width=104;tile.height=144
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
 if(g.female)lady(c,g,palette)
 else maleHead(c,foe,palette,helm,beard)
 layers.set(key,tile)
 return tile
}

function maleHead(c,foe,[,mid,base,hi],helm,beard){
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
 if(beard!==1){
  p(ink,-3,-78,5,-72,10,-74,20,-74,23,-71,14,-71,9,-69,19,-67,22,-68,19,-59,12,beard===2?-47:-56,4,-60,-3,-69)
  l(1,-70,9,-60,dark,2);l(13,-64,13,beard===2?-53:-59,'#584051',2)
 }
 // Helm crest or court cap, gilt rim, cheek guard and inset stone.
 if(helm===1){
  p(ink,-23,-102,-18,-124,12,-125,19,-111,24,-105,23,-98)
  p(mid,-20,-104,-16,-121,10,-122,16,-108,20,-104)
  l(-15,-120,10,-121,hi,2);b(5,-122,4,18,gold);b(6,-121,1,16,shine)
 }else{
  p(ink,8,-110,-2,-126,-15,-132,-27,-131,-39,-120,-26,-122,-31,-115,-18,-119,-6,-114)
  p(foe?gold:base,4,-114,-5,-126,-17,-130,-26,-128,-34,-123,-22,-125,-25,-119,-16,-123,-4,-116)
  l(-24,-128,-11,-127,foe?shine:hi,2)
  b(-4,-119,11,12,ink);b(-2,-117,7,9,gold);b(0,-117,2,8,shine)
 }
 p(ink,-28,-93,-24,-105,-12,-114,8,-115,21,-108,26,-99,31,-96,31,-91,0,-90,-13,-81,-25,-84)
 p(foe?bronze:mid,-25,-95,-21,-104,-10,-111,7,-112,18,-106,24,-98,10,-98,-10,-96)
 p(foe?gold:base,-13,-98,-6,-110,7,-112,18,-106,23,-99)
 l(-15,-107,-7,-111,foe?shine:hi,2);l(-7,-111,5,-112,foe?shine:hi,2)
 l(5,-111,11,-98,gold,3);l(6,-111,12,-98,shine)
 p(bronze,-26,-95,21,-100,29,-96,29,-93,0,-92,-12,-87,-25,-88)
 l(-24,-94,21,-99,gold,3);l(0,-97,23,-99,shine)
 p(ink,-23,-90,-10,-91,-10,-73,-16,-67,-26,-72)
 p(mid,-21,-88,-12,-89,-12,-74,-17,-71,-23,-74)
 l(-21,-84,-13,-85,base,2);l(-22,-79,-13,-80,base,2);l(-22,-75,-16,-73,gold,2)
 p(ink,6,-97,13,-106,21,-98,14,-90)
 p(gold,8,-97,13,-103,19,-98,14,-92)
 b(12,-100,4,5,foe?'#b62d2d':mid);b(13,-100,2,2,shine)
}

// On the stacked formation board the camera looks over our officers' shoulders.
export function verticalOfficer(c,g,foe,role){
 const [shadow,mid,base,hi]=colors[foe?3:g.spec]
 const {block:b,stroke:l,shape:p}=brush(c)
 const [style,,sash,accent]=design(g)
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
  l(-28,-22,0,-17,gold,2);l(0,-17,28,-22,gold,2)
  p(gold,0,-55,12,-44,0,-31,-12,-44)
  p(shadow,0,-50,7,-44,0,-37,-7,-44);b(-2,-46,5,5,shine)
 }else{
  l(-17,-65,3,-49,ink,6);l(15,-65,-4,-49,shine,4)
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
  if(!g.female&&g.no%3!==1){
   p(ink,-16,-76,-6,-74,0,-76,6,-74,16,-76,12,-61,0,g.no%3===2?-47:-55,-12,-61)
   l(-8,-68,-3,-59,dark,3);b(-4,-71,9,2,tan)
  }
 }
 if(g.female){
  if(foe){
   p(ink,-30,-95,-21,-113,-9,-120,-8,-132,9,-132,12,-118,25,-110,30,-95,25,-64,18,-76,18,-95,8,-102,-5,-93,0,-102,-17,-93,-20,-64,-27,-73)
   l(-21,-105,-7,-115,silk,3);l(-7,-115,17,-110,sash,5)
   b(-18,-108,11,10,accent);b(-15,-106,5,5,shine)
   for(const x of [-17,13])b(x,-79,5,2,'#f5947a')
   b(-5,-71,10,2,'#ad4353')
  }else{
   p(hair,-27,-98,-18,-114,0,-120,19,-114,27,-98,22,-74,0,-62,-22,-74)
   for(const side of [-1,1]){
    c.save();c.scale(side,1)
    l(5,-115,20,-104,violet,4);l(19,-104,23,-92,silk,2)
    l(0,-92,24,-100,gold,3);b(18,-102,8,8,accent)
    c.restore()
   }
   const rider=style==='rider'||style==='crest'
   const y=rider?-105:-88
   p(ink,-14,y,-9,-132,7,-136,14,y,-1,y+17)
   b(-7,-129,14,18,hair);b(-5,-129,6,4,silk)
   p(ink,-10,y,10,y,6,-75,-5,-53,-29,-37,-24,-51,-37,-46,-16,-79)
   p(violet,-7,y,6,y,1,-76,-11,-55,-24,-47,-15,-69)
   l(-4,y+3,-11,-72,silk,2)
   p(sash,-2,y,-26,y-10,-22,y+7,-5,y+3,-37,y+30,-15,y+21,0,y+5,18,y+29,16,y+8,28,y-7,8,y-3)
   b(-5,y-5,11,10,gold);b(-3,y-3,7,6,accent)
  }
 }else{
  if(g.spec===1){
   b(-20,-127,40,24,ink);b(-16,-123,32,15,mid);b(-3,-123,6,17,gold)
  }else{
   p(ink,-6,-110,-17,-127,-8,-136,11,-138,24,-127,12,-129,16,-120,3,-124,6,-112)
   p(trim,-3,-116,-12,-126,-6,-133,10,-134,16,-130,5,-131,9,-125,0,-128)
  }
  p(ink,-33,-92,-27,-109,-14,-117,14,-117,27,-109,33,-92)
  p(mid,-29,-95,-24,-106,-13,-114,13,-114,24,-106,29,-95)
  p(base,-21,-98,-13,-110,7,-113,13,-98)
  l(-18,-106,-8,-111,trim,2);b(-3,-115,6,20,gold)
  b(-31,-98,62,6,bronze);b(-30,-98,60,3,gold)
  if(foe){
   p(ink,0,-110,9,-99,0,-90,-9,-99);p(shine,0,-106,6,-99,0,-93,-6,-99)
  }
  for(let y=-91;y<=-71;y+=7){
   for(const side of [-1,1])b(side<0?-27:18,y,10,5,mid)
   if(!foe){b(-17,y,34,5,base);b(-15,y,30,2,mid)}
  }
  if(!foe)b(-18,-70,36,3,gold)
 }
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
 if(g.female)sweptHair(c,g,time,walk)
 else{
  const tail=round(5*sin(time*7))
  p(ink,-13,-64,-36,-66,-56,-63+tail,-41,-57+tail,-49,-50+tail,-32,-52,-15,-48)
  p(base,-16,-61,-36,-63,-50,-62+tail,-37,-58+tail,-44,-53+tail,-31,-55,-14,-53)
  l(-39,-60+tail,-22,-60,hi,2)
 }
 b(14,-61,20+strike,15,ink);b(17,-59,16+strike,10,mid);b(21,-58,12+strike,4,base)
 b(26+strike,-60,4,12,gold)
 c.drawImage(armor(g,foe,palette),-58,-141)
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
