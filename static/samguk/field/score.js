// 안무 도구: 고유 기술의 몸짓을 '언제까지 무엇을 한다'로 이어 적으면 관절 키로 바꿔 줘요. 장수마다의 안무는 forms.js 에 있어요.
// 발은 step 으로만 옮겨서 땅에서 미끄러지지 않아요. 무기와 몸의 방향은 바로 앞 자세에서 가까운 쪽으로 돌아요.
const{max,min,abs,round,cos,sin,PI}=Math,near=(v,p)=>v+360*round((p-v)/360),FLAT={side:0,roll:0,hr:0},ARMS=['gw','ga','wx','wy','wz','gf','gu','gr','el','az','edge','hR','hL','onR','onL','lf','lu','lr','rf','ru','rr'];
// ── 몸: 골반 자리(px 앞, py 위)와 방향(yaw), 허리 비틀기(tw), 기울기(lean), 고개(hp), 뒤꿈치(frp) ──
const BODY={
 stand:{px:0,py:-3,yaw:52,tw:6,lean:0,hp:0,frp:0},sink:{px:-4,py:-23,yaw:64,tw:14,lean:25,hp:-12,frp:20},coil:{px:-6,py:-8,yaw:76,tw:26,lean:-6,hp:3,frp:0},tall:{px:-1,py:2,yaw:58,tw:10,lean:-9,hp:-15,frp:14},
 cut:{px:16,py:-12,yaw:26,tw:-3,lean:17,hp:-1,frp:28},low:{px:20,py:-19,yaw:17,tw:-14,lean:28,hp:-12,frp:42},open:{px:15,py:-4,yaw:24,tw:-12,lean:-8,hp:-9,frp:8},side:{px:17,py:-13,yaw:8,tw:-23,lean:15,hp:-2,frp:32},
 dart:{px:20,py:-14,yaw:20,tw:-8,lean:20,hp:-4,frp:34},deep:{px:24,py:-16,yaw:16,tw:-11,lean:24,hp:-9,frp:42},wide:{px:2,py:-14,yaw:46,tw:0,lean:9,hp:-6,frp:0},run:{px:0,py:-13,yaw:28,tw:-4,lean:32,hp:-24,frp:20},
 kneel:{px:0,py:-22,yaw:46,tw:2,lean:14,hp:8,frp:58},bow:{px:-2,py:-8,yaw:50,tw:4,lean:36,hp:34,frp:0},shot:{px:-1,py:-5,yaw:70,tw:18,lean:-3,hp:-2,frp:0},air:{px:2,yaw:80,tw:28,lean:-15,hp:14},fold:{px:-2,py:-24,yaw:44,tw:4,lean:60,hp:46,frp:20}};
