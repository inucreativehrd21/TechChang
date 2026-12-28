// 관절 인형 엔진: 3차원 뼈대에 원화 부위를 입히고, 매 프레임 도트로 다시 찍어요.
// 좌표(단위 = 키의 1/100): x 적 쪽, y 위, z 보는 사람 쪽. 가까운 팔이 오른팔(R), 먼 팔이 왼팔(L)이에요.
const D=Math.PI/180,{sin,cos,sqrt,max,min,abs,PI,atan2,floor}=Math;
export const hypot=(a,b,c=0)=>sqrt(a*a+b*b+c*c);// Math.hypot 은 느려요
export const clamp=(v,a=0,b=1)=>v<a?a:v>b?b:v, lerp=(a,b,t)=>a+(b-a)*t, smooth=t=>(t=clamp(t),t*t*(3-2*t));
const add=(a,b,k=1)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k],sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],len=a=>hypot(a[0],a[1],a[2]),mix=(a,b,t)=>[lerp(a[0],b[0],t),lerp(a[1],b[1],t),lerp(a[2],b[2],t)];
const norm=a=>{const l=len(a)||1;return[a[0]/l,a[1]/l,a[2]/l]},cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
export const vec={add,sub,dot,len,mix,norm,cross};

// ── 도트 찍기 ──────────────────────────────────────────────
export class Dots{
 constructor(w,h,ss=2){this.w=w;this.h=h;this.s=ss;this.W=w*ss;this.H=h*ss;const n=this.W*this.H;this.c=new Uint32Array(n);this.z=new Float32Array(n).fill(-1e9);this.out=new Uint8ClampedArray(w*h*4);this.zo=new Float32Array(w*h).fill(-1e9);this.b=[0,0,this.W,this.H]}
 // 지난번에 찍은 자리만 지워요.
 clear(){const[x0,y0,x1,y1]=this.b,{W,w,s}=this;for(let y=y0;y<y1;y++){this.c.fill(0,y*W+x0,y*W+x1);this.z.fill(-1e9,y*W+x0,y*W+x1)}
  const a=max(0,floor(x0/s)-1),b=min(w,floor(x1/s)+2);for(let y=max(0,floor(y0/s)-1);y<min(this.h,floor(y1/s)+2);y++){this.out.fill(0,(y*w+a)*4,(y*w+b)*4);if(s>1)this.zo.fill(-1e9,y*w+a,y*w+b)}this.b=[this.W,this.H,0,0]}
 // 꼭짓점 [x,y,z,u,v] (x,y는 도트 좌표), f는 밝기. 줄마다 채울 범위를 먼저 구해 빠르게 채워요.
 tri(a,b,c,t,f=1){
  const s=this.s,W=this.W,ax=a[0]*s-.5,ay=a[1]*s-.5,bx=b[0]*s-.5,by=b[1]*s-.5,cx=c[0]*s-.5,cy=c[1]*s-.5,ar=(bx-ax)*(cy-ay)-(cx-ax)*(by-ay);if(ar<1e-4&&ar>-1e-4||ar!==ar)return;
  let x0=floor(min(ax,bx,cx)),x1=floor(max(ax,bx,cx))+1,y0=floor(min(ay,by,cy)),y1=floor(max(ay,by,cy))+1;if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=this.H)y1=this.H-1;if(x0>x1||y0>y1)return;
  const B=this.b;if(x0<B[0])B[0]=x0;if(y0<B[1])B[1]=y0;if(x1>=B[2])B[2]=x1+1;if(y1>=B[3])B[3]=y1+1;
  const i=1/ar,g1=(cy-ay)*i,h1=-(cx-ax)*i,g2=-(by-ay)*i,h2=(bx-ax)*i,g0=-g1-g2,m=t.m,px=t.px,tw=t.w,th=t.h,Z=this.z,C=this.c,e=-1e-3,
   za=a[2],zb=b[2]-za,zc=c[2]-za,ua=a[3]*m,ub=b[3]*m-ua,uc=c[3]*m-ua,va=a[4]*m,vb=b[4]*m-va,vc=c[4]*m-va,dz=zb*g1+zc*g2,du=ub*g1+uc*g2,dv=vb*g1+vc*g2,sh=f!==1;
  for(let y=y0;y<=y1;y++){const Y=y-ay,a1=(x0-ax)*g1+Y*h1,a2=(x0-ax)*g2+Y*h2,a0=1-a1-a2;let lo=0,hi=x1-x0;
   if(g1>0){const q=(e-a1)/g1;if(q>lo)lo=q}else if(g1<0){const q=(e-a1)/g1;if(q<hi)hi=q}else if(a1<e)continue;
   if(g2>0){const q=(e-a2)/g2;if(q>lo)lo=q}else if(g2<0){const q=(e-a2)/g2;if(q<hi)hi=q}else if(a2<e)continue;
   if(g0>0){const q=(e-a0)/g0;if(q>lo)lo=q}else if(g0<0){const q=(e-a0)/g0;if(q<hi)hi=q}else if(a0<e)continue;
   lo=Math.ceil(lo);hi=floor(hi);if(lo>hi)continue;const w1=a1+lo*g1,w2=a2+lo*g2;let z=za+w1*zb+w2*zc,u=ua+w1*ub+w2*uc,v=va+w1*vb+w2*vc,k=y*W+x0+lo;
   for(let n=hi-lo;n>=0;n--,k++,z+=dz,u+=du,v+=dv){if(z<=Z[k])continue;let U=u|0,V=v|0;if(U<0)U=0;else if(U>=tw)U=tw-1;if(V<0)V=0;else if(V>=th)V=th-1;let q=px[V*tw+U];if((q>>>24)<118)continue;
    if(sh){let r=(q&255)*f,g=(q>>8&255)*f,l=(q>>16&255)*f;q=(l>255?255:l)<<16|(g>255?255:g)<<8|(r>255?255:r)}C[k]=q|0xff000000;Z[k]=z}}}
 quad(a,b,c,d,t,f){this.tri(a,b,c,t,f);this.tri(a,c,d,t,f)}
 // 겹쳐 찍은 점을 줄이고 바깥 먹선과 깊이가 갈리는 안쪽 선을 넣어요. 그린 자리(box)만 훑어요.
 finish({line=[22,14,18],inner=.5,gap=5,tint=null}={}){
  const{w,h,s,W,c,z,out,zo,b:B}=this,need=s*s/2,x0=max(0,floor(B[0]/s)-1),x1=min(w,floor((B[2]-1)/s)+2),y0=max(0,floor(B[1]/s)-1),y1=min(h,floor((B[3]-1)/s)+2);this.box=[x0,y0,x1,y1];if(x1<=x0)return out;
  if(s==1){const O=this.o32||(this.o32=new Uint32Array(out.buffer)),L=(0xff000000|line[2]<<16|line[1]<<8|line[0])>>>0;for(let y=y0;y<y1;y++)for(let x=x0,o=y*w+x0;x<x1;x++,o++){const Z=z[o],l=x?z[o-1]:-1e9,r=x<w-1?z[o+1]:-1e9,u=y?z[o-w]:-1e9,d=y<h-1?z[o+w]:-1e9;if(Z<-1e8){if(l>-1e8||r>-1e8||u>-1e8||d>-1e8)O[o]=L;continue}
   let q=c[o];const k=(l>r?l:r)-Z>gap||(u>d?u:d)-Z>gap?inner:1;if(k!=1||tint){let R=(q&255)*k,G=(q>>8&255)*k,B=(q>>16&255)*k;if(tint){const t=tint[3];R+=(tint[0]-R)*t;G+=(tint[1]-G)*t;B+=(tint[2]-B)*t}q=0xff000000|B<<16|G<<8|R}O[o]=q}return out}
  if(s==2)for(let y=y0;y<y1;y++)for(let x=x0,o=y*w+x0,k=y*2*W+x0*2;x<x1;x++,o++,k+=2){const a=z[k],b=z[k+1],e=z[k+W],f=z[k+W+1],A=a>-1e8,B=b>-1e8;if(A?!B&&e<-1e8&&f<-1e8:B?e<-1e8&&f<-1e8:e<-1e8||f<-1e8)continue;// 가장 흔한 두 배 찍기는 네 점을 펼쳐서 셈해요
   let Z=a>b?a:b,r=0,g=0,l=0,m=0,q;if(e>Z)Z=e;if(f>Z)Z=f;Z-=gap;if(a>Z){q=c[k];r+=q&255;g+=q>>8&255;l+=q>>16&255;m++}if(b>Z){q=c[k+1];r+=q&255;g+=q>>8&255;l+=q>>16&255;m++}if(e>Z){q=c[k+W];r+=q&255;g+=q>>8&255;l+=q>>16&255;m++}if(f>Z){q=c[k+W+1];r+=q&255;g+=q>>8&255;l+=q>>16&255;m++}zo[o]=Z+gap;const p=o*4;out[p]=r/m;out[p+1]=g/m;out[p+2]=l/m;out[p+3]=255}
  else for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){const o=y*w+x,k0=y*s*W+x*s;let n=0,Z=-1e9;for(let j=0;j<s;j++)for(let i=0;i<s;i++){const v=z[k0+j*W+i];if(v>-1e8){n++;if(v>Z)Z=v}}if(n<need)continue;
   let r=0,g=0,b=0,m=0;Z-=gap;for(let j=0;j<s;j++)for(let i=0;i<s;i++){const k=k0+j*W+i;if(z[k]>Z){const q=c[k];r+=q&255;g+=q>>8&255;b+=q>>16&255;m++}}zo[o]=Z+gap;const p=o*4;out[p]=r/m;out[p+1]=g/m;out[p+2]=b/m;out[p+3]=255}
  for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){const o=y*w+x,p=o*4,Z=zo[o],l=x?zo[o-1]:-1e9,r=x<w-1?zo[o+1]:-1e9,u=y?zo[o-w]:-1e9,d=y<h-1?zo[o+w]:-1e9;
   if(Z<-1e8){if(l>-1e8||r>-1e8||u>-1e8||d>-1e8){out[p]=line[0];out[p+1]=line[1];out[p+2]=line[2];out[p+3]=255}continue}
   if((l>r?l:r)-Z>gap||(u>d?u:d)-Z>gap){out[p]*=inner;out[p+1]*=inner;out[p+2]*=inner}
   if(tint){const q=tint[3];out[p]+=(tint[0]-out[p])*q;out[p+1]+=(tint[1]-out[p+1])*q;out[p+2]+=(tint[2]-out[p+2])*q}}
  return out}
}
// 부위 그림을 절반씩 줄인 단계. 크기에 맞는 단계를 골라 찍어 도트 굵기를 맞춰요. 가는 끈(thin)은 줄여도 끊기지 않게 남겨요.
export function levels(px,w,h,thin=1){const L=[{px,w,h,m:1}];while(L.length<4&&min(w,h)>3){const W=max(1,w>>1),H=max(1,h>>1),q=new Uint32Array(W*H);for(let y=0;y<H;y++)for(let x=0;x<W;x++){let r=0,g=0,b=0,a=0;for(let j=0;j<2;j++)for(let i=0;i<2;i++){const c=px[min(h-1,y*2+j)*w+min(w-1,x*2+i)],A=c>>>24;r+=(c&255)*A;g+=(c>>8&255)*A;b+=(c>>16&255)*A;a+=A}q[y*W+x]=a?(min(255,(a/4*thin)|0)<<24|((b/a)|0)<<16|((g/a)|0)<<8|(r/a)|0)>>>0:0}px=q;w=W;h=H;L.push({px,w,h,m:L.at(-1).m/2})}return L}

