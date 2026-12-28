// 여섯 장수 말고 나머지 모두의 동작.
// 무기 종류마다 네 자세(들기 up · 겨누기 aim · 버티기 plant · 당기기 back)를 정해 두고, 기본 공격은 여섯 장수의 것을 겨눔 자세만 바꿔 나눠 쓰고,
// 고유 기술의 몸짓은 자세를 이어 만들어요. 맞는 때(c)는 규칙(field.py)의 모으기 시간과 같아야 해요.
import {STAND} from './rig.js';
import {SETS,Move} from './moves.js';import {Score} from './score.js';import {FORMS} from './forms.js';
// 고유 기술마다 모으기 시작해서 맞을 때까지 걸리는 시간. 규칙(samguk_field.py)의 cast 와 같은 값이에요
export const CAST={slash:1.42,multi:1.62,charge:.98,thrust:1.1,daggers:1,wave:1.4,volley:1.3,snipe:1.4,fire:1.28,bolt:1.5,siege:1.3,ambush:1.1,bagua:1.62,roar:1.3,moon:1.3,poison:1.05,wall:1.2,shields:1.1,supply:1.2,bloom:1.3,talisman:1.2};
const G0={...STAND,px:0,pz:0},near=d=>((d+180)%360+360)%360-180,lerp=(a,b,t)=>a+(b-a)*t;
const HAND={onL:0,lf:4,lu:-18,lr:-12};
const W={
 pole:{up:{gw:.3,ga:0,gf:4,gu:30,gr:7,el:86,az:0,hR:-6,hL:-24,...HAND},aim:{gw:0,ga:0,gf:30,gu:-1,gr:5,el:1,az:-4,hR:-10,hL:-34,onL:0,lf:-13,lu:-14,lr:-6},plant:{gw:0,ga:1,wx:9,wz:17,el:90,az:0,hR:2,hL:-12,onL:1},back:{gw:1,ga:0,gf:-6,gu:-10,gr:14,el:8,az:0,hR:-24,hL:14,onL:1}},
 fan:{up:{gw:0,ga:0,gf:5,gu:27,gr:7,az:10,el:96,hR:0,onL:0,lf:15,lu:-4,lr:9},aim:{gw:0,ga:0,gf:30,gu:0,gr:4,az:0,el:8,hR:0,onL:0,lf:-10,lu:-16,lr:-8},plant:{gw:0,ga:0,gf:25,gu:2,gr:3,az:8,el:82,hR:0,onL:0,lf:24,lu:-3,lr:0},back:{gw:0,ga:0,gf:-6,gu:12,gr:16,az:8,el:128,hR:0,onL:0,lf:16,lu:-8,lr:-2}},
 staff:{up:{gw:0,ga:0,gf:6,gu:22,gr:9,el:92,az:0,hR:0,onL:0,lf:12,lu:-10,lr:0},aim:{gw:0,ga:0,gf:29,gu:-3,gr:5,el:24,az:-3,hR:-4,onL:0,lf:-10,lu:-16,lr:-6},plant:{gw:0,ga:1,wx:22,wz:12,el:90,az:0,hR:6,onL:0,lf:23,lu:-1,lr:0},back:{gw:0,ga:0,gf:-2,gu:4,gr:15,el:122,az:-8,hR:0,onL:0,lf:14,lu:-12,lr:-4}},
 sword:{up:{gw:0,ga:0,gf:4,gu:29,gr:8,el:90,az:0,hR:0,onL:0,lf:8,lu:-16,lr:-8},aim:{gw:0,ga:0,gf:31,gu:-2,gr:4,el:2,az:-2,hR:0,onL:0,lf:-12,lu:-13,lr:2},plant:{gw:0,ga:0,gf:23,gu:-5,gr:2,el:88,az:0,hR:0,onL:0,lf:22,lu:5,lr:3},back:{gw:0,ga:0,gf:-7,gu:-3,gr:14,el:12,az:0,hR:0,onL:0,lf:16,lu:-12,lr:-4}},
};
W.bow={...W.sword,up:{gw:0,ga:0,gf:24,gu:16,gr:-6,el:118,az:0,hL:0,onR:0,onL:1,rf:-4,ru:8,rr:4},aim:{gw:0,ga:0,gf:29,gu:0,gr:-7,el:90,az:0,hL:0,onR:0,onL:1,rf:-8,ru:0,rr:6},plant:{gw:0,ga:0,gf:20,gu:-8,gr:-6,el:84,az:0,hL:0,onR:0,onL:1,rf:12,ru:-14,rr:-4},back:{gw:0,ga:0,gf:14,gu:-18,gr:-4,el:60,az:0,hL:0,onR:0,onL:1,rf:-4,ru:-24,rr:4}};
const GUARD={
 staff:{...G0,py:-1,yaw:50,tw:4,lean:1,hy:22,frx:-8,frz:6,fra:56,flx:8,flz:-4,fla:18,ga:1,wx:21,wz:14,gf:20,gu:-12,gr:8,az:0,el:88,hR:3,onL:0,lf:-8,lu:-24,lr:8},
 sword:{...G0,py:-4,yaw:44,tw:8,lean:4,hy:22,frx:-17,frz:8,fra:58,flx:15,flz:-6,fla:12,gf:19,gu:-12,gr:9,az:-4,el:40,hR:0,onL:0,lf:-8,lu:-21,lr:6},
 bow:{...G0,py:-3,yaw:52,tw:8,lean:2,hy:20,frx:-15,frz:8,fra:58,flx:14,flz:-6,fla:12,gf:19,gu:-14,gr:-5,az:0,el:70,hL:0,onR:0,onL:1,rf:4,ru:-22,rr:-2},
};
const CARRY={staff:{ga:0,gf:13,gu:-15,gr:12,el:98,az:0,hR:0,lf:-6,lu:-22,lr:6},sword:{gf:1,gu:-21,gr:15,el:206,az:0,hR:0,lf:8,lu:-20,lr:3},bow:{gf:16,gu:-14,gr:-6,el:40,hL:0,rf:-4,ru:-22,rr:4}};
const WK=['gw','ga','wx','wy','wz','gf','gu','gr','el','az','edge','hR','hL','onR','onL','lf','lu','lr','rf','ru','rr'];
const pick=(o,K)=>Object.fromEntries(K.filter(k=>k in o).map(k=>[k,o[k]])),mid=(a,b,t)=>{const r={};for(const k of WK)r[k]=lerp(a[k],b[k]??a[k],t);return r};
// 다른 장수의 동작을 겨눔 자세 b에서 시작하고 끝나게 바꿔요(one=한 손 무기, 마지막 자세를 지키는 동작은 시작만)
function swap(d,a,b,one){const n=d.keys.length-1,D=Object.keys(b).filter(k=>a[k]!==b[k]),used=new Set(d.keys.slice(1,n).flatMap(([,z])=>Object.keys(z)));
 return{...d,keys:d.keys.map(([t,p],i)=>{const q={...p},fin=i==n&&!d.hold;if(i&&!fin){if(i==1||i==n-1)for(const k of D)if(!used.has(k))q[k]=a[k];if(one){delete q.hL;q.onL=0;q.hR=0}return[t,q]}
  const mir='el'in q&&Math.abs(near(q.el-a.el))>1;for(const k of D)q[k]=(k in q?q[k]:a[k])+(b[k]-a[k])*(mir&&k=='el'?-1:1);if(one)q.onL=b.onL;return[t,q]})}}
