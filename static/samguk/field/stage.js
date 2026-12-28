// 무대: 한 장의 도트 판에 배경·그림자·장수·이펙트를 순서대로 찍어요. 반투명은 섞지 않고 점을 솎아(디더) 표현해요.
import {Dots,clamp,lerp,smooth,solve,hypot} from './rig.js';
const{sin,cos,PI,abs,max,min,floor,ceil,round,sign}=Math,TAU=PI*2;
export const hex=s=>{const n=parseInt(s.slice(1),16);return(0xff000000|(n&255)<<16|(n>>8&255)<<8|n>>16)>>>0};
export const INK=hex('#1c1520'),PAPER=hex('#f7eccf'),RED=hex('#c4301c'),GOLD=hex('#e9b34b');
export const B4=new Float32Array([0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5].map(v=>(v+.5)/16));
// 같은 수를 넣으면 늘 같은 무작위 값(0~1)
export const hash=n=>{let x=Math.imul(n*4096|0,0x9E3779B1);x^=x>>>15;x=Math.imul(x,0x85EBCA6B);x^=x>>>13;x=Math.imul(x,0xC2B2AE35);return((x^x>>>16)>>>0)/4294967296};
const mixc=(a,b,t)=>{const q=(x,s)=>x>>>s&255;return(0xff000000|round(lerp(q(a,16),q(b,16),t))<<16|round(lerp(q(a,8),q(b,8),t))<<8|round(lerp(q(a,0),q(b,0),t)))>>>0};
// 장수마다 획의 색: [밝은 획, 가운데, 먹]
export const TONE={guanyu:['#d9f0d2','#3f8f5f','#173f2c'],zhangfei:['#f3dfc2','#7a5344','#241a1c'],lubu:['#ffd9c2','#c4301c','#4a1016'],zhugeliang:['#f4f8f6','#93abb4','#38485a'],zhangliao:['#d6e4f7','#3f66b0','#17224a'],zhouyu:['#ffe2a0','#d8632a','#5a1a14']};for(const k in TONE)TONE[k]=TONE[k].map(hex);

