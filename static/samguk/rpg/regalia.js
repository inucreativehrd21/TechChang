// Headpiece, enamel, scarf/plume, facial hair, embroidered device.
// The same insignia is worn on the side pauldron and the back of the cloak.
const dyes={
 jade:['#114439','#138662','#84efad'],blue:['#182962','#3057b8','#84ceff'],
 ice:['#36537a','#9fc5e3','#f6ffff'],wine:['#601938','#ad2a46','#ff8272'],
 sun:['#854120','#eda324','#fff49e'],onyx:['#1b152c','#413854','#9c93ac'],
 teal:['#13394b','#147d90','#67ede2'],violet:['#352055','#7549a4','#d8a4ff'],
 fire:['#7d2524','#e35222','#ffbb51'],snow:['#635971','#ddd7ce','#fffff2'],
 rose:['#69244c','#db4380','#ffb5c7'],earth:['#502830','#995032','#ffb65e']
}
const court={
 caocao:'crown onyx wine fork sun', simayi:'tower violet ice grey moon',
 zhangliao:'horn blue sun trim bolt', guojia:'wrap ice teal bare moon',
 xunyu:'court blue snow trim flower', xiahoudun:'wing onyx blue patch bolt',
 xiahouyuan:'tail blue fire trim arrow', caoren:'fort onyx ice full wall',
 xuhuang:'wrap snow blue full axe', zhanghe:'wing violet rose bare flower',
 dianwei:'tiger earth fire wild axe', xuchu:'band fire onyx wild wall',
 xunyou:'tower blue teal trim wall', jiaxu:'court violet onyx grey moon',
 dengai:'peak teal ice trim arrow', zhonghui:'crown ice violet bare bolt',
 chengyu:'tower onyx sun elder arrow', pangde:'horn snow wine full axe',
 caopi:'crown violet blue bare flower', simashi:'fort violet ice trim moon',
 haozhao:'fort blue fire trim wall',
 liubei:'crown jade sun trim flower', guanyu:'wrap jade wine river moon',
 zhangfei:'mane onyx fire wild bolt', zhaoyun:'tail ice blue bare bolt',
 zhugeliang:'fan snow teal long wall', machao:'wing snow ice bare arrow',
 huangzhong:'peak sun wine elder arrow', pangtong:'wrap earth violet wild flower',
 fazheng:'court jade onyx trim moon', jiangwei:'peak ice jade bare wall',
 weiyan:'horn wine jade full bolt', xushu:'band teal snow trim axe',
 madai:'wing earth snow trim arrow', guanping:'band jade sun bare moon',
 yanyan:'fort earth sun elder axe', wangping:'tail teal jade trim wall',
 sunjian:'tiger sun wine full sun', sunce:'tail wine sun bare sun',
 sunquan:'crown wine violet purple sun', zhouyu:'wing wine snow bare flower',
 luxun:'court snow wine bare sun', lumeng:'wrap snow fire trim sun',
 ganning:'band teal fire bare bolt', taishici:'horn ice fire trim arrow',
 lusu:'tower earth wine trim sun', huanggai:'band wine sun elder axe',
 lukang:'peak wine ice bare sun', zhoutai:'mane earth wine scar wall',
 chengpu:'tail earth wine grey sun', xusheng:'fort wine sun full bolt',
 dingfeng:'wrap ice wine grey axe', zhugeke:'fan wine sun bare moon',
 lubu:'pheasant onyx wine bare axe', yuanshao:'crown sun wine full wall',
 dongzhuo:'tiger violet sun wild wall', zhangjiao:'wrap sun earth elder bolt',
 diaochan:'orchid rose violet bare flower', chengong:'court earth teal long wall',
 yanliang:'horn sun blue full arrow', wenchou:'mane violet sun wild axe',
 gongsunzan:'tail snow teal trim arrow', gaoshun:'fort onyx wine trim axe',
 mateng:'wing teal earth grey bolt', tianfeng:'tower jade snow elder moon',
 jushou:'fan blue sun trim arrow', huaxiong:'tiger wine onyx full axe',
 xurong:'peak onyx fire full sun', zhangren:'tail jade sun full moon',
 huangfusong:'peak violet sun grey wall',
 menghuo:'tiger earth jade wild sun', zhurong:'tail fire teal bare arrow',
 huatuo:'wrap snow jade elder flower', simahui:'tower teal snow elder moon',
 huangyueying:'fan sun teal bare wall', zuoci:'wrap violet snow grey bolt',
 guanlu:'court ice onyx bare moon', yuji:'tower snow violet long flower',
 dongcheon:'crown wine onyx full arrow', milu:'fort earth ice trim wall',
 yuyu:'band blue wine bare bolt', eulpaso:'court teal sun grey wall',
 seokuro:'wing blue snow trim sun', goi:'crown violet sun fork wall',
 himiko:'orchid snow wine bare sun', eulji:'wing onyx ice full moon',
 yangmanchun:'fort wine snow grey wall', gyebaek:'tail earth onyx full axe',
 kimyusin:'peak blue sun grey bolt', gwanggaeto:'crown onyx sun full arrow',
 gangamchan:'court blue ice elder moon', yisunsin:'fort onyx wine long sun',
 musashi:'band onyx earth trim axe', yoshitsune:'wing violet snow bare moon',
 kenshin:'wrap snow blue trim moon', shingen:'mane wine sun full bolt',
 yukimura:'horn wine fire trim sun'
}
const motifs={
 sun:['01110','11011','10001','11011','01110'],
 wall:['10101','11111','10001','10101','11111'],
 bolt:['00111','01100','11111','00110','11100'],
 moon:['01100','11000','11000','11101','01110'],
 flower:['00100','10101','01110','10101','00100'],
 arrow:['00100','01110','10101','00100','00100'],
 axe:['10001','11011','01110','11011','10001']
}
const profiles=new Map()
export function regalia(g){
 if(profiles.has(g.code))return profiles.get(g.code)
 // Lower ranks keep their personal colours through a promotion.
 const n=g.no||0
 const [hat,metal,sash,beard,mark]=court[g.code]?.split(' ')||[
  ['band','fort','peak','court','tail'][n%5],Object.keys(dyes)[n%12],
  ['ice','wine','sun','jade','blue','snow','fire'][Math.floor(n/5)%7],
  ['trim','bare','full'][n%3],Object.keys(motifs)[n%7]]
 const r={hat,metal:dyes[metal],sash:dyes[sash],beard,mark:motifs[mark]}
 profiles.set(g.code,r)
 return r
}