// 시간표를 늘리거나 줄여요: T=[[원래 때, 새 때],…]
const retime=(d,T)=>{const f=t=>{for(let i=1;i<T.length;i++)if(t<=T[i][0]){const[a,b]=T[i-1],[c,e]=T[i];return b+(t-a)/(c-a)*(e-b)}const[a,b]=T.at(-1);return b+t-a};return{...d,hit:d.hit.map(f),trail:(d.trail||[]).map(q=>q.map(f)),keys:d.keys.map(([t,p])=>[f(t),p])}};

// ── 고유 기술의 몸짓. g=겨눔, w=무기 자세 넷, c=맞는 때, v=장수마다 다른 변주(0~3), dx=나아가는 거리 ──
// 지휘: 몸을 낮춰 기운을 모으고, 무기를 하늘로 들었다가 앞발을 디디며 적을 겨눠요. v: 1 한 바퀴 돌리며 들기, 2 두 번 들기, 3 낮게 깔아 겨누기
function command(g,w,c,v,dx=0){const s=v==1&&w!==W.fan?-360:0,U=mid(g,w.up,1),A=mid(g,w.aim,1),B=mid(g,w.back,.6),a=v==3?{gu:A.gu-9,el:A.el-6}:{},lo=v==3?-5:0;
 return{hit:[c],trail:[[c-.16,c+.14]],dx,keys:[[0,{...g}],[.26*c,{...g,...B,px:-3,py:g.py-6,yaw:g.yaw+10,tw:g.tw+8,lean:g.lean+5,hp:9}],
  [.55*c,{...U,el:U.el+s,px:-2,py:1,yaw:g.yaw+13,tw:g.tw+6,lean:-7,hp:-15}],...(v==2?[[.68*c,{...U,gu:U.gu-10,py:-5,lean:-1,px:-2}]]:[]),[.84*c,{...U,gu:U.gu+1,el:U.el+s+8,px:-3,py:1,yaw:g.yaw+17,tw:g.tw+10,lean:-10,hp:-11,flx:g.flx,fly:0,flp:0,frx:g.frx,fry:0,frp:0}],
  [c-.09,{flx:g.flx+9+dx*.6,fly:6,flp:-10,px:3+dx*.3,el:U.el+s-30}],[c,{...A,...a,el:(a.el??A.el)+s,px:12+dx,py:-8+lo,yaw:22,tw:-4,lean:13-lo,hp:0,flx:g.flx+17+dx,fly:0,flp:0,frp:18+dx*.5,frx:g.frx+dx*.3}],
  [c+.1,{px:15+dx,py:-9+lo,yaw:15,tw:-12,lean:16-lo,frp:27+dx*.4}],[c+.5,{...A,...a,el:(a.el??A.el)+s,px:14+dx,py:-8+lo,yaw:17,tw:-10,lean:14-lo,frp:25+dx*.4,frx:g.frx+dx*.3,fry:0,flx:g.flx+17+dx,fly:0}],
  [c+.7,{...mid({...A,el:A.el+s},{...g,el:g.el+s},.6),px:7+dx,py:-4,yaw:g.yaw-10,tw:0,lean:6,frp:6,fry:dx?5:0,frx:g.frx+dx*.7,flx:g.flx+(dx?17:9)+dx,fly:dx?0:4}],[c+.96,{...g,el:g.el+s,px:dx,flx:g.flx+dx,fly:0,flp:0,frx:g.frx+dx,fry:0,frp:0}]]}}
