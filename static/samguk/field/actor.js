// 장수 한 명의 연기: 시간표에 놓인 동작(공격·걸음·맞기·쓰러지기)을 이어서 한 포즈로 만들어요.
// 발은 걸음 계획(언제 떼고 어디에 딛는지)으로만 움직여서 땅에서 미끄러지지 않아요.
import {Puppet,STAND,clamp,lerp,smooth,hypot} from './rig.js';
import {breathe,Move} from './moves.js';
import {build,CAST} from './styles.js';
const {sin,cos,PI,abs,max,min,round}=Math,ANG={el:1,az:1,edge:1,yaw:1,hy:1,fra:1,fla:1,tum:1},near=d=>((d+180)%360+360)%360-180;
// 무기 방향은 (el, az)와 (180-el, az+180)이 같아요. 가까운 쪽으로 이어야 무기가 엉뚱하게 한 바퀴 돌지 않아요.
const flat=(a,b)=>{const d=(e,z)=>abs(near(b.el-e))+abs(near(b.az-z))*max(abs(cos(b.el*PI/180)),abs(cos(e*PI/180)));return d(180-a.el,a.az+180)<d(a.el,a.az)?{...a,el:180-a.el,az:a.az+180,edge:a.edge+180}:a};
export function mixPose(a,b,k,feet){if(k>=1)return b;if(k<=0&&!feet)return a;a=flat(a,b);const p={};for(const c in b)p[c]=feet&&FOOT.test(c)?b[c]:ANG[c]?a[c]+near(b[c]-a[c])*k:lerp(a[c],b[c],k);return p}
const FOOT=/^f[rl][xypaz]$/;
export const shift=(p,d,u=0)=>{p.px+=d;p.frx+=d;p.flx+=d;p.wx+=d;if(u){p.py+=u;p.fry+=u;p.fly+=u}return p};
// 겨눔 자세 기준으로 적는 키: 숫자는 더하는 값, 문자열은 그대로 쓰는 값이에요.
const rel=(g,keys)=>keys.map(([t,p])=>[t,Object.fromEntries(Object.entries(p).map(([k,v])=>[k,typeof v=='string'?+v:g[k]+v]))]);
// ── 맞는 반응: 어디를 어떻게 맞았는지에 따라 몸이 다르게 꺾여요. 가슴이 먼저 밀리고 머리와 무기는 늦게 따라가요 ──
const Z={px:0,py:0,yaw:0,tw:0,lean:0,side:0,hy:0,hp:0,hr:0,gf:0,gu:0,gr:0,el:0,frx:0,fry:0,frp:0,flx:0,fly:0,flp:0};
const REACT={
 // 베인 충격: 어깨가 돌아가며 뒤로 젖혀지고 뒷발로 버텨요.
 cut:{dx:-9,keys:[[0,Z],[.05,{px:-4,py:-2,yaw:12,tw:14,lean:-12,hp:4,gf:-5,gu:3,el:8}],[.12,{px:-9,py:-5,yaw:16,tw:18,lean:-15,hp:-14,hr:-6,gf:-7,gu:2,el:14,frx:0,fry:0,flp:10}],[.17,{frx:-6,fry:4,frp:8}],[.23,{px:-13,py:-7,lean:-8,hp:-6,frx:-14,fry:0,frp:0,flp:4}],[.32,{flx:0,fly:0,flp:0,lean:2,tw:4,yaw:4,hp:4}],[.39,{flx:-6,fly:3}],[.46,{flx:-9,fly:0,px:-10,frx:-14,py:-3}],[.62,{...Z,px:-9,frx:-9,flx:-9}]]},
 // 찔린 충격: 배를 뒤로 빼며 앞으로 접혀요.
 thrust:{dx:-10,keys:[[0,Z],[.05,{px:-6,py:-3,lean:10,hp:-6,gf:-3,gu:-2}],[.13,{px:-13,py:-9,lean:22,tw:6,hp:12,gf:-8,gu:-6,el:-8,frx:0,fry:0,flp:0}],[.18,{frx:-7,fry:4,frp:10}],[.25,{px:-15,py:-10,lean:19,hp:14,frx:-16,fry:0,frp:0}],[.4,{flx:0,fly:0,lean:10,hp:6,gu:-3}],[.47,{flx:-6,fly:3}],[.54,{flx:-10,fly:0,px:-11,py:-3,lean:3,frx:-16}],[.72,{...Z,px:-10,frx:-10,flx:-10}]]},
 // 걷어 올려진 충격: 턱이 들리고 뒤꿈치가 떠요.
 up:{dx:-12,keys:[[0,Z],[.05,{px:-3,py:4,lean:-14,hp:-12,gu:6,el:10}],[.14,{px:-9,py:8,lean:-22,hp:-26,tw:8,gu:10,gf:-6,el:22,frp:26,flp:18,flx:2,fly:4,fry:0,frx:0}],[.22,{frx:-6,fry:5,frp:10,flx:-3,fly:6}],[.32,{px:-15,py:-12,lean:-4,hp:-4,gu:-2,el:4,frx:-18,fry:0,frp:0,flx:-8,fly:0,flp:0}],[.46,{px:-15,py:-13,lean:8,hp:8,gu:-4,el:-4}],[.6,{flx:-8,frx:-18}],[.78,{...Z,px:-12,frx:-12,flx:-12}]]},
 // 내려찍힌 충격: 무릎이 꺾이고 허리가 눌려요.
 slam:{dx:-8,keys:[[0,Z],[.05,{px:-2,py:-8,lean:10,hp:8,gu:-5}],[.13,{px:-5,py:-20,lean:26,hp:22,tw:8,gu:-12,gf:-4,el:-16,frp:18,frx:0,fry:0}],[.34,{px:-6,py:-21,lean:27,hp:24,gu:-12,el:-15}],[.46,{frx:-5,fry:3,frp:10,py:-14}],[.54,{frx:-12,fry:0,frp:0}],[.66,{flx:0,fly:0,py:-7,lean:9,hp:4}],[.74,{flx:-5,fly:3}],[.82,{flx:-8,fly:0,frx:-12}],[.98,{...Z,px:-8,frx:-8,flx:-8}]]},
 // 크게 밀려남: 두 걸음 비틀거리며 물러나요. 왼팔은 균형을 잡으려고 벌어져요.
 heavy:{dx:-34,keys:[[0,Z],[.06,{px:-8,py:0,yaw:16,tw:18,lean:-18,hp:4,gf:-6,gu:5,el:12,frx:0,fry:0,flp:16,flx:0,fly:0}],[.14,{px:-17,py:-3,yaw:22,tw:22,lean:-25,hp:-20,hr:-8,gf:-9,gu:7,el:26,frx:-9,fry:7,frp:8,flp:34}],[.24,{px:-28,py:-8,lean:-19,hp:-12,frx:-34,fry:0,frp:-10,flx:-4,fly:2}],[.34,{px:-36,py:-9,lean:-9,flx:-24,fly:8,flp:10,frp:0,hp:-2,yaw:14,tw:8}],[.46,{px:-41,py:-12,lean:6,flx:-40,fly:0,flp:0,hp:8,el:4,gu:-4,gf:-2}],[.6,{px:-42,py:-14,lean:13,hp:12,tw:2,yaw:4,frx:-34,fry:0}],[.72,{frx:-40,fry:3,px:-40}],[.82,{frx:-46,fry:0,px:-39,py:-11,lean:10,hp:8,flx:-40,fly:0}],[.96,{flx:-37,fly:2,px:-37}],[1.08,{...Z,px:-34,frx:-34,flx:-34}],[1.1,{...Z,px:-34,frx:-34,flx:-34}]]},
 // 비바람에 버팀: 몸을 숙이고 왼팔로 얼굴을 가린 채 조금씩 밀려요.
 brace:{dx:-22,keys:[[0,{...Z,onL:'0',lf:0,lu:0,lr:0}],[.16,{px:-2,py:-9,yaw:14,tw:4,lean:15,hp:16,lf:'15',lu:'4',lr:'8',onL:'0',gf:-4,gu:-6}],[.5,{px:-6,py:-11,lean:19,hp:20,frx:0,fry:0,lu:'6'}],[.62,{frx:-6,fry:3}],[.72,{frx:-14,fry:0,px:-10,lean:16}],[.95,{flx:0,fly:0,px:-13}],[1.05,{flx:-6,fly:3}],[1.15,{flx:-12,fly:0,px:-15,lean:20,py:-12}],[1.4,{frx:-14,fry:0,px:-17,lean:17}],[1.5,{frx:-20,fry:3}],[1.6,{frx:-26,fry:0,px:-20}],[1.85,{flx:-12,fly:0,px:-22,lean:14,hp:14,lu:'2',yaw:10,py:-9,onL:'0'}],[1.95,{flx:-18,fly:3}],[2.05,{flx:-22,fly:0,frx:-26,lf:0,lu:0,lr:0}],[2.3,{...Z,px:-22,frx:-22,flx:-22,onL:0,lf:0,lu:0,lr:0}]]},
 // 회오리에 휘말림: 발이 떨어져 돌다가 무릎으로 떨어져요.
 whirl:{dx:-20,keys:[[0,{...Z,az:0,gw:0,fra:0,fla:0,onL:0,lf:0,lu:0,lr:0}],[.14,{px:-3,py:3,lean:-16,hp:-18,yaw:20,hy:0,az:0,gw:'0',onL:'0',lf:4,lu:14,lr:-10,frp:20,flp:10}],[.3,{px:-6,py:20,yaw:120,hy:100,az:100,lean:-8,hp:-8,frx:0,fry:19,frp:44,flx:-6,fly:15,flp:36}],[.55,{px:-9,py:33,yaw:330,hy:320,az:320,lean:8,hp:6,frx:4,fry:31,frp:52,flx:-14,fly:25,flp:30,lf:2,lu:18,lr:-14}],[.85,{px:-14,py:30,yaw:590,hy:590,az:590,lean:4,frx:-6,fry:27,frp:40,flx:-22,fly:22,flp:40}],[1.05,{px:-18,py:10,yaw:706,hy:712,az:712,lean:10,frx:-26,fry:7,frp:20,flx:-24,fly:9,flp:16,lu:6}],[1.16,{px:-21,py:-19,yaw:722,hy:720,az:720,lean:24,hp:20,frx:-34,fry:0,frp:24,flx:-20,fly:0,flp:0,fra:0,fla:0,gu:-8,lf:0,lu:0,lr:0}],[1.5,{px:-22,py:-18,yaw:720,lean:22,hp:18,frx:-34,frp:20,gu:-8}],[1.66,{frx:-28,fry:3,frp:8,py:-10,lean:10}],[1.76,{frx:-20,fry:0,frp:0}],[2.0,{...Z,px:-20,frx:-20,flx:-20,yaw:720,hy:720,az:720,gw:0,fra:0,fla:0,onL:0,lf:0,lu:0,lr:0}]]},
};
// ── 피하기: 맞는 순간을 보고 몸을 빼요. 뒤로 뛰기(D만큼), 위아래로 비켜서기, 숙이기 ──
const evBack=(D,T)=>{const k=D/64,q=T/.42;return{dx:-D,keys:[[0,Z],[.07*q,{px:-5,py:-10,lean:-6,hp:6,gf:-5,gu:-2,flp:0,frp:0}],[.13*q,{px:-14*k,py:-2,lean:-15,hp:9,gf:-7,gu:3,el:9,flx:0,fly:0,flp:18,frx:0,fry:0,frp:12}],[.22*q,{px:-38*k,py:7,lean:-13,hp:6,flx:-26*k,fly:13,flp:-6,frx:-40*k,fry:11,frp:-4,gu:4}],[.31*q,{px:-58*k,py:0,lean:-4,frx:-66*k,fry:0,frp:0,flx:-50*k,fly:7}],[.38*q,{px:-64*k,py:-11,lean:8,hp:-2,flx:-62*k,fly:0,flp:0,gu:-4,gf:-1,el:-3}],[.5*q,{px:-65*k,py:-9,lean:6}],[.68*q,{...Z,px:-D,frx:-D,flx:-D}]]}};
const EV={slip:{dx:-10,keys:[[0,Z],[.06,{px:-3,py:-9,yaw:16,tw:10,lean:-7,side:8,hp:5,gf:-6,gu:2}],[.18,{px:-9,py:-13,yaw:30,tw:14,lean:-12,side:12,hp:8,gf:-9,gu:4,el:10}],[.3,{px:-11,py:-10,yaw:18,tw:8,lean:-3,side:4,hp:0,gf:-3}],[.42,{px:-10,py:-6,lean:4}],[.56,{...Z,px:-10,frx:-10,flx:-10}]]},
 duck:{dx:0,keys:[[0,Z],[.08,{px:-3,py:-16,lean:14,hp:12,gu:-6,gf:-3,frp:16}],[.18,{px:-5,py:-30,lean:36,hp:22,tw:6,gu:-13,gf:-4,el:-6,frp:38,frx:-6,flx:3}],[.28,{px:-4,py:-29,lean:34,hp:16,gu:-12,frp:36}],[.4,{px:1,py:-12,lean:14,hp:-2,gu:-4,frp:12}],[.56,{...Z}]]}};