// 장수를 찍는 판(한 장에 10MB)이에요. 한 명을 찍고 바로 옮겨 담으니 모든 무대가 나눠 써요.
const SHEET={};export const dots=ss=>SHEET[ss]||=new Dots(600,430,ss);
export class Stage{
 constructor(w,h,bg,ss=2){this.w=w;this.h=h;this.bg=bg;this.fb=new Uint32Array(w*h);this.out=new Uint8ClampedArray(this.fb.buffer);this.k=bg.k||1;this.cam={x:bg.w/2/this.k,y:bg.h/2/this.k,z:this.k};this.R=dots(ss);this.ss=ss;this.xi=new Int32Array(w);this.who=new Uint8Array(w*h);this.see=0}
 X(x){return(x-this.cam.x)*this.cam.z+this.w/2} Y(y){return(y-this.cam.y)*this.cam.z+this.h/2}
 // 배경. dim=어둡게(0~1), paper=한지로 덮는 정도(0~1)
 back(dim=0,paper=0,sheet=PAPER){this.who.fill(0);const{w,h,fb,bg,cam,xi}=this,k=1-dim,z=cam.z,q=this.k;for(let x=0;x<w;x++)xi[x]=clamp(floor(((x+.5-w/2)/z+cam.x)*q),0,bg.w-1);
  const px=bg.px,K=round(k*256),add=round(20*dim)<<16|round(13*dim)<<8|round(14*dim);const whole=!dim&&xi[w-1]-xi[0]==w-1;let pr=-1;for(let y=0;y<h;y++){const r=clamp(floor(((y+.5-h/2)/z+cam.y)*q),0,bg.h-1)*bg.w,o=y*w;if(r==pr)fb.copyWithin(o,o-w,o);else if(whole)fb.set(px.subarray(r+xi[0],r+xi[0]+w),o);else if(!dim)for(let x=0;x<w;x++)fb[o+x]=px[r+xi[x]];else for(let x=0;x<w;x++){const c=px[r+xi[x]];fb[o+x]=(0xff000000|((c&0xff00ff)*K>>>8&0xff00ff)+((c&0xff00)*K>>>8&0xff00)+add)>>>0}pr=r}
  if(paper>0)for(let y=0;y<h;y++){const o=y*w,by=(y&3)*4;for(let x=0;x<w;x++)if(B4[by+(x&3)]<paper)fb[o+x]=sheet}}
 // see: 0보다 크면 장수의 무릎 위를 덮는 점을 그만큼만 남겨서, 무엇에 가려도 장수가 비쳐 보여요.
 px(x,y,c){x=floor(x);y=floor(y);if(x>=0&&y>=0&&x<this.w&&y<this.h&&!this.thin(x,y))this.fb[y*this.w+x]=c}
 dt(x,y,c,a){x=floor(x);y=floor(y);if(x>=0&&y>=0&&x<this.w&&y<this.h&&B4[(y&3)*4+(x&3)]<a&&!this.thin(x,y))this.fb[y*this.w+x]=c}
 thin(x,y){return this.see>0&&this.who[y*this.w+x]&&B4[(y&3)*4+(x&3)]>=this.see}
 rect(x,y,w,h,c,a=1){x=round(x);y=round(y);for(let j=0;j<h;j++)for(let i=0;i<w;i++)a>=1?this.px(x+i,y+j,c):this.dt(x+i,y+j,c,a)}
 line(x0,y0,x1,y1,c,wd=1,a=1,taper=0){const n=max(1,ceil(max(abs(x1-x0),abs(y1-y0))));for(let i=0;i<=n;i++){const u=i/n,q=max(1,round(wd*(taper?1-taper*abs(u*2-1):1)));this.rect(lerp(x0,x1,u)-q/2,lerp(y0,y1,u)-q/2,q,q,c,typeof a=='function'?a(u):a)}}
 disc(x,y,rx,ry,c,a=1){for(let j=-ceil(ry);j<=ry;j++){const w=rx*Math.sqrt(max(0,1-j*j/(ry*ry)));for(let i=-floor(w);i<=w;i++)this.dt(x+i,y+j,c,a)}}
 ring(x,y,rx,ry,wd,c,a=1,a0=0,a1=TAU){const n=ceil(max(rx,ry)*(a1-a0)*1.1)+3;for(let i=0;i<=n;i++){const g=lerp(a0,a1,i/n),q=typeof a=='function'?a(g):a;if(q>0)for(let k=0;k<wd;k++)this.dt(x+cos(g)*(rx-k),y+sin(g)*(ry-k*ry/rx),c,q)}}
 // 세모 채우기: f(u,v,x,y)가 색을 주면 찍어요.
 tri(a,b,c,f){const ar=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]);if(abs(ar)<.05)return;const x0=max(0,floor(min(a[0],b[0],c[0]))),x1=min(this.w-1,ceil(max(a[0],b[0],c[0]))),y0=max(0,floor(min(a[1],b[1],c[1]))),y1=min(this.h-1,ceil(max(a[1],b[1],c[1])));
  for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const X=x+.5,Y=y+.5,w1=((X-a[0])*(c[1]-a[1])-(c[0]-a[0])*(Y-a[1]))/ar,w2=((b[0]-a[0])*(Y-a[1])-(X-a[0])*(b[1]-a[1]))/ar,w0=1-w1-w2;if(w0<-.001||w1<-.001||w2<-.001)continue;const q=f(a[2]*w0+b[2]*w1+c[2]*w2,a[3]*w0+b[3]*w1+c[3]*w2,x,y);if(q)this.fb[y*this.w+x]=q}}
 // 멀리 선 사람은 조금 작게
 scale(y){return lerp(.92,1.08,clamp((y-240)/390))}
 // 세워 둔 물건(나무·바위·천막)과 병사: 도트 그림을 그대로 찍어요. a는 솎기, tint는 덮을 색
 sprite(im,x,y,{flip=false,k=1,a=1,tint=0,dim=0}={}){const z=this.cam.z/this.k*k,w=im.w*z,h=im.h*z,X=round(this.X(x)-(flip?im.w-im.ax:im.ax)*z),Y=round(this.Y(y)-im.ay*z);if(X>this.w||X+w<0||Y>this.h||Y+h<0)return;const{fb,w:W,who,see,xi}=this,K=256-round(dim*256),i0=max(0,-X),px=im.px,plain=a>=1&&!tint&&!dim&&!(see>0);
  let n=0;for(let i=i0;i<w&&X+i<W;i++){const u=min(im.w-1,floor(i/z));xi[n++]=flip?im.w-1-u:u}
  for(let j=max(0,-Y);j<h&&Y+j<this.h;j++){const r=min(im.h-1,floor(j/z))*im.w,by=((Y+j)&3)*4;let o=(Y+j)*W+X+i0;if(plain){for(let i=0;i<n;i++,o++){const c=px[r+xi[i]];if(c>>>24)fb[o]=c}continue}
   for(let i=0;i<n;i++,o++){const c=px[r+xi[i]];if(!(c>>>24))continue;const q=B4[by+((X+i0+i)&3)];if(q>=a||see>0&&q>=see&&who[o])continue;fb[o]=tint||(dim?(0xff000000|((c&0xff00ff)*K>>>8&0xff00ff)|((c&0xff00)*K>>>8&0xff00))>>>0:c)}}}
 // 동작이 몸을 옮긴 거리. s.x 는 동작을 시작한 자리라서, 길게 달리면 몸은 수백 칸 앞에 있어요.
 ran(A,s=A.s){return s.P.px-A.g.px}
 // 몸의 한 점 [앞, 위] → 화면
 at(A,p,s=A.s){const d=s.dir||A.dir,k=this.ran(A,s),z=this.cam.z*this.scale(s.y);return[this.X(s.x+k*d)+(p[0]-k)*z*d,this.Y(s.y)-p[1]*z]}
 under(A){const f=A.s.P,k=this.ran(A);return this.X(A.s.x+(k+(f.px-k)*.9+(f.frx+f.flx-f.px*2)*.2)*A.dir)}
 shadow(A){const s=A.s,z=this.cam.z*this.scale(s.y),f=s.P,cx=this.under(A),y=this.Y(s.y)+1.5*z,lift=clamp(max(0,min(f.fry,f.fly))/40),w=(20+abs(f.flx-f.frx)*.36)*z*(1-lift*.5);this.disc(cx,y,w,5.2*z,INK,.55-lift*.25);this.disc(cx,y,w*.72,3.4*z,INK,.8-lift*.4)}
 // 장수 한 명. tint=[r,g,b,세기], veil=점을 솎아 흐리게, wl=물 높이(그 아래는 물에 잠겨 안 보여요)
 officer(A,{tint=null,veil=1,keep=false,line,wl=1e9,under=null}={}){const s=A.s,z=this.cam.z*this.scale(s.y),R=this.R,d=A.dir,k=this.ran(A),wx=s.x+k*d,sx=this.X(wx),sy=this.Y(s.y),ax=300,ay=350,knee=sy-20*z;const sq=s.turn??1;R.clear();if(sx<-160*z||sx>this.w+160*z)return null;
  const ox=d>0?ax+sx-floor(sx):ax+ceil(sx)-sx,oy=ay+sy-floor(sy),qx=d>0?floor(sx)-ax:round(sx+ox),qy=floor(sy)-ay;A.p.draw(R,z,ox-k*z,oy);const o=new Uint32Array(R.finish({tint,...(line?{line}:{})}).buffer),[x0,y0,x1,y1]=R.box,{fb,w,h,who}=this,RW=R.w;let img=null;if(keep||under){img={w:max(0,x1-x0),h:max(0,y1-y0),d:new Uint8Array(max(0,(x1-x0)*(y1-y0))),wx,wy:s.y,z,x:0,y:y0-ay,dir:d,x0:x0-ax};for(let y=y0;y<min(y1,wl-qy);y++)for(let x=x0;x<x1;x++)if(o[y*RW+x]>>>24)img.d[(y-y0)*img.w+x-x0]=1;if(under)under(img)}
  for(let y=max(y0,-qy);y<min(y1,h-qy,wl-qy);y++){const r=y*RW,by=((y+qy)&3)*4,fo=(y+qy)*w,up=y+qy<knee?1:0;for(let x=x0;x<x1;x++){const c=o[r+x];if(!(c>>>24))continue;let X=d>0?x+qx:qx-x-1;if(sq<1){X=round(sx+(X-sx)*sq)}if(X<0||X>=w)continue;if(veil<1&&B4[by+(X&3)]>=veil)continue;fb[fo+X]=c;who[fo+X]=up}}
  return img}
 // 지나간 자리에 남는 그림자(잔상)
 ghost(g,c,a){const sx=this.X(g.wx),sy=this.Y(g.wy),k=this.cam.z*this.scale(g.wy)/g.z;for(let y=0;y<g.h*k;y++){const r=min(g.h-1,floor(y/k))*g.w;for(let x=0;x<g.w*k;x++)if(g.d[r+min(g.w-1,floor(x/k))]){const lx=g.x0*k+x;this.dt(g.dir>0?sx+lx:sx-lx-1,sy+g.y*k+y,c,a)}}}
 // 1비트 글자
 stamp(m,x,y,c,edge=INK,a=1){x=round(x-m.w/2);y=round(y-m.h/2);const lay=(L,c)=>{for(let k=0;k<L.length;k+=2)a>=1?this.px(x+L[k],y+L[k+1],c):this.dt(x+L[k],y+L[k+1],c,a)},[body,rim]=m.dots||=split(m);lay(body,c);if(edge)lay(rim,edge)}
}
// 글자의 획과 테두리가 찍힐 자리. 글자마다 한 번만 찾아요.
function split(m){const on=(i,j)=>i>=0&&j>=0&&i<m.w&&j<m.h&&m.d[j*m.w+i],A=[],B=[];for(let j=-2;j<m.h+2;j++)for(let i=-2;i<m.w+2;i++)if(on(i,j))A.push(i,j);else if(on(i-1,j)||on(i+1,j)||on(i,j-1)||on(i,j+1)||on(i-1,j-1)||on(i+1,j+1)||on(i-1,j+1)||on(i+1,j-1)||on(i,j-2)||on(i,j+2)||on(i-2,j)||on(i+2,j))B.push(i,j);return[A,B]}
// 무기 날의 두 끝을 화면 좌표로. 휘두른 자국은 이 값으로만 그려서 몸동작과 어긋나지 않아요.
export function bladeAt(S,A,t,ext=0){const s=A.sample(t),J=solve(s.P,A.p.B,A.p.ends),z=S.cam.z*S.scale(s.y),b=A.k.blade,q=v=>{const p=[0,1,2].map(i=>J.W.o[i]+J.W.d[i]*v),a=S.at(A,p,s);return[a[0],a[1]+p[2]*z*.1]};return[q(b[0]),q(b[1]+ext),z]}
// 휘두른 자국: 붓이 지나간 초승달
export function trail(S,A,t,[t0,t1],o={}){const life=o.life||.15,a=max(t0,t-life),b=min(t1,t);if(b<=a+.001)return;const c=o.tone||TONE[A.code],n=max(4,ceil((b-a)/.007)),P=[];for(let i=0;i<=n;i++){const tt=lerp(a,b,i/n),q=bladeAt(S,A,tt,o.ext||0);P.push([q[0],q[1],clamp((t-tt)/life),q[2]])}
 if(o.thrust){const L=P.at(-1),F=P[0],z=L[3];for(const[k,w,col]of[[0,5,c[1]],[0,2,c[0]],[-7,1,c[0]],[6,1,c[2]]])S.line(F[1][0],F[1][1]+k*z,L[1][0]-(k?14*z*A.dir:0),L[1][1]+k*z,col,max(1,round(w*z)),u=>.15+u*.95);return}
 const sh=(u,v,x,y)=>{const band=.62+.55*hash(floor(v*11)+7),al=Math.pow(1-u,1.15)*(.25+.85*v)*band*(o.a||1.25);if(B4[(y&3)*4+(x&3)]>=al)return 0;return v>.9&&u<.62?PAPER:v>.8&&u<.4?c[0]:u<.2&&v>.35?c[0]:u<.6?c[1]:c[2]};
 for(let i=0;i<n;i++){const p=P[i],q=P[i+1],m=(a,u,v)=>[a[0],a[1],u,v];S.tri(m(p[0],p[2],0),m(p[1],p[2],1),m(q[1],q[2],1),sh);S.tri(m(p[0],p[2],0),m(q[1],q[2],1),m(q[0],q[2],0),sh)}}