// ── 뼈대 ───────────────────────────────────────────────────
export const BONES={hip:47.5,thigh:24.3,shin:24,ankle:4.4,hipW:5.2,waist:9,chest:17.5,shoW:13,up:17,fore:17,neck:4};
const frame=yaw=>{const c=cos(yaw*D),s=sin(yaw*D);return{f:[c,0,s],u:[0,1,0],r:[-s,0,c]}};
function tilt(F,lean,side){const l=lean*D,s=side*D;let u=norm([F.f[0]*sin(l)+F.r[0]*sin(s),cos(l)*cos(s),F.f[2]*sin(l)+F.r[2]*sin(s)]);const r=norm(sub(F.r,mul(u,dot(F.r,u)))),f=cross(u,r);return{f,u,r}}
const mul=(a,k)=>[a[0]*k,a[1]*k,a[2]*k],at=(O,F,l)=>[O[0]+F.f[0]*l[0]+F.u[0]*l[1]+F.r[0]*l[2],O[1]+F.f[1]*l[0]+F.u[1]*l[1]+F.r[1]*l[2],O[2]+F.f[2]*l[0]+F.u[2]*l[1]+F.r[2]*l[2]],into=(O,F,p)=>{const d=sub(p,O);return[dot(d,F.f),dot(d,F.u),dot(d,F.r)]};
export const frames={frame,tilt,at,into};
// 두 마디 관절: 어깨·엉덩이 S에서 T까지, 팔꿈치·무릎은 pole 쪽으로 접혀요.
export function ik(S,T,a,b,pole){let d=sub(T,S),L=len(d);const R=(a+b)*.998,over=max(0,L-R);if(over)L=R;const n=norm(d);L=max(L,abs(a-b)+.5);const x=(a*a-b*b+L*L)/(2*L),h=sqrt(max(0,a*a-x*x));let p=sub(pole,mul(n,dot(pole,n)));p=norm(p);return{j:add(add(S,n,x),p,h),e:add(S,n,L),over}}
export const STAND={px:0,py:0,pz:0,yaw:48,roll:0,tw:0,lean:4,side:0,hy:30,hp:0,hr:0, frx:-15,frz:9,fry:0,fra:55,frp:0, flx:15,flz:-7,fly:0,fla:12,flp:0, gf:0,gu:0,gr:0,az:0,el:60,edge:0,hR:0,hL:-26,onR:1,onL:1, rf:0,ru:-30,rr:4,lf:0,lu:-30,lr:-4, wind:1,gw:0,pl:0,ga:0,wx:0,wy:60,wz:16,tum:0,vl:0};// tum=앞으로 구른 각도, vl=사라진 정도(0~1)
export function solve(P,B,W){
 const J={P},pel=frame(P.yaw),pr=tilt(pel,P.lean*.25+(P.pl||0),P.roll||0);
 let o=[P.px,B.hip+P.py,P.pz];const foot={};
 for(const s of['r','l']){const F=frame(P['f'+s+'a']),t=P['f'+s+'p']*D,pv=t>=0?8.5:-3.2,y=P['f'+s+'y'];// 앞꿈치나 뒤꿈치를 축으로 발이 들려요
  const fwd=pv-pv*cos(t)+sin(t)*B.ankle,A=[P['f'+s+'x']+F.f[0]*fwd,y+B.ankle*cos(t)+abs(sin(t)*pv),P['f'+s+'z']+F.f[2]*fwd];foot[s]={A,F,p:P['f'+s+'p'],y}}
 const Lm=(B.thigh+B.shin)*.992,hw={r:1,l:-1};// 두 발이 닿는 높이까지 골반을 낮춰요(발이 미끄러지거나 뜨지 않게).
 for(let i=0;i<2;i++)for(const s of['r','l']){const h=at(o,pr,[0,0,B.hipW*hw[s]]),A=foot[s].A,q=Lm*Lm-(h[0]-A[0])**2-(h[2]-A[2])**2,top=A[1]+sqrt(max(1,q));if(h[1]>top)o=[o[0],o[1]-(h[1]-top),o[2]]}
 J.pel={o,F:pr};
 for(const s of['r','l']){const h=at(o,pr,[0,0,B.hipW*hw[s]]),k=foot[s],pole=norm(add(add(add(mul(pel.f,.75),k.F.f,.9),pel.r,hw[s]*.22),[0,-1,0],2.2*smooth((k.p-40)/35))),q=ik(h,k.A,B.thigh,B.shin,pole);J['hip'+s]=h;J['knee'+s]=q.j;J['ank'+s]=q.e;J['foot'+s]=k;J.legOver=max(J.legOver||0,q.over)}
 const waist=add(o,tilt(pel,P.lean*.5,P.side*.5).u,B.waist),ch=tilt(frame(P.yaw+P.tw),P.lean,P.side),C=add(waist,ch.u,B.chest);
 J.waist=waist;J.chest={o:C,F:ch};
 const hf=tilt(frame(P.hy),P.hp,P.hr),N=add(C,ch.u,B.neck);J.neck=N;J.head={o:N,F:hf};
 // 무기: 손이 닿지 않으면 무기를 몸 쪽으로 당겨 두 손이 자루에서 떨어지지 않게 해요.
 const e=P.el*D,a=P.az*D,d=[cos(e)*cos(a),sin(e),cos(e)*sin(a)];let G=at(C,ch,[P.gf,P.gu,P.gr]);if(P.gw)G=mix(G,at(C,frame(0),[P.gf,P.gu,P.gr]),P.gw);if(P.ga)G=mix(G,[P.wx,P.wy,P.wz],P.ga);if(W){const lo=min(G[1]+d[1]*W[0],G[1]+d[1]*W[1]);if(lo<1.5)G=[G[0],G[1]+(1.5-lo)*(1-P.ga),G[2]]}// ga=1: 땅에 꽂아 세운 무기, 그 밖에는 자루 끝이 땅을 뚫지 않게 들어 올려요
 const sho=(s,t)=>{const k=hw[s];let S=at(C,ch,[0,0,B.shoW*k]);const v=sub(t,S),up=clamp((t[1]-S[1])/20,0,1);S=add(S,ch.u,up*3);return add(S,norm(v),min(2.4,len(v)*.08))};
 const reach=(B.up+B.fore)*.99;
 for(let i=0;i<4;i++){let mv=[0,0,0],n=0;for(const s of['r','l']){if(!P[s=='r'?'onR':'onL'])continue;const t=add(G,d,P[s=='r'?'hR':'hL']),S=sho(s,t),v=sub(S,t),L=len(v);n++;if(L>reach)mv=add(mv,v,(L-reach)/L)}if(!n||len(mv)<.05)break;G=add(G,mv,(n>1?.8:1)*(1-P.ga))}
 const e0=[sin(e)*cos(a),-cos(e),sin(e)*sin(a)],e1=[-sin(a),0,cos(a)],g=(P.edge||0)*D;// 날이 서는 방향: 0 내려치기, 180 올려치기, ±90 가로 베기
 J.W={o:G,d,e:norm(add(mul(e0,cos(g)),e1,sin(g)))};
 for(const s of['r','l']){const on=P[s=='r'?'onR':'onL'],free=at(C,ch,s=='r'?[P.rf,P.ru,P.rr+B.shoW]:[P.lf,P.lu,P.lr-B.shoW]),t=on>=1?add(G,d,P[s=='r'?'hR':'hL']):on>0?mix(free,add(G,d,P[s=='r'?'hR':'hL']),on):free,S=sho(s,t),k=hw[s],pole=add(add(mul(ch.u,-.8),ch.r,.62*k),ch.f,-.34),q=ik(S,t,B.up,B.fore,pole);J['sho'+s]=S;J['elb'+s]=q.j;J['hand'+s]=q.e;J['on'+s]=on;J.armOver=max(J.armOver||0,q.over)}
 if(P.tum)roll(J,P.tum);return J}