// ── 막기와 힘겨루기: 무기를 몸 앞에 비스듬히 세워요 ──
const PARRY={dx:-5,keys:[[0,{...Z,az:0,edge:0,onL:0,gw:0}],[.07,{px:-2,py:-5,yaw:6,tw:4,lean:-3,gw:'1',gf:'23',gu:'2',gr:'5',el:'74',az:'8',edge:'90',onL:'1',frx:0,fry:0}],[.13,{px:-8,py:-8,lean:-8,hp:2,gf:'17',gu:'4',el:'86',frp:0}],[.2,{frx:-4,fry:3}],[.28,{frx:-9,fry:0,px:-9,py:-7,gf:'20',el:'78',onL:'1',gw:'1',az:'8',edge:'90'}],[.36,{flx:0,fly:0}],[.42,{flx:-3,fly:2}],[.48,{flx:-5,fly:0,frx:-9}],[.6,{...Z,px:-5,frx:-5,flx:-5,az:0,edge:0,onL:0,gw:0}]]};
const lockPose=g=>({...g,px:9,py:-12,yaw:34,tw:2,lean:17,hy:14,hp:-4,frp:22,frx:g.frx-6,flx:g.flx+10,gw:1,gf:27,gu:3,gr:6,el:72,az:6,edge:90,onL:1,onR:1,hL:min(g.hL,-16)});
// ── 쓰러짐: 비틀거리다 한쪽 무릎을 꿇고, 무기에 기대 고개를 떨궈요 ──
function koKeys(g,W,B){const st=W.wy>0,K=d=>''+(B.thigh+2.2-B.hip+d),end=st?{gw:'0',ga:'1',wx:'4',wy:''+W.wy,wz:'11',el:'90',az:'0',edge:'0',hR:''+(45-W.wy),onR:'1',onL:'0',lf:'9',lu:'-33',lr:'5'}:{gf:'20',gu:'-25',gr:'3',el:'-14',az:'14',onL:'0',lf:'15',lu:'-30',lr:'8'};
 return[[0,{...Z,az:0,edge:0,gw:0,ga:0,hR:0,onL:0,lf:0,lu:0,lr:0,roll:0,pl:0}],[.07,{px:-6,py:0,yaw:14,tw:18,lean:-18,hp:0,gu:5,gf:-5}],[.17,{px:-14,py:-3,lean:-25,hp:-26,yaw:20,tw:20,frx:-8,fry:7,frp:10,flp:28,flx:0,fly:0,el:10}],[.3,{px:-24,py:-9,lean:-14,hp:-14,frx:-34,fry:0,frp:0,flp:10}],
  [.5,{px:-26,py:-12,lean:6,hp:10,flx:-6,fly:4,flp:0,yaw:8,tw:6,...(st?{}:{gu:-14})}],[.66,{px:-25,flx:-12,fly:0,frx:-34,frp:14,lean:14,hp:18,py:-16,...(st?{ga:'.7',wy:''+(W.wy+4),wx:'2',wz:'12',el:'82',az:'0',edge:'0',hR:''+(49-W.wy),onL:'0',gw:'0'}:{})}],
  [.86,{px:-24,py:K(-1),pl:0,lean:'20',hp:'26',hr:4,frp:'58',tw:4,yaw:4,...end}],[.96,{py:K(1.5),lean:'16',hp:'20'}],[1.16,{py:K(-.6),lean:'22',hp:'34',hr:6,frx:-34,frp:'60',flx:-12,...end}],[1.3,{px:-24,py:K(-.6),lean:'22',hp:'36',hr:6,yaw:4,tw:4,frx:-34,fry:0,frp:'60',flx:-12,fly:0,flp:0,...end}]]}