// 버티기: 무기를 들었다가 발을 구르며 땅에 꽂고 넓게 버텨 서요
function brace(g,w,c,v){const U=mid(g,w.up,v==1?1:.6),B=mid(g,w.plant,1);
 return{hit:[c],trail:[],dx:0,keys:[[0,{...g}],[.42*c,{...U,px:-3,py:2,yaw:g.yaw+8,tw:g.tw+6,lean:-6,hp:-9,flx:g.flx,fly:0,frx:g.frx}],[.78*c,{...mid(U,B,.3),px:-4,py:3,lean:-9,hp:-6,flx:g.flx+3,fly:9,flp:12,frx:g.frx}],
  [c,{...B,px:3,py:-13,yaw:g.yaw-6,tw:0,lean:9,hp:-3,flx:g.flx+10,fly:0,flp:0,frx:g.frx,frp:0}],[c+.09,{px:4,py:-17,lean:12,hp:-6}],[c+.26,{px:3,py:-14,lean:9,hp:-8}],[c+.62,{...B,px:3,py:-14,yaw:g.yaw-5,tw:0,lean:9,hp:-7,flx:g.flx+10,fly:0,frx:g.frx}],
  [c+.8,{...mid(B,g,.6),px:1,py:-6,lean:4,flx:g.flx+5,fly:4}],[c+1.0,{...g}]]}}
// 북돋우기: 낮게 웅크렸다가 발끝까지 뻗어 무기를 하늘로 치켜들고, 두 번 흔들어요
function rally(g,w,c,v){const U=mid(g,w.up,1),B=mid(g,w.back,.45),q=v%2?10:6;
 return{hit:[c],trail:[],dx:0,keys:[[0,{...g}],[.4*c,{...B,px:-2,py:-13,yaw:g.yaw+8,tw:g.tw+8,lean:14,hp:14}],[.72*c,{...B,px:-3,py:-14,lean:15,hp:15,frp:0}],
  [c,{...U,px:2,py:3,yaw:g.yaw+6,tw:g.tw+4,lean:-10,hp:-22,frp:16,flp:0}],[c+.17,{gu:U.gu-q,py:-4,lean:-4,hp:-15,frp:4}],[c+.34,{gu:U.gu+1,py:3,lean:-11,hp:-23,frp:16}],[c+.5,{gu:U.gu-q*.7,py:-3,lean:-5,frp:4}],[c+.68,{...U,py:2,yaw:g.yaw+6,tw:g.tw+4,lean:-10,hp:-20,frp:10}],[c+1.0,{...g}]]}}