// ── 무기: 가슴에서 본 손 자리(gf 앞, gu 위, gr 옆), 날이 향하는 곳(el 위아래, az 옆), 두 손이 쥔 자리(hR hL), 놀고 있는 왼팔(lf lu lr) ──
const BASE={gw:0,ga:0,edge:0,az:-4,onR:1,onL:0,rf:0,ru:-30,rr:4,lf:4,lu:-18,lr:-12},both=(o,l=1)=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,{...BASE,onL:l,...v}]));
const ARM={over:{lf:14,lu:-8,lr:-6},cut:{lf:-12,lu:-14,lr:-10},down:{lf:-15,lu:-12,lr:-10},tail:{lf:16,lu:-12,lr:2},drop:{lf:12,lu:-14,lr:-2},lift:{lf:-10,lu:-16,lr:-10},high:{lf:-10,lu:-18,lr:-14},wind:{lf:17,lu:-6,lr:4},flat:{lf:-6,lu:-6,lr:-17},past:{lf:-14,lu:-8,lr:-14},back:{lf:21,lu:-5,lr:2},aim:{lf:-14,lu:-9,lr:-8},hug:{lf:12,lu:-14,lr:4},spread:{lf:2,lu:3,lr:-27},port:{lf:16,lu:-12,lr:2}};
const HAND=o=>both(Object.fromEntries(Object.entries(o).map(([k,v])=>[k,{hR:0,hL:-18,...ARM[k],...v}])),0);
const POSE={
 pole:both({over:{gf:-3,gu:21,gr:8,el:142,az:-8,hR:-3,hL:-29},cut:{gf:25,gu:-1,gr:3,el:11,hR:-3,hL:-29},down:{gf:21,gu:-14,gr:-2,el:-27,az:-8,hR:-3,hL:-30},tail:{gf:0,gu:-13,gr:16,el:202,az:-8,edge:150,hR:-4,hL:-30},drop:{gf:12,gu:-20,gr:14,el:270,az:-8,edge:180,hR:-4,hL:-30},
  lift:{gf:26,gu:-4,gr:3,el:8,edge:180,hR:-3,hL:-29},high:{gf:15,gu:16,gr:0,el:74,edge:180,hR:-3,hL:-29},wind:{gf:4,gu:-7,gr:15,el:6,az:155,edge:-90,hR:-5,hL:-30},flat:{gf:26,gu:-6,gr:2,el:2,az:6,edge:-90,hR:-5,hL:-30},past:{gf:17,gu:-6,gr:-10,el:6,az:-62,edge:-90,hR:-5,hL:-30},
  back:{gw:1,gf:-8,gu:-9,gr:13,el:4,az:-2,hR:-24,hL:16},aim:{gf:28,gu:-5,gr:4,el:-1,az:-3,hR:-26,hL:-6},port:{gf:20,gu:-2,gr:4,el:74,az:6,edge:90,hR:-2,hL:-24},hug:{gf:16,gu:-12,gr:0,el:4,az:84,hR:-6,hL:-24},
  bar:{gf:5,gu:24,gr:3,el:4,az:-4,hR:8,hL:-28},spread:{gf:4,gu:3,gr:25,el:82,az:0,hR:-4,hL:-24,onL:0,...ARM.spread},rest:{gf:1,gu:5,gr:12,el:152,az:-14,hR:-22,hL:-44,onL:0,lf:3,lu:-27,lr:-9},one:{gf:31,gu:-2,gr:5,el:1,az:-3,hR:-10,hL:-34,onL:0,...ARM.aim}}),
 sword:HAND({over:{gf:-4,gu:24,gr:12,el:136,az:-8},cut:{gf:29,gu:-2,gr:3,el:8},down:{gf:21,gu:-14,gr:-5,el:-44,az:-10},tail:{gf:-4,gu:-19,gr:15,el:205,az:-6,edge:150},drop:{gf:8,gu:-22,gr:13,el:270,edge:180},lift:{gf:29,gu:-5,gr:4,el:12,edge:180},high:{gf:13,gu:20,gr:8,el:80,edge:180},
  wind:{gf:-2,gu:-4,gr:17,el:8,az:150,edge:-90},flat:{gf:29,gu:-5,gr:3,el:3,az:4,edge:-90},past:{gf:16,gu:-4,gr:-14,el:8,az:-70,edge:-90},back:{gf:-8,gu:-3,gr:14,el:8,az:0},aim:{gf:31,gu:-2,gr:4,el:1,az:-2},port:{gf:22,gu:0,gr:2,el:82,az:0,edge:90},hug:{gf:12,gu:-10,gr:2,el:10,az:80},spread:{gf:2,gu:2,gr:27,el:30,az:60}}),
 fan:HAND({over:{gf:-6,gu:20,gr:14,el:128,az:6},cut:{gf:30,gu:0,gr:4,el:8,az:0},down:{gf:25,gu:-14,gr:-7,el:-36,az:-8},tail:{gf:-4,gu:-17,gr:16,el:200,az:-6,edge:150},drop:{gf:12,gu:-22,gr:8,el:270,edge:180},lift:{gf:29,gu:-3,gr:5,el:16,edge:180},high:{gf:12,gu:20,gr:12,el:84,edge:180},
  wind:{gf:0,gu:-2,gr:18,el:20,az:140,edge:-90},flat:{gf:30,gu:-3,gr:4,el:14,az:0,edge:-90},past:{gf:18,gu:-2,gr:-15,el:20,az:-66,edge:-90},back:{gf:-6,gu:4,gr:15,el:60,az:20},aim:{gf:31,gu:0,gr:4,el:10,az:0},port:{gf:17,gu:-6,gr:3,el:78,az:30},hug:{gf:12,gu:-9,gr:3,el:70,az:50},spread:{gf:4,gu:4,gr:26,el:62,az:40}}),
 staff:HAND({over:{gf:-3,gu:20,gr:12,el:134,az:-6},cut:{gf:28,gu:-2,gr:4,el:8},down:{gf:24,gu:-13,gr:-4,el:-28,az:-8},tail:{gf:-3,gu:-16,gr:16,el:203,az:-6},drop:{gf:10,gu:-20,gr:12,el:270},lift:{gf:28,gu:-4,gr:4,el:10},high:{gf:14,gu:18,gr:6,el:78},wind:{gf:0,gu:-5,gr:17,el:6,az:150},flat:{gf:28,gu:-5,gr:3,el:3,az:4},
  past:{gf:16,gu:-4,gr:-13,el:8,az:-68},back:{gf:-7,gu:-4,gr:14,el:8,az:0},aim:{gf:30,gu:-3,gr:5,el:4,az:-3},port:{gf:20,gu:-4,gr:3,el:84,az:0},hug:{gf:12,gu:-10,gr:2,el:16,az:78},spread:{gf:4,gu:4,gr:26,el:84,az:0}})};