const ink='#211b32',gold='#efad41',light='#fff1b0'
export function badge({block:b},r,x,y,s){
 const d=5*s
 b(x-3,y-3,d+6,d+6,ink);b(x-2,y-2,d+4,d+4,gold);b(x,y,d,d,r.sash[0])
 r.mark.forEach((row,j)=>{
  for(let i=0;i<5;i++)if(row[i]==='1')b(x+i*s,y+j*s,s,s,light)
 })
}

export function whiskers({shape:p,stroke:l,block:b},r,front){
 const type=r.beard
 if(type==='bare')return
 const grey=['grey','elder'].includes(type)
 const base=grey?'#d2d6de':type==='purple'?'#62365a':ink
 const hi=grey?'#fff9e9':type==='purple'?'#bd6790':'#594155'
 const x=front?0:11,end=({river:-34,elder:-40,long:-43,full:-50,wild:-48,fork:-49})[type]||-56
 if(type==='patch'){
  l(front?-18:0,-92,x+8,-82,ink,3);b(x+1,-87,11,10,ink);b(x+3,-85,6,3,hi)
 }
 if(type==='scar')l(x+9,-91,x+3,-75,'#a34236',2)
 for(const sign of [-1,1]){
  const edge=x+sign*(front?17:13),tip=x+sign*(type==='fork'?8:2)
  p(base,edge,-78,x,-71,x,-65,x+sign*8,-67,x,end-9,tip,end,edge,-61)
  p(base,x,-75,edge,-72,edge,-67,x,-72)
  if(type==='wild')p(ink,edge,-80,edge+sign*7,-63,edge,-65,edge+sign*4,-54,edge-sign*6,-57,tip,end)
  l(x+sign*9,-64,tip,end-6,hi,2)
 }
 b(x-4,-71,9,2,'#ca704b')
}