// 던지기: 무기는 옆으로 비키고, 빈손을 뒤로 당겼다가 앞으로 뿌려요
function fling(g,w,c,v){const H={...mid(g,w.back,.35),onL:0,hR:g.hR,...(g.onR?{}:{onR:1,onL:0})};
 return{hit:[c],trail:[],dx:0,keys:[[0,{...g}],[.3*c,{...H,lf:2,lu:-22,lr:6,px:-1,py:-5,yaw:g.yaw-8,tw:g.tw-4,lean:6,hp:6}],[.68*c,{...H,lf:-17,lu:8,lr:-11,px:-6,py:-6,yaw:12,tw:-20,lean:-6,hp:-4,flx:g.flx,fly:0}],[.86*c,{lf:-14,lu:14,lr:-9,px:-5,flx:g.flx+5,fly:6}],
  [c,{...H,lf:29,lu:4,lr:4,px:11,py:-8,yaw:58,tw:14,lean:13,hp:0,flx:g.flx+14,fly:0,frp:18}],[c+.12,{lf:25,lu:-13,lr:12,px:13,yaw:64,tw:18,lean:17,frp:24}],[c+.45,{...H,lf:22,lu:-15,lr:12,px:12,yaw:62,tw:16,lean:14,frp:20,flx:g.flx+14}],[c+.64,{lf:6,lu:-18,lr:4,px:5,flx:g.flx+7,fly:4,frp:4}],[c+.88,{...g}]]}}
// 진법·주문: 무기를 머리 위에서 크게 돌려 원을 그리고 땅으로 내리눌러요
function hex(g,w,c,v){const n=v%2?-2:-1,U=mid(g,w.up,1),A=mid(g,w.aim,1),e=w===W.fan?30:58;
 return{hit:[c],trail:[[.34*c,.86*c],[c-.12,c+.14]],dx:0,keys:[[0,{...g}],[.24*c,{...U,gu:U.gu-14,px:-2,py:-4,yaw:g.yaw+6,lean:3,hp:8}],[.36*c,{...U,el:e,az:U.az,px:-2,py:1,yaw:g.yaw+10,tw:g.tw+4,lean:-8,hp:-15}],[.6*c,{az:U.az+180*n,el:e-8,gu:U.gu+1,yaw:g.yaw+4}],[.84*c,{...U,el:e,az:U.az+360*n,px:-3,py:2,yaw:g.yaw+14,tw:g.tw+8,lean:-10,hp:-12,flx:g.flx,fly:0}],
  [c-.09,{flx:g.flx+7,fly:5}],[c,{...A,az:A.az+360*n,el:A.el-14,gu:A.gu-6,px:10,py:-12,yaw:20,tw:-6,lean:17,hp:-4,flx:g.flx+14,fly:0,frp:20}],[c+.12,{px:12,py:-15,yaw:15,tw:-12,lean:21,frp:28}],[c+.72,{...A,az:A.az+360*n,el:A.el-14,gu:A.gu-6,px:11,py:-13,yaw:17,tw:-10,lean:18,hp:-5,flx:g.flx+14,fly:0,frp:26}],
  [c+.95,{...mid({...A,az:A.az+360*n},{...g,az:g.az+360*n},.6),px:4,py:-5,yaw:g.yaw-10,lean:7,flx:g.flx+7,fly:4,frp:6}],[c+1.22,{...g,az:g.az+360*n}]]}}
