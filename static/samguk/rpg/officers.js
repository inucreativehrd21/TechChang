import {regalia,badge,whiskers,headpiece} from './regalia.js?v=2'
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
// Side, front and rear views share the same
// garment, hairstyle and ornaments. The moving ribbons are separate layers.
const ladies={
 zhurong:['flame','#411831','#963448','#f77b4d','#742039','#e35425','#ffd16c','#16887b'],
 huangyueying:['wheel','#663723','#b96e32','#ffcf66','#163e54','#1e8986','#a2f1d4','#905426'],
 himiko:['mirror','#201730','#473151','#93669c','#7d1937','#cc3450','#fff2d5','#8e2d4d'],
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
const pearl='#fff8e5',night='#160f1c'
// Native 68 × 52 battle grid. Feet at (0,0), collar at -22, eyes at
// -27, crown at -40. Each cell is a single pixel in the formation sprite.
const locks=[
 '...........K.........',
 '........KKKhKK.......',
 '......KKhhhhhhKK.....',
 '.....KhhllhhhhhhK....',
 '....KhhllhhhhhhhlK...',
 '...KhlhhhhhhhlhhhhK..',
 '..KhhhhhlhhhhhhhhhhK.',
 '.KhhhlhlhhhhhlhlhhhK.',
 '.KhhllhhhlhhhlhhhlhK.',
 'KhhhlhhhhhhhhhhlhhhK.',
 'KhhhhhhhdhhhdhhhhhdhK',
 'KhdhhhdhdhhhdhhdhddhK',
 'KhdhhddhddhhdhddhddK.',
 'Kdhhdd.dd.ddd.dddhhK.',
 'Kdhhd...........dhhK.',
 'Kdhh............dhhK.',
 'Kdhh............dhdK.',
 '.Kdhh..........dhhdK.',
 '.Kddhh.........hhdK..',
 '.KdKdhK.......KhdK...',
 'Kdh.KdhK.....KdhK....',
 'KK...KK.......KK.....'
]
const face=[
 '..KKKKKKKKKKK..',
 '.KsssssssssssK.',
 'KssffffffffffsK',
 'KsKKKKfffKKKKsK',
 'KsWKKfffffKKWsK',
 'KsWKifffffiKWsK',
 '.KbbfffffffbbK.',
 '..KsffrrfffsK..',
 '...KKfffffKK...',
 '.....KKKKK.....'
]
const coat=[
 '.....KKfffKK.....',
 '...KKttWfWttKK...',
 '..KtWWtWWWtWWtK..',
 '.KtWmmmtWtmmmWtK.',
 '.KWmaammWmmaamWK.',
 'KtmmaammaammaamtK',
 'KtmaKKKKKKKKKamtK',
 'KWaKKgggTgggKKawK',
 'KwK.KaaaGaaaK.KwK',
 'KK..KmmamaamK..KK',
 '...KtmmamaammK...',
 '...KtmmaamaamK...',
 '..KtmmaammmaamK..',
 '..KmmaammtmmaaK..',
 '.KmaaammtWtmmaaK.',
 '.KaatWWtKKtWWtaK.',
 '.KKtgggKKKKgggtK.',
 '...KKKK....KKKK..'
]
const sleeve=[
 '.....KKK.',
 '....KtWtK',
 '...KtWmaK',
 '..KtWmaK.',
 '.KtWmaK..',
 'KtWmaK...',
 'KWmmaK...',
 'KtaamK...',
 'KmammtK..',
 'KammWtK..',
 'KaWtggK..',
 '.KgKKK...',
 '..K......'
]
function ladyTile(g,view,foe){
 const key='silk/'+g.code+'/'+view+'/'+foe
 if(layers.has(key))return layers.get(key)
 const tile=document.createElement('canvas');tile.width=68;tile.height=52
 const c=tile.getContext('2d');c.translate(34,47)
 const {shape:p,stroke:l,block:b}=brush(c)
 const [style,d,h,light,a,m,t,iris]=ladies[g.code]||ladies.zhenji
 const side=view==='side',back=view==='back',high=['comet','rider','flame'].includes(style)
 const pal={K:night,h,d,l:light,a,m,t,i:iris,g:gold,G:shine,W:pearl,w:'#c8c2ce',
  f:'#fff1e3',s:'#f2b39b',b:'#ff998e',r:'#b33b53',T:foe?'#f13732':'#458bff'}
 function stamp(pattern,x,y,flip=false){
  pattern.forEach((row,j)=>{
   for(let i=0;i<row.length;i++)if(row[i]!=='.')
    b(x+(flip?-i:i),y+j,1,1,pal[row[i]])
  })
 }
 function flower(x,y){
  stamp(['..aa...','.atta..','atWWata','atgGgta','.atgta.','..ata..'],x-3,y-3)
 }
 function bead(x,y){
  b(x-1,y,3,1,gold);b(x,y-1,1,3,gold);b(x,y,1,1,pearl)
 }
 function bun(x,y){
  stamp(['..KKKK..','.KhhllK.','KdhhlhhK','KdhhhhdK','KddhhddK','.KmmmmK.','..KttK..'],x-4,y)
 }
 // The long hair falls outside the sleeves; warriors wear their tails high.
 if(high){
  stamp([
   '.........KKKKKKK....',
   '......KKKllhhhhK....',
   '....KKlhhhhhddhhK...',
   '...KlhhhhhdddhhhK...',
   '..KhhhdhhhhdddhhhK..',
   '.KhhddhhdKKKdddhhK..',
   'KhdKdhhdK...KKddhK..',
   'KK.KhhdK......KKKK..',
   '..KhhdhK............',
   '.KhhdhdK............',
   '.KhdKdhhK...........',
   'KdhK.KdhK...........',
   'KKK..KhhK...........',
   '....KhhdK...........',
   '...KhhddK...........',
   '..KhdKKK............',
   '.KKKK...............'
  ],side?-18:-15,-46)
  bun(side?-4:0,-45)
 }else{
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   const end=style==='twins'?-12:style==='comb'?-3:-6
   p(night,1,-34,10,-32,11,-20,14,end-3,17,end-4,15,end,9,end+1,2,end-6)
   p(d,3,-31,9,-30,10,-19,13,end-2,15,end-2,12,end,5,end-4)
   l(9,-26,10,-16,h);l(10,-16,12,end-3,h)
   c.restore()
  }
  if(style==='wheel'){
   bun(-8,-42);bun(5,-44)
   // A trailing plait, with a brass clasp at each crossing.
   for(let j=0;j<4;j++)stamp(['.KKK.','KlhhK','KhdhK','.KgdK','..KK.'],-14+j%2,-30+j*4)
  }
  else if(style==='mirror'){
   for(const sign of [-1,1]){
    bun(9*sign,-40)
    stamp(['.KKK.','KhlhK','KhdhK','KhhdK','KddhK','KhdhK','KddhK','.KgK.'],sign*11-2,-33)
   }
  }
  else if(style==='twins'){bun(-7,-42);bun(7,-42)}
  else if(style==='crown'||style==='jade')bun(0,-46)
  else if(style==='orchid'){bun(-4,-44);bun(3,-44)}
  else bun(-7,-39)
 }
 // Narrow waist and wide hems; the arm holding the weapon animates separately.
 stamp(coat,-8,-23)
 if(high){
  stamp(['.KKKKKKKKK.','KgtmmmmmtgK','KaaamTmaaaK','.KKagGgaKK.','..KaaKaaK..','...KK.KK...'],-5,-17)
  stamp(['..KKKK..','.KllhlK.','KlhhhdhK','KddggddK','.KKKKKK.'],-10,-22)
 }else{
  stamp(sleeve,-12,-21)
  if(!side)stamp(sleeve,12,-21,true)
  if(style==='comb'||style==='jade'){
   stamp(['KtgK','KtmK','KtmK','KtmK','KtmK','KttK','KggK','.KK.'],-2,-13)
  }
 }
 if(side)b(-10,-16,2,2,pal.f)
 // The belt, split skirt and robe borders stay on the same grid as the coat.
 if(style==='flame'){
  stamp(['KtgggK','KggGgtK','KaamagK','.KaaKK.'],-11,-21)
  stamp(['..ggigg..','.aagGgaa.','amigagima','atmamamta','gtma.amtg','Kga...agK'],-4,-15)
  for(const x of [-6,5])stamp(['KgK','KiK','KgK','.g.'],x,-12)
 }else if(style==='wheel'){
  stamp(['KggggK','KgttgK','KgWWgK','KgtagK','KgttgK','KggggK','.KKKK.'],-11,-17)
  stamp(['gtttg','amgma','mtWtm','mWgWm','mtWtm','amgma','.gtg.'],-2,-14)
 }else if(style==='mirror'){
  for(const sign of [-1,1]){
   stamp(['..KKK..','.KtWtK.','KtWWWtK','KWgWgWK','KWWgWWK','KtWWWtK','.KmamK.','..KgK..'],sign*9,-18,sign>0)
   l(2*sign,-13,6*sign,-7,pearl)
  }
  stamp(['agGga','gWiWg','agGga','.gtg.','.gWg.','.gtg.','..g..'],-2,-16)
 }
 // Face window behind hair, with a short lash, a dark pupil and a warm lower lid.
 const dx=side?2:0
 if(!back)stamp(face,dx-7,-30)
 stamp(locks,dx-10,-41)
 if(!back){
  if(high){
   stamp(['..hlh...','..hhhd..','.hlhhd..','hhhdhd..','hhd..d..','hd...d..','d.......'],dx-5,-35)
   b(dx-1,-23,1,1,pal.f)
  }else if(style==='wheel'){
   stamp(['..hhhllhhh...','.hhllhhhdhh..','hlhhhddhd.hh.','hhdhd..d...hd','hd.d........d','d............'],dx-7,-34)
  }else if(style==='mirror'){
   stamp(['hhhhlllhhhhhhhh','hlhhhlhhhlhhhhd','hhhddhhhhddhhhd','hdd..dddd..ddhd','hd...........dd'],dx-7,-34)
  }else if(style==='comb'||style==='peony'){
   stamp(['..hhhlhhh','..hlhhhdh','.hlhhhdd.','hhhhdd...','hhdd.....','dd.......'],dx-7,-33)
  }else if(style==='twins'||style==='jade'){
   stamp(['hhhlhhhlhhh','hhhlhhhlhhh','hhdhhhhddhh','dd.dddd.ddd'],dx-5,-32)
  }else{
   l(dx-6,-30,dx,-35,h,2);l(dx+1,-35,dx+5,-30,h,2)
   b(dx,-29,1,2,gold)
  }
  if(style==='crown'||style==='jade'||style==='orchid'){
   l(dx-8,-26,dx-8,-22,gold);bead(dx-8,-21)
  }
 }else{
  p(d,-9,-33,8,-33,9,-23,7,-15,11,-9,2,-12,-5,-7,-8,-9,-6,-18)
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   l(1,-34,7,-30,h,2);l(7,-30,2,-25,h)
   l(1,-25,8,-29,gold)
   p(a,0,-25,8,-28,7,-22,3,-23,8,-12,4,-14)
   l(2,-25,6,-26,t);l(2,-23,5,-17,m)
   c.restore()
  }
  if(high){
   p(night,-4,-39,4,-39,5,-29,2,-21,-6,-13,-4,-18,-11,-15,-6,-25)
   p(d,-3,-38,3,-38,4,-29,0,-20,-3,-17,-2,-21,-8,-18,-5,-27)
   l(0,-37,-3,-23,h,2);l(1,-33,0,-26,light)
  }
  bead(0,-25)
 }
 if(style==='flame'){
  // Three feathers rise from a turquoise rosette.
  stamp(['K......K....','KtK....KtK..','KgtK...KgtK.','.KmtK..KgmK.','..KmtK.KmtK.','K..KmgKKmgK.','KtKKKmgKggK.','.KgttgKiigK.','..KmmgiGigK.','...KKKgigK..','......KgK...'],-16,-46)
  l(-8,-36,dx+6,-34,night,3);l(-8,-35,dx+6,-33,gold)
  stamp(['.ggg.','giGig','.gig.','..g..'],dx-2,-35)
  for(const x of [-10,9])stamp(['g','i','G','i','g'],x,-28)
  if(back)stamp(['.gGg.','giWig','.gGg.','..i..','..g..'],-2,-25)
 }else if(style==='wheel'){
  // Toothed hairpin and paired jade pendants.
  l(-14,-36,6,-41,night,3);l(-14,-35,6,-40,shine)
  stamp(['...KgK...','.KKgGgKK.','.gGgggGg.','KggKtKggK','gGgtWtgGg','KggKtKggK','.gGgggGg.','.KKgGgKK.','...KgK...'],-14,-40)
  stamp(['g..g','G..t','t..g','g..W','W..t','t...','g...'],-12,-32)
  if(back)stamp(['..ggg..','.gtmtg.','gtmWmtg','.gtmtg.','..ggg..'],-3,-27)
 }else if(style==='mirror'){
  // Ritual sun mirror, comb and hanging pearl strands.
  stamp(['......g......','..g..gGg..g..','..G..gWg..G..','g.ggKKKKKgg.g','GgKKgGGGgKKgG','ggKgGWWWGgKgg','.KgGWmmmWGgK.','.KgGWmGmWGgK.','..KgGWmWGgK..','...KggGggK...','....KKgKK....'],dx-6,-47)
  for(const sign of [-1,1]){
   l(dx+sign*2,-37,sign*11,-34,gold,2)
   stamp(['g.g','W.g','g.W','W.g','g.W','m.g','G.m','..G'],11*sign,-34,sign<0)
  }
  if(back)stamp(['..ggg..','.gWWWg.','gWmmmWg','gWmGmWg','gWmmmWg','.gWWWg.','..ggg..'],-3,-28)
 }else if(high){
  l(-8,-36,2,-41,night,3);l(-8,-36,2,-41,m,2);l(-8,-36,2,-41,t)
  if(style==='comet')stamp(['K......','KWK....','KhlKK..','.KlhhK.','KllhhgK','.KKKggK'],-12,-42)
  else stamp(['g......','gg..g..','.gGgg..','..gGgg.','...ggg.'],-12,-42)
  bead(-7,-37)
 }else if(style==='crown'){
  for(let x=-6;x<=6;x+=3){
   const y=-41+round(Math.abs(x)/2)
   l(x,y,x,y+2,gold);bead(x,y)
  }
  l(-6,-37,1,-34,gold);l(1,-34,7,-37,gold);bead(1,-34)
 }else if(style==='comb'||style==='jade'){
  if(style==='comb')for(let i=0;i<4;i++)l(-10+i,-34-i,-13+i,-37-i,pearl)
  else l(-14,-37,-5,-33,gold)
  bead(-10,-35);l(-11,-34,-11,-28,gold);bead(-11,-28)
 }else if(style==='twins'){
  flower(-8,-36);flower(8,-36)
 }else if(style==='peony'){
  flower(-9,-33);flower(-6,-37);l(-11,-31,-11,-26,gold);bead(-11,-26)
 }else{
  for(const sign of [-1,1]){
   c.save();c.scale(sign,1)
   p(gold,1,-39,11,-45,9,-40,12,-41,8,-37)
   l(4,-39,9,-42,t);c.restore()
  }
  flower(-7,-36);bead(0,-37)
 }
 layers.set(key,tile)
 return tile
}

