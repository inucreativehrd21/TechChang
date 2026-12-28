// 동작 = 시간표에 적은 키 포즈. 채널마다 따로 이어서 힘을 모으고(느리게) 터뜨리고(빠르게) 거두어요.
import {STAND,clamp,lerp,smooth} from './rig.js';
// 단조 3차 보간: 멈춘 발은 멈춰 있고, 지나가는 키는 속도를 잃지 않아요.
class Curve{constructor(k){this.k=k;const n=k.length;this.m=new Array(n).fill(0);if(n>2){const d=[];for(let i=0;i<n-1;i++)d.push((k[i+1][1]-k[i][1])/(k[i+1][0]-k[i][0]));for(let i=1;i<n-1;i++)if(d[i-1]*d[i]>0){const h0=k[i][0]-k[i-1][0],h1=k[i+1][0]-k[i][0],w1=2*h1+h0,w2=h1+2*h0;this.m[i]=(w1+w2)/(w1/d[i-1]+w2/d[i])}}}
 at(t){const k=this.k,n=k.length;if(t<=k[0][0])return k[0][1];if(t>=k[n-1][0])return k[n-1][1];let i=0;while(t>k[i+1][0])i++;const h=k[i+1][0]-k[i][0],s=(t-k[i][0])/h,a=s*s,b=a*s;return(2*b-3*a+1)*k[i][1]+(b-2*a+s)*h*this.m[i]+(3*a-2*b)*k[i+1][1]+(b-a)*h*this.m[i+1]}}
// 몸은 골반 → 가슴 → 팔 순서로 돌아요. 시선은 먼저, 무기는 마지막이에요.
const LEAD={yaw:.035,px:.02,py:.015,roll:.03,tw:.012,lean:.01,hy:.05,hp:.03,rf:-.02,ru:-.02,rr:-.02,lf:-.03,lu:-.03,lr:-.03};
export class Move{
 constructor(base,def){this.def=def;this.dur=def.keys.at(-1)[0];this.dx=def.dx||0;this.hit=def.hit||[];const c={};for(const[t,p]of def.keys)for(const[k,v]of Object.entries(p))(c[k]||(c[k]=[])).push([t,v]);
  this.base=base;this.c={};for(const k in c){const a=c[k];if(a[0][0]>0)a.unshift([0,base[k]]);this.c[k]=new Curve(a)}}
 at(t){const p={...this.base};for(const k in this.c)p[k]=this.c[k].at(t+(LEAD[k]||0)*(this.def.lead??1));
  // 옮겨 가는 발은 빠를수록 높이 들어요(끌리지 않게).
  for(const f of['fr','fl']){const c=this.c[f+'x'];if(c)p[f+'y']=Math.max(p[f+'y'],Math.min(5,Math.abs(c.at(t+.008)-c.at(t-.008))*2.6))}return p}
}
// 숨과 무게 이동: 멈춘 자세도 살아 있게 해요.
export function breathe(p,t,a=1){const b=sin(t*1.75),s=sin(t*.83+.6);p.py+=(b*.55-.3)*a;p.gu+=b*.7*a;p.lean+=b*.7*a;p.px+=s*1.1*a;p.roll+=s*1*a;p.tw+=sin(t*.83+.1)*1.6*a;p.hp+=sin(t*1.75-.5)*1.1*a;p.el+=sin(t*1.75-.8)*1.2*a;return p}
const sin=Math.sin;

