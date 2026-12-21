// 삼국지 전장 도트 연출. 384 폭 월드 격자에 1단위 사각형만 찍는다(발광·보간·그라데이션 없음).
// 무엇을(패턴·기술 → 모티프) × 누가(장수 → 색·변형·인장)로 고른다. 기보와 확률은 건드리지 않는다.
// t 는 0..1, 0.5 가 피해가 들어가는 순간이다. 로컬 좌표는 +x 가 공격 진행 방향, y=ground 가 땅이다.
const INK='#1c1520',PAPER='#f7eccf',RED='#c4301c',SEAL='#7d1c10',GOLD='#e9b34b',STEEL='#dfe5ea',WOOD='#8a5a2b'
const FIRE=['#5a1009','#a8260f','#e2561b','#f8a12f','#ffe48f']
const SMOKE=['#2f2a2e','#4e4649','#7b7175','#a59ba0']
const WATER=['#1b2c44','#2c5878','#5f93b2','#c6e2ea']
const DUST=['#6d4a2c','#9c7347','#c9a273']
const LEAF=['#4e6a2c','#7f9a3e','#b4c25e']
const BRICK=['#8c7a62','#b3a083']
const GROUP={wei:'#4f74c8',shu:'#3fae74',wu:'#d8483a',qun:'#d9a441',yi:'#a77bd1',gaiden:'#c98a4a',giyeon:'#c98a4a'}

const table={
 slash:'참격 결단 결전 양도 단병 분전 기본 결정타 일격참 옥룡참 대표격 배수 불굴 군율',
 multi:'쌍극 연환 연격 무쌍 이도 차륜 혼전참 쾌연환 포위',
 thrust:'관통',
 charge:'지휘관돌격 반대진 대표복수 후열침투 북벌 측습 대표협공 선봉 철기 추격 양주 정복 돌격',
 volley:'교차사격 쌍시 학익 차단 사수응징 원격돌파 기원궁 쌍두혈',
 snipe:'저격 유성전',
 fire:'화공 연소 고육 역화 풍화 봉황술',
 bolt:'낙뢰',
 talisman:'부적 강시대법',
 roar:'포효',
 siege:'공성 파진 파편',
 wave:'파도 급류 반전 해위 강탈 퇴로',
 wall:'성벽 요새 제방 성수 가성',
 shields:'방진 호위 방호술 함진 경기공',
 supply:'보급 목우 진대',
 bloom:'의형 구출 동맹 정화타 군기 천거 예고 율령 신탁 합동 직언 장계',
 bagua:'팔진 양면책 복제 반사 후열봉쇄',
 ambush:'매복 매복타 함정 잠입 포박',
 daggers:'비도 비도선격',
 moon:'이간 폐월참',
 poison:'마비산'
}
export const motifOf=new Map()
for(const [motif,keys] of Object.entries(table))for(const k of keys.split(' '))motifOf.set(k,motif)
// 새 패턴이 생겨도 skill-show.js 의 테마로 떨어진다.
const byType={edge:'slash',cross:'multi',rush:'charge',rain:'volley',flame:'fire',bolt:'siege',tide:'wave',guard:'shields',bloom:'bloom',seal:'bagua'}
const seals={slash:'斬',multi:'連',thrust:'貫',charge:'突',volley:'射',snipe:'射',fire:'火',bolt:'雷',talisman:'符',roar:'喝',
 siege:'破',wave:'水',wall:'城',shields:'守',supply:'米',bloom:'仁',bagua:'陣',ambush:'伏',daggers:'飛',moon:'月',poison:'毒'}
const tint={bloom:'#f5a3b8',moon:'#f3a6c0',poison:'#7fb35a',bolt:'#f2d23c',talisman:'#f2d23c',bagua:GOLD,fire:FIRE[3],supply:GOLD,snipe:GOLD}
// 일기토 장비 기술은 장수와 무관하게 이름으로 모양을 바꾼다.
const gear={옥룡참:{c:'#49b07c',v:'dragon',seal:'龍'},폐월참:{c:'#efd9ff'},봉황술:{v:'phoenix',seal:'鳳'},유성전:{v:'meteor',seal:'星'},
 강시대법:{seal:'屍'},쾌연환:{seal:'快'},결정타:{seal:'決'}}