// 같은 동작을 r배 빠르게(광폭화) 또는 느리게
export const fast=(m,r)=>({def:{...m.def,cast:m.def.cast&&m.def.cast/r,trail:(m.def.trail||[]).map(q=>q.map(v=>v/r))},hit:m.hit.map(v=>v/r),dur:m.dur/r,dx:m.dx,at:t=>m.at(t*r)});
// ── 패시브의 몸짓 ──
// 여포: 무너질 듯 주저앉았다가 가슴을 열어젖히며 포효해요. 제갈량: 태연히 서서 부채만 부쳐요.
export const FEAT={rage:(g,u)=>{const a=smooth(u/.11)*(1-smooth((u-.11)/.09)),b=smooth((u-.1)/.1),s=sin(u*70)*b*.7,P={...g};P.py+=-19*a+2*b;P.lean+=26*a-17*b+s;P.hp+=30*a-27*b;P.hr+=s;P.yaw+=10*a+8*b;P.tw+=6*b;P.px+=-5*a+2*b;P.gu+=-10*a+6*b;P.gf+=8*b;P.gr+=6*b;P.el+=lerp(0,-64,b);P.az+=20*b;P.lf+=-15*b;P.lu+=lerp(0,14,b);P.lr+=-15*b;P.flx+=13*b;P.frx-=11*b;P.frp+=18*a;return P},
 calm:(g,u)=>{const k=smooth(u/.2),P={...g};P.lean+=(-4+1.5*sin(u*3))*k;P.hp+=-5*k;P.gu+=(5+2.4*sin(u*6.4))*k;P.gf+=(4-2*sin(u*6.4))*k;P.el+=(17*sin(u*6.4))*k;P.yaw+=6*k;return P}};