function silkOfficer(c,g,view,foe,time=0,walk=0,step=0,mount=false){
 const {shape:p,stroke:l,block:b}=brush(c)
 const [style,,,,a,m,t]=ladies[g.code]||ladies.zhenji
 const wave=round(5*sin(time*6+g.no)*(1+walk))
 const y=(['comet','rider','flame'].includes(style)?-23:-14)+wave
 p(night,-10,-50,-37,y-7,-57,y+1,-81,y-7,-70,y+6,-47,y+9,-19,-30)
 p(a,-16,-43,-36,y-4,-58,y+4,-75,y-3,-67,y+3,-46,y+6,-19,-33)
 l(-56,y+2,-39,y-3,t,3)
 p(night,-12,-49,-39,y-15,-63,y-12,-75,y-18,-66,y-8,-36,y-7,-15,-36)
 l(-39,y-12,-62,y-10,m,3)
 // Boot soles remain anchored at y=0 throughout the stride.
 if(!mount)for(const sign of [-1,1]){
  const x=sign*(10+step)
  b(x-7,-30,15,30,night);b(x-4,-24,9,20,a)
  b(x-4,-14,9,8,m);b(x-4,-13,9,3,t)
  b(x-7,-8,17,8,night);b(x-4,-6,10,3,a)
 }
 c.save()
 c.imageSmoothingEnabled=false
 c.drawImage(ladyTile(g,view,foe),-102,-141,204,156)
 c.restore()
}