// 자주 쓰는 다리: 앞발(왼발)·뒷발(오른발)
const G0={...STAND,px:0,pz:0};
export const SETS={};
// ── 관우: 언월도. 오른손이 날 쪽, 왼손이 자루 끝 쪽. 어깨 뒤로 세워 든 겨눔 ──
{const g={...G0,py:-5,yaw:50,tw:14,lean:3,hy:24,frx:-19,frz:9,fra:62,flx:16,flz:-7,fla:14,gf:9,gu:-5,gr:10,az:-6,el:114,hR:2,hL:-27};
SETS.guanyu={guard:g,blade:[12,43],carry:{gw:1,gf:-6,gu:-19,gr:17,el:201,az:0,hR:4,hL:-20,onL:0,lf:9,lu:-20,lr:4,edge:0},moves:{
 win:{hold:1,keys:[[0,{px:0,py:-5,yaw:50,tw:14,lean:3,hy:24,hp:0,gf:9,gu:-5,gr:10,az:-6,el:114,hR:2,hL:-27,onR:1,rf:6,ru:-20,rr:0}],[.34,{hL:-14,el:98,gf:12,gu:-8,gr:-4,onR:1}],[.44,{onR:0}],[.62,{px:0,py:-3,yaw:56,tw:4,lean:-3,hp:-7,el:90,az:0,gf:12,gu:-10,gr:-15,hL:-8,rf:14,ru:-1,rr:-11}],[1.15,{rf:15,ru:-23,rr:-10,hp:-5}],[1.45,{rf:18,ru:-8,rr:-6}],[1.7,{rf:14,ru:-1,rr:-11,hp:-8}],[2.3,{px:0,py:-3,yaw:56,tw:4,lean:-4,hy:24,hp:-9,el:90,az:0,gf:12,gu:-10,gr:-15,hL:-8,onR:0,rf:15,ru:-24,rr:-10}]]},
 // 내려베기: 뒤로 젖혔다가 앞발을 디디며 허리로 끌어내려요.
 slash:{hit:[.37],trail:[[.26,.5]],dx:9,keys:[[0,{px:0,py:-5,yaw:50,tw:14,lean:3,roll:0,flx:16,fly:0,flp:0,frx:-19,frp:0,fry:0,gf:9,gu:-5,gr:10,el:114,az:-6,hL:-27}],
  [.17,{px:-5,py:-8,yaw:72,tw:26,lean:-7,roll:3,flx:16,fly:0,gf:-1,gu:9,gr:12,el:150,az:-10,hp:4,flp:0}],
  [.27,{fly:5,flp:-12,flx:24,el:128,gu:14}],[.33,{flx:31,fly:0,flp:-8,frp:12}],
  [.37,{px:15,py:-10,yaw:24,tw:4,lean:13,gf:24,gu:0,gr:2,el:14,az:-4,flp:0}],
  [.45,{px:18,py:-13,yaw:16,tw:-12,lean:22,gf:20,gu:-12,gr:-2,el:-34,az:-8,frp:32}],
  [.62,{px:17,py:-12,yaw:17,tw:-11,lean:19,el:-38,gu:-13,flx:31,frx:-19,frp:28,fry:0}],[.78,{frx:-14,fry:3,frp:18}],
  [.98,{px:9,py:-5,yaw:50,tw:14,lean:3,roll:0,flx:25,fly:0,frx:-10,fry:0,frp:0,gf:9,gu:-5,gr:10,el:114,az:-6,hp:0,hL:-27}]]},
 // 걷어 올리기: 날을 뒤로 떨어뜨려 아래로 크게 돌리고, 뒷발을 내디디며 올려 베요.
 rise:{hit:[.42],trail:[[.28,.58]],dx:9,keys:[[0,{px:0,py:-5,yaw:50,tw:14,lean:3,roll:0,flx:16,flp:0,frx:-19,fry:0,frp:0,fra:62,gf:9,gu:-5,gr:10,el:114,az:-6,edge:0}],
  [.18,{px:-4,py:-12,yaw:74,tw:24,lean:8,gf:2,gu:-10,gr:15,el:196,edge:120,frx:-19,fry:0,frp:0}],
  [.3,{el:270,edge:180,gf:12,gu:-20,gr:14,py:-13,yaw:46,tw:10,frx:-4,fry:6,frp:20,fra:30}],
  [.42,{px:15,py:-7,yaw:20,tw:-2,lean:2,el:368,gf:26,gu:-4,gr:3,frx:27,fry:0,frp:-6,fra:16}],
  [.54,{px:17,py:-4,yaw:18,tw:-10,lean:-7,el:428,gf:16,gu:14,gr:-1,frp:0,flp:22}],
  [.74,{el:440,gu:12,px:16,yaw:20,tw:-6,frx:27,fry:0,flx:16,fly:0,flp:22,fra:16}],
  [.86,{frx:8,fry:4,frp:-4,flx:19,flp:8}],
  [1.08,{px:9,py:-5,yaw:50,tw:14,lean:3,roll:0,flx:25,fly:0,flp:0,frx:-10,fry:0,frp:0,fra:62,gf:9,gu:-5,gr:10,el:474,az:-6,edge:360}]]},
 // 청룡언월: 걸어 나가며 언월도를 두 바퀴 돌려 기세를 모으고, 크게 디뎌 화면을 가르듯 내려 베요. 마지막엔 수염을 쓸어내려요.
 sig:{hit:[1.42],trail:[[.44,1.12],[1.26,1.6]],dx:44,keys:[[0,{px:0,py:-5,yaw:50,tw:14,lean:3,roll:0,hy:24,hp:0,flx:16,fly:0,flp:0,frx:-19,fry:0,frp:0,fra:62,gf:9,gu:-5,gr:10,el:114,az:-6,hR:2,hL:-27,onR:1}],
  [.28,{px:-7,py:-12,yaw:78,tw:24,lean:-4,hp:8,gf:3,gu:3,gr:15,el:138,az:-8,hL:-24,frx:-19,fry:0,frp:0,fra:62}],
  [.46,{px:0,py:-7,yaw:58,tw:8,lean:4,el:70,gf:15,gu:1,gr:15,az:0,hR:6,hL:-7,frx:-6,fry:6,frp:18,fra:40}],
  [.6,{frx:20,fry:0,frp:-6,px:12,el:-60,yaw:44,fra:40}],
  [.76,{px:22,py:-6,el:-222,yaw:40,tw:4,gf:16,gu:0,gr:16,frp:0,flx:16,fly:0,flp:24}],
  [.88,{flx:32,fly:7,flp:14,el:-372,px:30}],
  [1.0,{flx:48,fly:0,flp:-8,px:34,py:-8,el:-500,yaw:54,tw:10,frx:20,fry:0,frp:10,hR:4,hL:-14,fra:44}],
  [1.14,{px:34,py:-4,yaw:78,tw:28,lean:-13,gf:-4,gu:18,gr:13,el:-568,az:-12,hL:-29,flp:0,flx:48,frx:20,fry:0,frp:18}],
  [1.25,{px:37,py:-3,yaw:80,tw:29,lean:-14,el:-576,frx:33,fry:9,frp:18,gu:19,gf:-5,fra:34}],
  [1.35,{px:56,py:-9,yaw:54,tw:16,lean:6,el:-630,gu:17,gf:9,frx:72,fry:5,frp:-16,fra:14}],
  [1.42,{px:70,py:-16,yaw:32,tw:0,lean:20,el:-712,gf:25,gu:0,gr:3,az:-4,frx:92,fry:0,frp:0,hR:4,flp:30}],
  [1.5,{px:75,py:-20,yaw:22,tw:-13,lean:28,el:-752,gf:20,gu:-13,gr:-3,az:-8,flp:48,hp:-10}],
  [1.9,{px:74,py:-19,yaw:23,tw:-12,lean:26,el:-755,gu:-13,gf:20,gr:-3,frx:92,fry:0,flx:48,flp:48,fly:0,hy:18,hp:-8,fra:14,hL:-29}],
  [2.12,{px:64,py:-6,yaw:46,tw:6,lean:4,el:-640,gf:14,gu:-6,gr:0,flp:16,onR:1,flx:50,frx:90}],
  [2.24,{frx:58,fry:5,flp:0,onR:0,rf:12,ru:2,rr:-9,fra:50}],
  [2.4,{px:44,py:-3,yaw:56,tw:4,lean:-3,hp:-7,frx:25,fry:0,frp:0,fra:66,flx:58,fly:0,el:-630,gf:12,gu:-10,gr:-15,hL:-8,az:0,rf:14,ru:-4,rr:-11}],
  [2.75,{rf:15,ru:-22,rr:-10,hp:-5,px:44,py:-3,yaw:56,el:-630,gf:12,gu:-10,gr:-15,onR:0,hL:-8,lean:-3}],
  [2.85,{ru:-24,rf:14,onR:0,hL:-10}],
  [3.1,{px:44,py:-5,yaw:50,tw:14,lean:3,roll:0,hy:24,hp:0,flx:60,fly:0,flp:0,frx:25,fry:0,frp:0,fra:62,gf:9,gu:-5,gr:10,el:-606,az:-6,hR:2,hL:-27,onR:1}]]},
}}}
// ── 장비: 장팔사모. 낮고 넓게 벌려 선 채 창끝을 적에게 겨눠요 ──
{const g={...G0,py:-9,yaw:54,tw:6,lean:9,hy:22,hp:-3,frx:-23,frz:10,fra:58,flx:20,flz:-8,fla:10,gw:1,gf:12,gu:-15,gr:11,az:-3,el:3,hL:3,hR:-27};
SETS.zhangfei={guard:g,blade:[27,52],carry:{gw:1,gf:2,gu:-13,gr:14,el:10,az:-4,hR:-20,hL:6},moves:{
 win:{hold:1,roar:[.55,1.3],keys:[[0,{px:0,py:-9,yaw:54,tw:6,lean:9,hp:-3,gw:1,gf:12,gu:-15,gr:11,el:3,az:-3,hL:3,hR:-27,onL:1,lf:4,lu:-26,lr:-8}],[.2,{onL:0,py:-13,gu:-17,gf:6,el:30}],[.46,{px:0,py:-1,yaw:60,tw:12,lean:-10,hp:-20,gw:.3,gf:4,gu:30,gr:7,el:80,hR:-8,lf:4,lu:-16,lr:-17}],[.7,{py:-6,gu:22,lean:-4}],[.95,{py:0,gu:31,lean:-11,hp:-24}],[1.2,{py:-6,gu:23,lean:-4}],[1.5,{px:0,py:-1,yaw:60,tw:12,lean:-10,hp:-22,gw:.3,gf:4,gu:30,gr:7,el:82,az:-3,hR:-8,hL:3,onL:0,lf:4,lu:-16,lr:-17}]]},
 // 찌르기: 창을 뒤로 당겼다가 앞발로 땅을 차고 온몸으로 밀어 넣어요. 앞손은 자루를 미끄러뜨려요.
 thrust:{hit:[.36],trail:[[.27,.42]],thrust:1,dx:8,keys:[[0,{px:0,py:-9,yaw:54,tw:6,lean:9,flx:20,fly:0,flp:0,frx:-23,fry:0,frp:0,gf:12,gu:-15,gr:11,el:3,hL:3,hR:-27}],
  [.18,{px:-8,py:-13,yaw:74,tw:12,lean:2,gf:-9,gu:-12,gr:13,el:5,hL:22,flx:20,fly:0}],
  [.27,{flx:30,fly:5,flp:-14,gf:-4,hL:20}],[.33,{flx:42,fly:0,flp:-6}],
  [.36,{px:21,py:-14,yaw:24,tw:-6,lean:19,gf:27,gu:-6,gr:4,el:-1,hL:-6,flp:0,frp:30}],
  [.42,{px:24,py:-15,yaw:20,tw:-9,lean:21,gf:30,gu:-6,gr:3,el:-2,hL:-9,frp:38}],
  [.52,{px:23,gf:27,hL:-7,frp:38}],[.68,{px:14,gf:6,gu:-12,gr:10,hL:8,yaw:50,tw:4,lean:10,flx:42,frx:-23,frp:20,fry:0}],
  [.8,{flx:32,fly:3,frx:-18,fry:0,frp:6}],[.92,{px:8,py:-9,yaw:54,tw:6,lean:9,flx:28,fly:0,flp:0,frx:-15,fry:0,frp:0,gf:12,gu:-15,gr:11,el:3,hL:3,hR:-27}]]},
 // 내려찍기: 사모를 머리 위로 크게 넘겨 땅까지 후려쳐요.
 smash:{hit:[.46],trail:[[.34,.56]],dx:10,quake:1,keys:[[0,{px:0,py:-9,yaw:54,tw:6,lean:9,flx:20,fly:0,flp:0,frx:-23,fry:0,frp:0,gw:1,gf:12,gu:-15,gr:11,el:3,az:-3,hL:3,hR:-27}],
  [.2,{px:-6,py:-7,yaw:76,tw:18,lean:-10,gw:.4,gf:6,gu:12,gr:4,el:100,hL:-4,hR:-30,flx:20,fly:0}],
  [.32,{px:0,py:1,yaw:78,tw:20,lean:-15,gf:0,gu:22,gr:4,el:142,flx:30,fly:9,flp:-14}],
  [.42,{flx:46,fly:0,flp:-6,el:70,gu:18,gf:14,lean:4}],
  [.46,{px:24,py:-13,yaw:30,tw:-2,lean:20,gf:25,gu:0,gr:3,el:10,flp:0}],
  [.53,{px:28,py:-20,yaw:22,tw:-10,lean:31,gf:22,gu:-15,gr:0,el:-22,frp:44,hp:-14}],
  [.76,{px:27,py:-19,el:-23,lean:29,frp:42,flx:46,frx:-23,fry:0,gu:-15,yaw:23}],
  [.92,{px:18,py:-11,gw:1,gf:14,gu:-12,gr:9,el:-4,yaw:48,lean:13,frp:10,flx:40,fly:3}],
  [1.08,{px:10,py:-9,yaw:54,tw:6,lean:9,hp:-3,flx:30,fly:0,flp:0,frx:-13,fry:0,frp:0,gw:1,gf:12,gu:-15,gr:11,el:3,az:-3,hL:3,hR:-27}]]},
 // 장판교의 포효: 자루를 땅에 찍어 세우고, 숨을 끝까지 들이마신 뒤 온몸으로 고함을 내질러요.
 sig:{hit:[1.3],roar:[1.3,2.25],plant:.42,dx:0,keys:[[0,{px:0,py:-9,pl:0,yaw:54,tw:6,lean:9,hy:22,hp:-3,flx:20,fly:0,flp:0,frx:-23,fry:0,frp:0,gw:1,gf:12,gu:-15,gr:11,el:3,az:-3,ga:0,wx:-14,wy:74,wz:20,hL:3,hR:-27,onL:1,lf:4,lu:-26,lr:-8}],
  [.24,{px:-4,py:-3,yaw:64,tw:10,lean:-4,gf:-4,gu:8,gr:20,el:88,az:0,hR:0,hL:-10,onL:1,ga:.5,wy:80}],
  [.34,{onL:0,py:0,ga:1,wy:78}],
  [.42,{px:-2,py:-10,wx:-14,wy:62.5,wz:20,el:90,hR:-4,lean:8,hp:4,lf:12,lu:-22,lr:-9}],
  [.56,{py:-8,lean:6}],
  [1.08,{px:-7,py:-1,pl:-4,yaw:60,tw:12,lean:-17,hp:-24,lf:-7,lu:-15,lr:-14,flx:20,fly:0,hR:-4}],
  [1.2,{px:-7,lean:-18,hp:-26,flx:24,fly:7,lf:-9,lu:-14}],
  [1.3,{px:9,py:-13,pl:4,yaw:42,tw:-2,lean:24,hp:-20,flx:34,fly:0,lf:-15,lu:-23,lr:-12,hR:-12}],
  [1.42,{px:11,py:-15,lean:27,hp:-24}],
  [2.2,{px:10,py:-14,pl:4,yaw:42,tw:-2,lean:25,hp:-22,lf:-15,lu:-23,lr:-12,flx:34,fly:0,frx:-23,el:90,ga:1,wx:-14,wy:62.5,hR:-12,onL:0}],
  [2.42,{px:4,py:-8,pl:0,yaw:50,tw:4,lean:8,hp:-4,flx:26,fly:4,ga:.5,wy:70,el:76,hR:-12}],
  [2.7,{px:0,py:-9,pl:0,yaw:54,tw:6,lean:9,hy:22,hp:-3,flx:20,fly:0,flp:0,frx:-23,fry:0,frp:0,gw:1,gf:12,gu:-15,gr:11,el:3,az:-3,ga:0,hL:3,hR:-27,onL:1,lf:4,lu:-26,lr:-8}]]},
}}}
// ── 여포: 방천화극. 극을 어깨에 걸치고 턱을 든 채 내려다봐요 ──
{const g={...G0,py:-2,yaw:46,tw:8,lean:-3,hy:22,hp:-6,frx:-14,frz:8,fra:60,flx:14,flz:-7,fla:16,gf:1,gu:5,gr:12,az:-14,el:152,hR:-22,hL:-44,onL:0,lf:3,lu:-27,lr:-9};
SETS.lubu={guard:g,blade:[20,50],carry:{gw:1,gf:-8,gu:-20,gr:17,el:200,az:0,hR:-2,onL:0,lf:9,lu:-20,lr:2},moves:{
 win:{hold:1,keys:[[0,{px:0,py:-2,yaw:46,tw:8,lean:-3,hp:-6,gf:1,gu:5,gr:12,az:-14,el:152,hR:-22,hL:-44,onL:0,lf:3,lu:-27,lr:-9}],[.18,{py:-6,el:120,gu:2,gf:6}],[.4,{px:3,py:-4,yaw:26,tw:-6,lean:3,hp:-3,gf:30,gu:-1,gr:5,el:0,az:-4,hR:-16}],[1.05,{px:3,py:-4,yaw:27,tw:-5,lean:2,hp:-6,gf:30,gu:-1,gr:5,el:1,hR:-16}],[1.35,{el:100,gf:14,gu:6,yaw:42}],[1.65,{px:0,py:-1,yaw:48,tw:10,lean:-8,hp:-15,gf:1,gu:5,gr:12,az:-14,el:152,hR:-22}],[1.8,{py:0,lean:-9,hp:-17}],[1.95,{py:-2,lean:-7,hp:-14}],[2.1,{py:0,lean:-9,hp:-17}],[2.25,{py:-2,lean:-7}],[2.5,{px:0,py:-1,yaw:48,tw:10,lean:-8,hp:-15,gf:1,gu:5,gr:12,az:-14,el:152,hR:-22,hL:-44,onL:0,lf:3,lu:-27,lr:-9}]]},
 // 휩쓸기: 어깨에서 떨어뜨린 극을 허리째 돌려 가로로 쓸어요.
 sweep:{hit:[.4],trail:[[.26,.56]],flat:1,dx:9,keys:[[0,{px:0,py:-2,yaw:46,tw:8,lean:-3,flx:14,fly:0,flp:0,frx:-14,fry:0,frp:0,fra:60,gf:1,gu:5,gr:12,el:152,az:-14,edge:0,hR:-22,hL:-44,onL:0}],
  [.2,{px:-6,py:-10,yaw:80,tw:30,lean:5,gf:4,gu:-7,gr:14,el:168,az:-28,edge:-70,hR:-6,hL:-30,onL:1,flx:14,fly:0}],
  [.31,{az:-88,el:172,edge:-90,flx:25,fly:5,flp:-10,yaw:60,tw:16}],
  [.36,{flx:36,fly:0,flp:-4}],
  [.4,{px:14,py:-13,yaw:22,tw:-2,lean:14,gf:23,gu:-7,gr:2,az:-172,el:177,flp:0,frp:24}],
  [.5,{px:18,py:-13,yaw:6,tw:-24,lean:15,gf:17,gu:-6,gr:-10,az:-232,el:174,frp:34,edge:-90}],
  [.66,{px:17,az:-242,el:172,yaw:8,tw:-22,frp:32,flx:36,frx:-14,fry:0}],
  [.84,{px:12,py:-6,gf:12,gu:4,gr:6,az:-200,el:140,yaw:36,tw:0,lean:2,frx:-8,fry:3,frp:8,edge:-30,onL:1,hR:-14}],
  [1.04,{px:9,py:-2,yaw:46,tw:8,lean:-3,flx:23,fly:0,frx:-5,fry:0,frp:0,gf:1,gu:5,gr:12,el:28,az:-194,edge:0,hR:-22,hL:-44,onL:0}]]},
 // 쳐올려 베기
 lift:{hit:[.42],trail:[[.3,.58]],dx:9,keys:[[0,{px:0,py:-2,yaw:46,tw:8,lean:-3,flx:14,fly:0,flp:0,frx:-14,fry:0,frp:0,fra:60,gf:1,gu:5,gr:12,el:152,az:-14,edge:0,hR:-22,hL:-44,onL:0}],
  [.2,{px:-6,py:-13,yaw:78,tw:26,lean:9,gf:0,gu:-13,gr:16,el:214,az:-8,edge:150,hR:-4,hL:-30,onL:1}],
  [.31,{el:280,gu:-19,gf:12,frx:-2,fry:6,frp:20,fra:34,edge:180,yaw:50,tw:12}],
  [.42,{px:15,py:-8,yaw:20,tw:-4,lean:4,el:366,gf:26,gu:-5,gr:3,frx:26,fry:0,frp:-6,fra:16}],
  [.54,{px:17,py:-2,yaw:20,tw:-12,lean:-9,el:432,gf:14,gu:17,gr:0,frp:0,flp:26}],
  [.72,{px:16,el:442,gu:16,flp:24,frx:26,flx:14,fly:0,fra:16}],
  [.86,{frx:8,fry:4,flx:18,flp:8,onL:1,hR:-10}],
  [1.06,{px:9,py:-2,yaw:46,tw:8,lean:-3,flx:23,fly:0,flp:0,frx:-5,fry:0,frp:0,fra:60,gf:1,gu:5,gr:12,el:512,az:-14,edge:360,hR:-22,hL:-44,onL:0}]]},
 // 방천무쌍: 휩쓸고, 그 힘으로 한 바퀴 돌아 다시 쓸고, 뛰어올라 내리찍어요.
 sig:{hit:[.44,.86,1.62],trail:[[.3,.98],[1.46,1.74]],flat:1,flatUntil:1.1,dx:52,quake:1,keys:[[0,{px:0,py:-2,yaw:46,tw:8,lean:-3,hy:22,hp:-6,flx:14,fly:0,flp:0,frx:-14,fry:0,frp:0,fra:60,fla:16,gf:1,gu:5,gr:12,el:152,az:-14,edge:0,hR:-22,hL:-44,onL:0}],
  [.24,{px:-8,py:-14,yaw:84,tw:32,lean:8,hp:4,gf:4,gu:-8,gr:14,el:170,az:-30,edge:-80,hR:-4,hL:-30,onL:1,flx:14,fly:0}],
  [.35,{az:-92,edge:-90,flx:27,fly:5}],[.4,{flx:38,fly:0}],
  [.44,{px:18,py:-14,yaw:20,tw:0,lean:14,gf:24,gu:-7,gr:2,az:-172,el:178,hy:14}],
  [.54,{px:26,yaw:-34,tw:-14,az:-240,py:-12,gf:20,gr:-4,frx:-14,fry:0,frp:30,hy:0,fla:16}],
  [.64,{px:32,yaw:-130,tw:-14,az:-330,frx:12,fry:7,frp:20,hy:-100,fra:-60,fla:-60,lean:10}],
  [.76,{px:38,yaw:-250,tw:-6,az:-440,frx:34,fry:0,frp:0,hy:-240,fra:-200,flx:38,fla:-180}],
  [.86,{px:48,yaw:-334,tw:-2,az:-532,frx:32,flx:50,fly:4,hy:-340,fra:-310,fla:-330,py:-13,lean:13}],
  [.93,{flx:66,fly:0,px:52,yaw:-350,tw:-14,az:-585,gf:18,gr:-8,hy:-344,fla:-345}],
  [1.1,{px:52,py:-14,yaw:-312,tw:-6,az:-566,el:176,edge:-90,gf:16,gu:-4,frp:24,frx:32,fry:0,flx:66,hy:-338,fra:-300,fla:-345}],
  [1.26,{px:50,py:-18,yaw:-288,tw:14,lean:10,az:-540,el:128,edge:0,gf:4,gu:12,gr:10,frp:10,hp:4,hL:-32}],
  [1.38,{px:58,py:14,yaw:-284,tw:22,lean:-13,el:70,gf:-2,gu:22,gr:8,fry:14,frx:42,flx:70,fly:15,frp:34,flp:20,hp:10}],
  [1.48,{px:72,py:20,yaw:-288,tw:22,lean:-15,el:34,az:-540,gu:23,gf:-4,fry:22,frx:56,flx:86,fly:18,frp:40,flp:-10}],
  [1.56,{px:84,py:6,lean:6,el:86,gu:20,gf:12,frx:60,fry:8,flx:100,fly:3,yaw:-314,tw:8,flp:-14}],
  [1.62,{px:88,py:-14,yaw:-330,tw:-4,lean:22,el:166,gf:25,gu:-1,gr:2,frx:62,fry:0,frp:34,flx:104,fly:0,flp:0,hp:-8}],
  [1.7,{px:91,py:-24,yaw:-338,tw:-12,lean:33,el:206,gf:21,gu:-14,gr:-2,frp:52,hp:-18}],
  [2.05,{px:90,py:-23,yaw:-337,tw:-11,lean:31,el:207,gu:-14,gf:21,frp:50,flx:104,frx:62,fry:0,hp:-16,hy:-338,fla:-345,fra:-318}],
  [2.3,{px:74,py:-8,yaw:-326,tw:0,lean:6,el:120,gf:12,gu:4,gr:6,frp:14,flx:92,fly:4,hR:-12,onL:1,edge:0,hp:-4}],
  [2.55,{px:52,py:-2,yaw:-314,tw:8,lean:-3,hy:-338,hp:-6,flx:66,fly:0,flp:0,frx:38,fry:0,frp:0,fra:-300,fla:-344,gf:1,gu:5,gr:12,el:28,az:-554,edge:0,hR:-22,hL:-44,onL:0}]]},
}}}
// 광폭화의 첫 수: 낮게 웅크렸다가 뛰어올라 극을 머리 뒤로 넘기고, 땅을 내리찍은 다음 자루 끝을 쥐고 한 바퀴 돌려 베어요.
// D=나아가는 거리, G=내리찍고 나서 돌려 벨 때까지. 땅을 차는 때 .2, 내리찍는 때 .64
export const pounce=(D,G=.4)=>{const g=SETS.lubu.guard,L=.64,S=L+G,H=58+Math.min(24,Math.abs(D)*.06),at=(k,x)=>D*k+x;
 return{hit:[L,S],trail:[[L-.13,L+.1],[S-.22,S+.14]],dx:D+4,keys:[[0,{px:2,py:0,yaw:54,tw:14,lean:-20,hy:22,hp:-33,gf:9,gu:11,gr:18,el:88,az:6,edge:0,hR:-22,hL:-44,onL:0,lf:-12,lu:-13,lr:-24,flx:27,fly:0,flp:0,flz:-7,fla:16,frx:-25,fry:0,frp:0,frz:8,fra:60}],
  [.15,{px:-5,py:-25,yaw:66,tw:20,lean:27,hp:-14,gf:-4,gu:-13,gr:15,el:208,az:-10,hR:-8,hL:-32,onL:1,flx:22,fly:0,frx:-20,fry:0,frp:8}],[.2,{px:at(.02,0),py:-14,lean:22,el:202,frp:34,flp:12,flx:22,fly:0,frx:-20,fry:0}],
  [.28,{px:at(.2,2),py:H*.6,yaw:74,tw:24,lean:6,hp:-2,gf:-9,gu:3,gr:14,el:172,flx:at(.2,16),fly:H*.6+13,flp:26,frx:at(.2,-26),fry:H*.6-6,frp:62}],
  [.36,{px:at(.4,2),py:H*.92,yaw:80,tw:28,lean:-10,hp:10,gf:-6,gu:18,gr:9,el:146,flx:at(.4,18),fly:H*.92+21,flp:18,frx:at(.4,-24),fry:H*.92+12,frp:66}],
  [.44,{px:at(.6,3),py:H,yaw:82,tw:30,lean:-17,hp:16,gf:-3,gu:25,gr:7,el:130,flx:at(.6,17),fly:H+22,flp:10,frx:at(.6,-20),fry:H+18,frp:58}],
  [.51,{px:at(.76,4),py:H*.9,yaw:78,tw:26,lean:-14,hp:16,gf:0,gu:25,el:122,flx:at(.76,17),fly:H*.9+12,flp:0,frx:at(.76,-20),fry:H*.9+14,frp:46}],
  [.58,{px:at(.9,4),py:H*.5,yaw:58,tw:12,lean:2,hp:6,gf:14,gu:17,gr:5,el:78,flx:at(.9,18),fly:H*.5+2,flp:-8,frx:at(.9,-24),fry:H*.5+8,frp:36}],
  [L,{px:at(1,2),py:-14,yaw:32,tw:-3,lean:23,hp:-6,gf:26,gu:-2,gr:2,el:12,az:-4,flx:D+18,fly:0,flp:0,frx:D-26,fry:0,frp:34}],[L+.07,{px:D+4,py:-25,yaw:22,tw:-13,lean:34,hp:-20,gf:22,gu:-14,gr:-2,el:-25,frp:52,hL:-32,hR:-8,edge:0}],
  ...(G>.46?[[S-.3,{px:D+4,py:-24,yaw:23,tw:-12,lean:32,hp:-18,gf:22,gu:-14,gr:-2,el:-26,az:-4,frp:50,hL:-32,hR:-8,edge:0}]]:[]),
  [S-.24,{py:-21,yaw:32,tw:2,lean:22,hy:22,hp:-10,gf:26,gu:-10,gr:3,el:-14,az:0,edge:-90,flx:D+18,flp:8,fla:14,frx:D-24,fry:0,frz:8,fra:50}],
  [S-.18,{px:D+8,py:-16,yaw:-14,tw:-4,lean:15,hy:6,hp:-6,gf:34,gu:-7,gr:2,el:9,az:-26,hR:-18,hL:-40,frx:D-8,fry:8,frz:24,fra:0,frp:20,flp:16,fla:-20}],
  [S-.12,{px:D+11,yaw:-112,tw:-8,lean:13,hy:-70,gf:38,el:24,az:-118,hR:-22,hL:-44,frx:D+26,fry:12,frz:20,fra:-100,fla:-112}],
  [S-.06,{px:D+9,py:-14,yaw:-226,tw:-8,lean:12,hy:-200,el:-17,az:-236,frx:D+34,fry:10,frz:-18,fra:-215,fla:-226}],
  [S,{px:D+7,py:-14,yaw:-330,tw:-3,lean:15,hy:-336,hp:-8,gf:40,gu:-7,gr:2,el:-3,az:-354,edge:-90,frx:D+2,fry:5,frz:-8,fra:-290,frp:8,fla:-338,flp:6}],
  [S+.07,{px:D+9,py:-16,yaw:-352,tw:-17,lean:17,az:-418,gf:34,gr:-8,el:14,frx:D-15,fry:0,frz:8,fra:-300,frp:26,flp:0,fla:-344}],
  [S+.18,{px:D+9,py:-15,yaw:-351,tw:-17,lean:16,az:-430,el:16,gf:33,gu:-7,gr:-9,frp:26,edge:-90,hy:-338,hR:-22,hL:-44,onL:1}],
  [S+.34,{px:D+6,py:-6,yaw:-326,tw:0,lean:4,el:70,az:-394,gf:14,gu:3,gr:6,frp:8,edge:-30,onL:.4}],
  [S+.5,{px:D+4,py:g.py,yaw:g.yaw-360,tw:g.tw,lean:g.lean,hy:g.hy-360,hp:g.hp,gf:g.gf,gu:g.gu,gr:g.gr,el:g.el,az:g.az-360,edge:0,onL:0,hR:-22,hL:-44,lf:g.lf,lu:g.lu,lr:g.lr,flx:D+18,fly:0,flp:0,flz:-7,fla:-344,frx:D-10,fry:0,frz:8,frp:0,fra:-300}]]}};