// 맞는 순간의 먹 튐. e={t0,x,y,h,dir,kind,code}
export function spark(S,t,e){const u=(t-e.t0)/(e.dur||.26);if(u<0||u>1)return;const z=S.cam.z,x=S.X(e.x),y=S.Y(e.y)-e.h*z,c=TONE[e.code]||TONE.zhangfei,big=e.big||1,d=e.dir,n=e.kind=='parry'?9:13,base=e.kind=='up'?-1.1:e.kind=='slam'?1.1:e.kind=='cut'?.35:0,sp=e.kind=='thrust'?.55:e.kind=='parry'?PI:1.05,o=1-(1-u)**3;
 for(let i=0;i<n;i++){const r=hash(i*7.3+e.t0*13),a=base+(i/(n-1)*2-1)*sp+(r-.5)*.3,L=(12+22*hash(i+e.t0*31))*z*big,r0=(5+o*30*big*(.7+r*.6))*z,r1=r0+L*(1-u)*(1-u),cx=cos(a)*d,cy=sin(a);if(u<.8)S.line(x+cx*r0,y+cy*r0*.8,x+cx*r1,y+cy*r1*.8,e.kind=='parry'?(i%3?PAPER:GOLD):i%3==0?PAPER:i%3==1?c[1]:INK,i%3==1?3*z:2*z,1-u*.5,.8)}
 if(u<.42){const q=(1-u/.42),r=(e.kind=='parry'?11:15)*z*big*(.6+q*.5);for(const[w,col]of[[5,INK],[3,PAPER]])for(let i=0;i<4;i++){const a=i*PI/4+.35+e.t0,k=i%2?.55:1;S.line(x-cos(a)*r*k,y-sin(a)*r*k*.8,x+cos(a)*r*k,y+sin(a)*r*k*.8,col,w*z*(.5+q*.5),1,.9)}}
 for(let i=0;i<8;i++){const v=60+90*hash(i*3+e.t0),a=base*.5+(hash(i*5+e.t0)-.5)*2.2,T=u*(e.dur||.26)*1.5;S.rect(x+cos(a)*v*T*d*z,y+(sin(a)*v*T-34*T+190*T*T)*z,2*z,2*z,i%2?c[2]:INK,1.1-u)}}