// 이름난 장수는 무기·색·인장을 따로 갖는다.
const officers={
 guanyu:{c:'#3fae74',v:'dragon',seal:'龍'},zhangfei:{c:'#8d93b0',seal:'喝'},lubu:{c:'#d23a2a',v:'halberd',seal:'無'},
 zhaoyun:{c:'#e9f1f7',seal:'龍'},machao:{c:'#e9f1f7',seal:'馬'},zhugeliang:{c:GOLD,seal:'八'},
 zhouyu:{v:'wind',seal:'赤'},shingen:{v:'wind'},huanggai:{seal:'苦'},huangzhong:{c:GOLD,seal:'弓'},
 gongsunzan:{c:'#f4f1ea',seal:'白'},taishici:{seal:'雙'},zhangjiao:{c:'#f2d23c',seal:'天'},yuji:{c:'#f2d23c'},
 diaochan:{c:'#f3a6c0'},liubei:{c:'#f5a3b8',seal:'仁'},sunce:{c:'#e0442c',seal:'王'},huatuo:{c:'#7fb35a'},
 zhurong:{c:'#ff8a3a'},yisunsin:{seal:'舟'},musashi:{seal:'二'},dianwei:{c:'#9a6a2e',seal:'惡'},caocao:{c:'#4f74c8'},
 simayi:{c:'#6c7fb8'},xiahoudun:{c:'#4f74c8'},yukimura:{c:'#d23a2a'}
}
export function pick(style,g){
 const motif=motifOf.get(style.key)||byType[style.type]||'slash'
 // 장비 기술은 누가 써도 그 기술 모양이고, 장수 고유 기술은 장수 모양이다.
 const own=gear[style.key]||officers[g?.code]||{}
 return {motif,v:own.v,seal:own.seal||seals[motif],c:own.c||tint[motif]||GROUP[g?.group]||GOLD}
}

const round=Math.round,sin=Math.sin,cos=Math.cos,PI=Math.PI
const clamp=x=>x<0?0:x>1?1:x
const ease=x=>1-(1-clamp(x))**3
const hash=n=>{const s=sin(n*127.1+311.7)*43758.5453;return s-Math.floor(s)}
let c,fade=0
// fade>0 은 픽셀 위치 기준 디더로 사라진다. 같은 픽셀은 같은 순간에 지워져 화면이 끓지 않는다.
function px(x,y,w,h,col){
 x=round(x);y=round(y);c.fillStyle=col
 if(!fade)return c.fillRect(x,y,w,h)
 for(let j=0;j<h;j++)for(let i=0;i<w;i++)if(hash((x+i)*7.31+(y+j)*13.17)>=fade)c.fillRect(x+i,y+j,1,1)
}
function line(x0,y0,x1,y1,col,w=1){
 const n=Math.max(1,round(Math.max(Math.abs(x1-x0),Math.abs(y1-y0))))
 for(let i=0;i<=n;i++)px(x0+(x1-x0)*i/n,y0+(y1-y0)*i/n,w,w,col)
}
function disc(x,y,r,col){
 r=round(r)
 for(let j=-r;j<=r;j++){const h=round(Math.sqrt(r*r-j*j));px(x-h,y+j,2*h+1,1,col)}
}
function sprite(rows,x,y,cols){
 rows.forEach((row,j)=>{for(let i=0;i<row.length;i++)if(cols[row[i]])px(x+i,y+j,1,1,cols[row[i]])})
}
const step=t=>Math.floor(t*24)

function spark(T,x=0,y=0,big=1){
 const a=T-.5
 if(a<0||a>=.12)return
 const r=round((a<.05?9:5)*big)
 line(x-r,y,x+r,y,PAPER);line(x,y-round(r*.6),x,y+round(r*.6),PAPER)
 px(x-r,y-1,2*r+1,1,INK);px(x-r,y+1,2*r+1,1,INK)
 for(const [u,v] of [[1,1],[1,-1],[-1,1],[-1,-1]])px(x+u*(r-2),y+v*(r-3),1,1,PAPER)
}
function splatter(T,n,col,o){
 const p=clamp((T-.5)/.4)
 if(!p)return
 fade=clamp((T-.8)/.2)
 for(let i=0;i<n;i++){
  const a=-1.3+hash(i+1)*2.6,d=4+p*(12+hash(i+9)*22)
  const s=p<.35?2:1
  px(cos(a)*d,sin(a)*d*.7+p*p*18,s,s,i%3?INK:col)
 }
 fade=0
}
function dust(x,y,age,n=1,i=0){
 if(age<0||age>.5)return
 fade=clamp(age*2.2-.2)
 for(let k=0;k<n;k++)disc(x+(hash(i+k)-.5)*10-age*8,y-age*10-k*2,2+age*10,DUST[(i+k)%3])
 fade=0
}

