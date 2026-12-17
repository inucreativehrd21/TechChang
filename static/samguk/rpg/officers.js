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
 // Cheek and tapered jaw, facing the same direction as the unit.
 p(ink,-26,-104,-10,-117,10,-116,24,-103,26,-92,24,-83,27,-79,24,-76,22,-69,13,-61,5,-61,-15,-70,-25,-80)
 p('#ce7360',-9,-99,16,-104,22,-94,21,-82,24,-79,21,-77,19,-70,12,-64,5,-65,-8,-72)
 p('#ffbb92',-6,-97,18,-100,20,-84,24,-79,20,-77,18,-70,12,-65,5,-66,-5,-75)
 p('#ffe0b3',1,-95,18,-99,19,-83,23,-79,18,-77,18,-71,12,-66,6,-68,1,-74)
 b(2,-76,7,3,'#f5987c');b(4,-76,3,1,'#ffd1a6')
 l(13,-71,18,-72,'#a44343',2);b(14,-69,3,1,'#ffb594')
 b(20,-78,2,1,'#ca7050')
 // Iris, upper lashes and a single bright catchlight survive downsampling.
 l(5,-92,10,warrior?-94:-93,hair,2);l(10,warrior?-94:-93,18,warrior?-89:-91,hair,2)
 const iris=style==='jade'?base:style==='diadem'?'#8768be':'#bd6060'
 p('#fff8e1',5,-85,14,-87,19,-84,18,-80,15,-78,9,-79)
 p(ink,9,-86,17,-86,18,-82,16,-78,12,-77,9,-80)
 b(10,-82,7,3,'#6a3a4e');b(12,-82,3,2,ink)
 b(11,-80,5,2,iris);b(12,-79,3,1,accent)
 p(ink,2,-89,7,-87,13,-88,17,-87,20,-84,14,-85,8,-84,6,-81,5,-85)
 l(3,-85,8,-85,ink);b(10,-85,3,3,'#ffffff');b(16,-82,1,2,pearl)
 b(9,-78,3,1,'#c97c6e')
 // Swept fringe, flyaway locks and rim lighting.
 p(ink,-29,-88,-29,-103,-19,-114,-6,-119,8,-118,20,-112,26,-103,27,-89,21,-92,16,-101,8,-94,-3,-88,-5,-79,-10,-68,-5,-57,-17,-62,-23,-74)
 p(hair,-26,-91,-25,-104,-16,-112,-6,-116,8,-115,18,-110,23,-102,24,-95,16,-105,6,-96,-6,-90,-12,-71,-10,-63,-18,-69)
 p(violet,-24,-95,-19,-108,-5,-115,6,-114,13,-111,-4,-108,-16,-100)
 l(-18,-106,-8,-112,silk,2);l(-6,-112,1,-113,'#ad7885',2)
 l(-12,-97,8,-108,violet,3);l(15,-104,7,-94,hair,2)
 p(ink,4,-96,-1,-81,3,-69,-3,-74,-6,-86)
 l(-2,-88,-1,-81,violet,2)
 if(style==='orchid'||style==='plum'||style==='comb'){
  p(hair,12,-105,9,-96,3,-88,3,-96,-5,-89,0,-100)
  l(7,-100,4,-95,violet)
 }
 if(style==='diadem'||style==='peony')p(hair,19,-108,24,-101,24,-91,20,-99,13,-102)
 if(style==='jade'||style==='comb')l(0,-81,3,-73,hair,2)
 b(-11,-84,5,8,'#f1906e');b(-10,-83,4,4,'#ffcca2')
 l(-8,-76,-8,-66,gold,2);jewel(-8,-65,light)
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