export function dust(S,t,e){const T=e.dur||.55,u=(t-e.t0)/T;if(u<0||u>1)return;const z=S.cam.z,n=e.n||6,c=e.c||[hex('#e6cf9f'),hex('#b89766')];for(let i=0;i<n;i++){const r=hash(i*9.1+e.t0*17),q=hash(i*4.7+e.t0*5),dx=((e.dir?e.dir*(.4+r):(i/(n-1||1)*2-1))*(e.spread||26))*(1-(1-u)**2),R=(2.5+q*4.5)*(e.big||1)*(.55+u*.8)*z;puff(S,S.X(e.x+dx+(r-.5)*8),S.Y(e.y)-(1+q*9*u*(e.big||1))*z,R*1.5,c[i%2],(.95-u)*1.05,i+e.t0)}}
// 땅에 남는 자국
export function mark(S,t,e){const u=t-e.t0;if(u<0)return;const z=S.cam.z,x=S.X(e.x),y=S.Y(e.y),a=e.a||.62,g=smooth(u/.12);if(e.kind=='crack'){for(let i=0;i<9;i++){let px=x,py=y,an=i/9*TAU+hash(i+e.t0)*.5;const L=(16+34*hash(i*3+e.t0))*(e.size||1)*g;for(let k=0;k<5;k++){const nx=px+cos(an)*L/5*z*1.5,ny=py+sin(an)*L/5*z*.5;S.line(px,py,nx,ny,INK,max(1,round((3-k*.6)*z)),a+.2);px=nx;py=ny;an+=(hash(i*11+k+e.t0)-.5)*1.1}}S.disc(x,y,15*z*(e.size||1),4.5*z,INK,a)}
 else if(e.kind=='scar'){for(let i=0;i<=40;i++){const q=i/40*g,an=-.95+q*1.9;S.disc(x+(sin(an)*(e.size||46))*z,y+(1-cos(an))*(e.size||46)*-.25*z,(3.4*sin(PI*i/40)+.6)*z,(1.6*sin(PI*i/40)+.5)*z,INK,a)}}
 else if(e.kind=='line'){S.line(x,y,S.X(e.x+(e.x2-e.x)*g),y,INK,2*z,a,.8)}
 else if(e.kind=='burn'){for(let i=0;i<14;i++)S.disc(S.X(e.x+(hash(i*3+e.t0)-.5)*(e.size||120)),S.Y(e.y+(hash(i*7+e.t0)-.5)*18),(5+9*hash(i+e.t0))*z,(1.5+2*hash(i*5))*z,INK,a*.75*g)}}
// 땅을 치고 번지는 고리와 돌조각
export function quake(S,t,e){const u=(t-e.t0)/.62;if(u<0||u>1)return;const z=S.cam.z,x=S.X(e.x),y=S.Y(e.y),o=1-(1-u)**2.4,c=TONE[e.code];const K=e.size||1;for(const[r,w,q,a]of[[150,10,INK,1.15],[142,7,PAPER,1.2],[126,6,c[1],1.1],[104,4,c[2],1]])S.ring(x,y,(12+r*K*o)*z,(4+r*K*.3*o)*z,max(1,round(w*(1-u)*z)),q,a-1.3*u);
 for(let i=0;i<16;i++){const r=hash(i*3.3+e.t0),q=hash(i*8.7+e.t0),T=u*.62,X=x+((r-.5)*2*150*T+(r-.5)*30)*z,Y=y-(110+130*q)*T*z+520*T*T*z;if(Y>y+6*z)continue;const s=(2+q*3.4)*z;S.rect(X-1,Y-1,s+2,s+2,INK);S.rect(X,Y,s,s,i%2?hex('#c79a5e'):hex('#8d6a48'))}}

// 고유 기술이 닿을 자리: 땅에 먹선으로 먼저 보여 줘서, 보는 사람도 왜 피하는지 알 수 있어요.
export function area(S,t,e){const{a,shape:[k,A,B],dir:d,end,t0}=e,u=clamp((t-t0)/.35),q=clamp((end-t)/.12),z=S.cam.z,c=e.red?hex('#8f2a1c'):hex('#27457c'),p=k=='spot'?{x:e.x,y:e.y}:a.posAt(t0),al=.95*q*(e.cut&&t>end-.05?.3:1),P=[];if(q<=0)return;const add=(x,y)=>P.push([S.X(x),S.Y(y)]),K=1.6;
 if(k=='spot'||k=='ring'){const cx=p.x+(k=='ring'?B*d:0);for(let i=0;i<=48;i++){const g=i/48*TAU;add(cx+cos(g)*A*u,p.y+sin(g)*A*u/K)}}
 else if(k=='arc'){for(let i=0;i<=30;i++){const g=(i/30-.5)*2.1;add(p.x+d*cos(g)*A*u,p.y+sin(g)*A*u*.44)}add(p.x-d*14,p.y);P.push(P[0])}
 else if(k=='cone'){add(p.x,p.y);for(let i=0;i<=30;i++){const g=(i/30-.5)*1.42;add(p.x+d*cos(g)*A*u,p.y+sin(g)*A*u*.72)}P.push(P[0])}
 else{const x0=p.x+d*(k=='lane'?24:12),x1=p.x+d*A*u,h=B/K;add(x0,p.y-h);add(x1,p.y-h);add(x1,p.y+h);add(x0,p.y+h);P.push(P[0])}
 const g=(t*1.1)%1,ys=P.map(p=>p[1]),y0=max(0,floor(min(...ys))),y1=min(S.h-1,ceil(max(...ys)));for(let y=y0;y<=y1;y++){const X=[];for(let i=1;i<P.length;i++){const[a0,b0]=P[i-1],[a1,b1]=P[i];if((b0<=y)!=(b1<=y))X.push(a0+(a1-a0)*(y-b0)/(b1-b0))}X.sort((m,n)=>m-n);for(let i=0;i+1<X.length;i+=2)for(let x=max(0,ceil(X[i]));x<X[i+1]&&x<S.w;x++)if(((x+y*2+floor(t*16))%11)<2)S.dt(x,y,c,.5*al)}
 for(let i=1;i<P.length;i++)S.line(P[i-1][0],P[i-1][1],P[i][0],P[i][1],c,max(1,round(2.6*z)),al)}