// 패시브가 걸릴 때 하던 걸음 위에 얹는 짧은 몸짓: [길이, 몸에 더할 값(u초 뒤), 왼손이 갈 자리(어깨에서 앞·위·옆), 맞춰 갈 값]. 왼손은 무기를 놓았다가 다시 쥐어요.
const GEST={
 roar:[.95,u=>({lean:-17+1.3*sin(u*64),hp:-24,py:2,tw:6,gr:6,gu:3}),()=>[-5,16,-25]],// 가슴을 열고 고함
 brace:[.9,()=>({py:-13,lean:15,hp:-10,gf:-3,gu:3})],// 웅크려 버팀
 raise:[1.05,u=>({lean:-9,hp:-15,py:2,gu:18+2*sin(u*15),gf:-5}),()=>[-6,-17,-17],{el:86,ga:0}],// 무기를 높이 들어 우리 편을 북돋움
 point:[1,u=>({lean:8,yaw:-8,hp:-4}),u=>[31,7+3*sin(u*14),3]],// 왼손을 뻗어 가리킴
 aim:[1,u=>({lean:11,yaw:-14,hp:-4,px:3}),()=>[-13,-8,-10],{gf:30,gu:7,gr:3,el:9,az:-3,ga:0}],// 쥔 것을 뻗어 가리킴(한 손 무기)
 think:[1.1,u=>({lean:3,hp:12+3*sin(u*11),hr:5}),()=>[13,6,12]],// 턱을 짚고 헤아림
 laugh:[1.25,u=>({lean:-19+4*sin(u*25),hp:-27+5*sin(u*25+1),py:-3+2.2*sin(u*25),gu:2.5*sin(u*25+.6),frp:8}),()=>[14,-15,6]],// 배를 잡고 크게 웃음
 heart:[1.05,()=>({lean:10,hp:19}),()=>[12,-5,12]],// 가슴에 손을 얹고 고개 숙임
 look:[1.15,u=>({lean:6,hp:-5,hy:40*sin(u*6-.4)}),()=>[15,15,8]],// 손차양을 하고 둘러봄
 snap:[.75,u=>({lean:-6+16*smooth((u-.2)/.12),tw:10-18*smooth((u-.2)/.12)}),u=>{const k=smooth((u-.2)/.1);return[lerp(4,31,k),lerp(17,2,k),lerp(-10,5,k)]}],// 손끝을 튕겨 신호를 보냄
 fan:[1.25,u=>({lean:-10,hp:-10,yaw:6,gf:5+3*sin(u*10+.8),gu:7+3.5*sin(u*10),gr:3*sin(u*10),el:30*sin(u*10),py:1})],// 느긋하게 부채질
 beard:[1.25,u=>({lean:-8,hp:-9,yaw:6}),u=>[14,5-19*smooth((u-.25)/.6),12]],// 수염을 쓸어내림
 veil:[1.3,u=>({lean:-5+2*sin(u*6),side:4*sin(u*6),hp:8,hr:12+4*sin(u*6)}),()=>[4,-20,-14],{gf:-6,gu:11,gr:13,el:126,az:0}],// 한 손을 머리 뒤로 얹고 몸을 살랑임
 beckon:[1.05,u=>({lean:-8,hp:-10}),u=>{const k=max(0,sin(u*14));return[29-9*k,2+7*k,0]}],// 손을 까닥여 부름
};
const gest=(P,q,u)=>{const[,add,hand,to={}]=GEST[q.k],o=min(.26,q.T*.4),w=smooth(u/min(.16,q.T*.3))*(1-smooth((u-q.T+o)/o)),d=add(u);for(const k in d)P[k]+=d[k]*w;for(const k in to)P[k]+=near(to[k]-P[k])*w;if(hand){const[f,h,r]=hand(u);P.onL*=1-w;P.lf=lerp(P.lf,f,w);P.lu=lerp(P.lu,h,w);P.lr=lerp(P.lr,r,w)}};
// ── 걸음 ──────────────────────────────────────────────────
const run01=(u,a=.2,b=.26)=>{u=clamp(u);const v=1/(1-a/2-b/2);return u<a?v*u*u/(2*a):u<1-b?v*(u-a/2):1-v*(1-u)*(1-u)/(2*b)};// 속도가 사다리꼴로 오르고 내려요
export function stride(g,D,dy,T,style){ // 발마다 [뗄 때, 딛을 때, 어디서, 어디로, 높이, 도착 각도]
 const fx={r:g.frx,l:g.flx},yb=t=>dy*smooth(t/T),xb=t=>style=='hop'?D*smooth(clamp((t/T-.2)/.6)):style=='shuf'?D*smooth(clamp((t/T-.05)/.85)):D*run01(t/T),F={r:[],l:[]},put=(f,a,b,x,h,last)=>{const p=F[f].at(-1);F[f].push({a,b,x0:p?p.x1:fx[f],x1:x,y0:p?p.y1:0,y1:last?dy:yb(b),h,last})};let n=0,tau=T;
 if(style=='shuf'){const A=D>=0?['l','r']:['r','l'];put(A[0],.03*T,.5*T,D+fx[A[0]],4,1);put(A[1],.46*T,.95*T,D+fx[A[1]],4,1)}
 else if(style=='hop'){put('l',.16*T,.8*T,D+fx.l,10,1);put('r',.24*T,.68*T,D+fx.r,8,1)}
 else{const L=style=='walk'?25:58;n=max(style=='walk'?3:2,round(abs(D)/L));tau=T/n;const sw=tau*(style=='walk'?.9:1.36),st=2*tau-sw;for(let k=1;k<=n;k++){const f=(n-k)%2?'r':'l',b=k*tau*.985,a=max(.01,b-sw),last=k>n-2;put(f,a,b,last?D+fx[f]:xb(b+st/2)+(style=='walk'?1:3),style=='walk'?5:k==n?7:15,last)}}
 return{F,xb,yb,n,tau,T,D,dy,style}}
function foot(L,g0,t,ang,S){let x=g0,y=0,h=0,p=0,a=ang;for(const s of L){if(t<s.a){const w=s.a-t;if(S.style!='shuf'&&S.style!='hop'&&w<.12&&s!==L[0]||s===L[0]&&w<.06)p=max(p,(S.style=='walk'?22:44)*(1-w/(s===L[0]?.06:.12)));break}
  if(t<s.b){const u=(t-s.a)/(s.b-s.a),e=smooth(u);x=lerp(s.x0,s.x1,e*.75+u*.25);y=lerp(s.y0,s.y1,e);const run=S.style=='run';h=s.h*(run&&!s.last?sin(PI*Math.pow(u,.72)):sin(PI*u));p=S.style=='shuf'||S.style=='hop'?10*sin(PI*u):lerp(run?52:26,-13,smooth(u*1.12))*(s.last?.7:1);a=s.last?lerp(run?14:ang*.6,ang,smooth(u*1.5-.5)):14;return{x,y,h,p,a}}
  x=s.x1;y=s.y1;h=0;p=t-s.b<.07&&S.style!='shuf'&&S.style!='hop'?-13*(1-(t-s.b)/.07)*(s.last?.7:1):0;a=s.last?ang:14}
 return{x,y,h,p,a}}
