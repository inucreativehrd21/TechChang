// 먹붓 도구: 획과 도형을 먹선으로 두르고 색을 채워 무대의 점 판에 찍어요. 짐승·새·물건 그림(beasts.js, props.js)이 이 도구만 써요.
import {B4,INK} from './stage.js';import {lerp} from './rig.js';
const{sin,cos,PI,max,min,floor,ceil,hypot}=Math;
// 여러모꼴 채우기(겹쳐도 구멍이 안 나요). a 는 솎기. 장면마다 수백 번 불리니 무대의 점 판(fb)에 바로 써요.
const CX=[],CW=[];
export function fill(S,P,c,a=1){let y0=1e9,y1=-1e9;const n=P.length;for(const p of P){if(p[1]<y0)y0=p[1];if(p[1]>y1)y1=p[1]}if(!(y1-y0<4e3)||!(a>0))return;y0=max(0,floor(y0));y1=min(S.h-1,ceil(y1));const{fb,who,see,w:W,ok}=S;
 for(let y=y0;y<=y1;y++){const Y=y+.5;let m=0;for(let i=0,p=P[n-1];i<n;i++){const q=P[i];if((p[1]<=Y)!=(q[1]<=Y)){const x=p[0]+(q[0]-p[0])*(Y-p[1])/(q[1]-p[1]),w=q[1]>p[1]?1:-1;let j=m++;while(j>0&&CX[j-1]>x){CX[j]=CX[j-1];CW[j]=CW[j-1];j--}CX[j]=x;CW[j]=w}p=q}
  const o=y*W,b=(y&3)*4;for(let i=0,w=0;i<m-1;i++){w+=CW[i];if(!w)continue;const x0=max(0,ceil(CX[i]-.5)),x1=min(W-1,floor(CX[i+1]-.5));if(x1<x0)continue;if(a>=1&&!(see>0)&&!ok){fb.fill(c,o+x0,o+x1+1);continue}for(let x=x0;x<=x1;x++){const B=B4[b+(x&3)];if(B<a&&(!(see>0)||!who[o+x]||B<see)&&(!ok||ok(x,y)))fb[o+x]=c}}}}
// 한쪽만 찍히는 점 판: ok(x,y) 가 참인 자리만 찍어요(붓으로 그려 나가는 그림에 써요)
export const clip=(S,ok)=>{const q=Object.create(S);q.ok=ok;q.dt=(x,y,c,a)=>{if(ok(floor(x),floor(y)))S.dt(x,y,c,a)};q.px=(x,y,c)=>{if(ok(floor(x),floor(y)))S.px(x,y,c)};return q};
// 붓획 한 줄의 테두리: P=[[x,y,반지름]…], g 는 더 굵게 할 만큼
export function band(P,g=0){const n=P.length,L=[],R=[];if(n<2)return P[0]?ball(P[0][0],P[0][1],P[0][2]+g):[];let a0=0,a1=0;for(let i=0;i<n;i++){const p=P[max(0,i-1)],q=P[min(n-1,i+1)],m=hypot(q[0]-p[0],q[1]-p[1])||1,x=-(q[1]-p[1])/m,y=(q[0]-p[0])/m,r=max(.5,P[i][2]+g);L.push([P[i][0]+x*r,P[i][1]+y*r]);R.push([P[i][0]-x*r,P[i][1]-y*r]);if(!i)a0=Math.atan2(y,x);if(i==n-1)a1=Math.atan2(y,x)}
 const cap=(p,a)=>{const r=max(.5,p[2]+g),k=r<1.3?1:r<4?3:6,o=[];for(let i=1;i<k+1;i++){const q=a-PI*i/(k+1);o.push([p[0]+cos(q)*r,p[1]+sin(q)*r])}return o};return[...L,...cap(P[n-1],a1),...R.reverse(),...cap(P[0],a0+PI)]}
export const ball=(x,y,r,ry=r)=>{const n=max(6,min(28,ceil(r*2.2))),o=[];for(let i=0;i<n;i++)o.push([x+cos(i/n*2*PI)*r,y+sin(i/n*2*PI)*ry]);return o};
// 점 몇 개를 부드러운 곡선으로 잇기(반지름까지)
export function bend(P,n=4){if(P.length<3)return P;const o=[];for(let i=0;i<P.length-1;i++){const a=P[max(0,i-1)],b=P[i],c=P[i+1],d=P[min(P.length-1,i+2)];for(let k=0;k<n;k++){const t=k/n,u=t*t,v=u*t;o.push(b.map((_,j)=>.5*(2*b[j]+(c[j]-a[j])*t+(2*a[j]-5*b[j]+4*c[j]-d[j])*u+(3*b[j]-a[j]-3*c[j]+d[j])*v)))}}o.push(P.at(-1));return o}
// 붓: 놓을 자리(x,y 화면 점)와 크기 k, 보는 쪽 d, 기울기 rot 을 정하면 그림의 좌표(앞 u, 위 v)로 그려요.
// 모양 = [[u,v,반지름]…] 붓획, {p:[[u,v]…]} 여러모꼴, {o:[u,v,가로,세로]} 동그라미
export class Pen{
 constructor(S,x,y,k=1,{d=1,rot=0,a=1,edge=INK}={}){Object.assign(this,{S,x,y,k,d,rot,a,edge,c:cos(rot),s:sin(rot)})}
 at(u,v){const{k,c,s}=this;return[this.x+(u*c-v*s)*k*this.d,this.y-(u*s+v*c)*k]}
 // 이 붓 위의 한 자리에서 새로 시작하는 붓
 sub(u,v,{k=1,rot=0,a=1,d=1}={}){const[x,y]=this.at(u,v);return new Pen(this.S,x,y,this.k*k,{d:this.d*d,rot:d<0?rot-this.rot:rot+this.rot,a:this.a*a,edge:this.edge})}
 shape(q,g=0){if(q.o){const[u,v,r,ry=r]=q.o,n=max(8,min(36,ceil(r*this.k*1.6))),o=[];for(let i=0;i<n;i++){const t=i/n*2*PI,e=g/this.k;o.push(this.at(u+cos(t)*(r+e),v+sin(t)*(ry+e)))}return o}if(q.p)return q.p.map(p=>this.at(p[0],p[1]));return band(q.map(p=>{const m=this.at(p[0],p[1]);m.push(p[2]*this.k);return m}),g)}
 // 먹선을 두르고 칠하기. 한 번에 넘긴 모양끼리는 사이에 선이 생기지 않아요.
 part(c,...Q){const w=max(1,this.k*1.15);if(this.edge)for(const q of Q)if(q.p){const P=this.shape(q);for(let i=0;i<P.length;i++){const a=P[i],b=P[(i+1)%P.length];fill(this.S,band([[a[0],a[1],w],[b[0],b[1],w]]),this.edge,this.a)}}else fill(this.S,this.shape(q,w),this.edge,this.a);return this.in(c,...Q)}
 in(c,...Q){for(const q of Q)fill(this.S,this.shape(q),c,this.a);return this}
 ink(...Q){return this.in(this.edge||INK,...Q)}
}
export const mix=(a,b,t)=>{const q=s=>Math.round(lerp(a>>>s&255,b>>>s&255,t))<<s;return(0xff000000|q(16)|q(8)|q(0))>>>0};
// 0→1 로 갔다가(늦춤 없이) 멈추는 값, 그리고 제자리에서 튀는 값
export const seg=(t,a,b)=>max(0,min(1,(t-a)/(b-a))),out=u=>1-(1-u)**3,back=u=>1+2.2*(u-1)**3+1.2*(u-1)**2;