export function headpiece(c,{shape:p,stroke:l,block:b},r,side,back){
 const {hat,metal:[lo,m,h],sash:[a,s,t]}=r
 const dx=side?11:0
 const cloth=['court','crown','tower','fan','wrap','band','mane'].includes(hat)
 if(!side){
  for(let y=-92;y<=-71;y+=7){
   for(const x of [-27,17])b(x,y,11,5,cloth?ink:m)
   if(back){b(-17,y,34,5,cloth?lo:m);b(-15,y,30,2,cloth?m:lo)}
  }
  if(back)b(-18,-70,36,3,gold)
 }
 if(hat==='wrap'||hat==='band'){
  p(ink,-24,-101,-45,-88,-36,-88,-46,-72,-28,-80,-14,-95)
  l(-22,-98,-38,-82,s,5);l(-22,-98,-36,-90,t,2)
 }
 p(ink,-30,-91,-26,-106,-14,-117,11,-118,24,-109,30,-91)
 p(lo,-27,-94,-23,-105,-12,-114,11,-115,22,-107,26,-94)
 p(m,-21,-99,-12,-113,10,-114,21,-106,24,-99)
 l(-13,-110,5,-113,h,3)
 if(!cloth){
  if(side){
   p(ink,-26,-95,-9,-96,-9,-74,-18,-66,-28,-73)
   for(let y=-91;y<=-74;y+=6){b(-24,y,13,5,lo);b(-22,y,11,3,m)}
  }
  l(0,-115,dx,-99,gold,5);l(0,-115,dx,-99,light,2)
 }
 if(['crown','court','tower','fan','fort'].includes(hat)){
  const y=hat==='fort'?-119:hat==='tower'?-137:-130
  const w=hat==='tower'?13:20
  p(ink,-24,-105,-w,y,w,y,24,-105)
  p(lo,-20,-107,3-w,y+3,w-3,y+3,20,-107)
  b(3-w,y+3,w*2-6,5,m)
  for(let x=5-w;x<w-2;x+=7)l(x,y+4,x,-108,hat==='fan'?h:gold,3)
  if(hat==='court'||hat==='tower'){
   b(-37,-115,74,7,ink);b(-34,-113,68,3,s)
  }else if(hat==='crown'){
   b(-32,-132,64,9,ink);b(-30,-130,60,4,gold)
   for(const x of [-29,-23,22,28])for(let j=0;j<4;j++)b(x,-124+j*6,4,4,j%2?s:light)
  }else if(hat==='fan'){
   l(-17,-128,9,-109,lo,4);l(14,-128,-9,-109,h,3)
  }
 }else if(hat==='wrap'){
  p(ink,-29,-102,-19,-120,4,-126,21,-119,28,-100)
  p(m,-25,-101,-17,-117,3,-123,19,-116,24,-100)
  l(-22,-106,17,-117,h,4);l(-18,-99,19,-111,lo,4)
 }else if(hat==='band'||hat==='mane'){
  b(-11,-130,22,21,ink);b(-8,-127,13,6,lo);b(-13,-120,26,5,gold)
  p(ink,-25,-100,-17,-114,10,-115,24,-104,23,-98)
  l(-13,-110,8,-112,'#61415a',3)
 }else if(hat==='tail'){
  p(ink,6,-114,-6,-132,-25,-137,-42,-130,-54,-107,-39,-114,-42,-101,-23,-120,-8,-118)
  p(s,1,-117,-8,-129,-24,-134,-40,-127,-47,-114,-32,-122,-35,-113,-24,-124,-10,-121)
  l(-36,-127,-22,-131,t,3);b(-6,-121,10,9,gold)
 }else if(hat==='peak'){
  p(ink,-14,-106,0,-138,13,-106)
  p(s,-10,-108,0,-130,9,-108);l(0,-129,0,-110,t,3)
 }
 for(const sign of [-1,1]){
  c.save();c.scale(sign,1)
  if(hat==='wing'){
   p(ink,14,-101,45,-129,42,-111,35,-106,41,-108,32,-94,18,-90)
   p(h,18,-101,41,-121,38,-112,21,-96)
   l(21,-96,33,-101,gold,3)
  }else if(hat==='horn'){
   p(ink,12,-106,30,-120,35,-136,40,-115,27,-95)
   p(gold,17,-106,33,-119,35,-126,36,-116,26,-100)
   l(23,-106,33,-116,light,3)
  }else if(hat==='tiger'){
   p(ink,15,-111,34,-124,29,-99)
   p(s,21,-110,30,-117,27,-106)
   l(19,-109,6,-104,ink,4);l(7,-111,2,-107,ink,3)
  }else if(hat==='mane'){
   p(ink,15,-113,34,-123,30,-110,43,-113,32,-100,41,-94,23,-84)
   l(19,-105,30,-111,s,3)
  }else if(hat==='pheasant'){
   p(ink,4,-108,13,-130,33,-138,46,-123,48,-91,40,-74,38,-110,30,-125,21,-121,15,-105)
   l(10,-113,17,-127,s,5);l(17,-127,31,-134,s,5);l(31,-134,42,-121,s,5)
   l(42,-121,42,-92,s,4);l(20,-128,30,-132,t,2)
   for(let y=-117;y<-90;y+=10)b(41,y,5,4,gold)
  }
  c.restore()
 }
 const band=['mane','band','wrap'].includes(hat)
 b(-29,-101,58,10,ink);b(-27,-100,54,7,band?s:gold)
 b(-24,-100,48,2,band?t:light);b(-26,-95,52,2,band?a:'#a4572b')
 p(ink,dx,-109,dx+10,-99,dx,-89,dx-10,-99)
 p(light,dx,-105,dx+7,-99,dx,-92,dx-7,-99)
 b(dx-3,-102,6,7,s);b(dx-2,-101,3,3,t)
}