// 공중제비와 구르기: 다 푼 관절을 골반을 축으로 통째로 돌려요
function roll(J,deg){const c=cos(deg*D),s=sin(deg*D),O=J.pel.o,v=a=>[a[0]*c+a[1]*s,a[1]*c-a[0]*s,a[2]],p=a=>add(O,v(sub(a,O))),F=f=>({f:v(f.f),u:v(f.u),r:v(f.r)});
 J.pel={o:O,F:F(J.pel.F)};for(const k of['chest','head'])J[k]={o:p(J[k].o),F:F(J[k].F)};J.waist=p(J.waist);J.neck=J.head.o;J.W={o:p(J.W.o),d:v(J.W.d),e:v(J.W.e)};for(const s of['r','l']){for(const k of['hip','knee','ank','sho','elb','hand'])J[k+s]=p(J[k+s]);const f=J['foot'+s];J['foot'+s]={...f,A:p(f.A),F:F(f.F)}}}

// ── 천과 끈 ─────────────────────────────────────────────────
const G=330;// 천이 가볍게 보이도록 실제 중력보다 조금 느려요(키 100 = 1.9m면 516).
class Rope{ // 수염·끈·술·소맷자락
 constructor(n,L,o={}){this.n=n;this.seg=L/(n-1);this.o=o;this.p=null}
 init(root,dir){this.p=[];for(let i=0;i<this.n;i++)this.p.push(add(root,dir,this.seg*i));this.q=this.p.map(v=>[...v])}
 step(root,dt,wind,push){const{p,q,n,seg,o}=this,dr=o.drag??.965,g=(o.g??1)*G*dt*dt;for(let i=1;i<n;i++){const v=sub(p[i],q[i]);q[i]=p[i];p[i]=[p[i][0]+v[0]*dr+wind[0]*dt*dt,p[i][1]+v[1]*dr+wind[1]*dt*dt-g,p[i][2]+v[2]*dr+wind[2]*dt*dt];push?.(p[i],q[i])}
  p[0]=root;q[0]=root;if(this.shape){const k0=o.keep[0],k1=o.keep[1];for(let i=1;i<n;i++)p[i]=mix(p[i],at(root,this.F,this.shape[i]),lerp(k0,k1,Math.pow(i/(n-1),.5)))}for(let k=0;k<3;k++)for(let i=1;i<n;i++){const d=sub(p[i],p[i-1]),L=len(d)||1;if(i==1||k==2)p[i]=add(p[i-1],d,seg/L);else{const m=(L-seg)/L/2;p[i-1]=i>1?add(p[i-1],d,m):p[i-1];p[i]=add(p[i],d,-m)}}for(let i=1;i<n;i++)if(p[i][1]<.6)p[i][1]=.6}
}
class Cape{ // 어깨에 고정한 천
 constructor(cols,rows,topW,hemW,L){Object.assign(this,{cols,rows,topW,hemW,L});this.v=L/(rows-1)}
 pin(c,J){const t=c/(this.cols-1)*2-1;return at(J.chest.o,J.chest.F,[-7.2-2.5*(1-t*t),4-1.5*abs(t),this.topW/2*t])}
 init(J){const{cols,rows}=this;this.p=[];for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){const a=this.pin(c,J),t=c/(cols-1)*2-1,w=lerp(this.topW,this.hemW,r/(rows-1))/2,O=J.chest;this.p.push(r?add(add(a,O.F.f,-r*1.6),[O.F.r[0]*t*(w-this.topW/2),-r*this.v*.97,O.F.r[2]*t*(w-this.topW/2)]):a)}this.q=this.p.map(v=>[...v])}
 step(J,dt,wind,t){const{p,q,cols,rows,v}=this,g=G*dt*dt,o=J.chest.o,F=J.chest.F,pl=J.pel.o;
  for(let i=cols;i<p.length;i++){const r=i/cols|0,c=i%cols,b=sub(p[i],q[i]);q[i]=p[i];const w=.6+.5*sin(t*3.1+c*.9-r*.55)+.25*sin(t*7.3+c*1.7-r*.9);p[i]=[p[i][0]+b[0]*.972+wind[0]*w*dt*dt,p[i][1]+b[1]*.972-g+wind[1]*w*dt*dt,p[i][2]+b[2]*.972+(wind[2]+22*sin(t*2.3+c*1.3))*dt*dt]}
  for(let c=0;c<cols;c++){p[c]=this.pin(c,J);q[c]=p[c]}
  const pull=(i,j,L,k,only)=>{const d=sub(p[j],p[i]),l=len(d)||1;if(only&&l<L)return;const m=(l-L)/l*k,a=i<cols?0:.5,b=i<cols?1:.5;if(a)p[i]=add(p[i],d,m*a);p[j]=add(p[j],d,-m*b)};
  for(let n=0;n<3;n++)for(let r=1;r<rows;r++){const w=lerp(this.topW,this.hemW,r/(rows-1))/(cols-1);for(let c=0;c<cols;c++){pull((r-1)*cols+c,r*cols+c,v,1);if(c)pull(r*cols+c-1,r*cols+c,w,.6,false)}}
  // 몸 뒤에 머물고 땅에 닿으면 멈춰요.
  for(let i=cols;i<p.length;i++){const y=p[i][1],k=clamp((o[1]-y)/(o[1]-pl[1]+1),0,1),c=mix(o,pl,k),l=into(c,F,p[i]),lim=-6.5-2*k;if(l[0]>lim&&abs(l[2])<15)p[i]=add(p[i],F.f,(lim-l[0])*.5);const r=i/cols|0,top=p[i%cols][1]+r*v*.22-r*r*.12;if(p[i][1]>top){p[i][1]=top;q[i][1]=mix(q[i],p[i],.7)[1]}if(p[i][1]<1.2){p[i][1]=1.2;q[i]=mix(q[i],p[i],.5)}}}
}
// ── 인형 ───────────────────────────────────────────────────
const TEX=new WeakMap();// 부위 그림은 장수마다 한 번만 풀어요
export class Puppet{
 constructor(def,atlas,lod=1){ // def = out/<code>.json + 동작 설정, atlas={px:Uint32Array,w,h}, lod=옷과 몸통을 나누는 촘촘함(작게 보일 땐 .65면 충분해요)
  this.d=def;this.U=def.H/100;this.B={...BONES,...def.bones};this.t=TEX.get(atlas)||{};this.time=0;this.lod=lod;this.settle=lod<1?60:150;const cut=(n,m)=>max(m,Math.round(n*lod));
  if(!TEX.has(atlas)){TEX.set(atlas,this.t);for(const[k,m]of Object.entries(def.parts)){const px=new Uint32Array(m.w*m.h);for(let y=0;y<m.h;y++)px.set(atlas.px.subarray((m.ay+y)*atlas.w+m.ax,(m.ay+y)*atlas.w+m.ax+m.w),y*m.w);this.t[k]={...m,L:levels(px,m.w,m.h,m.hw?2:1),px}}}
  const S=def.sim||{};this.ropes={};for(const[k,o]of Object.entries(S.ropes||{})){const t=this.t[o.tex||k],r=this.ropes[k]=new Rope(o.n||6,t.len/this.U*(o.k||1),o);r.at=o.at;r.tex=o.tex||k;if(o.shape){const F=frame(def.headYaw),q=i=>{const x=i/(r.n-1)*16,a=min(15,floor(x));return[lerp(t.pts[a][0],t.pts[a+1][0],x-a),lerp(t.pts[a][1],t.pts[a+1][1],x-a)]},z=q(0);r.shape=Array.from({length:r.n},(_,i)=>{const v=q(i);return into([0,0,0],F,[(v[0]-z[0])/this.U,-(v[1]-z[1])/this.U,0])})}}
  if(S.cape)this.cape=new Cape(cut(S.cape.cols||7,5),cut(S.cape.rows||9,5),S.cape.top,S.cape.hem,S.cape.len);
  this.tubes={};for(const[k,o]of Object.entries(def.tubes||{}))this.tubes[k]=this.tube(k,{...o,rows:cut(o.rows,4),cols:cut(o.cols||8,4)})}
 X(x){return(x-this.d.x0)/this.U} Y(y){return(this.d.ground-y)/this.U}
 // 몸통·머리·치마: 줄마다 원화의 왼쪽·오른쪽 끝을 재서 타원 기둥으로 말아요.
 tube(k,o){const T=this.t[k],{w,h,px}=T,R=o.rows,C=o.cols||8,row=[];let pl=0,pr=w-1;for(let i=0;i<=R;i++){const v=min(h-1,(i/R*(h-1)*.985+h*.006)|0);let a=0;while(a<w&&(px[v*w+a]>>>24)<118)a++;let b=w-1;while(b>=0&&(px[v*w+b]>>>24)<118)b--;if(b-a<4){a=pl;b=pr}pl=a;pr=b;row.push([v,a,b])}
  const rest=frame(o.yaw??this.d.yaw),nodes=[];for(const[v,a,b]of row){const c=(a+b)/2,hw=(b-a)/2,xs=[];for(let j=0;j<C*2;j++){const g=o.back?(j<=C?-72+144*j/C:72+216*(j-C)/C):-90+180*j/C,X=(T.x+c+hw*sin(g*D)),Z=(o.depth??.62)*min(hw,(o.max??99)*this.U)*cos(g*D)/this.U,p=[this.X(X),this.Y(T.y+v),Z];xs.push({l:into([0,0,0],rest,p),u:c+(hw-.6)*sin(g*D),b:a+(b-a)*clamp((g-72)/216),v:v+.5,g})}xs.w0=a;xs.w1=b;nodes.push(xs)}
  return{nodes,C,R,o,p:null}}
 // 포즈 하나를 반영하고 천을 dt만큼 움직여요.
 pose(P,dt=0){const J=solve(P,this.B,this.ends||(this.ends=[this.shaft(...this.d.weapon.axis.slice(0,2))[0],this.shaft(...this.d.weapon.axis.slice(2))[0]]));this.J=J;const w0=P.wind??1,t=this.time,wind=[-150*w0-50*w0*sin(t*1.7),26*w0*sin(t*2.9),30*w0*sin(t*1.3)],W=add(wind,this.gust||[0,0,0]);
  const spot=this.spots(J);
  if(!this.ready||dt<0){this.ready=1;this.cape?.init(J);for(const r of Object.values(this.ropes)){r.F=J.head.F;r.init(spot[r.at],[0,-1,0]);if(r.shape)r.p.forEach((_,i)=>{r.p[i]=at(spot[r.at],J.head.F,r.shape[i]);r.q[i]=[...r.p[i]]})}for(const T of Object.values(this.tubes))T.p=null;if(!this.warm){this.warm=1;for(let i=0;i<this.settle;i++)this.sim(J,1/120,W,spot);this.warm=0}}
  else{const n=max(1,Math.round(dt*(this.hz||120)));const J0=this.J0||J;for(let i=1;i<=n;i++){this.time+=dt/n;this.sim(J,dt/n,W,spot,i/n)}}
  this.skin(J,dt);this.J0=J;return J}
 sim(J,h,W,spot){const o=J.chest.o,F=J.chest.F;this.cape?.step(J,h,W,this.time);for(const[k,r]of Object.entries(this.ropes)){const f=r.o.front;r.F=J.head.F;r.step(spot[r.at],h,mul(W,r.o.wind??1),f?(p,q)=>{const R0=spot[r.at],up=R0[1]-.42*hypot(p[0]-R0[0],p[2]-R0[2])-1;if(p[1]>up){const m=(up-p[1])*.35;p[1]+=m;q[1]+=m*.6}const l=into(o,F,p);if(l[0]<f&&abs(l[2])<14&&l[1]<8){const m=(f-l[0])*.5;for(let i=0;i<3;i++){p[i]+=F.f[i]*m;q[i]+=F.f[i]*m}}}:this.d.spots[r.at].on=='head'?(p,q)=>{const H=J.head,x0=into(H.o,H.F,spot[r.at])[0]+1.5,l=into(H.o,H.F,p);const hi=spot[r.at][1]+2;if(p[1]>hi&&!r.shape){const m=(hi-p[1])*.3;p[1]+=m;q[1]+=m*.6}if(l[0]>x0){const m=(x0-l[0])*.6;for(let i=0;i<3;i++){p[i]+=H.F.f[i]*m;q[i]+=H.F.f[i]*m*.7}}}:null)}}
 cheat(e,d){const m=hypot(e[0],e[1]);if(m>=.62)return e;const l=hypot(d[0],d[1])||1,n=[-d[1]/l,d[0]/l],k=(e[0]*n[0]+e[1]*n[1])>=0?.62:-.62;return[n[0]*k,n[1]*k,e[2]]}
 spots(J){const d=this.d,h=(x,y,z=0)=>{const T=frame(d.headYaw),l=into([this.X(d.head[0]),this.Y(d.head[1]),0],T,[this.X(x),this.Y(y),z]);return at(J.head.o,J.head.F,l)},S={};
  for(const[k,v]of Object.entries(d.spots||{}))S[k]=v.on=='head'?h(...v.p):v.on=='weapon'?this.onShaft(J,v.p[0],v.p[1]):v.on=='foreL'?mix(J.elbl,J.handl,v.p[0]):v.on=='foreR'?mix(J.elbr,J.handr,v.p[0]):v.on=='pelvis'?at(J.pel.o,J.pel.F,v.p):v.on=='chest'?at(J.chest.o,J.chest.F,v.p):J.chest.o;return S}
 axis(){const w=this.d.weapon;if(w.ax)return w.ax;const[x0,y0,x1,y1]=w.axis,l=hypot(x1-x0,y1-y0),d=[(x1-x0)/l,(y1-y0)/l],q=(w.grip-y0)/(y1-y0);return w.ax={g:[x0+(x1-x0)*q,w.grip],d,n:[-d[1],d[0]]}}
 shaft(x,y){const a=this.axis(),dx=x-a.g[0],dy=y-a.g[1];return[(dx*a.d[0]+dy*a.d[1])/this.U,(dx*a.n[0]+dy*a.n[1])/this.U]}
 onShaft(J,x,y){const[s,t]=this.shaft(x,y);return add(add(J.W.o,J.W.d,s),J.W.e,t)}
 // 몸통·치마 점의 자리: 골반과 가슴 사이를 잇고, 치마는 다리를 따라가며 늦게 흔들려요.
 skin(J,dt){for(const[k,T]of Object.entries(this.tubes)){const o=T.o,d=this.d,B=this.B;let tg=T.nodes.map((row,i)=>row.map(n=>{
    if(o.on=='head'){const b=[this.X(d.head[0]),this.Y(d.head[1]),0],l=add(n.l,into([0,0,0],frame(o.yaw??d.yaw),b),-1);return at(J.head.o,J.head.F,l)}
    const y=n.l[1],cy=this.Y(d.chest[1]),py=B.hip,k=o.on=='skirt'?0:smooth((y-(py+3))/(cy-py-9)),a=at(J.pel.o,J.pel.F,[n.l[0],y-py,n.l[2]]),b=at(J.chest.o,J.chest.F,[n.l[0],y-cy,n.l[2]]);return k<=0?a:k>=1?b:mix(a,b,k)}));
   if(o.on=='skirt'){const rest=this.restLegs||(this.restLegs=this.legRest()),top=T.nodes[0][0].l[1],bot=T.nodes.at(-1)[0].l[1];
    const caps=[];for(const s of['r','l'])for(const[a,b]of[[J['hip'+s],J['knee'+s]],[J['knee'+s],J['ank'+s]]]){const d=sub(b,a);caps.push([a,d,1/dot(d,d)])}
    tg=tg.map((row,i)=>{const q=clamp((top-T.nodes[i][0].l[1])/(top-bot)),k=smooth(q*1.35)*(o.follow??.9),[Dr,Dl]=['r','l'].map(s=>sub(this.legAt(J,s,q),at(J.pel.o,J.pel.F,rest[s](q))));return row.map((p,j)=>{const e=T.nodes[i][j].l[2]/26,a=clamp(.5+e)*k,b=clamp(.5-e)*k;let x=p[0]+Dr[0]*a+Dl[0]*b,y=p[1]+Dr[1]*a+Dl[1]*b,z=p[2]+Dr[2]*a+Dl[2]*b;
     for(const[A,d,m]of caps){const t=clamp(((x-A[0])*d[0]+(y-A[1])*d[1]+(z-A[2])*d[2])*m),cx=A[0]+d[0]*t,cy=A[1]+d[1]*t,cz=A[2]+d[2]*t,vx=x-cx,vy=y-cy,vz=z-cz,L=hypot(vx,vy,vz),R=7.4-1.8*t;if(L<R){const f=J.pel.F.f,g=L>.3?R/L:0;x=cx+(g?vx*g:f[0]*R);y=cy+(g?vy*g:f[1]*R);z=cz+(g?vz*g:f[2]*R)}}return[x,y,z]})});
    if(!T.p||dt<=0){T.p=tg;T.q=tg.map(r=>r.map(v=>[...v]))}else{const n=max(1,Math.round(dt*(this.hz||120)));for(let m=0;m<n;m++)for(let i=0;i<tg.length;i++){const f=i/T.R,k=lerp(.5,.02,Math.pow(f,.6)),dr=lerp(.5,.9,f);for(let j=0;j<tg[i].length;j++){const p=T.p[i][j],v=sub(p,T.q[i][j]);T.q[i][j]=p;T.p[i][j]=[p[0]+v[0]*dr+(tg[i][j][0]-p[0])*k,max(.8,p[1]+v[1]*dr+(tg[i][j][1]-p[1])*k),p[2]+v[2]*dr+(tg[i][j][2]-p[2])*k]}}}
   }else T.p=tg}}
 legAt(J,s,q){return q<.5?mix(J['hip'+s],J['knee'+s],q*2):mix(J['knee'+s],J['ank'+s],q*2-1)}
 legRest(){const P={...STAND,...this.d.rest},J=solve({...P,yaw:this.d.yaw},this.B),m={};for(const s of['r','l'])m[s]=q=>into(J.pel.o,J.pel.F,this.legAt(J,s,q));return m}
 // 도트로 찍기: k = 단위당 도트, (ox,oy) = 발밑 기준점
 draw(R,k,ox,oy){const J=this.J,d=this.d,U=this.U,q=k*R.s/U,lv=t=>{let i=0;while(i<t.L.length-1&&t.L[i+1].m>=q*.92)i++;return t.L[i]},S=p=>[ox+p[0]*k,oy-p[1]*k+p[2]*k*.1,p[2]*1],T=this.t;
  const vert=(p,u,v,b=0)=>{const a=S(p);return[a[0],a[1],a[2]+b,u,v]};
  // 뼈를 따라 도는 조각: a0→b0(원화) 축을 A→B(지금)에 맞춰요.
  const seg=(name,A,B,a0,b0,{r=2,bias=0,flip=1,f=1,w=1}={})=>{const t=T[name];if(!t)return;const L=lv(t),ax=b0[0]-a0[0],ay=-(b0[1]-a0[1]),l0=hypot(ax,ay),dx=ax/l0,dy=ay/l0,sa=S(A),sb=S(B),px=sb[0]-sa[0],py=-(sb[1]-sa[1]),pl=hypot(px,py)||1e-3,ex=px/pl,ey=py/pl,xs=[t.x,a0[0]+(b0[0]-a0[0])*.5,t.x+t.w];
   const P=(x,y)=>{const rx=x-a0[0],ry=-(y-a0[1]),s=(rx*dx+ry*dy)/l0,o=(-rx*dy+ry*dx)/U*k*flip*w,c=mix(A,B,s),z=lerp(A[2],B[2],clamp(s))+bias;const X=sa[0]+px*s-ey*o,Y=sa[1]-(py*s+ex*o);return[X,Y,z+r*(1-min(1,abs(o/k)/6)),x-t.x,y-t.y]};
   const rows=this.lod<1?1:3,G=[];for(let i=0;i<=rows;i++){const y=t.y+t.h*i/rows;G.push([P(t.x,y),P(t.x+t.w/2,y),P(t.x+t.w,y)])}for(let i=0;i<rows;i++)for(let j=0;j<2;j++)R.quad(G[i][j],G[i][j+1],G[i+1][j+1],G[i+1][j],L,f)};
  // 한 점에 붙는 조각(주먹·발·견갑)
  const pin=(name,at,c0,ang,{flip=1,bias=0,sx=1,sy=1,f=1}={})=>{const t=T[name];if(!t)return;const L=lv(t),s=S(at),c=cos(ang),n=sin(ang),P=(x,y)=>{const a=(x-c0[0])/U*k*sx*flip,b=(y-c0[1])/U*k*sy;return[s[0]+a*c-b*n,s[1]+a*n+b*c,s[2]+bias,x-t.x,y-t.y]};R.quad(P(t.x,t.y),P(t.x+t.w,t.y),P(t.x+t.w,t.y+t.h),P(t.x,t.y+t.h),L,f)};
  const a=d.art;
  for(const[k2,b]of Object.entries(this.tubes)){const L=lv(T[k2]),C=b.C,front=[],back=T[k2+'B']?lv(T[k2+'B']):L;const n=b.nodes,bi=b.o.on=='head'?3.5:b.o.on=='skirt'?3:0,V=b.p.map((row,r)=>row.map((p,c)=>vert(p,n[r][c].u,n[r][c].v,bi))),cull=this.lod<1;for(let i=0;i<b.R;i++)for(let j=0;j<C*2;j++){const j2=(j+1)%(C*2),isB=j>=C,A=V[i][j],B=V[i][j2],E=V[i+1][j2],H=V[i+1][j];if(cull&&(B[0]-A[0]+E[0]-H[0])*(H[1]-A[1]+E[1]-B[1])-(H[0]-A[0]+E[0]-B[0])*(B[1]-A[1]+E[1]-H[1])<0)continue;if(isB&&b.o.back){const mb=(q,r,c,e)=>[q[0],q[1],q[2],e?n[r][C].b+(n[r].w1-n[r].w0):n[r][c].b,q[4]];R.quad(mb(A,i,j),mb(B,i,j2,j2==0),mb(E,i+1,j2,j2==0),mb(H,i+1,j),back,.86)}else R.quad(A,B,E,H,isB?back:L,isB?.62:1)}}
  if(this.cape){const c=this.cape,t=T.cape,L=lv(t),p=c.p;for(let r=0;r<c.rows-1;r++)for(let i=0;i<c.cols-1;i++){const m=(R0,I)=>vert(p[R0*c.cols+I],I/(c.cols-1)*(t.w-1),R0/(c.rows-1)*(t.h-1),-1),a1=p[r*c.cols+i],b1=p[r*c.cols+i+1],c1=p[(r+1)*c.cols+i],n=norm(cross(sub(b1,a1),sub(c1,a1))),f=clamp(.72+abs(n[2])*.26+n[0]*.14,.5,1.05);R.quad(m(r,i),m(r,i+1),m(r+1,i+1),m(r+1,i),L,f)}}
  for(const r of Object.values(this.ropes)){const t=T[r.tex],L=lv(t),n=r.n,W=i=>{const x=i/(n-1)*8,q=min(7,floor(x));return lerp(t.hw[q],t.hw[q+1],x-q)/U*(r.o.w||1)},E=[];for(let i=0;i<n;i++){const A=S(r.p[max(0,i-1)]),B=S(r.p[min(n-1,i+1)]),dx=B[0]-A[0],dy=B[1]-A[1],l=hypot(dx,dy)||1,s=S(r.p[i]),w=W(i)*k,z=s[2]+(r.o.bias||0),v=i/(n-1)*(t.h-1);E.push([[s[0]+dy/l*w,s[1]-dx/l*w,z,0,v],[s[0]-dy/l*w,s[1]+dx/l*w,z,t.w-1,v]])}for(let i=0;i<n-1;i++){const m=r.o.mir;R.quad(E[i][m?1:0],E[i][m?0:1],E[i+1][m?0:1],E[i+1][m?1:0],L,r.o.f||1)}}
  // 다리
  for(const s of['r','l']){const n=s=='r'?.96:.8,ft=J['foot'+s],front=ft.F.f[2]>.8,sw=ft.F.f[0]>=0?1:-1;
   const lb=d.tubes?.skirt?(d.robe?-10:s=='r'?-5:-4):0;seg('thigh',J['hip'+s],J['knee'+s],a.thigh[0],a.thigh[1],{r:3,f:n,bias:lb});seg('shin',J['knee'+s],J['ank'+s],a.shin[0],a.shin[1],{r:2.4,f:n,flip:front?1:sw,bias:lb*.6});
   const sh=sub(J['ank'+s],J['knee'+s]);pin(front?'footF':'footS',J['ank'+s],front?a.footF:a.footS,(front?0:ft.p*D*sw)+(J.P.tum||0)*D,{flip:front?1:sw,sx:front?1:max(.55,abs(ft.F.f[0])),bias:1.5,f:n})}
  // 무기: 날이 움직이는 쪽을 앞세우고, 옆으로 누우면 너무 얇아지지 않게 폭을 지켜요.
  const w=d.weapon;if(w&&T.weapon){const t=T.weapon,L=lv(t),o=J.W.o,dv=J.W.d,e=this.cheat(J.W.e,dv),P=(x,y)=>{const[s,g]=this.shaft(x,y),p=add(add(o,dv,s),e,g);return vert(p,x-t.x,y-t.y,w.bias||0)};const n=8;for(let i=0;i<n;i++){const y0=t.y+t.h*i/n,y1=t.y+t.h*(i+1)/n;R.quad(P(t.x,y0),P(t.x+t.w,y0),P(t.x+t.w,y1),P(t.x,y1),L)}}
  // 팔
  for(const s of['l','r']){const R1=s=='r',n=R1?1:.88,S0=J['sho'+s],E=J['elb'+s],H=J['hand'+s],u=R1?'upperR':T.upperL?'upperL':'upperR',v=R1?'foreR':T.foreL?'foreL':'foreR',on=J['on'+s]>.5;
   seg(v,E,H,a[v][0],a[v][1],{r:2,f:n,bias:.6});seg(u,S0,E,a[u][0],a[u][1],{r:3,f:n,bias:1.2});
   const sh=S(E),sf=S(H),fa=atan2(sf[1]-sh[1],sf[0]-sh[0]);
   if(on){const q0=S(J.W.o),q1=S(add(J.W.o,J.W.d,10));let g=atan2(q1[1]-q0[1],q1[0]-q0[0])+PI/2,side=(cos(g)*(sf[0]-sh[0])+sin(g)*(sf[1]-sh[1]))>=0?1:-1;pin(T.gripF?'gripF':'fistR',H,T.gripF?a.gripF:a.fistR,g,{flip:side,bias:4,f:n})}else pin(R1||!T.fistL?'fistR':'fistL',H,R1||!T.fistL?a.fistR:a.fistL,fa-atan2(a.foreR[1][1]-a.foreR[0][1],a.foreR[1][0]-a.foreR[0][0]),{bias:3,f:n});
   const p=R1?'pauldron':T.pauldronL?'pauldronL':null;if(p&&T[p]){const sa=S(S0),se=S(E),r0=atan2(a[u][1][1]-a[u][0][1],a[u][1][0]-a[u][0][0]);let g=atan2(se[1]-sa[1],se[0]-sa[0])-r0;while(g>PI)g-=2*PI;while(g<-PI)g+=2*PI;pin(p,S0,a[p],g*.45,{bias:7,f:n})}}
 }
}