// 물에 떨어질 때와 올라올 때의 물보라
export function splash(S,t,e){const u=(t-e.t0)/.7;if(u<0||u>1)return;const z=S.cam.z,x=S.X(e.x),y=S.Y(e.y+16),C=['#f4f8f6','#a9cbd6','#4f7f97'].map(hex);S.ring(x,y,(10+62*u)*z,(4+20*u)*z,2,C[0],1.1-u);S.ring(x,y,(4+44*u)*z,(2+14*u)*z,2,C[1],1-u);for(let i=0;i<26;i++){const r=hash(i*3.1+e.t0),q=hash(i*7.7+e.t0),T=u*.7,X=x+((r-.5)*170*T+(r-.5)*26)*z,Y=y-(150+150*q)*T*z+560*T*T*z;if(Y<y+4)S.rect(X,Y,(1.5+3*q)*z,(2+4*q)*z,C[i%3],1.2-u)}}
// ── 관우: 날이 지나간 길을 따라 몸을 튼 먹룡 ─────────────────────
const HEAD=['....gg......................','.....ggg........gg..........','......aggg....aagga.........','..a....aagggaabbgga.........','.aca.....aagggbbba..........','.acca..aaabbbbbbbbaaa.......','..accaabbbbbbbggggbbbaaa....','aa.accbbbbbdbbbeiabbbbbbaa..','accaccbbbdddbbbeeabbbbbddba.','.acccbbbbbddbbbbbbbbbbbaibba','..accbbbbbbbbbbbbbbbbbbbbbba','aaacccbbbbbbbbbaaffaafaaafa.','acccccccbbbbbaffffeffeffef..','.aacccccbbbbafffffffffff....','...acccccbbbaffffffeffa.....','..aacccccbbbbaffefaabbba....','.accaaccccbbbbaaaabbbba.....','.aa..aacccccbbbbbbbbaa......','.......aaaccccccbaaa........','..........aaaaaaa...........'];
const DRAGON=['#2c6e48','#1d4f35','#5aa873','#e9e2b4','#b9b27c','#8e1f1a'].map(hex);
export function dragon(S,t,e){const{A,t0,hit,end}=e;if(t<t0||t>end)return;const z=S.cam.z*(e.k||1),DR=e.c?[...e.c,DRAGON[5]]:DRAGON,way=e.path,tip=q=>bladeAt(S,A,q,9),h0=hit-.004,o=way?smooth((t-t0)/.24):smooth((t-hit+.24)/.24),fade=clamp((end-t)/.3)*lerp(.55,1.2,o)*(e.a??1),len=e.len||.17+.25*o;
 // 벤 뒤에는 날이 가던 방향 그대로 땅을 스치고 솟구쳐요.
 let after=null;if(!way&&t>h0){const a=tip(h0-.03)[1],b=tip(h0)[1];let x=b[0],y=b[1],g=Math.atan2(b[1]-a[1],b[0]-a[0]);const d=Math.cos(g)<0?-1:1,g1=d>0?-.62:PI+.62,g0=d>0?clamp(g,-.2,1.05):PI-clamp(PI-(g<0?g+TAU:g),-.2,1.05);after=[[x,y]];for(let q=0;q<t-h0+.012;q+=.01){const k=smooth(q/.2),v=(860-900*q)*z*.01,w=lerp(g0,g1,k)+.16*sin(q*15);x+=Math.cos(w)*v;y+=Math.sin(w)*v;after.push([x,y])}}
 const at=way||(q=>{if(q<=h0||!after)return tip(min(q,h0))[1];const k=(q-h0)/.01,i=min(after.length-2,floor(k)),f=k-i;return[lerp(after[i][0],after[i+1][0],f),lerp(after[i][1],after[i+1][1],f)]});
 const P=[],N=54;let L=0;for(let i=0;i<=N;i++){const q=t-len*i/N;if(q<t0)break;const p=at(q),b=P.at(-1);if(b)L+=hypot(p[0]-b.x,p[1]-b.y);P.push({x:p[0],y:p[1],L})}if(P.length<5||L<8)return;
 for(let i=0;i<P.length;i++){const a=P[max(0,i-1)],b=P[min(P.length-1,i+1)],m=hypot(b.x-a.x,b.y-a.y)||1,p=P[i],v=p.L/max(L,60);p.nx=-(b.y-a.y)/m;p.ny=(b.x-a.x)/m;const w=sin(p.L*.045-t*13)*4*z*v*o;p.x+=p.nx*w;p.y+=p.ny*w;p.w=lerp(2.2,9.2,o)*z*(v<.12?.72+v*2.4:Math.pow(1-v,.62)*1.07)+.8}
 const up=P[0].x>P[min(8,P.length-1)].x?1:-1,shade=(u,v,x,y)=>{if(B4[(y&3)*4+(x&3)]>=fade)return 0;v*=-up;if(abs(v)>.8)return INK;if(o<.3)return v<.1?DR[2]:DR[0];if(v<-.28){const k=(u/z)%5;return k<1.1?DR[4]:DR[3]}const r=floor((v+.28)*3.4),k=((u/z+r*2.5)%5);return k<1.2?DR[1]:v>.5&&k>3?DR[2]:DR[0]};
 // 갈기
 if(o>.3)for(let i=2;i<P.length-3;i+=2){const p=P[i],q=P[i+2],s2=-up,l=(5.5+3*hash(i))*z*(1-p.L/L*.6),bx=p.x+p.nx*s2*-p.w*.8,by=p.y+p.ny*s2*-p.w*.8,tx=q.x+q.nx*s2*-(q.w+l),ty=q.y+q.ny*s2*-(q.w+l);S.line(bx,by,tx,ty,INK,3.4*z,fade,.6);S.line(bx,by,tx,ty,i%4?RED:GOLD,1.8*z,fade,.6)}
 for(let i=0;i<P.length-1;i++){const a=P[i],b=P[i+1],m=(p,s2)=>[p.x+p.nx*p.w*s2,p.y+p.ny*p.w*s2,p.L,-s2];S.tri(m(a,-1),m(a,1),m(b,1),shade);S.tri(m(a,-1),m(b,1),m(b,-1),shade)}
 if(o<.45)return;// 머리: 돌려 놓은 자리의 점을 거꾸로 찾아 구멍 없이 찍어요.
 const h=P[0],b=P[min(4,P.length-1)],dx=h.x-b.x,dy=h.y-b.y,m=hypot(dx,dy)||1,ex=dx/m,ey=dy/m,q=1.28*z,R=20*q,pal={a:INK,b:DR[0],c:DR[1],d:DR[2],e:PAPER,i:INK,f:DR[5],g:GOLD};for(let y=-R;y<=R;y++)for(let x=-R;x<=R;x++){const lx=x*ex+y*ey,ly=(-x*ey+y*ex)*up,i=floor(lx/q+11),j=floor(ly/q+10),ch=HEAD[j]?.[i];if(ch&&ch!='.')S.dt(h.x+x,h.y+y,pal[ch],fade)}
 for(const s2 of[-1,1]){let x=h.x+(ex*14-ey*s2*2*up)*q,y=h.y+(ey*14+ex*s2*2*up)*q;for(let k=0;k<13;k++){const nx=x-ex*3*q+(-ey)*s2*(1.9-k*.2)*q,ny=y-ey*3*q+ex*s2*(1.9-k*.2)*q+sin(t*15+k*.7+s2)*z;S.line(x,y,nx,ny,k<9?GOLD:RED,max(1,round(1.5*z)),fade);x=nx;y=ny}}}
