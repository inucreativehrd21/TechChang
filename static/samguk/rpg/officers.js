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
const layers=new Map()
function armor(g,foe,palette){
 const beard=g.code==='guanyu'?2:g.no%3,helm=g.spec
 const key=[foe,helm,beard].join('/')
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
 layers.set(key,tile)
 return tile
}

export function officer(c,x,y,g,foe,time,walk,attack,stun,down,ranged,mount){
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
 const strike=ranged?0:round(attack*13)
 if(!mount)for(const sign of [-1,1]){
  const x=sign*(12+step)
  b(x-9,-28,17,27,ink);b(x-6,-21,12,13,sign<0?shadow:mid)
  b(x-5,-17,10,2,base);b(x-6,-12,13,3,gold)
  b(x-8,-8,23,8,ink);b(x+7,-7,6,3,'#856052')
 }
 c.translate(strike-round(stun*11),bob)
 const tail=round(5*sin(time*7))
 p(ink,-13,-64,-36,-66,-56,-63+tail,-41,-57+tail,-49,-50+tail,-32,-52,-15,-48)
 p(base,-16,-61,-36,-63,-50,-62+tail,-37,-58+tail,-44,-53+tail,-31,-55,-14,-53)
 l(-39,-60+tail,-22,-60,hi,2)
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
 }else if(g.spec!==2){
  const u=g.spec===0?round(68+attack*24):43+strike
  const v=g.spec===0?round(-95+attack*42):-91
  l(hand-3,-58,u-3,v,ink,9);l(hand,-56,u,v+2,g.spec===0?'#91b8d1':gold,5)
  l(hand,-56,u,v+2,'#fffadd',2);b(hand-3,-64,10,5,gold)
  if(g.spec===1){b(u-6,v,15,14,ink);b(u-4,v+2,11,10,base);b(u-1,v+3,5,4,shine)}
 }
 b(hand-4,-57,13,12,ink);b(hand-2,-55,9,8,tan);b(hand-2,-55,8,5,skin);b(hand,-55,5,2,lit)
 if(!ranged&&g.spec===2){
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