// 斬: 먹 붓 초승달. 칼끝이 지나간 자리만 남고, 끝나면 먹이 흩어진다.
function arc(T,o,rot=0,delay=0,R=27,col=o.c){
 const a0=-2.4,a1=1.1
 const head=a0+(a1-a0)*ease((T-.34-delay)/.16),tail=a0+(a1-a0)*ease((T-.5-delay)/.24)
 if(head<=a0+.02)return
 fade=clamp((T-.6-delay)/.28)
 const cr=cos(rot),sr=sin(rot),grow=fade*5
 for(let a=tail;a<=head;a+=.025){
  const u=(a-a0)/(a1-a0),th=round(1+(R>20?7:5)*sin(PI*u))
  for(let k=-1;k<=th;k++){
   const r=R+grow-k,x=cos(a)*r,y=sin(a)*r*.72
   px(x*cr-y*sr,x*sr+y*cr,1,1,k<0||k===th?INK:k===0?PAPER:col)
  }
 }
 fade=0
 if(o.v==='dragon'&&T<.6){
  const x=cos(head)*R,y=sin(head)*R*.72
  sprite(DRAGON,round(x*cr-y*sr)-4,round(x*sr+y*cr)-4,{'#':INK,g:col,w:PAPER,r:RED})
 }
}
const DRAGON=[
 '..##.##...',
 '.#gg#gg#..',
 '#ggggggg##',
 '#grggggwww#',
 '.#ggggggw#.',
 '..#######..'
]
function slash(T,o){
 arc(T,o)
 if(o.v==='halberd')arc(T,o,.25,.04,15,'#2a1a20')
 spark(T,0,0,o.v==='halberd'?1.3:1)
 splatter(T,o.v==='halberd'?14:9,o.c,o)
}
function multi(T,o){
 const rots=o.v==='halberd'?[-.5,.55,1.6,2.6]:[-.5,.55,1.6]
 rots.forEach((r,i)=>arc(T,o,r,i*.06-.04,18))
 spark(T)
 splatter(T,12,o.c,o)
}
// 貫: 창이 화면을 가로질러 찌르고 끝에서 충격파 고리.
function thrust(T,o){
 const tip=-46+64*ease((T-.28)/.22)-30*clamp((T-.62)/.25)
 if(T>.2&&T<.88){
  fade=clamp((T-.7)/.18)
  px(tip-44,-1,38,2,INK);px(tip-44,-1,38,1,WOOD)
  for(let i=0;i<7;i++){const h=round(3-i*.45);px(tip-6+i,-h,1,2*h+1,i<1?INK:STEEL)}
  px(tip-9,1,2,4,o.c);px(tip-8,5,1,2,o.c)
  if(T<.5)for(const y of [-8,-4,4,8])line(tip-64-hash(y)*8,y,tip-52,y,PAPER)
  fade=0
 }
 const a=T-.5
 if(a>0&&a<.3){
  fade=a/.3
  const r=4+a*60
  for(let s=-1.2;s<=1.2;s+=.08)px(cos(s)*r,sin(s)*r*.9,1,1,PAPER),px(cos(s)*(r+1),sin(s)*(r+1)*.9,1,1,INK)
  fade=0
 }
 spark(T)
}
// 突: 봉시진(鋒矢陣) 모양 창끝 쐐기가 먼지 꼬리를 끌고 달려든다.
function charge(T,o){
 const p=ease((T-.08)/.42),hx=o.fx*(1-p),hy=o.fy*(1-p)
 for(let i=0;i<12;i++){
  const born=.08+i*.035
  if(T<born)continue
  const q=ease((born-.08)/.42)
  dust(o.fx*(1-q),o.fy*(1-q)+o.gy-2,T-born,1,i)
 }
 if(T<.6){
  fade=clamp((T-.5)/.1)
  for(const [dx,dy] of [[0,0],[-8,-7],[-8,7],[-16,-14],[-16,14]]){
   const x=hx+dx,y=hy+dy
   px(x-16,y,13,2,INK);px(x-16,y,13,1,WOOD);px(x-3,y-2,1,6,INK)
   for(let k=0;k<6;k++){const h=round(2.5-k*.45);px(x-2+k,y-h+1,1,2*h,STEEL)}
   px(x-13,y-5,5,4,o.c);px(x-13,y-5,5,1,INK);px(x-8,y-5,1,5,INK)
  }
  if(T<.5)for(let k=0;k<5;k++){const y=hy+(k-2)*6+round(hash(k)*3);line(hx-30-k*4,y,hx-20-k*4,y,PAPER)}
  fade=0
 }
 if(T>=.5){
  const a=T-.5
  fade=clamp(a*2.4)
  for(let i=0;i<14;i++){
   const ang=-PI+hash(i)*PI,d=a*(40+hash(i+4)*50)
   px(cos(ang)*d*1.3,o.gy-4+sin(ang)*d*.6+a*a*80,2,2,DUST[i%3])
  }
  fade=0
  dust(-6,o.gy-2,a*.8,2,3);dust(8,o.gy-2,a*.8,2,7)
 }
 spark(T,0,0,1.2)
}
function arrow(x,y,dx,dy,col,fire){
 const n=Math.hypot(dx,dy)||1,u=dx/n,v=dy/n
 for(let i=0;i<11;i++){
  const X=x-u*i,Y=y-v*i
  px(X,Y,1,1,i<2?STEEL:i<8?INK:col)
  if(i>=8)px(X-v,Y+u,1,1,col),px(X+v,Y-u,1,1,col)
 }
 if(fire)for(let i=0;i<4;i++)px(x-u*(9+i*2)+(hash(i+x)-.5)*2,y-v*(9+i*2),1,1,FIRE[2+(i%3)])
}
// 射: 화살비. 진짜 화살이 포물선으로 떨어져 땅에 꽂힌다.
function volley(T,o,n=11,col=o.c,fire=false){
 for(let i=0;i<n;i++){
  const p=clamp((T-.14-i*.018)/.34)
  if(!p)continue
  const sx=-80-hash(i)*30,sy=-70-hash(i+3)*20
  const lx=-24+48*(n>1?i/(n-1):.5)+(hash(i+5)-.5)*6,ly=o.gy-2-hash(i+7)*14
  const at=q=>[sx+(lx-sx)*q,sy+(ly-sy)*q-28*sin(PI*q)]
  const [x,y]=at(p),[u,v]=at(Math.max(0,p-.06))
  if(p<1)arrow(x,y,x-u,y-v,col,fire)
  else{
   fade=clamp((T-.82)/.18)
   const [a,b]=at(.94),m=Math.hypot(x-a,y-b)||1
   for(let k=0;k<6;k++)px(x-(x-a)/m*k,y-(y-b)/m*k,1,1,k<4?INK:col)
   fade=0
   dust(x,y,T-.48-i*.018-.2,1,i)
  }
 }
}
// 단발 저격: 긴 잔상을 끄는 한 발. 유성전은 불꼬리.
function snipe(T,o){
 const p=ease((T-.32)/.18),sx=o.fx,sy=o.fy-4
 if(T>.3&&T<.62){
  fade=clamp((T-.5)/.12)
  const x=sx*(1-p),y=sy*(1-p),tail=Math.max(0,p-.55)
  for(let q=tail;q<p;q+=.012){
   const X=sx*(1-q),Y=sy*(1-q),k=(q-tail)/(p-tail+1e-6)
   if(o.v==='meteor'){px(X,Y-1,1,3,FIRE[1+round(k*3)])}
   else{px(X,Y,1,1,k>.5?o.c:'#b98a35');if(k>.8)px(X,Y-1,1,1,PAPER)}
  }
  if(p<1)arrow(x,y,-sx,-sy,o.v==='meteor'?FIRE[4]:o.c)
  fade=0
 }
 const a=T-.5
 if(a>=0&&a<.25){
  fade=a/.25
  for(let i=0;i<8;i++){
   const ang=i*PI/4,r0=3+a*20,r1=r0+(i%2?4:9)
   line(cos(ang)*r0,sin(ang)*r0,cos(ang)*r1,sin(ang)*r1,i%2?PAPER:o.c)
  }
  fade=0
 }
 spark(T)
}
// 火: 불화살 → 불기둥 → 검은 연기. 주유는 동남풍에 불꽃이 눕는다.
function fire(T,o){
 if(T<.52)volley(T,o,3,FIRE[3],true)
 const grow=ease((T-.46)/.14),die=clamp((T-.8)/.2),s=step(T),wind=o.v==='wind'
 if(wind&&T>.25&&T<.9){
  fade=clamp((T-.75)/.15)
  for(let k=0;k<6;k++){
   const y=-30+k*9,x=-60+((T*240+k*37)%110)
   for(let i=0;i<12;i++)px(x+i,y+round(sin(i*.5+k)*1.5),1,1,i%4?PAPER:'#cfd8dc')
  }
  fade=0
 }
 if(grow>0){
  fade=die
  for(let i=0;i<7;i++){
   const bx=-24+i*8+round((hash(i)-.5)*4),h=round((14+hash(i+2)*14)*grow*(1-die*.5))
   for(let y=0;y<h;y++){
    const q=y/h,w=round((4+hash(i+4)*2)*(1-q)**.7+(hash(s*7+i*3+y)>.75?1:0))
    const X=bx+(wind?round(q*q*12):0)+round(sin(s*.9+i+y*.4)*q*1.5),Y=o.gy-y
    px(X-w,Y,2*w+1,1,FIRE[1])
    if(w>1)px(X-w+1,Y,2*w-1,1,FIRE[2])
    if(w>2&&q<.65)px(X-w+2,Y,2*w-3,1,FIRE[3])
    if(w>3&&q<.3)px(X-1,Y,3,1,FIRE[4])
   }
   for(let j=0;j<2;j++){
    const age=T-.6-j*.09-hash(i)*.05
    if(age<=0)continue
    const f=fade;fade=Math.max(f,clamp(age*2.6))
    disc(bx+(wind?14:0)+age*(wind?40:8),o.gy-h-4-age*60,2+age*9,SMOKE[(i+j)%3])
    fade=f
   }
  }
  for(let i=0;i<12;i++)if((s+i)%3)px((hash(i)-.5)*56+sin(s+i)*2,o.gy-((T-.46)*120*(.4+hash(i+20))+i*3)%50,1,1,FIRE[3+(i%2)])
  if(o.v==='phoenix'&&T<.88)for(const side of [-1,1])for(let j=0;j<7;j++){
   const L=(22+j*2-Math.abs(j-3)*3)*grow,a=.15+j*.2
   const ex=side*cos(a)*L,ey=-8-sin(a)*L
   line(side*2,-8,ex,ey,FIRE[1],2);line(side*2,-8,ex*.9,-8+(ey+8)*.9,FIRE[3]);px(ex,ey,2,2,FIRE[4])
  }
  fade=0
 }
}
function talismanStrip(x,y){
 px(x-3,y-6,7,13,'#a77a1c');px(x-2,y-5,5,11,'#f3d36b')
 px(x,y-4,1,9,RED);px(x-1,y-2,3,1,RED);px(x-1,y+1,3,1,RED)
}
// 雷: 부적이 떠오르고 하늘에서 지그재그 번개.
function bolt(T,o){
 if(T<.5){fade=clamp((T-.42)/.08);talismanStrip(0,-36+round(sin(T*30)*2));fade=0}
 if(T>=.44&&T<.66){
  const seed=Math.floor(T*30)
  let x=(hash(seed)-.5)*10,y=-150
  const pts=[[x,y]]
  while(y<o.gy-6){y+=10+hash(seed+y)*8;x+=(hash(seed*3+y)-.5)*14;pts.push([x,y])}
  pts.push([0,o.gy])
  for(let i=1;i<pts.length;i++){
   line(pts[i-1][0],pts[i-1][1],pts[i][0],pts[i][1],o.c,3)
   line(pts[i-1][0]+1,pts[i-1][1]+1,pts[i][0]+1,pts[i][1]+1,PAPER)
   if(i===3||i===6){const [bx,by]=pts[i];line(bx+1,by+1,bx+12*(hash(seed+i)-.3),by+14,o.c)}
  }
 }
 if(T>.52){
  fade=clamp((T-.6)/.4)
  for(let k=-10;k<=10;k++)px(k,o.gy-1+round(Math.abs(k)/6),1,2,INK)
  for(let i=0;i<8;i++){const a=T-.52,ang=-PI+hash(i)*PI;px(cos(ang)*a*90,o.gy+sin(ang)*a*70+a*a*90,1,1,i%2?PAPER:o.c)}
  fade=0
 }
}
// 符: 부적 세 장이 맴돌다 달라붙고 먹 연기로 터진다.
function talisman(T,o){
 for(let i=0;i<3;i++){
  const r=18*(1-ease((T-.38)/.12)),a=T*9+i*2.09
  if(T<.5)talismanStrip(cos(a)*r,-6+sin(a)*r*.4)
 }
 if(T>=.5){
  const a=T-.5
  for(let i=0;i<6;i++){fade=clamp(a*2.4);disc((hash(i)-.5)*24,-6-a*30-(hash(i+3))*10,2+a*14,SMOKE[i%3]);fade=0}
  for(let i=0;i<10;i++)if(a<.25)px(cos(i)*a*80,sin(i)*a*50-6,2,2,i%2?RED:o.c)
 }
}
// 喝: 장수의 호통이 먹빛 충격 고리로 밀려온다.
function roar(T,o){
 for(let k=0;k<3;k++){
  const age=T-.2-k*.08
  if(age<=0||age>=.5)continue
  fade=age*2
  const r=age*170
  for(let s=-.9;s<=.9;s+=.03){
   const x=o.fx+cos(s)*r,y=o.fy+sin(s)*r*.75
   px(x,y,1,2,PAPER);px(x+1,y,1,2,INK)
  }
  fade=0
 }
 if(T>=.5&&T<.7)for(const y of [-14,-6,2])line(12+(T*40%3),y,18+(T*40%3),y-2,INK,1)
 spark(T)
}
function boulder(x,y,s){
 disc(x,y,6,INK);disc(x,y,5,SMOKE[1])
 const a=s*.8
 disc(x+round(cos(a)*2)-1,y+round(sin(a)*2)-1,2,SMOKE[3]);px(x+round(cos(a+2.5)*3),y+round(sin(a+2.5)*3),2,2,SMOKE[0])
}
// 破: 투석 바위가 떨어져 땅이 갈라진다.
function siege(T,o){
 const p=clamp((T-.15)/.35),s=step(T)
 if(p>0&&p<1)boulder(o.fx*(1-p),(o.fy-10)*(1-p)+(o.gy-6)*p-70*sin(PI*p),s)
 if(T>=.5){
  const a=T-.5
  fade=clamp((a-.25)/.25)
  for(let k=0;k<5;k++){
   let x=0,y=o.gy-2
   const dir=(k-2)*.7,len=ease(a/.1)*(10+hash(k)*8)
   for(let i=0;i<len;i++){x+=cos(dir)*1.4;y+=sin(dir)*.4+(hash(k*9+i)-.5)*.8;px(x,y,1,1,INK)}
  }
  for(let i=0;i<10;i++){
   const ang=-PI+hash(i)*PI,d=a*(50+hash(i+2)*40)
   px(cos(ang)*d,o.gy-6+sin(ang)*d*.9+a*a*120,2+(i%2),2,i%3?SMOKE[1]:SMOKE[3])
  }
  fade=0
  dust(-6,o.gy-3,a*.9,2,1);dust(6,o.gy-3,a*.9,2,5)
 }
 spark(T,0,o.gy-8,1.3)
}
// 水: 먹 테두리의 너울이 앞으로 말리며 덮치고 부서진다(호쿠사이식 물결선).
function wave(T,o){
 if(T<.18)return
 const front=-70+100*ease((T-.18)/.4),H=34*(1-ease((T-.6)/.3)),L=70,s=step(T)
 fade=clamp((T-.8)/.2)
 let peak=null
 for(let x=front-L;x<=front;x++){
  const u=(front-x)/L,h=round(H*(u<.2?sin(PI/2*u/.2):(1-(u-.2)/.8)**2))
  if(h<2)continue
  const top=o.gy-h
  px(x,top+2,1,h-2,WATER[1]);px(x,o.gy-3,1,4,WATER[0])
  for(const d of [7,14,21])if(h>d+3)px(x,top+d+round(sin(x*.3+d)*1.2),1,1,WATER[0])
  px(x,top,1,2,WATER[2]);px(x,top-1,1,1,INK)
  if(hash(x*3+s)>.78)px(x,top,1,1,WATER[3])
  if(!peak||top<peak[1])peak=[x,top]
 }
 if(peak&&H>6){
  // 꼭대기에서 앞으로 말려 내려오는 관(tube). 바깥은 먹선, 끝은 흰 포말.
  const r=Math.max(4,round(H*.42)),cx=peak[0]-2,cy=peak[1]+r
  for(let a=-PI/2;a<PI*.7;a+=.05)for(let k=0;k<4;k++){
   const rr=r-k,x=cx+cos(a)*rr,y=cy+sin(a)*rr
   px(x,y,1,1,k===0?INK:a>PI*.35?(k===3?PAPER:WATER[3]):k===3?WATER[1]:WATER[2])
  }
 }
 if(T>.45){
  const a=T-.45
  for(let i=0;i<16;i++){
   const ang=-PI*.9+hash(i)*PI*.8
   px(front-8+cos(ang)*a*80,o.gy-H*.8+sin(ang)*a*70+a*a*150,i%3?1:2,1,i%2?PAPER:WATER[3])
  }
 }
 fade=0
}
// 城: 아군 부대 앞(적 쪽)에 벽돌 성벽이 솟는다. 부대 대열은 장수 자리에서 앞으로 약 13~37 칸이다.
function wall(T,o){
 const h=round(28*ease((T-.28)/.2))
 fade=clamp((T-.84)/.16)
 for(let y=0;y<h;y++){
  const row=Math.floor(y/4),Y=o.gy-y
  for(let x=0;x<16;x++){
   const brick=Math.floor((x+(row%2)*4)/8),mortar=y%4===3||(x+(row%2)*4)%8===7
   px(30+x,Y,1,1,mortar?INK:BRICK[round(hash(row*13+brick))])
  }
 }
 if(h>=27)for(let k=0;k<4;k++){px(30+k*4,o.gy-h-3,3,3,INK);px(30+k*4,o.gy-h-2,3,2,BRICK[1])}
 fade=0
 if(T<.55)dust(38,o.gy-1,T-.3,2,4)
 if(T>=.5&&T<.56)px(30,o.gy-h-1,16,1,GOLD)
}
// 守: 둥근 방패가 차례로 세워진다.
function shields(T,o){
 fade=clamp((T-.84)/.16)
 for(let i=0;i<4;i++){
  const r=round(5*ease((T-.3-i*.04)/.08))
  if(r<1)continue
  const x=38,y=-14+i*10
  disc(x,y,r+1,INK);disc(x,y,r,GOLD);if(r>1)disc(x,y,r-1,o.c);px(x,y,1,1,PAPER)
  const g=step(T)-12-i*2
  if(g>=0&&g<6)px(x-3+g,y-3+g,1,1,PAPER)
 }
 fade=0
}
// 糧: 군량 자루가 떨어지고 금빛 기운이 오른다.
function supply(T,o){
 for(let i=0;i<3;i++){
  const p=clamp((T-.2-i*.06)/.22),x=-12+i*12
  if(!p)continue
  const y=-60+(o.gy-4+60)*p**2-(p>=1?round(3*sin(clamp((T-.42-i*.06)/.08)*PI)):0)
  fade=clamp((T-.85)/.15)
  px(x-6,y-8,13,11,INK);px(x-5,y-7,11,9,'#d8b47a');px(x-5,y-7,11,2,'#ecd09a');px(x-2,y-10,5,3,INK);px(x-1,y-9,3,1,'#d8b47a');px(x-2,y-3,5,2,RED)
  fade=0
 }
 motes(T,o)
}
function motes(T,o){
 if(T<.45)return
 const s=step(T)
 for(let i=0;i<12;i++){
  const y=o.gy-(T-.45)*90*(.5+hash(i+31))-hash(i)*6
  if((s+i)%3)px((hash(i+30)-.5)*44,y,1,1,i%4?GOLD:PAPER)
 }
}
// 仁: 복사꽃 잎이 흩날리고 발밑에 금빛 고리.
function bloom(T,o){
 const s=step(T)
 for(let i=0;i<26;i++){
  const p=clamp((T-.08-hash(i)*.25)/.55)
  if(!p||p>=1)continue
  fade=clamp((p-.8)/.2)
  const x=(hash(i+1)-.5)*64+sin(p*7+i)*6,y=-58+hash(i+2)*10+p*(o.gy+58)
  const f=(Math.floor(p*12)+i)%2
  px(x-1,y-1,f?4:3,f?3:4,'#9c3a58');px(x,y,f?2:1,f?1:2,o.c);px(x+f,y+1-f,1,1,PAPER)
 }
 fade=clamp((T-.85)/.15)
 if(T>.3)for(let k=0;k<24;k++){
  const a=k*PI/12+s*.08
  if(k%3)px(cos(a)*24,o.gy-1+sin(a)*6,2,1,GOLD),px(cos(a)*24,o.gy+sin(a)*6,2,1,WOOD)
 }
 fade=0
 motes(T,o)
}
const TRIGRAMS=[7,6,5,4,3,2,1,0]
// 陣: 땅에 팔괘진이 그려지고 효(爻)마다 빛기둥이 선다.
function bagua(T,o){
 const rev=2*PI*ease((T-.1)/.3),rot=step(T)*.04,y0=o.gy-2
 if(T<.1)return
 fade=clamp((T-.82)/.18)
 const flash=T>=.5&&T<.56
 for(let a=0;a<rev;a+=.03){
  const x=cos(a+rot)*30,y=y0+sin(a+rot)*9
  px(x,y,1,1,flash?PAPER:INK);px(x*.9,y0+(y-y0)*.9,1,1,GOLD)
 }
 TRIGRAMS.forEach((bits,k)=>{
  const a=k*PI/4+rot
  if(a-rot>rev)return
  const x=round(cos(a)*36),y=round(y0+sin(a)*12)
  for(let b=0;b<3;b++){
   const Y=y-2+b*2
   if(bits>>b&1)px(x-3,Y,7,1,GOLD)
   else{px(x-3,Y,3,1,GOLD);px(x+1,Y,3,1,GOLD)}
  }
  if(T>=.5&&T<.8){
   const h=round(24*ease((T-.5)/.08))
   px(x-1,y-4-h,3,h,GOLD);px(x,y-4-h,1,h,PAPER)
  }
 })
 disc(0,y0,3,INK);px(0,y0-3,4,7,PAPER);px(-1,y0-2,1,1,PAPER);px(1,y0+1,1,1,INK)
 fade=0
}
// 伏: 풀숲이 흔들리다 창이 일제히 솟는다.
function ambush(T,o){
 const s=step(T)
 for(let i=0;i<6;i++){
  const x=-25+i*10+round((hash(i)-.5)*4),y=o.gy
  const shake=T>.25&&T<.48?(s+i)%2:0
  fade=clamp((T-.85)/.15)
  for(let k=-2;k<=2;k++)line(x+k,y,x+k*2+shake,y-4-Math.abs(k===0?2:0),LEAF[(k+2)%3])
  if(T>=.44){
   const h=round(26*ease((T-.44)/.08)),tx=x*.8
   line(x,y,tx,y-h,INK,1);line(x+1,y,tx+1,y-h,WOOD)
   for(let k=0;k<4;k++)px(tx-round(1-k*.3),y-h-k,2-round(k*.4)+1,1,STEEL)
  }
  fade=0
 }
 if(T>=.45&&T<.8)for(let i=0;i<14;i++){
  const a=T-.45,ang=-PI+hash(i)*PI
  px(cos(ang)*a*90,o.gy-4+sin(ang)*a*80+a*a*140,1,1,LEAF[i%3])
 }
}
// 飛: 회전하는 비도 세 자루.
function daggers(T,o){
 const s=step(T)
 for(let i=0;i<3;i++){
  const p=clamp((T-.2-i*.05)/.28)
  if(!p||p>=1)continue
  const x=o.fx*(1-p)+(i-1)*2,y=o.fy*(1-p)+(i-1)*7-18*sin(PI*p),a=s*PI/3+i
  line(x-cos(a)*2,y-sin(a)*2,x+cos(a)*5,y+sin(a)*5,INK,2)
  line(x-cos(a)*1,y-sin(a)*1,x+cos(a)*5,y+sin(a)*5,STEEL)
  px(x-cos(a)*4-1,y-sin(a)*4-1,3,3,o.c)
 }
 for(let i=0;i<3;i++)spark(T-i*.05,(i-1)*2,(i-1)*7,.6)
}
// 月: 초승달과 꽃잎. 폐월참은 달빛 베기가 더해진다.
function moon(T,o){
 fade=Math.max(1-ease((T-.05)/.25),clamp((T-.85)/.15))
 for(let y=-8;y<=8;y++)for(let x=-8;x<=8;x++)
  if(x*x+y*y<=64&&(x-4)**2+(y+2)**2>36)px(x,y-40,1,1,x*x+y*y>49?INK:'#fbf3d0')
 fade=0
 bloom(T,{...o,c:'#f3a6c0'})
 if(o.c!=='#f3a6c0')arc(T,o,0,0,22)
 spark(T)
}
// 毒: 침이 날아가고 푸른 독안개가 퍼진다.
function poison(T,o){
 for(let i=0;i<5;i++){
  const p=clamp((T-.28-i*.03)/.2)
  if(p>0&&p<1){const x=o.fx*(1-p),y=(o.fy+(i-2)*5)*(1-p);line(x,y,x-4,y,STEEL)}
 }
 if(T>=.5){
  const a=T-.5
  for(let i=0;i<8;i++){
   fade=clamp(a*2.2+hash(i)*.2)
   disc((hash(i)-.5)*40+sin(a*8+i)*3,-4+(hash(i+5)-.5)*24-a*10,2+a*12,i%2?'#5f8a4a':o.c)
  }
  fade=0
 }
}
const draw={slash,multi,thrust,charge,volley,snipe,fire,bolt,talisman,roar,siege,wave,wall,shields,supply,bloom,bagua,ambush,daggers,moon,poison}