// 초승달 검기: 베고 난 획이 앞으로 뻗어 나가요.
export function wave(S,t,e){const T=e.dur||.42,u=(t-e.t0)/T;if(u<0||u>1)return;const c=e.tone||TONE[e.code],z=S.cam.z,R=(e.size||58)*z*(.8+.35*u),x=S.X(e.x+e.dir*e.dist*(1-(1-u)**1.7)),y=S.Y(e.y+(e.dy||0)*u)-e.h*z,a=1.3-u*1.15;for(let i=0;i<=70;i++){const g=(i/70*2-1)*1.15,w=(1-Math.pow(abs(i/35-1),2.2))*(17-7*u)*z*(e.fat||1);for(let k=0;k<w;k+=.8){const v=k/w,r=R-k,X=x+cos(g)*r*e.dir-R*.55*e.dir,Y=y+sin(g)*r*.95;S.dt(X,Y,v<.16?PAPER:v<.4?c[0]:v<.75?c[1]:c[2],a*(1.15-v*.75))}}}

// ── 제갈량: 비바람 ────────────────────────────────────────
const NW=256,NH=128,NOISE=(()=>{const g=new Float32Array(NW*NH);for(let o=0,f=8,a=.5;o<4;o++,f*=2,a*=.5)for(let y=0;y<NH;y++)for(let x=0;x<NW;x++){const X=x/NW*f,Y=y/NH*f*.5,i=floor(X),j=floor(Y),u=smooth(X-i),v=smooth(Y-j),h=(p,q)=>hash((p%f+f)%f*17.3+(q%(f/2))*91.7+o*7);g[y*NW+x]+=a*lerp(lerp(h(i,j),h(i+1,j),u),lerp(h(i,j+1),h(i+1,j+1),u),v)}return g})();
export const noise=(x,y)=>NOISE[(floor(y)&NH-1)<<8|floor(x)&NW-1];// 판 크기가 2의 거듭제곱이라 나머지 대신 비트로 잘라요
export const stormK=(t,e)=>{if(t<e.t0||t>e.t1+.7)return 0;const g=smooth((t-e.t0)/(e.hit-e.t0))*.6+.4*smooth((t-e.hit+.1)/.2);return g*(1-smooth((t-e.t1+.25)/.8))};
export function stormBack(S,t,e){const k=stormK(t,e);if(!k)return;const{w,fb}=S,C=[hex('#15131f'),hex('#262637'),hex('#3d4056'),hex('#666c82')],d=e.dir,hC=round(S.sky?clamp(S.Y(S.sky)+22*S.cam.z,S.h*.17,S.h*.46):S.h*.44);
 for(let y=0;y<hC;y++){const g=(1-y/hC)*1.25*k+k*.12;let q=0;const wv=sin(y*.05+t*.9)*7;for(let x=0;x<w;x++){if(!(x&1)){const X=x-d*t*46;q=(noise(X*.62+wv,y*1.1+t*5)+.38*noise(X*1.7+t*20,y*2.2))*1.05+g-1.12}if(q<=-.05)continue;const b=B4[(y&3)*4+(x&3)];if(q<.05&&b>(q+.05)*10)continue;fb[y*w+x]=q>.42?C[0]:q>.22?(b<(q-.22)*5?C[0]:C[1]):q>.09?(b<(q-.09)*7.6?C[1]:C[2]):b<q*11?C[2]:C[3]}}
 twister(S,t,e,-1)}
