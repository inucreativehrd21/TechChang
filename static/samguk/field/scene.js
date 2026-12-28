// 장면 붓: 고유 기술에 나오는 그림을 놓을 자리와 때를 재요. 그림은 그대로 두고 자리만 바꾸면 되도록, 모든 장면이 이 자를 써요.
// u 는 장수가 기술을 시작한 자리에서 적 쪽으로, h 는 땅에서 위로, dy 는 보는 사람 쪽으로 잰 거리(전장 칸)이고, T 는 시작하고 지난 초예요.
import {hash,hex,INK} from './stage.js';import {clamp,lerp,smooth} from './rig.js';
import {fill,band,bend,Pen,seg,out} from './ink.js';import {beast,tall} from './beasts.js';import {bird} from './birds.js';
const{sin,cos,PI,max,min,ceil,round,pow}=Math;
export const L=a=>a.split(' ').map(c=>hex('#'+c));
export class Scene{
 // D 적까지의 거리, H 맞는 때, back 이면 장수들 뒤에 그리는 차례
 constructor(S,t,e,back,a){Object.assign(this,{S,t,e,back,a,T:t-e.s,H:e.h-e.s,D:max(40,Math.abs(e.x-e.fx)),d:e.dir})}
 y(u){return lerp(this.e.fy,this.e.y,clamp(u/this.D))}
 z(u=0,dy=0){return this.S.cam.z*this.S.scale(this.y(u)+dy)}
 at(u,h=0,dy=0){const y=this.y(u)+dy;return[this.S.X(this.e.fx+this.d*u),this.S.Y(y)-h*this.S.cam.z*this.S.scale(y)]}
 pen(u,h=0,{dy=0,k=1,d=1,rot=0,a=1}={}){const[x,y]=this.at(u,h,dy);return new Pen(this.S,x,y,k*this.z(u,dy),{d:this.d*d,rot,a:a*this.a})}
 // 기술을 쓰는 장수가 지금(또는 T 초에) 서 있는 자리
 me(T=this.T){return(this.e.a.posAt(this.e.s+T).x-this.e.fx)*this.d}
 // 맞은 적이 지금 있는 자리(밀려나면 따라가요)
 foe(T=this.T){const w=this.e.who;return w?(w.posAt(this.e.s+T).x-this.e.fx)*this.d:this.D}
 // a~b 초에 0 에서 1 로
 in(a,b=a+.2){return smooth(seg(this.T,a,b))}
 // 글자 도장. 크기는 화면 점(짝수)
 word(ch,size,u=0){return this.S.word?.(ch,max(10,2*round(size*this.z(u)/2)))}
 // 짐승: 발이 땅에 닿게 놓아요. rear 는 앞발을 든 각도(뒷발이 땅에 붙어요)
 beast(u,h,kind,k,{dy=0,rear=0,rot=0,a=1,d=1,...o}={}){const B=21,H=tall(kind);if(rear){u+=(-B+B*cos(rear)-H*sin(rear))*k*d;h+=(B*sin(rear)+H*cos(rear)-H)*k}const[x,y]=this.at(u,h+H*k,dy);return beast(this.S,x,y,{kind,k:k*this.z(u,dy),d:this.d*d,rot:rot+rear,a:a*this.a,...o})}
 bird(u,h,k,{dy=0,a=1,d=1,...o}={}){const[x,y]=this.at(u,h,dy);bird(this.S,x,y,{k:k*this.z(u,dy),d:this.d*d,a:a*this.a,...o});return[x,y]}
 // 포물선: t0~t1 초에 P 에서 Q 로 H 만큼 솟았다 떨어져요 → [u, h, 기울기, 지난 정도]
 arc(t0,t1,P,Q,H=0){const q=seg(this.T,t0,t1);return[lerp(P[0],Q[0],q),lerp(P[1],Q[1],q)+4*H*q*(1-q),Math.atan2(Q[1]-P[1]+4*H*(1-2*q),Q[0]-P[0]),q]}
 // 덮치기: t0 초에 a 에서 뛰어올라 t1 초에 b(적)를 덮치고, 그대로 넘어가 t2 초에 z 에 내려앉아요 → [u, h, 기울기, 지난 정도]
 pounce(t0,t1,t2,a,b,z,H){const q=seg(this.T,t0,t2),m=(t1-t0)/(t2-t0);return[q<m?lerp(a,b,q/m):lerp(b,z,(q-m)/(1-m)),4*H*q*(1-q),.4*(1-2*q),q]}
 // 터지는 조각: t0 초에 (u,h) 에서 n 개가 튀어 올랐다 떨어져요. f(붓, 번호, 지난 정도), wide·deep 처음 흩어진 너비와 높이
 bits(t0,n,u,h,f,{v=150,up=190,g=560,life=.75,fw=0,sd=0,wide=0,deep=0,k=1,flat=0}={}){const q=this.T-t0;if(q<0||q>life)return;for(let i=0;i<n;i++){const r=hash(sd+i*3.7),s=hash(sd+i*7.9+1),w=hash(sd+i*5.3+2);f(this.pen(u+(w-.5)*wide+(fw+(r*2-1)*v)*q,max(0,h+(hash(sd+i*2.9+3)-.5)*deep+(.35+.65*s)*up*q-g*q*q/2),{dy:(w-.5)*26,k,rot:flat?0:(r-.5)*18*q+i,a:1-smooth((q/life-.6)/.4)}),i,q/life)}}
 // 내리는 것: n 개가 u0~u1 사이에서 h0 높이부터 떨어지기를 되풀이해요. f(붓, 번호, 지난 정도)
 fall(n,u0,u1,h0,f,{v=90,wind=30,sway=8,k=1,sd=0,a=1}={}){for(let i=0;i<n;i++){const r=hash(sd+i*2.3),s=hash(sd+i*6.1+1),w=(r*7.3)%1,q=(r+this.T*v*(.7+.6*s)/h0)%1;f(this.pen(lerp(u0,u1,s)+wind*q+sin(q*9+i)*sway,h0*(1-q),{dy:(w-.4)*60,k,a:a*smooth(q*6)*smooth((1-q)*9)}),i,q)}}
 // 붓 자국: t0 초에 점들을 따라 그어지고 잠깐 남아요. w 굵기, core 속 색
 cut(t0,P,w,{c=INK,core=0,life=.4,grow=.08}={}){const q=this.T-t0;if(q<0||q>life)return;const B=bend(P.map(p=>this.at(p[0],p[1],p[2])),7),n=B.length,m=max(2,ceil(n*out(seg(q,0,grow)))),z=this.z(P[0][0]),a=this.a*(1-smooth((q/life-.4)/.6)),l=(k,o)=>band(B.slice(0,m).map((p,i)=>[p[0]+o*z*.3,p[1]+o*z,w*z*k*pow(sin(PI*min(1,i/(n-1)*.84+.12)),.8)+.3]));
  for(const o of[-1.25,1.2])fill(this.S,l(.16,o*w),c,a);fill(this.S,l(1,0),c,a);if(core)fill(this.S,l(.5,-w*.12),core,a)}
}