// 베기: 무기를 돌려 기세를 모으고 크게 내디디며 내려 베요(한 손 무기)
function cleave(g,w,c,v,dx){const U=mid(g,w.up,1),B=mid(g,w.back,1),A=mid(g,w.aim,1),s=v%2?-360:0,p=v>1?1:0;
 return{hit:[c],trail:[[.3*c,.6*c],[c-.12,c+.16]],dx,keys:[[0,{...g}],[.2*c,{...B,el:150,gu:4,px:-5,py:-9,yaw:74,tw:22,lean:-2,hp:4}],[.36*c,{...A,el:-30,gu:-12,gr:-4,px:6,py:-9,yaw:26,tw:-10,lean:12}],[.52*c,{...B,el:s?-150:150,gu:-2,px:4,py:-6,yaw:66,tw:16,lean:0,frx:g.frx,fry:0}],
  [.72*c,{...U,el:(s?-216:144),gu:20,gf:-5,gr:13,px:3,py:-3,yaw:80,tw:28,lean:-13,hp:-3,flx:g.flx,fly:0}],[.86*c,{...U,el:(s?-222:138),gu:22,gf:-6,gr:13,px:8,py:p?8:-2,yaw:80,tw:28,lean:-14,flx:g.flx+14,fly:p?14:8,frx:g.frx+4,fry:p?9:0,frp:14}],
  [c,{...A,el:s?-352:8,px:24+dx,py:-10,yaw:26,tw:-2,lean:18,hp:0,flx:g.flx+17+dx,fly:0,flp:0,frx:g.frx+4+dx*.8,fry:0,frp:30}],[c+.09,{...A,el:s?-404:-44,gf:21,gu:-14,gr:-5,px:28+dx,py:-14,yaw:14,tw:-15,lean:26,hp:-9,frp:44}],[c+.5,{...A,el:s?-406:-46,gf:21,gu:-14,gr:-5,px:27+dx,py:-13,yaw:16,tw:-14,lean:24,hp:-8,frp:42,flx:g.flx+17+dx,frx:g.frx+4+dx*.8,fry:0}],
  [c+.72,{...mid({...A,el:s?-360:0},{...g,el:g.el+s},.6),px:12+dx,py:-6,yaw:g.yaw-6,tw:2,lean:7,frx:g.frx+4+dx*.85,fry:4,frp:8,flx:g.flx+14+dx}],[c+1.0,{...g,el:g.el+s,px:dx,flx:g.flx+dx,fly:0,flp:0,frx:g.frx+dx,fry:0,frp:0}]]}}
// 세 번 베기: 내려 베고, 올려 베고, 뛰어들어 찔러요
function triple(g,w,c,v,dx){const B=mid(g,w.back,1),A=mid(g,w.aim,1);
 return{hit:[.5,.95,c],trail:[[.38,.62],[.82,1.08],[c-.14,c+.1]],dx,keys:[[0,{...g}],[.26,{...B,el:146,gu:12,px:-5,py:-7,yaw:72,tw:24,lean:-6,flx:g.flx,fly:0}],[.42,{flx:g.flx+12,fly:5}],[.5,{...A,el:6,px:14,py:-9,yaw:24,tw:-4,lean:13,flx:g.flx+18,fly:0,frp:20}],[.6,{...A,el:-46,gf:20,gu:-15,gr:-8,px:18,yaw:10,tw:-18,lean:18,frp:26}],[.78,{el:-70,gf:12,gu:-18,gr:-12,px:20,yaw:14,frx:g.frx+16,fry:5,frp:16}],
  [.95,{...A,el:32,gu:4,px:30,py:-4,yaw:46,tw:10,lean:2,frx:g.frx+30,fry:0,frp:0}],[1.08,{...A,el:96,gf:10,gu:24,gr:10,px:32,py:0,yaw:66,tw:20,lean:-9,hp:-8}],[1.34,{...B,el:16,gu:2,px:30,py:-10,yaw:74,tw:20,lean:3,flx:g.flx+18,fly:0}],[c-.14,{px:44,py:3,flx:g.flx+40,fly:9,frp:26,el:6}],
  [c,{...A,px:24+dx,py:-10,yaw:14,tw:-10,lean:21,flx:g.flx+20+dx,fly:0,frx:g.frx+50,frp:36}],[c+.42,{...A,px:23+dx,py:-9,yaw:16,tw:-9,lean:19,frp:34,flx:g.flx+20+dx,frx:g.frx+50,fry:0}],[c+.66,{...mid(A,g,.6),px:10+dx,py:-6,yaw:g.yaw-8,lean:7,frx:g.frx+dx-2,fry:3,frp:6}],[c+.95,{...g,px:dx,flx:g.flx+dx,fly:0,frx:g.frx+dx,fry:0,frp:0}]]}}