const layers=new Map()
// One 204×156 suit per view. Keep the grip at (-52 y) for the animated weapon.
function suit(g,view){
 const key=g.code+'/'+view
 if(layers.has(key))return layers.get(key)
 const tile=document.createElement('canvas');tile.width=204;tile.height=156
 const c=tile.getContext('2d');c.translate(102,141)
 const pen=brush(c),{block:b,stroke:l,shape:p}=pen
 const r=regalia(g),[lo,m,h]=r.metal,[wine,sash,edge]=r.sash
 const side=view==='side',back=view==='back'
 const silk=['court','tower','fan','wrap'].includes(r.hat)
 const big=['wild','full','river'].includes(r.beard)||r.hat==='pheasant'
 const steel='#434155',light='#888697'
 c.save();c.scale(big?1.08:silk?.89:1,1)
 // Split brocade coat, two suspended hip guards.
 p(ink,-17,-83,14,-84,24,-73,17,-53,29,-20,7,-16,1,-22,-7,-16,-30,-21,-19,-56,-25,-74)
 p(lo,-15,-80,15,-80,19,-71,14,-52,25,-23,9,-20,1,-29,-9,-20,-26,-23,-16,-55)
 for(const d of [-1,1]){
  c.save();c.scale(d,1)
  p(m,3,-49,14,-51,22,-25,8,-23)
  p(lo,10,-45,16,-26,12,-25)
  l(5,-48,9,-23,gold,2);l(9,-23,24,-26,gold,2)
  if(!silk)for(let row=0;row<4;row++){
   const y=-46+row*5
   for(let j=0;j<3;j++){
    const x=5+j*4+row
    b(x,y,4,5,ink);b(x,y,3,4,j===1?steel:lo);b(x,y,3,1,j===1?light:m)
   }
  }
  c.restore()
 }
 if(!silk)for(let j=0;j<4;j++)for(let i=0;i<6;i++){
  const x=-16+i*5,y=-75+j*5+Math.floor(3-Math.abs(i-2.5))
  b(x,y,5,5,ink);b(x,y,4,4,i<2?lo:steel);b(x,y,4,1,i<2?m:light)
  b(x+1,y+2,1,1,gold)
 }
 l(-14,-83,10,-58,ink,6);l(-14,-83,10,-58,m,4);l(-13,-83,11,-59,h,1)
 l(12,-81,-10,-60,ink,7);l(12,-81,-10,-60,sash,4);l(12,-81,-10,-60,gold,2)
 b(-19,-56,38,10,ink);b(-17,-54,34,6,wine);b(-17,-54,34,2,sash)
 const x=side?9:0
 for(let i=-16;i<17;i+=6)b(i,-52,3,3,gold)
 p(ink,x-8,-51,x,-59,x+8,-51,x,-43)
 p(gold,x-6,-51,x,-57,x+6,-51,x,-45)
 b(x-2,-53,5,5,lo);b(x-1,-53,2,2,shine)
 if(!side){
  p(ink,-10,-47,10,-47,12,-16,0,-10,-12,-16)
  p(m,-8,-46,8,-46,9,-18,0,-13,-9,-18)
  l(-7,-45,-7,-20,h,1);l(-7,-19,0,-15,gold,2);l(7,-19,0,-15,gold,2)
 }
 // Rounded gilded pauldrons above laced arm plates, then gauntlets.
 for(const d of side?[1]:[1,-1]){
  c.save();c.scale(d,1)
  p(ink,-30,-76,-14,-70,-20,-52,-14,-42,-25,-37,-35,-52)
  for(let i=0;i<3;i++){
   const y=-66+i*5
   l(-33,y,-19,y+4,ink,6);l(-31,y,-21,y+3,lo,4);l(-30,y,-21,y+3,i===2?gold:m,2)
  }
  l(-30,-51,-24,-43,bronze,7);l(-29,-51,-24,-44,gold,3)
  b(-25,-44,11,10,ink);b(-23,-43,7,6,tan);b(-22,-42,6,3,lit)
  p(ink,-38,-68,-31,-81,-19,-86,-9,-81,-6,-70,-17,-62,-32,-65)
  p(bronze,-35,-69,-29,-79,-19,-83,-11,-79,-9,-71,-18,-65)
  p(gold,-35,-70,-29,-79,-19,-83,-12,-79,-10,-72,-20,-68)
  p(lo,-31,-71,-26,-78,-19,-80,-13,-77,-12,-72,-20,-69)
  p(m,-29,-74,-23,-79,-16,-77,-19,-73)
  l(-30,-78,-20,-82,shine,2);l(-32,-69,-20,-66,shine,1)
  if(big){p(ink,-37,-70,-41,-84,-29,-78);p(gold,-36,-75,-39,-81,-31,-78)}
  b(-23,-76,6,6,bronze);b(-22,-76,4,4,gold);b(-21,-76,2,2,shine)
  c.restore()
 }
 if(back){
  p(ink,-18,-78,18,-78,22,-45,34,-15,0,-8,-34,-15,-23,-45)
  p(wine,-15,-76,15,-76,19,-43,30,-17,0,-11,-30,-17,-20,-44)
  p(sash,-15,-75,11,-74,20,-29,9,-48,13,-17,0,-15,-5,-51,-20,-22)
  l(-28,-20,0,-15,gold,2);l(0,-15,28,-20,gold,2)
  badge(pen,r,-8,-63,3)
 }
 c.restore()
 // The gorget overlaps the jaw even at the top of the breathing cycle.
 p(ink,-15,-91,13,-93,18,-80,5,-72,-18,-81)
 p(lo,-13,-90,11,-90,15,-81,5,-75,-14,-82)
 l(-15,-85,4,-78,m,4);l(4,-78,14,-84,h,2)
 l(-15,-82,4,-75,gold,1)
 if(r.hat==='pheasant'){
  for(const n of [0,1]){
   const x=side?-1:n?1:-1
   c.save();c.scale(x,1)
   for(let i=0;i<44;i++){
    const u=i+4,v=-119-round(sin(i/44*Math.PI)*(n&&side?13:20))+round(i*i/47)
    b(u,v,3,9,ink);b(u,v+2,2,5,i%8===2?gold:sash);b(u,v+2,2,1,edge)
   }
   c.restore()
  }
 }
 c.save();c.translate(side?3:0,-41);c.scale(.66,.66)
 if(side)maleHead(c,r)
 else{
  p(ink,-30,-99,-19,-114,18,-114,30,-99,26,-72,11,-61,-11,-61,-27,-73)
  if(!back){
   const red=r.beard==='river'
   p(red?'#d85a33':skin,-21,-96,21,-96,18,-74,9,-65,-9,-65,-18,-74)
   b(-15,-92,30,16,red?'#ff945a':lit)
   for(const d of [-1,1]){
    c.save();c.scale(d,1)
    b(4,-85,12,5,'#fff4da');b(5,-86,6,6,ink);b(6,-85,2,2,'white')
    l(2,-88,15,-92,ink,3);c.restore()
   }
   b(-3,-77,6,2,tan);b(-5,-71,10,2,deep)
   whiskers(pen,r,true)
  }
  headpiece(c,pen,r,false,back)
 }
 c.restore()
 if(!back&&['river','elder','long','wild'].includes(r.beard)){
  const end={river:-42,elder:-51,long:-50,wild:-63}[r.beard]
  const grey=r.beard==='elder',hair=grey?'#d3c6bc':'#191322'
  c.save();c.translate(side?10:0,0)
  p(hair,-11,-91,0,-88,11,-91,10,-72,4,end-4,2,end-15,-2,end,-5,end-10,-9,-72)
  for(const j of [-6,0,6])l(j,-83,j/2,end-13,grey?'#fff2d9':'#483547',1)
  c.restore()
 }
 layers.set(key,tile)
 return tile
}