POSE.bow=POSE.sword;
// ── 치는 몸짓: 준비 → 닿는 순간 → 지나간 뒤. d 닿고 나서 지나가는 데 걸리는 시간 ──
const BLOW={cut:[['coil','over'],['cut','cut'],['low','down'],.08],rise:[['sink','drop'],['cut','lift',{lean:4,py:-9}],['open','high'],.11],sweep:[['coil','wind'],['cut','flat'],['side','past'],.1],swipe:[['side','past',{edge:90}],['cut','flat',{edge:90}],['open','wind',{edge:90,az:112,yaw:52,tw:16,lean:4}],.1],stab:[['coil','back',{lean:2,py:-12}],['dart','aim'],['deep','aim'],.06,1]};

const GATHER=/^(stand|tall|coil|sink|kneel|bow|shot)$/;
export class Score{
 // g 겨눔 자세, w 무기 자세 넷(styles.js), c 맞는 때, dx 끝났을 때 나아가 있을 거리, wy 세워 짚는 높이
 constructor({g,w,cls,c,dx,wy}){Object.assign(this,{g,cls,c,dx,wy,w:{...POSE[cls],...Object.fromEntries(Object.entries(w).map(([k,v])=>[k,{...BASE,...v,...(v.ga?{wy}:{})}])),...(cls=='pole'?{back:POSE.pole.back,aim:POSE.pole.aim}:{}),guard:Object.fromEntries(ARMS.map(k=>[k,g[k]]))},t:0,x:0,f:{l:g.flx,r:g.frx},z:{l:0,r:0},h:{},p:{...g},K:[[0,{...g}]],trail:[],fx:[],def:{}})}
 // 벌어진 발 거두기: 서거나 웅크릴 때 겨눔 너비로 다시 디뎌요(그대로 두면 몸이 바닥까지 내려앉아요)
 gather(t){const a=this.t,T=t-a,e=f=>this.h[f]||this.z[f]>a+.02?0:abs(this.x+this.g['f'+f+'x']-this.f[f]);if(T<.09||this.d)return;const L=['r','l'].filter(f=>e(f)>14).sort((p,q)=>e(q)-e(p));L.forEach((f,i)=>this.step(f,a+T*(i?.42:.04),a+T*(L[1]&&!i?.5:.9),this.g['f'+f+'x'],5))}
 // t 때까지 이 자세로. b 몸 이름, w 무기 이름, o 더하거나 바꿀 값(raw 면 도는 방향을 적은 그대로)
 to(t,b,w,{raw,...o}={}){if(GATHER.test(b))this.gather(t);const p=this.p,P={...(b?{...FLAT,...BODY[b]}:{}),...(w?this.w[w]:{}),...o};if(w)this.at=w;
  if('px'in P)P.px+=this.x;if('wx'in P)P.wx+=this.x;if('yaw'in P&&!('hy'in P))P.hy=abs(near(P.yaw,46)-46)>56?P.yaw-18:this.g.hy;// 많이 돌아서면 고개도 몸을 따라가요
  if(!raw){for(const k of['yaw','hy','fra','fla'])if(k in P)P[k]=near(P[k],p[k]);
   if('el'in P){const e=P.el,a=P.az??p.az,c=max(abs(cos(p.el*PI/180)),abs(cos(e*PI/180))),e1=near(e,p.el),a1=near(a,p.az),e2=near(180-e,p.el),a2=near(a+180,p.az),far=(e,a)=>abs(e-p.el)+abs(a-p.az)*c;if(far(e2,a2)<far(e1,a1)){P.el=e2;P.az=a2;P.edge=near((P.edge||0)+180,p.edge)}else{P.el=e1;P.az=a1;P.edge=near(P.edge||0,p.edge)}}}
  Object.assign(p,P);this.K.push([t,P]);this.t=t;return this}
 // 지금 자세에서 몇 가지만 더해요
 add(t,o){const P={};for(const k in o)P[k]=(this.p[k]||0)+o[k];Object.assign(this.p,P);this.K.push([t,P]);this.t=t;return this}
 // 발 떼어 옮기기: x 는 지금 몸 자리에서 잰 거리
 step(f,t0,t1,x,h=6,o={}){t0=max(t0,this.z[f]);t1=max(t1,t0+.04);this.z[f]=t1;const k='f'+f,X=this.x+x,y=this.h[f]||0,q=Object.fromEntries(Object.keys(o).map(n=>[n,this.p[n]]));this.K.push([t0,{[k+'x']:this.f[f],[k+'y']:y,...q}],[(t0+t1)/2,{[k+'y']:max(h,y),[k+'p']:f=='l'?-9:20}],[t1,{[k+'x']:X,[k+'y']:0,[k+'p']:0,...o}]);this.f[f]=X;this.h[f]=0;Object.assign(this.p,o);return this}
 // 발을 든 채로 있기(내릴 때는 step). h 높이, p 발끝을 내린 각도
 knee(f,t,{x=f=='l'?14:-8,h=24,p=24}={}){const k='f'+f,X=this.x+x;this.K.push([this.t,{[k+'x']:this.f[f],[k+'y']:this.h[f]||0,[k+'p']:0}],[t,{[k+'x']:X,[k+'y']:h,[k+'p']:p}]);this.f[f]=X;this.h[f]=h;this.z[f]=t;return this}
 // 돌아서기: 겨눔 자세에서 d 도만큼 돌려 서요(180 이면 등을 보여요). 두 발을 차례로 옮겨 디뎌요
 turn(t,d,b,w,o={}){const g=this.g,t0=this.t,T=t-t0,a=d*PI/180,put=(f,s,e)=>{const x=g['f'+f+'x'],z=g['f'+f+'z'];this.d=d;this.step(f,t0+T*s,t0+T*e,x*cos(a)-z*sin(a),5,{['f'+f+'z']:x*sin(a)+z*cos(a),['f'+f+'a']:near(g['f'+f+'a']+d,this.p['f'+f+'a'])})};put('r',.02,.6);put('l',.4,1);const B=BODY[b];return this.to(t,b,w,{yaw:B.yaw+d,hy:g.hy+d,...o})}
 stance(t0,t1,l,r){const m=(t0+t1)/2;return this.step('l',t0,m+.03,l).step('r',m-.03,t1,r)}
 // 치기. x 나아가며 치는 거리, r 앞발을 더 내딛는 거리, w 준비에 쓰는 시간, go 닿고 나서 미끄러지며 밀고 가는 거리, pre·hb·ha 준비·닿는 순간·지나간 뒤에 바꿀 값
 blow(n,t,{x=0,r=17,w=.16,go=0,hb={},ha={},pre={},foot=1}={}){const[A,B,C,d,th]=BLOW[n],g=this.g,air=this.air===t;if(!air){if(this.at!==A[1])this.to(max(this.t+.05,t-w),A[0],A[1],{...A[2],...pre});else if(t-w-this.t>.03)this.hold(t-w)}
  const fw=f=>this.d?{['f'+f+'a']:near(g['f'+f+'a'],this.p['f'+f+'a']),['f'+f+'z']:g['f'+f+'z']}:{};
  if(!air&&foot){this.step('l',max(this.t-.03,t-.16),t-.025,x+g.flx+r,6,fw('l'));if(this.d||abs(this.x+x+g.frx+2-this.f.r)>4)this.step('r',max(this.t-.02,t-(x>18?.15:.12)),t-.002,x+g.frx+2,5,fw('r'));this.d=0}
  this.x+=x;this.to(t,B[0],B[1],{...B[2],...hb});this.trail.push([t-(th?.09:.12),t+d+.03,th?1:0]);if(go){const{l,r:q}=this.f,px=this.p.px,E=t+.22;this.K.push([t,{flx:l,frx:q}],[t+.09,{flx:l+go*.72,frx:q+go*.72}],[E-.02,{flx:l+go,frx:q+go}],[t+.025,{px}]);this.f={l:l+go,r:q+go};this.z={l:E,r:E};this.to(t+d,C[0],C[1],{...C[2],...ha});delete this.K.at(-1)[1].px;this.K.push([t+.11,{px:this.p.px+go*.72}]);this.x+=go;return this.to(E,C[0],C[1],{...C[2],...ha})}return this.to(t+d,C[0],C[1],{...C[2],...ha})}
 cut(t,o){return this.blow('cut',t,o)} rise(t,o){return this.blow('rise',t,o)} sweep(t,o){return this.blow('sweep',t,o)} swipe(t,o){return this.blow('swipe',t,o)} stab(t,o){return this.blow('stab',t,o)}
 // 뛰어오르기: 지금부터 t(땅에 닿는 때)까지. 닿는 순간의 치기가 바로 뒤에 와요
 leap(t,{x=40,h=56,w='over',b={},tum=0}={}){const t0=this.t,D=t-t0,X=this.x,y0=this.g.py,at=u=>t0+D*u,K=[[.22,.62,14,-5,60,24],[.46,1,21,13,64,12],[.7,.88,13,14,46,0],[.87,.45,3,8,36,-8]];
  this.K.push([at(.05),{flx:this.f.l,fly:0,frx:this.f.r,fry:0,frp:34}]);for(const[u,k,l,r,rp,lp]of K){const px=X+x*(u*.9+.06),H=h*k;this.K.push([at(u),{px:px+2,py:H+y0*.5,flx:px+17,fly:H+l,flp:lp,frx:px-(tum?14:25),fry:H+r,frp:rp}])}
  this.f={l:X+x+34,r:X+x-20};this.z={l:t,r:t};this.K.push([t,{flx:this.f.l,fly:0,flp:0,frx:this.f.r,fry:0}]);const{px,...A}=BODY.air;this.to(at(.42),0,w,{...FLAT,...A,...b});this.to(at(.72),0,w,{...A,...b});if(tum){this.K.push([at(.06),{tum:this.p.tum||0}],[at(.9),{tum:(this.p.tum||0)+tum}]);this.p.tum=(this.p.tum||0)+tum}
  this.x=this.p.px=X+x;this.p.py=-8;this.air=t;return this}
 // 달려들기: 지금부터 t 까지 x 만큼 달려요. e 는 빨라지는 정도
 dash(t,x,{w='back',b={},n=max(2,round(abs(x)/36)),e=1.35,h=12,tail=26}={}){const t0=this.t,D=t-t0,X=this.x,at=u=>X+x*Math.pow(max(0,min(1,u)),e);for(let i=1;i<=n;i++){const f=(n-i)%2?'r':'l',u1=i/n,u0=max(0,(i-1.4)/n),k='f'+f,x1=i>n-2?X+x+(f=='l'?this.g.flx+10:this.g.frx):at(u1)+tail;this.K.push([t0+D*u0,{[k+'x']:this.f[f],[k+'y']:0,[k+'p']:i>1?44:0}],[t0+D*(u0*.4+u1*.6),{[k+'y']:h,[k+'p']:22}],[t0+D*u1,{[k+'x']:x1,[k+'y']:0,[k+'p']:i==n?0:-8}]);this.f[f]=x1;this.z[f]=t0+D*u1}
  for(let i=1;i<=4;i++)this.K.push([t0+D*i/4,{px:at(i/4),py:-13+(i%2?2.5:-1)}]);const{px,py,...R}=BODY.run;this.to(t0+D*.35,0,w,{...FLAT,...R,...b});this.to(t,0,w,{...R,...b});this.x=this.p.px=X+x;this.p.py=py;return this}
 // 앞구르기: 몸을 말고 어깨로 굴러요
 roll(t,x,o={}){const t0=this.t,D=t-t0,X=this.x,q=this.p.tum||0,{px,...F}=BODY.fold;for(let i=0;i<=4;i++){const u=.1+i*.2,px=X+x*u;this.K.push([t0+D*u,{px,flx:px+9,fly:5,flp:10,frx:px-3,fry:7,frp:20}])}this.K.push([t0+D*.08,{tum:q}],[t0+D*.92,{tum:q+360}],[t,{flx:X+x+16,fly:0,flp:0,frx:X+x-18,fry:0}]);this.f={l:X+x+16,r:X+x-18};this.z={l:t,r:t};this.p.tum=q+360;this.to(t0+D*.2,0,'hug',{...FLAT,...F,...o});this.to(t0+D*.78,0,'hug',{...F,...o});this.x=this.p.px=X+x;this.t=t0+D*.9;return this}
 // 몸을 축으로 돌기: 지금부터 t 까지 n 바퀴. 무기를 뻗어 둘레를 쓸고, t 에 날이 앞을 지나요
 spin(t,{n=1,x=0,tilt=22,py=-13,lean=14,far={},end=1}={}){const t0=this.t,D=t-t0,X=this.x,Y=near(18,this.p.yaw),N=5*n,F=this.w.flat;if(this.cls=='pole')Object.assign(far,{gf:36,hR:-20,hL:-42});this.to(t0+D*.16,'coil','flat',{...far,az:8,el:-6,yaw:Y+14,py,lean:lean+4});
  for(let i=1;i<=N;i++){const u=i/N,a=-360*n*u,q=X+x*u,A=a*PI/180,px=q+4+7*sin(PI*u);this.to(t0+D*(.16+.84*u),0,'flat',{...FLAT,...far,raw:1,px:px-this.x,py:py+(i%2?1:-1),yaw:Y+a,hy:Y+a+(i<N?-24:4),tw:-6,lean,hp:-5,el:i<N?-sin(A)*tilt:0,az:a-4,edge:-90});
   if(i<N)this.K.push([t0+D*(.16+.84*u),{frx:q+18-26*cos(A),fry:9,frz:8-24*sin(A)*(i%5<3?1:.8),fra:Y+a+34,frp:14,flx:this.f.l+x*u,flp:14,fla:Y+a-6}])}
  this.K.push([t0+D*.16,{frx:this.f.r,fry:0,flx:this.f.l,fly:0}],[t,{frx:X+x-14,fry:3,frz:this.g.frz,fra:Y-360*n+40,frp:14,flx:X+x+18,flp:4,fla:Y-360*n-4}],[t+.06,{fry:0}]);this.f={l:X+x+18,r:X+x-14};this.z={l:t,r:t+.06};this.x=X+x;this.trail.push([t0+D*.3,t+.12]);this.p.fra=Y-360*n+40;this.p.fla=Y-360*n-4;if(end)this.to(t+.09,'side','past',{az:this.p.az-52,raw:1,el:12,yaw:Y-360*n-8,hy:near(this.g.hy,this.p.hy),edge:-90,...(this.cls=='pole'?{gf:32,hR:-20,hL:-42}:{})});this.at='past';return this}
 // 무기만 돌리기: 앞으로 넘기는 쪽으로 n 바퀴(음수면 거꾸로)
 twirl(t,n=1,{b='stand',o={},z=0}={}){const t0=this.t,D=t-t0,p=this.p,e0=p.el,m=max(3,round(abs(n)*3)),P=this.cls=='pole'?{hR:3,hL:-11,onL:1}:{onL:0};for(let i=1;i<=m;i++){const u=i/m;this.to(t0+D*u,i==m||m<4?b:0,0,{raw:1,gw:0,ga:0,gf:17+3*sin(u*9),gu:4+z,gr:9,onR:1,...P,edge:p.edge,el:e0-360*n*u,az:p.az,lf:14,lu:-14,lr:-2,...o})}this.trail.push([t0+D*.12,t]);this.at='';return this}
 // 머리 위에서 돌리기: n 바퀴(음수면 거꾸로). e 는 무기가 선 각도
 whirl(t,n=1,{b='tall',e=34,z=0,o={}}={}){const t0=this.t,D=t-t0,a0=this.p.az,m=max(3,round(abs(n)*4)),P=this.cls=='pole'?{hR:2,hL:-12,onL:1}:{onL:0,...ARM.high};for(let i=1;i<=m;i++){const u=i/m;this.to(t0+D*u,i==1||i==m?b:0,0,{raw:1,gw:0,ga:0,gf:8+4*sin(u*9),gu:27+z,gr:8,onR:1,edge:-90,...P,el:e,az:a0-360*n*u,...o})}this.trail.push([t0+D*.2,t]);this.at='';return this}
 // 땅에 꽂아 세우기(wx 몸에서 떨어진 거리). 장대만 어울려요
 plant(t,{wx=10,wz=17,b='wide',o={}}={}){this.step('l',t-.16,t-.01,this.g.flx+8);return this.to(t,b,0,{gw:0,ga:1,wx,wz,wy:this.wy,el:90,az:0,edge:0,hR:2,hL:-12,onR:1,onL:1,rf:0,ru:-30,rr:4,lf:4,lu:-18,lr:-8,...o})}
 // 활쏘기: k = nock 시위에 손 얹기, draw 당기기, loose 놓기. 활을 쥔 장수는 제 활로, 창을 든 장수는 창을 꽂아 두고 붓활로 쏴요
 shoot(t,k,{b='shot',...o}={}){const[f,u,r,rf,ru,rr]={nock:[8,-6,-31,12,-6,-38],draw:[3,4,-42,6,5,-8],loose:[3,3,-42,-3,3,14]}[k];return this.to(t,b,0,{...(this.cls=='bow'?{gw:0,ga:0,gf:f,gu:u,gr:r,el:90,az:0,edge:0,hL:0,onL:1}:{onL:0,lf:f,lu:u,lr:r+13}),onR:0,rf,ru,rr,...o})}
 // 날이 지나간 자리에 획을 남겨요(a 부터 b 까지)
 ink(a,b,th=0){this.trail.push([a,b,th]);return this}
 // 발 구르기
 stomp(t,{x=0,f='l',h=22}={}){const k='f'+f,X=this.x+x+(f=='l'?this.g.flx+8:this.g.frx);this.K.push([t-.24,{[k+'x']:this.f[f],[k+'y']:0,[k+'p']:0}],[t-.08,{[k+'x']:(this.f[f]+X)/2+4,[k+'y']:h,[k+'p']:8}],[t,{[k+'x']:X,[k+'y']:0,[k+'p']:0}]);this.f[f]=X;this.z[f]=t;this.x+=x;return this}
 // 지금 자세를 t 까지 지켜요(조금 가라앉아요)
 hold(t,o={}){const p=this.p,q={};for(const k of['px','py','yaw','tw','lean','hp','hy','gf','gu','gr','el','az','lf','lu','lr','frp'])q[k]=p[k];Object.assign(q,{lean:p.lean-1.5,py:p.py+1},o);this.K.push([t,q]);Object.assign(p,q);this.t=t;return this}
 // 겨눔으로 돌아와요: 뒷발, 앞발 차례로 제자리에 놓고, 멀리 나갔으면 뒤로 훌쩍 뛰어요
 guard(t){const g=this.g,x=this.dx,T=t-this.t,a=this.t,mv=(f,s,e,to,h=min(7,3+abs(this.f[f]-to)*.12))=>{const k='f'+f,A=near(g[k+'a'],this.p[k+'a']),z=g[k+'z'];if(abs(this.f[f]-to)>1.5||this.h[f]||abs(A-this.p[k+'a'])>4||abs(z-this.p[k+'z'])>3)this.step(f,a+T*s,a+T*e,to-this.x,h,{[k+'a']:A,[k+'z']:z})};this.d=0;if(abs(x-this.x)>22){const p=this.p;this.K.push([a+T*.12,{px:p.px,py:p.py-4}],[a+T*.38,{py:g.py+6}],[a+T*.64,{px:x-3,py:g.py-7}]);mv('l',.1,.58,x+g.flx,14);mv('r',.15,.64,x+g.frx,11)}else{mv('r',.08,.55,x+g.frx);mv('l',.42,.94,x+g.flx)}this.x=x;const tum=near(0,this.p.tum||0);this.to(t,0,0,{...g,px:0,tum});this.K.push([t,{flx:x+g.flx,frx:x+g.frx,fly:0,fry:0,flp:0,frp:0}]);return this}
 // 딸린 효과: 동작 안의 때(t)에 무대 효과를 붙여요
 do(type,t,o={}){this.fx.push([type,t,o]);return this}
 set(o){Object.assign(this.def,o);return this}
 // 관절 키 묶음으로: 같은 때의 키는 합쳐요
 end(){const K=[];for(const[t,p]of this.K.sort((a,b)=>a[0]-b[0])){const q=K.at(-1);if(q&&t-q[0]<.004)Object.assign(q[1],p);else K.push([t,{...p}])}return{hit:[this.c],trail:this.trail,dx:this.dx,fx:this.fx,keys:K,...this.def}}
}