// 활: 겨누고, 숨을 멈추고 당겼다가 놓아요
function draw(g,w,c,v){const A=w.aim,T={...g,...A};return{hit:[c],cast:c,trail:[],dx:0,keys:[[0,{...g}],[.3*c,{...T,gu:-3,rf:25,ru:-3,rr:-14,px:0,py:-3,yaw:66,tw:14,lean:-1,hp:0}],[.45*c,{rf:22,ru:-1,rr:-12}],[.78*c,{...T,rf:-6,ru:1,rr:5,px:-3,py:-5,yaw:74,tw:18,lean:-3}],[c-.03,{rf:-8,ru:1,rr:6,px:-3,lean:-3}],[c+.05,{...T,rf:-15,ru:4,rr:10,px:-1,yaw:72,lean:-2}],[c+.4,{...T,rf:-14,ru:2,rr:10,yaw:71,px:-1,lean:-1}],[c+.8,{...g}]]}}
// 춤: 무기를 뻗은 채 한 바퀴 돌고 끝에서 상대를 바라봐요
function dance(g,w,c,v){const A=mid(g,w.aim,1),U=mid(g,w.up,1),Y=(q)=>({yaw:q,hy:q-22,fra:q+8,fla:q-32});
 return{hit:[c],trail:[[.3*c,c]],dx:0,keys:[[0,{...g}],[.24*c,{...A,az:-30,el:12,gf:20,px:-2,py:-6,yaw:g.yaw+18,tw:20,lean:4}],[.42*c,{...A,el:14,...Y(-40),tw:-6,px:2,frx:g.frx+18,fry:6,frp:18,lean:2,lf:-22,lu:-4,lr:-8}],[.58*c,{...A,el:22,...Y(-150),px:4,py:0,frx:16,fry:0,frp:0,flx:4,fly:4}],[.74*c,{...A,el:30,...Y(-250),px:3,py:1,flx:-10,fly:0,frx:14}],[.88*c,{...U,...Y(-312),px:1,frx:4,fry:5,flx:8,fly:0,lean:-6}],
  [c,{...A,el:20,gu:4,...Y(-318),px:6,py:-3,tw:-2,lean:-3,hp:-7,frx:g.frx,fry:0,flx:g.flx,lf:-20,lu:2,lr:-6}],[c+.55,{...A,el:22,gu:3,...Y(-316),px:5,py:-3,tw:-2,lean:-4,hp:-8,frx:g.frx,flx:g.flx,lf:-20,lu:0,lr:-6}],[c+.95,{...g,yaw:g.yaw-360,hy:g.hy-360,fra:g.fra-360,fla:g.fla-360}]]}}