function mantle(c,g,time,walk,mount){
 const {shape:p,stroke:l}=brush(c)
 const r=regalia(g)
 const [lo,m,h]=r.beard==='river'?r.metal:r.sash
 const tip=-69-round(14*walk),y=(mount?-48:-24)-round(9*walk+4*sin(time*6))
 p(ink,-11,-80,-31,-76,tip+17,y-15,tip,y-7,tip+16,y-6,tip+8,y+1,-32,y+5,-12,-44)
 p(lo,-15,-77,-29,-73,tip+19,y-13,tip+8,y-9,tip+22,y-8,tip+15,y,-34,y+2,-15,-46)
 p(m,-19,-73,-31,-67,tip+17,y-10,tip+31,y-10,tip+19,y-2,-39,y-6,-20,-46)
 l(-25,-66,tip+24,y-12,h,2);l(tip+20,y,-34,y+1,gold,1)
}

function polearm(c,code,x,y,angle){
 if(code!=='guanyu'&&code!=='lubu')return false
 const {block:b,stroke:l,shape:p}=brush(c)
 c.save();c.translate(x,y);c.rotate(angle)
 if(code==='guanyu'){
  p(ink,-5,5,-10,-9,-7,-19,0,-25,4,-39,10,-29,12,-17,7,0,3,6)
  p('#357071',-3,3,-7,-9,-4,-18,2,-24,5,-33,10,-19,4,1)
  p('#ddfffa',4,-33,10,-22,9,-13,4,-1,6,-17)
  l(-3,-13,2,-20,'#93d6cc',3)
  l(-6,-6,1,-3,gold,3)
 }else{
  p(ink,-4,2,-5,-22,0,-37,5,-22,4,2)
  p('#eefbff',-2,0,-3,-20,0,-32,2,-20,2,0)
  for(const d of [-1,1]){
   c.save();c.scale(d,1)
   l(1,-9,10,-12,ink,5);l(1,-9,10,-12,gold,3)
   p(ink,12,-25,16,-16,15,-6,10,1,8,-9)
   p('#c6dfed',12,-21,14,-12,11,-5,10,-11)
   c.restore()
  }
 }
 b(-6,0,13,8,ink);b(-5,1,11,5,gold);b(-4,1,7,2,shine)
 c.restore()
 return true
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
// Laminated limbs, reflex tips and a drawn string anchored to the moving hand.
function warBow(c,x,y,hand){
 const {block:b,stroke:l,shape:p}=brush(c)
 const pull=round((38-hand)/4)
 for(const d of [-1,1]){
  const limb=[[0,0],[6,12],[6,21],[1,30],[-9-pull,38],[-8-pull,45]]
  const tip=x-8-pull
  l(tip,y+45*d,hand,y,ink,3);l(tip+1,y+45*d,hand+1,y,shine)
  for(const [color,size,offset] of [[ink,7,-3],[bronze,4,-1],[gold,2,1]]){
   for(let i=1;i<limb.length;i++){
    const [u,v]=limb[i-1],[r,t]=limb[i]
    l(x+u+offset,y+d*v+offset,x+r+offset,y+d*t+offset,color,size)
   }
  }
  b(tip-2,y+45*d-2,5,5,gold);b(tip-1,y+45*d-1,3,2,shine)
  for(const n of [7,11,19])l(x+(n>12?3:0),y+d*n,x+(n>12?9:6),y+d*n-d*2,shine,2)
 }
 b(x-3,y-6,8,14,dark)
 const tip=hand+52
 l(hand,y,tip,y,ink,4);l(hand,y+1,tip,y+1,shine,2)
 p(ink,tip-7,y-5,tip+7,y+2,tip-7,y+8,tip-4,y+2)
 p('#c3eaff',tip-4,y-2,tip+3,y+2,tip-4,y+4)
 for(const d of [-1,1])p('#d54135',hand+2,y+1,hand-3,y+1+d*6,hand+5,y+1+d*5,hand+11,y+1)
}

export function verticalOfficer(c,g,foe,role){
 const [,mid,base]=colors[foe?3:g.spec]
 const {block:b,stroke:l,shape:p}=brush(c)
 c.save()
 c.setTransform(1,0,0,1,102,141)
 p('#37223766',-47,0,-25,-8,27,-8,47,0,27,8,-27,8)
 if(!g.female)for(const side of [-1,1]){
  c.save();c.scale(side,1)
  b(4,-30,21,30,ink);b(7,-23,15,14,regalia(g).metal[0]);b(7,-17,15,3,gold)
  b(5,-9,foe?25:21,9,ink);b(9,-7,foe?18:14,3,dark)
  c.restore()
 }
 if(g.female)silkOfficer(c,g,foe?'front':'back',foe)
 else c.drawImage(suit(g,foe?'front':'back'),-102,-141)
 // The weapon stays outside the silhouette in both views.
 c.save()
 if(foe)c.scale(-1,1)
 if(g.female){
  const [,,,,shade,robe,edge]=ladies[g.code]||ladies.zhenji
  p(night,13,-61,23,-62,32,-55,41,-55,41,-41,27,-41,17,-48)
  p(shade,17,-58,22,-59,31,-52,38,-52,38,-44,28,-44,20,-50)
  l(21,-57,31,-50,robe,4);b(30,-53,3,10,edge)
 }
 if(role==='창병'){
  l(34,-10,53,-105,ink,7);l(36,-10,55,-105,bronze,3);l(36,-10,55,-105,shine)
  if(!polearm(c,g.code,55,-103,.19)){
   p(ink,55,-99,48,-111,55,-123,62,-139,64,-117,62,-106)
   p('#7496bc',56,-102,51,-111,61,-132,61,-110)
   p('#edfaff',51,-111,61,-132,55,-109,56,-103)
   l(56,-110,60,-125,'#bfe9ff',2)
  }
  p(ink,51,-101,59,-100,75,-87,64,-89,69,-79,56,-86,48,-76)
  p('#cb3534',53,-99,58,-98,69,-90,60,-93,65,-83,56,-90,51,-83)
  l(54,-96,60,-89,'#ff9351',2)
  for(const y of [-104,-100,-74,-17]){
   const x=round(32-y*.2)
   b(x-1,y,9,5,ink);b(x,y+1,7,3,gold);b(x+1,y+1,3,2,shine)
  }
 }else if(role==='궁병'){
  warBow(c,48,-48,34)
 }else{
  p(ink,21,-62,42,-75,64,-62,62,-31,42,-12,22,-31)
  p(gold,25,-60,42,-70,60,-60,58,-33,42,-17,26,-33)
  p(mid,29,-58,42,-65,56,-58,54,-35,42,-22,30,-35)
  p(base,42,-65,56,-58,54,-35,42,-22)
  p(gold,42,-57,52,-45,42,-32,32,-45);b(39,-49,7,8,shine)
  for(const [x,y] of [[42,-67],[27,-58],[56,-58],[28,-36],[55,-36],[42,-23]]){b(x-2,y-2,5,5,bronze);b(x-1,y-1,3,3,shine)}
 }
 if(role!=='방패병'){
  b(33,-54,17,15,ink);b(36,-51,11,9,tan);b(36,-51,11,5,lit)
 }
 c.restore()

 c.restore()
}

export function officer(c,x,y,g,foe,time,walk,attack,stun,down,role,mount){
 const [shadow,mid,base]=colors[foe?3:g.spec]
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
 if(!mount&&!g.female)for(const sign of [-1,1]){
  const x=sign*(14+step)
  b(x-9,-30,17,29,ink);b(x-6,-23,12,15,sign<0?dark:regalia(g).metal[0])
  b(x-5,-17,10,2,regalia(g).metal[1]);b(x-6,-12,13,3,gold)
  b(x-8,-8,23,8,ink);b(x+7,-7,6,3,'#856052')
 }
 c.translate(strike-round(stun*11),bob)
 if(g.female)silkOfficer(c,g,'side',foe,time,walk,step,mount)
 else mantle(c,g,time,walk,mount)
 const silk=g.female&&(ladies[g.code]||ladies.zhenji)
 b(14,-61,20+strike,15,ink)
 b(17,-59,16+strike,10,silk?silk[4]:regalia(g).metal[0]);b(21,-58,12+strike,4,silk?silk[5]:regalia(g).metal[1])
 b(26+strike,-60,4,12,gold)
 if(!g.female)c.drawImage(suit(g,'side'),-102,-141)
 if(mount){c.restore();return}
 const hand=ranged?round(38-27*attack):34+strike
 if(ranged){
  warBow(c,51,-55,hand)
 }else if(role==='창병'){
  const x=round(65+18*attack),y=round(-83+23*attack)
  const backX=hand-round((x-hand)*.9),backY=-56-round((y+56)*.9)
  l(backX,backY,x,y,ink,7);l(backX+2,backY+1,x+2,y+1,bronze,4)
  l(backX+3,backY+1,x+2,y+1,shine,1)
  const angle=Math.atan2(y+56,x-hand)
  if(!polearm(c,g.code,x,y,angle+Math.PI/2)){
   c.save();c.translate(x,y);c.rotate(angle)
   p(ink,-4,2,7,-6,18,-4,34,2,14,10,5,9)
   p('#7797bc',0,2,8,-3,28,2,12,7,6,6)
   p('#effbff',0,2,8,-3,28,2,9,1)
   l(4,2,25,2,'#c3eaff',2)
   p(ink,-7,3,1,3,-6,18,-9,13,-19,20,-14,9)
   p('#e53d31',-6,4,-2,4,-6,13,-9,9,-15,16,-11,9)
   l(-6,5,-12,11,'#ffb451',2)
   for(const i of [-14,-6,-2]){
    b(i,-3,4,11,ink);b(i+1,-2,2,9,gold);b(i+1,-2,2,3,shine)
  }
  c.restore()
  }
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
  for(const y of [-58,-32])for(const x of [32,52]){b(x-2,y-2,5,5,bronze);b(x-1,y-1,3,3,shine)}
 }
 c.restore()
}