// ── 제갈량: 백우선. 곧게 서서 한 손은 등 뒤에, 부채는 가슴 앞에 ──
{const g={...G0,py:-1,yaw:52,tw:4,lean:0,hy:22,hp:0,frx:-7,frz:5,fra:56,flx:7,flz:-4,fla:20,gf:17,gu:-15,gr:4,az:40,el:74,hR:0,onR:1,onL:0,lf:-9,lu:-24,lr:9};
SETS.zhugeliang={guard:g,blade:[14,44],carry:{gf:14,gu:-14,gr:6,el:70,az:40,lf:-9,lu:-24,lr:9},walk:1,moves:{
 win:{hold:1,keys:[[0,{px:0,py:-1,yaw:52,tw:4,lean:0,hp:0,gf:17,gu:-15,gr:4,az:40,el:74}],[.5,{hp:-5,lean:-2,az:24,el:62,gf:18,gu:-13}],[.9,{az:62,el:74,gf:16,gu:-14}],[1.3,{az:24,el:62,gf:18}],[1.7,{az:62,el:74,gf:16}],[2.1,{az:26,el:64,gf:18}],[2.6,{px:0,py:-1,yaw:52,tw:4,lean:-2,hp:-5,gf:17,gu:-14,gr:4,az:44,el:74}]]},
 // 바람 가르기: 부채를 어깨 뒤로 넘겼다가 소매째 펼쳐 바람 칼을 날려요.
 gust:{hit:[.46],cast:.42,trail:[[.32,.54]],dx:0,keys:[[0,{px:0,py:-1,yaw:52,tw:4,lean:0,hp:0,flx:7,fly:0,flp:0,frx:-7,fry:0,frp:0,gf:17,gu:-15,gr:4,az:40,el:74,edge:0,lf:-9,lu:-24,lr:9}],
  [.22,{px:-5,py:-4,yaw:78,tw:22,lean:-6,gf:-4,gu:4,gr:18,az:10,el:136,hp:3,lf:10,lu:-16,lr:-4,flx:7,fly:0}],
  [.32,{flx:14,fly:4,el:118,gu:8}],
  [.42,{px:8,py:-6,yaw:22,tw:-6,lean:8,gf:29,gu:-3,gr:5,az:0,el:18,flx:20,fly:0,lf:-10,lu:-20,lr:-4,frp:14}],
  [.52,{px:10,py:-7,yaw:14,tw:-16,lean:10,gf:27,gu:-12,gr:-6,az:-8,el:-32,frp:22,lf:-14,lu:-18,lr:-6}],
  [.74,{px:9,py:-6,yaw:16,tw:-14,lean:9,gf:26,gu:-12,gr:-5,el:-30,flx:20,frx:-7,frp:20}],
  [.9,{flx:14,fly:2,gu:-12,gf:20,el:30}],
  [1.08,{px:0,py:-1,yaw:52,tw:4,lean:0,hp:0,flx:7,fly:0,frx:-7,fry:0,frp:0,gf:17,gu:-15,gr:4,az:40,el:74,lf:-9,lu:-24,lr:9}]]},
 // 되돌려 부치기: 왼쪽 아래로 거둔 부채를 뒤집어 올려 회오리를 띄워요.
 whirl:{hit:[.5],cast:.46,trail:[[.34,.6]],dx:0,keys:[[0,{px:0,py:-1,yaw:52,tw:4,lean:0,flx:7,frx:-7,fry:0,frp:0,flp:0,gf:17,gu:-15,gr:4,az:40,el:74,edge:0,lf:-9,lu:-24,lr:9}],
  [.24,{px:-3,py:-7,yaw:26,tw:-18,lean:9,gf:15,gu:-22,gr:-17,az:-30,el:-46,edge:140,lf:-12,lu:-20,lr:0}],
  [.36,{gf:22,gu:-20,gr:-6,el:-30,edge:180}],
  [.46,{px:5,py:-3,yaw:52,tw:8,lean:1,gf:26,gu:0,gr:10,az:0,el:34,frp:10}],
  [.58,{px:5,py:0,yaw:66,tw:16,lean:-6,gf:12,gu:18,gr:16,az:6,el:82,lf:4,lu:-22,lr:-6,frp:0,hp:-8}],
  [.8,{px:4,gu:18,el:88,yaw:66,gf:11}],
  [1.06,{px:0,py:-1,yaw:52,tw:4,lean:0,hp:0,gf:17,gu:-15,gr:4,az:40,el:74,edge:0,lf:-9,lu:-24,lr:9}]]},
 // 폭풍우: 부채를 하늘로 들어 크게 두 번 돌려 먹구름을 모으고, 온몸으로 내려 부쳐 비바람을 쏟고, 되받아 올려 한 번 더 몰아쳐요.
 sig:{hit:[1.62,2.0,2.42],storm:[.5,3.05],trail:[[.6,1.3],[1.46,1.74],[2.26,2.5]],dx:0,keys:[[0,{px:0,py:-1,yaw:52,tw:4,lean:0,hy:22,hp:0,flx:7,fly:0,flp:0,frx:-7,fry:0,frp:0,gf:17,gu:-15,gr:4,az:40,el:74,edge:0,lf:-9,lu:-24,lr:9}],
  [.34,{py:-3,yaw:60,tw:8,lean:3,hp:9,gf:14,gu:-18,gr:0,el:60,lf:15,lu:-9,lr:7}],
  [.62,{px:-2,py:2,yaw:64,tw:10,lean:-8,hp:-16,gf:5,gu:27,gr:7,az:10,el:96,lf:15,lu:-4,lr:9}],
  [.8,{el:20,az:30,gu:27}],[.94,{az:120,el:12}],[1.08,{az:230,el:16}],[1.2,{az:330,el:26,gu:28}],
  [1.36,{px:-6,py:1,yaw:82,tw:24,lean:-13,hp:-8,gf:-7,gu:22,gr:15,az:366,el:124,lf:16,lu:-7,lr:-2,flx:7,fly:0}],
  [1.46,{px:-6,flx:12,fly:6,el:130,yaw:84}],
  [1.56,{flx:26,fly:0,px:6,el:78,gu:20,gf:12,yaw:52,lean:0}],
  [1.62,{px:14,py:-9,yaw:22,tw:-6,lean:15,hp:0,gf:30,gu:0,gr:4,az:360,el:8,lf:-10,lu:-16,lr:-8,frp:22}],
  [1.74,{px:18,py:-13,yaw:10,tw:-20,lean:21,gf:26,gu:-15,gr:-10,az:350,el:-42,lf:-16,lu:-12,lr:-8,frp:36,hp:-8}],
  [2.12,{px:17,py:-12,yaw:12,tw:-19,lean:19,gf:25,gu:-16,gr:-12,az:348,el:-44,frp:34,edge:0,lf:-16,lu:-12,lr:-8}],
  [2.24,{px:16,py:-13,yaw:8,tw:-22,lean:20,gf:22,gu:-20,gr:-15,el:-50,edge:120}],
  [2.42,{px:15,py:-3,yaw:52,tw:8,lean:0,gf:26,gu:2,gr:12,az:366,el:46,edge:180,lf:2,lu:-14,lr:-12,frp:16,hp:-6}],
  [2.56,{px:13,py:2,yaw:72,tw:18,lean:-10,gf:9,gu:24,gr:16,az:372,el:92,hp:-16,lf:10,lu:-8,lr:-12,frp:8}],
  [2.96,{px:12,py:1,yaw:70,tw:17,lean:-8,gf:9,gu:23,gr:16,el:94,lf:10,lu:-9,lr:-12,hp:-14,flx:26,frx:-7}],
  [3.16,{flx:16,fly:3,px:6,gu:4,gf:16,el:84,frp:0}],
  [3.4,{px:0,py:-1,yaw:52,tw:4,lean:0,hy:22,hp:0,flx:7,fly:0,flp:0,frx:-7,fry:0,frp:0,gf:17,gu:-15,gr:4,az:400,el:74,edge:360,lf:-9,lu:-24,lr:9}]]},
}}}
// ── 장료: 창. 뒷손을 높이 들어 창끝을 내리겨눈 상단 겨눔 ──
{const g={...G0,py:-9,yaw:50,tw:10,lean:7,hy:20,frx:-21,frz:9,fra:56,flx:18,flz:-7,fla:10,gw:1,gf:15,gu:-1,gr:9,az:-3,el:-11,hL:2,hR:-26};
SETS.zhangliao={guard:g,blade:[25,57],carry:{gw:1,gf:4,gu:-11,gr:13,el:4,az:-3,hR:-20,hL:8},moves:{
 win:{hold:1,keys:[[0,{px:0,py:-9,yaw:50,tw:10,lean:7,hp:0,gw:1,gf:15,gu:-1,gr:9,az:-3,el:-11,edge:0,hL:2,hR:-26,onL:1,onR:1,ga:0,wx:-9,wy:58,wz:18,lf:14,lu:-20,lr:4}],[.2,{el:60,gf:10,gu:-4,onL:0,hR:-14}],[.42,{el:180,gu:2,gf:4}],[.6,{el:330,gf:8}],[.78,{px:0,py:-3,el:450,ga:1,yaw:58,tw:6,lean:2,wx:-9,wy:58,wz:18,hR:-10,gf:-2,gu:-6,gr:18}],[1.05,{lf:16,lu:-6,lr:11,lean:3}],[1.4,{lean:15,hp:17,py:-5}],[1.75,{lean:14,hp:15}],[2.2,{px:0,py:-3,yaw:58,tw:6,lean:1,hp:-3,gw:1,ga:1,el:450,az:-3,hR:-10,wx:-9,wy:58,wz:18,lf:16,lu:-6,lr:11,onL:0}]]},
 // 두 번 찌르기: 짧게 떠보고 곧바로 깊게.
 double:{hit:[.2,.44],trail:[[.14,.24],[.37,.5]],thrust:1,dx:8,keys:[[0,{px:0,py:-9,yaw:50,tw:10,lean:7,flx:18,fly:0,flp:0,frx:-21,fry:0,frp:0,gf:15,gu:-1,gr:9,el:-11,hL:2,hR:-26}],
  [.1,{px:-3,gf:4,hL:13,yaw:58,gu:-1}],
  [.2,{px:7,py:-10,yaw:36,tw:0,lean:12,gf:27,gu:-3,gr:5,el:-5,hL:-7}],
  [.31,{px:0,py:-13,yaw:66,tw:14,lean:4,gf:-6,gu:-6,gr:11,el:-1,hL:19,flx:25,fly:4,flp:-10}],
  [.39,{flx:38,fly:0,flp:-5}],
  [.44,{px:21,py:-14,yaw:22,tw:-6,lean:19,gf:29,gu:-4,gr:3,el:-1,hL:-8,frp:30,flp:0}],
  [.51,{px:24,gf:31,hL:-10,frp:38,yaw:18,tw:-9}],
  [.72,{px:15,gf:10,gu:-4,hL:6,yaw:46,tw:6,lean:10,frp:16,flx:38,frx:-21,fry:0,gr:8,el:-6}],
  [.82,{flx:31,fly:3,frx:-16,frp:4}],
  [.96,{px:8,py:-9,yaw:50,tw:10,lean:7,flx:26,fly:0,flp:0,frx:-13,fry:0,frp:0,gf:15,gu:-1,gr:9,el:-11,hL:2,hR:-26}]]},
 // 감아 걷어치기: 창끝을 아래로 감아 돌려 올려 쳐요.
 hook:{hit:[.42],trail:[[.28,.56]],dx:8,keys:[[0,{px:0,py:-9,yaw:50,tw:10,lean:7,flx:18,fly:0,flp:0,frx:-21,fry:0,frp:0,fra:56,gw:1,gf:15,gu:-1,gr:9,el:-11,az:-3,edge:0,hL:2,hR:-26}],
  [.18,{px:-5,py:-13,yaw:66,tw:14,gw:.5,gf:12,gu:-8,gr:11,el:-52,az:4,edge:150,hL:-2,hR:-26}],
  [.3,{frx:-2,fry:6,frp:20,fra:32,el:-40,gu:-14,edge:180}],
  [.42,{px:15,py:-8,yaw:24,tw:-2,lean:5,gf:25,gu:-3,gr:4,el:12,frx:25,fry:0,frp:-5,fra:16}],
  [.54,{px:17,py:-4,yaw:26,tw:-4,lean:-6,gf:18,gu:12,gr:2,el:64,frp:0,flp:24}],
  [.7,{px:16,el:70,gu:12,frx:25,flx:18,flp:22,fly:0,fra:16}],
  [.84,{frx:8,fry:4,flx:20,flp:6}],
  [1.0,{px:8,py:-9,yaw:50,tw:10,lean:7,flx:26,fly:0,flp:0,frx:-13,fry:0,frp:0,fra:56,gw:1,gf:15,gu:-1,gr:9,el:-11,az:-3,edge:0,hL:2,hR:-26}]]},
 // 합비돌격: 땅에 붙을 만큼 웅크렸다가 창과 한 몸이 되어 적진을 꿰뚫어요.
 sig:{hit:[.86,.98,1.1],dash:[.72,1.16],trail:[[.7,1.18]],thrust:1,dx:150,keys:[[0,{px:0,py:-9,yaw:50,tw:10,lean:7,hy:20,hp:0,flx:18,fly:0,flp:0,frx:-21,fry:0,frp:0,fra:56,gw:1,gf:15,gu:-1,gr:9,el:-11,hL:2,hR:-26}],
  [.26,{px:-7,py:-22,yaw:62,tw:12,lean:20,hp:-14,gf:-6,gu:-9,gr:14,el:3,hL:18,frx:-27,frp:22,fry:0}],
  [.62,{px:-11,py:-26,yaw:64,tw:13,lean:25,hp:-19,gf:-10,gu:-9,gr:14,el:4,hL:21,frx:-27,frp:34,flx:18,fly:0}],
  [.72,{px:2,py:-18,yaw:38,tw:0,lean:34,gf:10,gu:-7,gr:6,el:2,hL:2,flx:30,fly:6,frp:58,hp:-26}],
  [.8,{px:36,py:-13,yaw:26,tw:-6,lean:36,gf:27,hL:-9,flx:62,fly:4,frx:2,fry:10,frp:60}],
  [.9,{px:78,flx:74,fly:4,flp:30,frx:92,fry:9,frp:-8,fra:14}],
  [1.0,{px:118,py:-13,flx:112,fly:13,flp:60,frx:128,fry:2,frp:-10}],
  [1.1,{px:150,py:-14,flx:174,fly:3,flp:-14,frx:138,fry:0,frp:24,lean:32,gf:29}],
  [1.2,{px:168,py:-19,lean:14,flx:192,fly:0,flp:-16,frx:142,frp:34,yaw:28,gf:24,hL:-6}],
  [1.36,{px:170,py:-20,lean:4,yaw:36,tw:-2,flx:192,fly:0,flp:0,gf:18,gu:-6,el:-4,hL:0,hp:-4}],
  [1.6,{px:166,py:-16,lean:4,frx:140,fry:0,frp:20,flx:190}],
  [1.9,{px:150,py:-9,yaw:50,tw:10,lean:7,hy:20,hp:0,flx:168,fly:0,flp:0,frx:129,fry:0,frp:0,fra:56,gf:15,gu:-1,gr:9,el:-11,hL:2,hR:-26}]]},
}}}
// ── 주유: 지휘창. 창을 뒤로 비껴 들고 왼손을 내민 채 우아하게 ──
{const g={...G0,py:-3,yaw:50,tw:6,lean:-1,hy:20,frx:-15,frz:7,fra:60,flx:12,flz:-6,fla:14,gf:-5,gu:-20,gr:11,az:-10,el:134,hR:0,hL:-20,onL:0,lf:20,lu:-13,lr:6};
SETS.zhouyu={guard:g,blade:[26,58],carry:{gw:1,gf:-5,gu:-16,gr:15,el:168,az:0,hR:0,onL:0,lf:10,lu:-18,lr:4},moves:{
 win:{hold:1,keys:[[0,{px:0,py:-3,yaw:50,tw:6,lean:-1,hp:0,gf:-5,gu:-20,gr:11,az:-10,el:134,hR:0,ga:0,wx:-13,wy:58,wz:17,lf:20,lu:-13,lr:6}],[.3,{el:60,gf:2,gu:-8,gr:15,py:-6}],[.56,{el:-90,gu:-2,gf:4}],[.8,{px:0,py:-2,el:-270,ga:1,wx:-13,wy:58,wz:17,hR:-8,yaw:56,tw:8}],[1.1,{lf:7,lu:9,lr:10,hp:-8,lean:-4}],[1.45,{lf:-3,lu:12,lr:2,hp:-10}],[1.8,{lf:2,lu:-26,lr:-9,hp:-5}],[2.2,{px:0,py:-2,yaw:56,tw:8,lean:-3,hp:-6,gf:-5,gu:-20,gr:11,az:-10,el:-270,hR:-8,ga:1,wx:-13,wy:58,wz:17,lf:2,lu:-27,lr:-9}]]},
 // 돌려 베기: 춤추듯 창을 한 바퀴 돌려 비껴 베요.
 dance:{hit:[.46],trail:[[.2,.6]],dx:8,keys:[[0,{px:0,py:-3,yaw:50,tw:6,lean:-1,flx:12,fly:0,flp:0,frx:-15,fry:0,frp:0,gf:-5,gu:-20,gr:11,el:134,az:-10,edge:0,onL:0,lf:20,lu:-13,lr:6}],
  [.16,{px:-3,py:-7,yaw:66,tw:14,lean:3,gf:6,gu:-12,gr:17,el:70,lf:14,lu:-16,lr:-3}],
  [.27,{el:-40,gf:12,gu:-10,gr:18,flx:18,fly:4,yaw:70}],
  [.36,{el:-190,gu:4,gf:6,flx:28,fly:0,px:4,lf:4,lu:-18,lr:-8,yaw:62,lean:-3}],
  [.46,{px:14,py:-8,yaw:24,tw:-2,lean:12,el:-348,gf:27,gu:-1,gr:4,frp:20,az:-4,lf:-8,lu:-14,lr:-12}],
  [.56,{px:17,py:-10,yaw:16,tw:-14,lean:16,el:-394,gf:24,gu:-12,gr:-4,frp:28,lf:-14,lu:-8,lr:-12}],
  [.76,{px:16,el:-396,gu:-12,yaw:18,flx:28,frx:-15,frp:26,lf:-13,lu:-8}],
  [.9,{frx:-10,fry:3,frp:10,el:-330,gu:-8,gf:16}],
  [1.08,{px:8,py:-3,yaw:50,tw:6,lean:-1,flx:20,fly:0,frx:-7,fry:0,frp:0,gf:-5,gu:-20,gr:11,el:-226,az:-10,onL:0,lf:20,lu:-13,lr:6}]]},
 // 한 손 찌르기: 뒷발을 내디디며 길게.
 lance:{hit:[.4],trail:[[.3,.48]],thrust:1,dx:8,keys:[[0,{px:0,py:-3,yaw:50,tw:6,lean:-1,flx:12,fly:0,flp:0,frx:-15,fry:0,frp:0,fra:60,gw:0,gf:-5,gu:-20,gr:11,el:134,az:-10,lf:20,lu:-13,lr:6,edge:0}],
  [.2,{px:-5,py:-9,yaw:74,tw:14,lean:2,gw:1,gf:-16,gu:-8,gr:14,el:20,az:-2,lf:18,lu:-6,lr:2,edge:90}],
  [.31,{frx:4,fry:6,frp:20,fra:30,el:4,gf:-8}],
  [.4,{px:17,py:-9,yaw:14,tw:-12,lean:15,gf:33,gu:-3,gr:4,el:-1,frx:32,fry:0,frp:-4,fra:14,lf:-12,lu:-12,lr:-10}],
  [.48,{px:20,py:-10,gf:34,frp:0,flp:30,yaw:10,lf:-15,lu:-8}],
  [.62,{px:19,gf:32,flp:28,frx:32,flx:12,fly:0,fra:14}],
  [.8,{gw:.6,gf:8,gu:-10,gr:10,el:60,frx:10,fry:4,flp:6,flx:14,yaw:40,lf:6,lu:-14,lr:-2}],
  [1.02,{px:8,py:-3,yaw:50,tw:6,lean:-1,flx:20,fly:0,flp:0,frx:-7,fry:0,frp:0,fra:60,gw:0,gf:-5,gu:-20,gr:11,el:134,az:-10,lf:20,lu:-13,lr:6,edge:0}]]},
 // 적벽화공: 창을 높이 들어 신호하고, 크게 휘둘러 내려 불길을 일으켜요.
 sig:{hit:[1.28,1.5,1.72],fire:[1.2,2.5],trail:[[.98,1.4]],dx:0,keys:[[0,{px:0,py:-3,yaw:50,tw:6,lean:-1,hy:20,hp:0,flx:12,fly:0,flp:0,frx:-15,fry:0,frp:0,gf:-5,gu:-20,gr:11,el:134,az:-10,hR:0,onL:0,lf:20,lu:-13,lr:6}],
  [.26,{px:-2,py:-8,yaw:58,tw:10,lean:5,hp:8,gf:4,gu:-20,gr:13,el:112,lf:12,lu:-18,lr:2}],
  [.6,{px:-1,py:1,yaw:62,tw:12,lean:-7,hp:-15,gf:6,gu:24,gr:9,el:92,az:0,lf:6,lu:-24,lr:-8,frp:0}],
  [.9,{px:-3,py:1,lean:-9,gu:25,el:98,yaw:66,tw:16,hp:-10,lf:12,lu:-20,lr:-2,flx:12,fly:0}],
  [1.02,{px:-3,gf:0,el:122,yaw:72,tw:20,flx:18,fly:6}],
  [1.14,{px:8,flx:32,fly:0,el:70,gf:16,gu:16,yaw:46}],
  [1.22,{px:16,py:-9,yaw:22,tw:-4,lean:13,hp:0,gf:30,gu:0,gr:4,el:6,frp:20,lf:-10,lu:-16,lr:-8}],
  [1.32,{px:19,py:-11,yaw:14,tw:-12,lean:16,gf:30,gu:-4,gr:0,el:-8,frp:30,lf:-17,lu:-8,lr:-9}],
  [2.4,{px:18,py:-10,yaw:16,tw:-11,lean:14,gf:29,gu:-3,gr:1,el:-5,frp:28,flx:32,fly:0,frx:-15,lf:-17,lu:-9,lr:-9,hp:-2}],
  [2.6,{flx:22,fly:3,px:8,el:50,gf:16,gu:-8,gr:8,frp:6}],
  [2.85,{px:0,py:-3,yaw:50,tw:6,lean:-1,hy:20,hp:0,flx:12,fly:0,flp:0,frx:-15,fry:0,frp:0,gf:-5,gu:-20,gr:11,el:134,az:-10,hR:0,onL:0,lf:20,lu:-13,lr:6}]]},
}}}