// 짧게 치기(한 손): 내려 베기, 찌르기
const cut=(g,w)=>({hit:[.34],trail:[[.24,.47]],dx:8,keys:[[0,{...g}],[.16,{...mid(g,w.back,1),el:140,gu:12,gf:-3,px:-4,py:g.py-3,yaw:68,tw:24,lean:-5}],[.25,{flx:g.flx+9,fly:4,flp:-10,el:122,gu:14}],[.31,{flx:g.flx+15,fly:0,flp:-6}],[.34,{...mid(g,w.aim,1),el:12,gf:28,px:14,py:g.py-5,yaw:22,tw:-2,lean:12,flp:0}],[.43,{px:17,py:g.py-7,yaw:12,tw:-14,lean:17,gf:22,gu:-14,gr:-6,el:-42,az:-12,frp:26}],[.6,{px:16,yaw:14,tw:-13,lean:15,el:-44,gu:-14,gf:22,flx:g.flx+15,frx:g.frx,frp:24,fry:0}],[.78,{frx:g.frx+4,fry:3,frp:10}],[.95,{...g,px:8,flx:g.flx+8,frx:g.frx+8,fly:0,fry:0,frp:0,flp:0}]]});
const stab=(g,w)=>({hit:[.36],trail:[[.28,.42]],thrust:1,dx:8,keys:[[0,{...g}],[.17,{...mid(g,w.back,1),px:-7,py:g.py-6,yaw:70,tw:16,lean:0}],[.27,{flx:g.flx+13,fly:5,flp:-12}],[.33,{flx:g.flx+24,fly:0,flp:-5}],[.36,{...mid(g,w.aim,1),px:22,py:g.py-9,yaw:16,tw:-8,lean:18,frp:30,flp:0}],[.42,{px:25,gf:32,frp:36}],[.6,{...mid(g,w.aim,1),gf:28,px:22,yaw:18,tw:-7,lean:15,frp:30,flx:g.flx+24,frx:g.frx,fry:0}],[.78,{...mid(g,w.aim,.4),px:13,flx:g.flx+15,fly:3,frx:g.frx+4,frp:6,lean:8,yaw:32}],[.95,{...g,px:8,flx:g.flx+8,frx:g.frx+8,fly:0,fry:0,frp:0,flp:0}]]});
// 지팡이: 머리를 내밀어 기운을 날리기, 휘둘러 치기
const point=(g,w)=>({hit:[.46],cast:.42,trail:[[.3,.54]],dx:0,keys:[[0,{...g}],[.2,{...mid(g,w.back,1),px:-4,py:-4,yaw:72,tw:18,lean:-5,hp:3}],[.33,{flx:g.flx+6,fly:4}],[.42,{...mid(g,w.aim,1),px:8,py:-6,yaw:22,tw:-5,lean:9,flx:g.flx+12,fly:0,frp:14}],[.52,{el:16,px:10,yaw:15,tw:-13,lean:11,frp:21}],[.74,{...mid(g,w.aim,1),el:17,px:9,py:-6,yaw:17,tw:-12,lean:10,flx:g.flx+12,frx:g.frx,frp:19}],[.9,{...mid(g,w.aim,.4),flx:g.flx+6,fly:2,frp:4}],[1.07,{...g}]]});
const rap=(g,w)=>({hit:[.44],trail:[[.3,.56]],dx:0,keys:[[0,{...g}],[.22,{...mid(g,w.back,1),el:140,gu:12,px:-5,py:-3,yaw:76,tw:22,lean:-7}],[.35,{flx:g.flx+7,fly:4,el:112,gu:14}],[.44,{...mid(g,w.aim,1),el:-2,gu:-6,px:11,py:-9,yaw:20,tw:-6,lean:15,flx:g.flx+14,fly:0,frp:20}],[.54,{el:-26,gu:-12,px:13,py:-11,yaw:13,tw:-14,lean:19,frp:26}],[.78,{...mid(g,w.aim,1),el:-26,gu:-12,px:12,py:-10,yaw:15,tw:-13,lean:17,flx:g.flx+14,frp:24,frx:g.frx}],[.94,{...mid(g,w.aim,.4),px:4,flx:g.flx+6,fly:3,frp:4,lean:6}],[1.1,{...g}]]});
const shoot=(g,w)=>({...draw(g,w,.46),hit:[.5],cast:.44});
const raise=(g,w,v)=>({hold:1,keys:[[0,{...g}],[.3,{...mid(g,w.back,.4),py:g.py-5,lean:g.lean+4}],[.62,{...mid(g,w.up,1),px:0,py:1,yaw:g.yaw+8,tw:g.tw+6,lean:-8,hp:-16}],[.9,{gu:w.up.gu-(v%2?9:4),py:-3,lean:-3}],[1.2,{...mid(g,w.up,1),py:1,lean:-9,hp:-18}],[1.55,{gu:w.up.gu-(v%2?9:3),py:-3,lean:-4}],[1.9,{...mid(g,w.up,1),px:0,py:0,yaw:g.yaw+8,tw:g.tw+6,lean:-8,hp:-15}]]});