export function stormFront(S,t,e){const k=stormK(t,e);if(!k)return;const{w,h}=S,d=e.dir,z=S.cam.z;twister(S,t,e,1);
 // 바람 줄기
 const n=30;for(let i=0;i<n;i++){const r=hash(i*3.7),q=hash(i*9.2),sp=(520+420*q)*(.5+.6*k),L=(46+88*r)*(.6+.6*k),x=((r*997+t*sp)%(w+240))-120,X=d>0?x:w-x,y0=(.13+.8*hash(i*5.1))*h;if(q>k*1.15)continue;let px=null;for(let j=0;j<=16;j++){const u=j/16,xx=X-d*L*(1-u),yy=y0+sin(xx*.017+i)*9+sin(xx*.041+i*2+t*3)*3;if(px)S.line(px[0],px[1],xx,yy,i%3?hex('#dfe8e8'):hex('#9db0ba'),i%5==0?2:1,sin(PI*u)*1.1*k);px=[xx,yy]}}
 // 비
 const rk=smooth((t-e.hit+.25)/.3)*k;for(let i=0;i<170*rk;i++){const r=hash(i*1.7),q=hash(i*6.3),v=620+240*q,y=((q*733+t*v)%(h+40))-20,x=((r*(w+320)+t*v*.62)%(w+320))-160,X=d>0?x:w-x,L=9+8*r;S.line(X,y,X-d*L*.6,y-L,i%4?hex('#c4d2da'):hex('#8fa3b3'),1,.85);if(i%6==0){const gx=hash(i*4.1+floor(t*9))*w,gy=S.Y(262+370*hash(i*2.9+floor(t*9)));S.px(gx-2,gy-1,hex('#dfe8e8'));S.px(gx+2,gy-1,hex('#dfe8e8'));S.px(gx,gy,hex('#9db0ba'))}}
 // 번개: 화면 전체는 번쩍이지 않고 줄기만 그려요. 꺾인 곳을 반으로 나눠 가며 흔들어 잔가지를 내요.
 for(const h0 of e.bolts||[]){const u=(t-h0.t)/.24;if(u<0||u>1)continue;const sd=h0.t*7+(u>.4?9:0),X=S.X(h0.x),Y1=S.Y(h0.y)-14*z,bolt=(a,b,am,sd,wd)=>{let P=[a,b];for(let k=0;k<5;k++){const Q=[P[0]];for(let i=1;i<P.length;i++){const p=P[i-1],q=P[i],r=(hash(sd+k*31+i*3.3)-.5)*am;Q.push([(p[0]+q[0])/2+r,(p[1]+q[1])/2+r*.25],q)}P=Q;am*=.56}for(const[w,c]of[[wd+3,INK],[wd,PAPER]])for(let i=1;i<P.length;i++)S.line(P[i-1][0],P[i-1][1],P[i][0],P[i][1],c,max(1,round(w*(1-u*.65)*(1-i/P.length*.4))),1.25-u);return P},M=bolt([X-d*(26+30*hash(sd)),-6],[X,Y1],84,sd,2.4);for(let k=0;k<4;k++){const p=M[5+floor(hash(sd+k*5)*20)],s2=hash(sd+k*9)<.5?-1:1;bolt(p,[p[0]+s2*(18+30*hash(sd+k)),p[1]+20+34*hash(sd+k*3)],22,sd+k*13,1)}}}
function twister(S,t,e,side){const a=smooth((t-e.hit+.3)/.35)*(1-smooth((t-e.t1+.3)/.5));if(a<=0)return;const z=S.cam.z,{w,h,fb}=S,X=S.X(e.x+e.dir*(t-e.hit)*16),Y=S.Y(e.y)+5*z,H=176*a*z,C=[PAPER,hex('#c3d0d4'),hex('#8398a6'),hex('#4b5c70'),hex('#2a3244')];
 // 깔때기 겉면을 한 줄씩: 앞면은 밝은 줄기만 성기게, 뒷면은 어둡게 채워서 휘말린 사람이 보여요.
 for(let y=max(0,floor(Y-H));y<min(h,Y+3*z);y++){const v=(Y-y)/H,rx=(11+64*Math.pow(max(0,v),1.3)+2.5*sin(t*9+v*20))*z*a,cx=X+(sin(v*4.2+t*5.2)*13*v+sin(v*9-t*7)*4*v)*z,ed=v>.86?(1-v)/.14:1;for(let x=max(0,ceil(cx-rx));x<min(w,cx+rx);x++){const n=(x-cx)/rx,g=Math.asin(n),th=side>0?g:PI-g,q=noise((th/TAU+t*(1.7-.7*v)+v*.9)*256,(v*150+sin(th)*7)*2.1)+.42*noise((th/TAU+t*2.3)*512,v*620),rim=n*n*n*n,b=B4[(y&3)*4+(x&3)],D=(side>0?(q-.74)*3.2+rim*.55:(q-.44)*2.6+.2+rim*.5)*a*ed;if(D<=b)continue;fb[y*w+x]=side>0?(q>.98?C[0]:q>.84?C[1]:C[2]):(q>.96?C[2]:q>.72?C[3]:C[4])}}
 for(let i=0;i<26;i++){const v=hash(i*3.9),ph=t*(7+4*hash(i))+i*1.7,rx=(24+66*v)*z*a;if((sin(ph)>0)!=(side>0))continue;const x=X+cos(ph)*rx,y=Y-(8+150*((v+t*.5*hash(i*2))%1))*z*a+sin(ph)*rx*.22,s2=(1.6+2.4*hash(i*7))*z;S.rect(x-1,y-1,s2+2,s2*.7+2,INK,a);S.rect(x,y,s2,s2*.7,i%3?hex('#a9905c'):hex('#d9c48f'),a)}}
// 뭉게뭉게한 연기와 흙먼지: 둥근 점무늬가 되지 않게 얼룩으로 모양을 깨요.
export function puff(S,x,y,r,c,a,sd=0){if(a<=0||r<1)return;for(let j=-r;j<=r;j++)for(let i=-r;i<=r;i++){const d=Math.sqrt(i*i+j*j*1.5)/r,m=noise(i*3.1/S.cam.z+sd*57,j*3.1/S.cam.z+sd*23);if(d+(m-.47)*1.5>.86)continue;S.dt(x+i,y+j,c,a*(1.25-d))}}

// ── 주유: 바람을 탄 불길 ───────────────────────────────────
const FIRE=['#2a1218','#4a1316','#7a1a16','#a8281a','#c4401c','#dc6424','#ea8a30','#f0ae48','#f6d280','#fbeec4'].map(hex);
export class Blaze{constructor(w=300,h=78){this.w=w;this.h=h;this.a=new Float32Array(w*h);this.n=0;this.t=-1}
 step(t,src,wind){if(this.t<0||t<this.t||t-this.t>.5){this.a.fill(0);this.t=t}while(this.t+1/110<=t){this.t+=1/110;this.n++;const{a,w,h}=this;for(let x=0;x<w;x++)a[(h-1)*w+x]=src(x/w,this.t);for(let y=0;y<h-1;y++)for(let x=0;x<w;x++){const r=hash(x*1.31+y*7.7+this.n*3.17),s=x-wind+floor(r*3)-1,b=s<0||s>=w?0:a[(y+1)*w+s];a[y*w+x]=max(0,b-(r*.021+.001))}}}
 draw(S,x0,y,flip,k=1){const{a,w,h}=this,z=S.cam.z;for(let j=0;j<h*z;j++)for(let i=0;i<w*z;i++){const v=a[floor(j/z)*w+floor(i/z)];if(v<.13)continue;const wb=(2.6*sin(i*.05/z)+2*sin(i*.13/z+1.7))*z;const q=min(9,v*10.5),n=floor(q),X=S.X(x0+(flip?-1:1)*i/z),Y=S.Y(y)-(h*z-j)+2+wb,lo=min(1,(h*z-j)/(5*z)+hash(floor(i/2))*.4);S.dt(X,Y,FIRE[n],(n<2?.55*k:n<3?.8*k:k)*lo)}}}