function stridePose(g,carry,S,t){const{T,tau,style,D}=S,p={...g},run=style=='run',walk=style=='walk',am=(run||walk)?smooth(t/.18)*smooth((T-t)/.2):0,ph=t/tau,yb=S.yb(t);
 if(am){const c=carry||{};for(const k in c)p[k]=ANG[k]?g[k]+near(c[k]-g[k])*am:lerp(g[k],c[k],am)}
 const side=sin(PI*(ph-(run?.35:.5)))*(S.n%2?1:-1);p.px=S.xb(t);
 if(run){p.py+=am*(1.5-3.6*cos(2*PI*(ph-.32)));p.lean=lerp(p.lean,17,am);p.yaw=lerp(p.yaw,30,am)+side*5*am;p.tw=lerp(p.tw,4,am)-side*9*am;p.roll=side*2*am;p.hp=lerp(p.hp,-9,am);p.gu+=am*1.6*cos(2*PI*(ph-.45));p.lf+=side*9*am;p.lu+=abs(side)*4*am}
 else if(walk){p.py+=am*(1.1*cos(2*PI*(ph-.5))-1);p.lean=lerp(p.lean,4,am);p.yaw=lerp(p.yaw,40,am)+side*3*am;p.tw-=side*4*am;p.gu+=am*.7*cos(2*PI*(ph-.6))}
 else if(style=='hop'){const u=t/T;p.py+=u<.2?-8*sin(PI*u/.4):u<.7?lerp(-8,-8,1)+18*sin(PI*(u-.2)/.5):-8*(1-smooth((u-.7)/.3));p.lean+=9*sin(PI*clamp(u*1.05));p.gu-=3*sin(PI*u);p.hp-=4*sin(PI*u)}
 else{const u=t/T,f=D>=0?1:-1;p.py-=4*sin(PI*u);p.lean+=f*4*sin(PI*u);p.gu+=1.2*sin(2*PI*u)}
 for(const f of['r','l']){const q=foot(S.F[f],f=='r'?g.frx:g.flx,t,f=='r'?g.fra:g.fla,S);p['f'+f+'x']=q.x;p['f'+f+'y']=q.h+(q.y-yb);p['f'+f+'p']=q.p;p['f'+f+'a']=q.a;S['h'+f]=q.h}
 return p}

// ── 발자취를 따라 걷고 뛰기 ──
// 서버가 남긴 자리(K=[[시각,x,y],…])를 부드러운 곡선으로 잇고, 빠르기에 맞춰 언제 어느 발을 어디에 디딜지 미리 정해요.
// 뒷걸음·옆걸음·달리기가 한 식에서 나와요. 디딘 발은 다음에 뗄 때까지 그 자리에 있어요.
export function track(g,K,dir){const n=K.length,T=K[n-1][0],m=K.map((_,i)=>{const a=K[max(0,i-1)],b=K[min(n-1,i+1)],h=b[0]-a[0]||1;return i==0||i==n-1?[0,0]:[(b[1]-a[1])/h,(b[2]-a[2])/h]});
 if(n>2){for(const[i,j]of[[0,1],[n-1,n-2]]){const h=abs(K[j][0]-K[i][0])||1;m[i]=[(K[max(i,j)][1]-K[min(i,j)][1])/h*.6,(K[max(i,j)][2]-K[min(i,j)][2])/h*.6]}}
 const at=t=>{t=clamp(t,0,T);let i=0;while(i<n-2&&t>K[i+1][0])i++;const h=K[i+1][0]-K[i][0]||1,s=(t-K[i][0])/h,a=s*s,b=a*s,q=c=>(2*b-3*a+1)*K[i][c]+(b-2*a+s)*h*m[i][c-1]+(3*a-2*b)*K[i+1][c]+(b-a)*h*m[i+1][c-1];return[q(1),q(2)]};
 const x0=K[0][1],y0=K[0][2],xb=t=>(at(t)[0]-x0)*dir,yb=t=>y0-at(t)[1],V=t=>{const a=clamp(t-.05,0,T),b=clamp(t+.05,0,T),p=at(a),q=at(b),h=b-a||1;return[(q[0]-p[0])*dir/h,(q[1]-p[1])*1.6/h]},sp=t=>hypot(...V(t)),RUN=v=>smooth((v-150)/90);
 const F={r:[],l:[]},L=[],P={r:[g.frx,0],l:[g.flx,0]};let t=0,last=null,idle=true;
 for(let k=0;k<400&&t<T;k++){const v=sp(t+.1),r=RUN(v),bx=xb(t),by=yb(t),er=f=>hypot(P[f][0]-bx-g['f'+f+'x'],(P[f][1]-by)*1.6);if(v<16&&max(er('r'),er('l'))<6){t+=.04;idle=true;last=null;continue}
  const tau=clamp(lerp(15,60,smooth((v-20)/280))/max(v,45),.185,.34),sw=tau*lerp(.92,1.36,r),st=2*tau-sw,[vx]=V(t+.1);let f=last?(last=='r'?'l':'r'):er('r')-er('l')>5?'r':er('l')-er('r')>5?'l':vx>=0?'r':'l';
  const b=min(t+(idle?max(tau,sw*.8):tau),T+.12),a=max(P[f][2]??0,b-sw,idle?t:0),q=min(T,b+st/2),x=xb(q)+g['f'+f+'x']*(1-r)+3*r,y=yb(q);F[f].push({a,b,x0:P[f][0],y0:P[f][1],x1:x,y1:y,r,h:lerp(3.5+min(3,v/40),15,r)});P[f]=[x,y,b];L.push([b,f=='r'?1:-1]);last=f;t=b;idle=false}
 // 걸음 박자: 디딘 때마다 1씩 늘어요.
 const ph=t=>{let i=0;while(i<L.length&&L[i][0]<=t)i++;const a=i?L[i-1][0]:0,b=i<L.length?L[i][0]:a+.25;return[i+clamp((t-a)/(b-a)),(i<L.length?L[i][1]:-(L[i-1]?.[1]??1))*(i%2?1:-1)]};
 return{T,xb,yb,V,F,ph,track:1,RUN,dir}}
function plant(L,g0,t,ang){let x=g0,y=0,h=0,p=0,a=ang;for(const s of L){if(t<s.a){const w=s.a-t;if(w<.11)p=lerp(10,44,s.r)*(1-w/.11);break}
  if(t<s.b){const u=(t-s.a)/(s.b-s.a),e=smooth(u);x=lerp(s.x0,s.x1,e*.75+u*.25);y=lerp(s.y0,s.y1,e);h=s.h*(s.r>.5?sin(PI*Math.pow(u,.72)):sin(PI*u));p=lerp(10*sin(PI*u),lerp(52,-13,smooth(u*1.12)),s.r);a=lerp(ang,14,s.r);return{x,y,h,p,a}}
  x=s.x1;y=s.y1;p=t-s.b<.07?-13*(1-(t-s.b)/.07)*s.r:0;a=lerp(ang,14,s.r)}return{x,y,h,p,a}}