const POLE=['guanyu','zhangfei','lubu','zhangliao','zhouyu'],OWNER={slash:'guanyu',rise:'guanyu',thrust:'zhangfei',smash:'zhangfei',sweep:'lubu',lift:'lubu',double:'zhangliao',hook:'zhangliao',dance:'zhouyu',lance:'zhouyu',gust:'zhugeliang',whirl:'zhugeliang'};
const STEP={slash:44,multi:52,thrust:60,charge:150};
function signature(cls,k,g,w,v){const c=CAST[k],one=cls!='pole',S=(who,o)=>swap(SETS[who].moves.sig,SETS[who].guard,g,o??one);
 if(k=='charge')return S('zhangliao');
 if(k=='thrust'){const d=S('zhangliao'),z=['px','flx','frx'],m=d.keys.map(([t,p])=>[t,Object.fromEntries(Object.entries(p).map(([q,x])=>[q,z.includes(q)?(q=='px'?0:g[q])+(x-(q=='px'?0:g[q]))*.4:x]))]);return{...d,hit:[1.1],dx:60,keys:m}}
 if(cls=='bow'&&(k=='snipe'||k=='volley'))return draw(g,w,c,v);
 if(cls=='pole'){
  if(k=='slash')return S('guanyu');if(k=='multi')return S('lubu');if(k=='roar')return S('zhangfei');if(k=='fire')return S('zhouyu');
  if(k=='wave'){const G=SETS.guanyu,d=swap(G.moves.rise,G.guard,g),n=d.keys.length-1,e=d.keys[n][1];d.keys[n][1]={...e,px:0,flx:g.flx,frx:g.frx};d.keys[n-1]=[d.keys[n-1][0],{...d.keys[n-1][1],flx:g.flx}];return{...retime(d,[[0,0],[.18,.6],[.2,1.0],[.3,1.24],[.42,1.4],[.54,1.54],[.74,1.98],[.86,2.14],[1.08,2.4]]),dx:0}}
 }else{if(k=='slash')return cleave(g,w,c,v,44);if(k=='multi')return triple(g,w,c,v,52);if(k=='wave')return command(g,w,c,2);if(k=='roar')return rally(g,w,c,v)}
 if(k=='moon')return dance(g,w,c,v);
 if(k=='wall'||k=='shields')return brace(g,w,c,v);
 if(k=='bloom'||k=='supply')return rally(g,w,c,v);
 if(k=='daggers'||k=='poison'||k=='talisman')return fling(g,w,c,v);
 if(k=='bagua'||k=='bolt')return cls=='fan'&&k=='bagua'?SETS.zhugeliang.moves.sig:hex(g,w,c,v);
 return command(g,w,c,v)}
// 장수 하나의 동작 모음(styles.json 한 줄). q={c:무기 종류, g:겨눔을 빌릴 장수, m:[가까이 치는 동작 둘], r:멀리 쏘는 동작, s:고유 기술 종류, v:변주 0~3, y:몸가짐 차이 -1~1}, end=무기 양 끝(자루 끝, 날 끝), wy=세워 짚는 높이
export function style(q,end,wy,code){
 const cls=q.c,w=W[cls],pole=cls=='pole',src=SETS[pole?q.g:'zhugeliang'],y=q.y||0,g={...G0,...(pole||cls=='fan'?src.guard:GUARD[cls]),wy};
 g.yaw+=4*y;g.lean+=2.5*y;g.py-=1.5*Math.abs(y);if(!g.ga)g.el+=5*y;g.hp-=2*y;
 const own=n=>{const o=SETS[OWNER[n]];return swap(o.moves[n],{...G0,...o.guard,wy},g,!pole)},B={cut,stab,point,rap,shoot},m={};for(const n of new Set([...q.m,q.r]))m[n]=B[n]?B[n](g,w):own(n);
 m.win=pole||cls=='fan'?swap(src.moves.win,{...G0,...src.guard,wy},g,!pole):raise(g,w,q.v);
 if(FORMS[code])m.sig=FORMS[code](new Score({g,w,cls,c:CAST[q.s],dx:STEP[q.s]||0,wy})).end();else{const S=signature(cls,q.s,g,w,q.v);m.sig={...S,keys:S.keys.map(([t,p])=>[t,'wx'in p||p.ga?{...p,wy:p.ga||p.wy===undefined?wy:p.wy}:p])}}
 const tip=end[1],blade=cls=='fan'?[14,44]:cls=='sword'||cls=='bow'?[tip*.3,tip]:[tip-26,tip];
 return{guard:g,blade,carry:pole||cls=='fan'?src.carry:CARRY[cls],moves:m,walk:0}}
// 동작 모음을 실제 동작으로. 고유 장수(forms.js)는 고유 기술의 몸짓이 저마다 달라요. 여섯 장수(q.o)는 자기 것에 무기로 겨눠 지휘하는 동작만 더해요
export function build(q,end,wy,code){const s=q.o?{...SETS[q.o],moves:{...SETS[q.o].moves}}:style(q,end,wy,code),m={};if(q.o&&!s.moves[q.r])s.moves[q.r]=point({...G0,...s.guard,wy},W.pole);for(const[k,d]of Object.entries(s.moves))m[k]=new Move(s.guard,d);return{...s,moves:m}}