export function embers(S,t,e){const k=smooth((t-e.t0)/.2)*(1-smooth((t-e.t1)/.6));if(k<=0)return;for(let i=0;i<44;i++){const r=hash(i*2.3),q=hash(i*7.9),T=((t*(.7+q*.6)+r)%1),x=e.x0+(e.x1-e.x0)*hash(i*3+floor(t*(.7+q*.6)+r))+e.dir*70*T,y=e.y-14-T*(70+60*q)-6*sin(T*9+i);S.rect(S.X(x),S.Y(y),i%4?1:2,i%4?1:2,FIRE[floor(4+5*(1-T))],k*(1.1-T))}
 for(let i=0;i<9;i++){const T=((t*.5+hash(i*5))%1),n=floor(t*.5+hash(i*5)),x=e.x0+(e.x1-e.x0)*hash(i*9+n*3)+e.dir*50*T;puff(S,S.X(x),S.Y(e.y-52-T*78),(9+17*T)*S.cam.z,hex('#2b2028'),k*(.75-T*.75),i+n)}}

// ── 장비: 함성 ────────────────────────────────────────────
// 소리의 벽: 붓으로 그은 두꺼운 초승달이 겹겹이 밀려나가고, 훑고 간 땅에서 흙이 뒤집혀요.
export function roar(S,t,e){const{A,t0,t1}=e;if(t<t0||t>t1+.5)return;const J=A.J,z=S.cam.z*S.scale(A.s.y),o=J.head.o,d=A.dir,[x,y]=S.at(A,[o[0]+J.head.F.f[0]*9,o[1]+3]),C=[INK,PAPER,hex('#a33a26'),hex('#4a1a18')];
 for(let i=0;i<9;i++){const b=t0+i*.14;if(b>t1)break;const u=(t-b)/.72;if(u<0||u>1)continue;const r=(18+300*(1-(1-u)**1.7))*z,w=max(2,(i%2?13:31)*(1-u*.7)*z),n=ceil(r*1.75);
  for(let j=0;j<=n;j++){const v=j/n*2-1,g=v*.8,r2=r+(noise(v*120+i*40,u*60)-.45)*30*z*(.3+u),ed=1-abs(v)**5,W=w*(.3+.7*ed),br=.62+.75*noise(v*170+i*9,i*31);for(let k=0;k<W;k++){const q=k/W;S.dt(x+cos(g)*(r2-k)*d,y+sin(g)*(r2-k)*.92,C[q<.14?0:q<.52?1:q<.8?2:3],(1.3-u*1.1)*ed*br*(q>.8?.6:1))}}
  for(let k=0;k<6;k++)puff(S,x+d*(r*.97-k*7*z),S.Y(A.s.y-14+k*8),(7+13*u)*z,k%2?hex('#e6cf9f'):hex('#a98b5e'),(1-u)*1.05,i*3+k)}
 // 날아가는 흙덩이
 for(let i=0;i<22;i++){const T0=t0+.05+hash(i*2.9)*(t1-t0),T=t-T0;if(T<0||T>.6)continue;const v=(260+240*hash(i*5.1))*z,s=(2+3.5*hash(i))*z,X=x+d*(30*z+v*T),Y=S.Y(A.s.y+(hash(i*7)-.5)*46)-((60+110*hash(i*3))*T-420*T*T)*z;S.rect(X-1,Y-1,s+2,s+2,INK,1.3-T*2);S.rect(X,Y,s,s,i%2?hex('#8d6a48'):hex('#c79a5e'),1.3-T*2)}
 const q=clamp((t-t0)/.12)*(1-smooth((t-t1)/.25));for(let i=0;i<11;i++){const g=(i/10*2-1)*.7,r0=13*z,r1=(30+30*hash(i*3+floor(t*14)))*z;S.line(x+cos(g)*r0*d,y+sin(g)*r0,x+cos(g)*r1*d,y+sin(g)*r1,i%2?PAPER:INK,(i%2?3:4)*z,q,.8)}}
// 장료: 꿰뚫고 간 줄. 창끝에는 바람이 갈라지는 날개가 서요.
export function pierce(S,t,e){const u=(t-e.t0)/.62;if(u<0||u>1)return;const z=S.cam.z,c=TONE[e.code],x0=S.X(e.x0),x1=S.X(lerp(e.x0,e.x1,smooth(u/.16))),y=S.Y(e.y)-e.h*z,o=1-u,d=sign(x1-x0)||1;
 for(const[k,w,q]of[[0,17,c[2]],[0,12,c[1]],[0,6,c[0]],[0,3,PAPER],[-15,3,c[0]],[13,2,c[1]],[-26,2,c[1]],[23,2,c[2]],[-38,1,PAPER],[34,1,c[0]]])S.line(lerp(x0,x1,u*.55),y+k*z,x1-abs(k)*1.2*z*d,y+k*z*(1+u*.35),q,max(1,round(w*z*o)),v=>(.08+v*1.2)*(1.3-u*1.15)*(.7+.6*noise(v*90+k,k*7)),.35);
 if(u<.7)for(const s of[-1,1])for(let i=0;i<=16;i++){const v=i/16,q=(1-v)*(6*o)*z+1;S.rect(x1-d*(v*v*58-6)*z,y+s*(3+v*36*(1+u))*z,q,q,v<.35?PAPER:c[v<.7?0:1],(1.25-u*1.6)*(1.1-v*.6))}
 for(let i=0;i<9;i++)puff(S,lerp(x0,x1,(i+.5)/9),S.Y(e.y)-(3+16*u)*z,(6+13*u)*z,i%2?hex('#e6cf9f'):hex('#b89766'),(1-u)*.95,i+e.t0)}
// 집중선(고정된 자리에서만 그려 번쩍이지 않아요)
export function rays(S,x,y,c,seed,a=1){for(let i=0;i<34;i++){const g=(i+hash(i+seed)*.8)/34*TAU,r0=(86+56*hash(i*3+seed))*S.h/270;for(let r=r0;r<360;r+=1.5){const w=max(1,(r-r0)*.034);S.rect(x+cos(g)*r*1.25,y+sin(g)*r*.82,w,w,c,a)}}}