function trackPose(g,carry,S,t){const p={...g},[vx,vy]=S.V(t),v=hypot(vx,vy),R=S.RUN(v),W=smooth((v-12)/60)*(1-R),fw=v>1?vx/max(v,40):0,[k,sg]=S.ph(t),yb=S.yb(t),c=carry||{},ax=clamp((S.V(t+.06)[0]-S.V(t-.06)[0])/.12,-1400,1400);
 if(R>0)for(const q in c)p[q]=ANG[q]?g[q]+near(c[q]-g[q])*R:lerp(g[q],c[q],R);const side=sin(PI*(k-(R>.5?.35:.5)))*sg;p.px=S.xb(t);
 p.py+=R*(1.5-3.6*cos(2*PI*(k-.32)))+W*(1.1*cos(2*PI*(k-.5))-1.6);p.lean=lerp(p.lean,17,R)+W*fw*5+ax*.006*(1-R*.5);p.yaw=lerp(p.yaw,30,R)+side*(5*R+3*W);p.tw=lerp(p.tw,4,R)-side*(9*R+4*W);p.roll=side*2*(R+W*.6);p.hp=lerp(p.hp,-9,R);p.gu+=R*1.6*cos(2*PI*(k-.45))+W*.8*cos(2*PI*(k-.6));p.lf+=side*9*R;p.lu+=abs(side)*4*R;
 for(const f of['r','l']){const q=plant(S.F[f],g['f'+f+'x'],t,g['f'+f+'a']);p['f'+f+'x']=q.x;p['f'+f+'y']=q.h+(q.y-yb);p['f'+f+'p']=q.p;p['f'+f+'a']=q.a}return p}

// ── 거리 맞추기: 상대가 조금 멀거나 가까우면 발을 떼어 더 내딛고, 치고 나서 제자리로 돌아와요 ──
// 돌려주는 값: [몸, 앞발, 뒷발]이 옮겨 간 거리, 발을 든 높이 둘, 몸이 옮겨 간 비율. keep 은 치고 나서도 돌아오지 않고 남는 거리예요
export function warpK(w,u,D){const a=max(0,w.h-w.lead),L=max(.08,w.h-a),b=w.h+.14,R=max(.2,min(.5,D-b-.02)),k=(s,e)=>smooth((u-a-s*L)/((e-s)*L)),r=(s,e)=>1-smooth((u-b-s*R)/((e-s)*R)),up=(s,e,q)=>{const v=q?(u-b-s*R)/((e-s)*R):(u-a-s*L)/((e-s)*L);return v>0&&v<1?sin(PI*v):0},f=w.e>=0,j=smooth((abs(w.e)-44)/40);// 멀리 내디딜수록 두 발이 함께 떠서 뛰어들어요
 const A=[.03*j,.82+.1*j],B=[.42-.3*j,1-.1*j],C=[.4-.34*j,1.08-.1*j],E=[.12*j,.6+.3*j],s=w.keep||0,back=abs(w.e-s)/max(1,abs(w.e)),go=(k,r)=>w.e*k*r+s*(1-r),lead=go(k(...A),r(...B)),trail=go(k(...C),r(...E)),hl=up(...A)+up(...B,1)*back,ht=up(...C)+up(...E,1)*back,K=k(.06,.98),Q=r(.12,.9);return[go(K,Q),f?lead:trail,f?trail:lead,f?hl:ht,f?ht:hl,K*Q]}