// from/to 는 월드 좌표. dir 은 화면상 공격 진행 방향(1 오른쪽, -1 왼쪽), ground 는 to 기준 발밑 높이(월드).
export function warFx(ctx,style,g,from,to,t,scale=1,{dir,ground=19}={}){
 if(t<=0||t>=1)return
 const m=pick(style,g)
 dir??=from[0]>to[0]?-1:1
 c=ctx;fade=0
 ctx.save();ctx.translate(round(to[0]),round(to[1]));ctx.scale(dir*scale,scale)
 draw[m.motif](t,{...m,fx:(from[0]-to[0])*dir/scale,fy:(from[1]-to[1])/scale,gy:round(ground/scale)})
 ctx.restore();fade=0
}

// 붉은 낙관. 글자는 작은 캔버스에 찍어 1비트로 잘라 도트처럼 보이게 한다.
// 3배로 찍고 3×3 칸마다 잉크 양으로 1비트를 정해 획이 끊기지 않게 한다.
const glyphs=new Map()
function glyph(ch){
 if(glyphs.has(ch))return glyphs.get(ch)
 const n=15,k=3,cv=document.createElement('canvas');cv.width=cv.height=n*k
 const g=cv.getContext('2d',{willReadFrequently:true})
 g.font='900 '+(13*k)+'px "Noto Serif KR","Noto Serif CJK KR","Batang","SimSun",serif'
 g.textAlign='center';g.textBaseline='middle';g.fillText(ch,n*k/2,n*k/2+1)
 const d=g.getImageData(0,0,n*k,n*k).data,on=[]
 for(let y=0;y<n;y++)for(let x=0;x<n;x++){
  let ink=0
  for(let j=0;j<k;j++)for(let i=0;i<k;i++)ink+=d[((y*k+j)*n*k+x*k+i)*4+3]
  if(ink>k*k*255*.3)on.push(x,y)
 }
 glyphs.set(ch,on)
 return on
}
export function seal(ctx,ch,x,y,t){
 if(!ch||t<=.04||t>=1)return
 c=ctx;fade=clamp((t-.82)/.18)
 ctx.save();ctx.translate(round(x),round(y)-(t<.1?3:0))
 px(-1,-1,19,19,SEAL);px(0,0,17,17,RED)
 const on=glyph(ch)
 for(let i=0;i<on.length;i+=2)px(on[i]+1,on[i+1]+1,1,1,PAPER)
 ctx.restore();fade=0
}