function warp(p,w,u,D){const[b,l,r,hl,hr,k]=warpK(w,u,D),H=min(7,abs(w.e)*.22);p.px+=b;p.flx+=l;p.frx+=r;if(p.fly<H)p.fly=max(p.fly,H*hl);if(p.fry<H)p.fry=max(p.fry,H*hr);p.py-=abs(w.e)*.07*sin(PI*k)}
const TURN=.13;// 돌아서는 시간
const SOFT={hit_cut:.27,hit_thrust:.32,hit_up:.42,hit_slam:.5,hit_heavy:.62,hit_brace:.55,hit_whirl:1.27,parry:.26};
let seed=0;
export class Actor{
 // q: 동작 묶음(styles.js), code: 장수
 constructor(def,atlas,q,{code=q.o||'',dir=1,x=0,y=0,lod=1}={}){this.p=new Puppet(def,atlas,lod);const w=def.weapon,ax=w.axis,U=def.H/100,l=hypot(ax[2]-ax[0],ax[3]-ax[1]),butt=-((w.grip-ax[1])/(ax[3]-ax[1]))*l/U;this.wy=w.kind=='fan'?0:max(20,-butt-1.5);this.k=build(q,[butt,butt+l/U],this.wy,code);this.code=code;this.q=q;this.own=q.o||'';this.sigT=CAST[q.s];this.g={...STAND,...this.k.guard};this.dir=dir;this.ph=(seed++*2.37)%7;this.tl=[{t0:-1e9,dur:0,x,y,x1:x,y1:y,dir}];
  this.m={};for(const[k,d]of Object.entries(REACT))this.m['hit_'+k]=new Move(this.g,{...d,keys:rel(this.g,d.keys),lead:0});
  for(const k in EV)this.m['ev_'+k]=new Move(this.g,{...EV[k],keys:rel(this.g,EV[k].keys),lead:0});this.m.parry=new Move(this.g,{...PARRY,keys:rel(this.g,PARRY.keys),lead:0});this.m.ko=new Move(this.g,{keys:rel(this.g,koKeys(this.g,{wy:this.wy},this.p.B)),lead:0,hold:1});for(const k in this.k.moves)this.m[k]=this.k.moves[k]}
 end(){const c=this.tl.at(-1);return{x:c.x1,y:c.y1,t:c.t0+c.dur}}
 at(t){let i=this.tl.length-1;while(i>0&&this.tl[i].t0>t)i--;return i}
 add(c){while(this.tl.length>1&&this.tl.at(-1).t0>=c.t0)this.tl.pop();const e=this.posAt(c.t0);this.tl.push({x:e.x,y:e.y,x1:e.x,y1:e.y,fade:.1,dir:this.tl.at(-1).dir,...c});return this.tl.at(-1)}
 dirAt(t){return this.tl[this.at(t)].dir}
 // 이 동작을 끊고 다음 동작으로 넘어가도 어색하지 않은 가장 이른 때
 free(){const c=this.tl.at(-1),m=c.move;if(!c.dur)return c.t0;if(c.pose||m?.def.hold)return c.t0+c.dur;if(!m)return c.t0+c.dur;const h=m.hit?.at(-1)??m.def.cast,s=(c.kind.startsWith('ev_')?.36:SOFT[c.kind])??(h!==undefined?h+(c.kind=='sig'?.42:.2):c.dur);return c.t0+min(c.dur,s-(c.off||0))}
 // 동작 하나: 끝나면 dx만큼 나아간 자리에서 다시 겨눠요.
 // off: 앞부분을 건너뛰고 중간부터, reach: 맞는 순간 몸이 있어야 할 거리(모자라거나 남는 만큼 발을 떼어 맞춰요)
 play(name,t0,o={}){const m=this.m[name],off=o.off||0,e=this.posAt(t0),d=o.dir??this.dirAt(t0),x=e.x-(off?m.at(off).px-this.g.px:0)*d,c=this.add({kind:name,move:m,t0,dur:m.dur-off,x,x1:x+(m.dx||0)*d,...o,dir:d});if(o.aim!==undefined){const h=o.h??m.hit.at(-1),E0=(o.aim-c.x)*d-o.R,E=E0<0?min(0,E0+26):E0;c.want=E;c.warp={e:clamp(E,-(o.max||62),o.max||62),h,lead:o.lead||.3}}return c}
 // 걸음: 거리에 따라 디딤발·뜀·뒷걸음을 고르고 시간을 정해요. by를 주면 그때 도착해요.
 go(x,y,t0,o={}){const e=this.posAt(t0),dir=o.dir??this.dirAt(t0),D=(x-e.x)*dir,dy=e.y-y,far=max(abs(D),abs(dy)*1.6),style=o.style||(D<-40?'hop':far<=36?'shuf':this.k.walk||o.walk?'walk':'run'),T=o.T||this.pace(D,dy,style);return this.add({kind:style,S:stride(this.g,D,dy,T,style),t0,dur:T,x1:x,y1:y,...o,dir})}
 // 발자취를 따라가요: K=[[시각,x,y],…](전투 시간)
 follow(K,o={}){const t0=K[0][0],e=this.posAt(t0),dir=o.dir??this.dirAt(t0),k=K.map(q=>[q[0]-t0,q[1],q[2]]);k[0]=[0,e.x,e.y];const S=track(this.g,k,dir);return this.add({kind:'track',S,t0,dur:S.T,x1:k.at(-1)[1],y1:k.at(-1)[2],...o,dir})}
 // 피하기
 dodge(kind,t0,o={}){const D=o.D||64,m=kind=='back'?new Move(this.g,{...evBack(D,o.T||.42),keys:rel(this.g,evBack(D,o.T||.42).keys),lead:0}):this.m[kind=='duck'?'ev_duck':'ev_slip'],e=this.posAt(t0),d=o.dir??this.dirAt(t0);return this.add({kind:'ev_'+kind,move:m,t0,dur:m.dur,x:e.x,x1:e.x+m.dx*d,y:e.y,fade:.05,...(o.dy?{y1:e.y+o.dy,ys:[.03,.3]}:{}),dir:d})}
 pace(D,dy,style){const far=max(abs(D),abs(dy)*1.6);return style=='shuf'?.26+far/150:style=='hop'?.44+abs(D)/500:style=='walk'?far/112+.2:far/235+.24}
 clip(c,t){const u=t-c.t0+(c.off||0);if(c.pose)return c.pose(u,this);
  if(c.S&&u<=c.dur)return(c.S.track?trackPose:stridePose)(this.g,this.k.carry,c.S,max(0,u));
  if(c.move){const D=c.dur+(c.off||0);if(u<=D||c.move.def.hold){const p=c.move.at(min(u,D));if(c.warp)warp(p,c.warp,u,D);if(u>D){const b=sin((u-D)*2.1);p.lean+=b*1.2;p.hp+=b*1.6;p.gu+=b*.5*(1-p.ga)}return p}}
  return breathe({...this.g},t+this.ph,1)}
 // 몸짓 얹기: 치거나 맞거나 피하지 않는 첫 틈(wait초 안, 가장 짧아도 .4초)에 놓아요. 시간표가 다 짜인 뒤에 불러요. 돌려주는 값은 놓은 때
 gesture(k,t,wait=1.6){const D=GEST[k][0],B=this.tl.flatMap((c,i)=>c.S||!c.dur?[]:[[c.t0,min(this.tl[i+1]?.t0??1e9,c.pose||c.move.def.hold?1e9:c.t0+c.dur)]]);let b=[0,0];for(const s of[t,...B.map(q=>q[1])]){if(s<t||s>t+wait||B.some(q=>q[0]<=s&&s<q[1]))continue;const l=min(D,...B.filter(q=>q[0]>=s).map(q=>q[0]-s));if(l>b[1]+.01)b=[s,l];if(l>=D*.7)break}if(b[1]<.4)return;(this.ge||=[]).push({k,t:b[0],T:b[1]});return b[0]}
 // t 시각의 포즈와 자리. 앞 동작의 끝과 부드럽게 섞어요.
 sample(t){const i=this.at(t),c=this.tl[i],done=t-c.t0>=c.dur&&!c.pose&&!c.move?.def.hold,x=done?c.x1:c.x,y=done?c.y1:c.y;let P=this.clip(c,t);
  // 동작이 끝난 뒤 숨쉬는 자세로 천천히 넘어가요.
  if(done&&c.dur&&t-c.t0-c.dur<.25){const d=c.dir;const q=c.S?(c.S.track?trackPose:stridePose)(this.g,this.k.carry,c.S,c.dur):c.move.at(c.dur+(c.off||0));shift(q,-(c.x1-c.x)*d+(c.warp?.keep||0));if(c.S)q.fry=q.fly=0;P=mixPose(q,P,smooth((t-c.t0-c.dur)/.25))}
  let turn=1,dir=c.dir;const b0=this.tl[i-1];if(i&&b0.dir!==c.dir&&t-c.t0<TURN){const q=(t-c.t0)/TURN;turn=q<.5?1-q*1.5:.25+(q-.5)*1.5;if(q<.5){P=this.over(this.clip(b0,t),t);dir=b0.dir;const p=this.posAt(c.t0-1e-4),bx=t-b0.t0>=b0.dur&&!b0.pose&&!b0.move?.def.hold?b0.x1:b0.x;return{P:shift(P,(bx-p.x)*dir),x:p.x,y:p.y,c,dir,turn}}}
  else if(i&&t-c.t0<c.fade){const b=b0,bd=t-b.t0>=b.dur&&!b.pose&&!b.move?.def.hold,bx=bd?b.x1:b.x;P=mixPose(shift(this.clip(b,t),(bx-x)*c.dir),{...P},smooth((t-c.t0)/c.fade),1)}
  if(i&&b0.dir===c.dir&&t-c.t0<.26&&!c.cut)this.feet(P,c,x,t);
  let yy=y;if(c.S&&!done)yy=y-c.S.yb(clamp(t-c.t0,0,c.dur));else if(c.ys&&!done){const u=t-c.t0+(c.off||0),[a,b]=c.ys,q=(s,e)=>smooth((u-a-(b-a)*s)/((b-a)*(e-s))),D=c.y1-c.y,B=q(.1,.95),f1=q(0,.72),f2=q(.32,1.1),up=v=>v>0&&v<1?4*sin(PI*v):0;yy=y+D*B;if(!c.air){P.fly+=(B-f1)*D+up(f1);P.fry+=(B-f2)*D+up(f2)}}
  this.over(P,t);if(this.idle&&done)this.idle(P,t);
  return{P,x,y:yy,c,dir,turn}}
 // 어떤 동작에든 얹히는 것: 움찔과 몸짓
 over(P,t){for(const f of this.fl||[]){const u=t-f.t;if(u>=0&&u<.4){const e=Math.exp(-u*9)*sin(min(1,u*22)*PI/2)*f.a;P.lean-=10*e;P.tw+=8*e;P.hp-=9*e;P.px-=5*e;P.gu+=3*e;P.py-=3*e}}
  for(const q of this.ge||[]){const u=t-q.t;if(u>0&&u<q.T)gest(P,q,u)}return P}
 // 동작이 바뀔 때 발은 섞지 않아요. 딛고 있던 자리에 그대로 두거나, 멀면 들어서 옮겨 디뎌요.
 feet(P,c,x,t){const F=c.feet||(c.feet=(()=>{const a=this.sample(c.t0-1e-4),q=this.clip(c,c.t0+.12),o={};for(const f of['fr','fl']){const w=a.x+a.P[f+'x']*a.dir,d=abs((w-c.x)*c.dir-q[f+'x']);o[f]={w,y:a.P[f+'y']+(c.y-a.y),p:a.P[f+'p'],a:a.P[f+'a'],z:a.P[f+'z'],T:clamp(d/120,c.fade,.24),h:d<2.5?0:min(8,2+d*.2)}}return o})());
  for(const f of['fr','fl']){const o=F[f],u=(t-c.t0)/o.T;if(u>=1)continue;const e=smooth(u),m=(k,v)=>{P[f+k]=lerp(v,P[f+k],e)};m('x',(o.w-x)*c.dir);m('y',o.y);m('p',o.p);m('z',o.z);P[f+'a']=o.a+near(P[f+'a']-o.a)*e;P[f+'y']+=o.h*sin(PI*u)}}
 // t 시각에 몸이 실제로 있는 자리(겨눔 자세 기준 뿌리 위치)
 posAt(t){const c=this.tl[this.at(t)],u=t-c.t0,o=c.off||0;if(u>=c.dur&&!c.move?.def.hold||c.pose)return{x:c.x1,y:c.y1};if(c.S)return{x:c.x+c.S.xb(clamp(u,0,c.dur))*c.dir,y:c.y-c.S.yb(clamp(u,0,c.dur))};const v=min(u,c.dur)+o;return{x:c.x+(c.move.at(v).px-this.g.px+(c.warp?warpK(c.warp,v,c.dur+o)[0]:0))*c.dir,y:c.ys?c.y+(c.y1-c.y)*smooth((v-c.ys[0]-(c.ys[1]-c.ys[0])*.1)/((c.ys[1]-c.ys[0])*.85)):c.y}}
 // 하던 동작을 끊고 그 자리에서 반응해요.
 react(kind,t,o={}){const m=this.m[kind],p=this.posAt(t),d=o.dir??this.dirAt(t);return this.add({kind,move:m,t0:t,dur:m.dur,x1:p.x+(m.dx||0)*d,fade:.06,...o,dir:d})}
 // 맞는 순간 둘만 잠깐 멈췄다가 따라잡아요(화면 전체는 멈추지 않아요).
 stop(t,d=.055){(this.st||(this.st=[])).push([t,d])}
 local(t){for(const[a,d]of this.st||[]){const u=t-a;if(u>=0&&u<d*3.4)return a+(u<d?u*.12:lerp(d*.12,d*3.4,(u-d)/(d*2.4)))}return t}
 flinch(t,a=1){(this.fl||(this.fl=[])).push({t,a})}
 // 화면에 그릴 준비: 천을 dt만큼 움직여요. 몸이 실제로 움직인 만큼 옷이 뒤로 날려요.
 step(t0,dt){const t=this.local(t0),s=this.sample(t),d=this.dir=s.dir;s.t=t;if(this.lx!==undefined&&dt>0){this.carryCloth((s.x-this.lx)*d)}this.lx=s.x;this.ly=s.y;this.J=this.p.pose(s.P,dt);this.s=s;return s}
 carryCloth(v){if(!v)return;const p=this.p,mv=a=>{a[0]-=v};if(p.cape){p.cape.p.forEach(mv);p.cape.q.forEach(mv)}for(const r of Object.values(p.ropes))if(r.p){r.p.forEach(mv);r.q.forEach(mv)}for(const T of Object.values(p.tubes))if(T.o.on=='skirt'&&T.p){T.p.forEach(r=>r.forEach(mv));T.q.forEach(r=>r.forEach(mv))}if(p.J0)p.J0=null}
}
// 무기 끝이 맞는 순간 몸에서 얼마나 떨어져 있는지: 거리를 맞춰 서는 데 써요.
export function reach(A,name,i=0){const m=A.m[name],t=m.hit[i]??m.def.cast,J=A.p.constructor&&solveAt(A,m.at(t)),b=A.k.blade,at=s=>J.W.o[0]+J.W.d[0]*s;return m.def.thrust?at(b[1])-7:at((b[0]*.35+b[1]*.65))}
import {solve} from './rig.js';const solveAt=(A,P)=>solve(P,A.p.B,A.p.ends);
export {lockPose};
