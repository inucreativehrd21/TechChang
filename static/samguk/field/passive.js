// 패시브와 극적인 순간의 연출: 몸을 감싸는 기운, 공성계의 성문, 솟는 붓자국, 갈라지는 땅, 마지막 한 방의 붓질.
import {bladeAt,hash,hex,noise,puff,INK,PAPER,RED,GOLD,TONE} from './stage.js';import {clamp,lerp,smooth} from './rig.js';
const{sin,cos,PI,abs,max,min,floor,ceil,round,hypot}=Math,TAU=PI*2,L=a=>a.split(' ').map(c=>hex('#'+c));
// 기운의 색: 몸에 붙은 쪽부터 바깥 끝까지
export const GLOW={rage:L('ffc89a ff6a44 dc3220 9c1b18 45101a'),burn:L('ffeeb8 f8b44c ea7a2c b83a1c 3a1416')};
// 몸의 윤곽(g)에서 피어오르는 불꽃 모양의 기운. H=높이, k=세기, gap=성긴 정도, edge=윤곽선 두께
export function aura(S,g,t,{pal,H=30,k=1,gap=0,edge=2,sd=0}){if(!g||k<=0)return;const z=S.cam.z*S.scale(g.wy),p=ceil(7*z),h=ceil(H*z),W=g.w+2*p,R=g.h+h,D=new Uint8Array(W*R),e=max(edge?1:0,round(edge*z)),sx=S.X(g.wx),sy=S.Y(g.wy)+g.y-h;
 for(let x=p;x<p+g.w;x++){let d=250;for(let y=R-1;y>=0;y--){d=y>=h&&g.d[(y-h)*g.w+x-p]?0:min(250,d+1);D[y*W+x]=d}}for(let x=0;x<p;x++)for(let y=0;y<R;y++)D[y*W+x]=D[y*W+W-1-x]=250;
 for(let y=0;y<R;y++)for(let x=0;x<W;x++){const q=D[y*W+x];if(!q)continue;const xx=clamp(x+round(2.6*z*sin(y*.13/z+t*8+x*.04)*min(1,q/(9*z))),0,W-1),d=D[y*W+xx],f=d<=h?1-d/h:0;let I=f?f*1.12+(noise(x*4.2/z+sd*41,y*2.7/z+t*165)-.5)*1.25-.1-gap*(.5+.9*noise(x*1.9/z+sd*17,t*31)):0;
  if(e&&I<.9)for(let i=1;i<=e;i++)if(x-i>=0&&!D[y*W+x-i]||x+i<W&&!D[y*W+x+i]){I=max(I,i<=(e>>1)+1?.98:.72);break}
  if(I>.3)S.dt(g.dir>0?sx+g.x0-p+x:sx-g.x0+p-x-1,sy+y,pal[I>.94?0:I>.74?1:I>.56?2:I>.42?3:4],clamp((I-.24)*3.2)*k)}}
// 발밑에서 일렁이는 고리: 광폭화한 동안 땅이 붉게 달아올라요.
export function ember(S,t,x,y,k,c){const z=S.cam.z*S.scale(y),X=S.X(x),Y=S.Y(y)+1.5*z,b=1+.07*sin(t*6.3);for(const[r,w,q]of[[46,5,c[3]],[42,3,c[2]],[38,1,c[1]]])S.ring(X,Y,r*z*b,r*.33*z*b,max(1,round(w*z)),q,g=>k*(.55+.65*noise(g*38+t*22,r*3+t*9)));
 for(let i=0;i<18;i++){const u=(t*(.7+.5*hash(i*3.1))+hash(i*7.7))%1,n=floor(t*(.7+.5*hash(i*3.1))+hash(i*7.7)),g=TAU*hash(i*5.3+n*1.7),q=(1.4+2.2*hash(i*2.3))*z;S.rect(X+cos(g)*44*z+sin(u*7+i)*4*z,Y+sin(g)*14*z-u*(54+46*hash(i))*z,q,q*1.5,c[u<.35?1:u<.7?2:3],k*(1.15-u))}}
// 터져 나오는 붓자국: 패시브가 걸리는 순간 발밑에서 바깥으로 뻗어요.
export function burst(S,t,e){const u=(t-e.t0)/(e.dur||.55);if(u<0||u>1)return;const z=S.cam.z*(e.size||1),x=S.X(e.x),y=S.Y(e.y),o=1-(1-u)**3,c=e.c;for(const[r,w,q]of[[96,7,INK],[92,5,c[2]],[84,3,c[1]],[74,2,c[0]]])S.ring(x,y,(14+r*o)*z,(5+r*.34*o)*z,max(1,round(w*(1-u)*z)),q,g=>(1.25-u)*(.45+.8*noise(g*40+e.t0*13,r)));
 for(let i=0;i<14;i++){const g=(i+hash(i+e.t0)*.7)/14*TAU,r0=(26+70*o)*z,r1=r0+(20+34*hash(i*3+e.t0))*(1-u)*z;S.line(x+cos(g)*r0,y+sin(g)*r0*.36,x+cos(g)*r1,y+sin(g)*r1*.36,i%3?c[1]:INK,max(1,round((i%3?3:4)*z*(1-u*.6))),1.15-u,.85)}}
// 몸을 감아 오르는 먹 소용돌이(체력을 되찾을 때): 굵은 붓획 두 줄기가 발밑에서 머리 위로 감겨요.
export function swirl(S,t,e){const u=(t-e.t0)/1.15;if(u<0||u>1)return;const z=S.cam.z*S.scale(e.y),X=S.X(e.x),Y=S.Y(e.y),c=e.c,up=smooth(u/.5),k=1-smooth((u-.62)/.38);for(let s=0;s<2;s++)for(let i=0;i<=150;i++){const v=i/150;if(v>up)break;const g=v*1.7*TAU+u*7+s*PI,r=(46-14*v)*z,f=sin(g),w=(12*sin(PI*clamp(v/up*.92+.06))+1)*z;if(f<-.05)continue;const x=X+cos(g)*r,y=Y-(4+112*v)*z+f*r*.3,b=.5+.8*noise(i*3.1+s*50,7+s*9);for(let j=-w/2;j<w/2;j+=1){const q=abs(j)/w*2;S.dt(x,y+j,q>.8?INK:q>.5?c[2]:q>.2?c[1]:c[0],k*b*(q>.8?.8:1.15));S.dt(x+1,y+j,q>.8?INK:q>.5?c[2]:q>.2?c[1]:c[0],k*b)}}
 for(let i=0;i<20;i++){const v=(hash(i*3.7+e.t0)+u*.9)%1,q=(2+2.6*hash(i))*z;S.rect(X+(hash(i*9.1+e.t0)-.5)*88*z,Y-(8+120*v)*z,q,q,i%2?c[0]:c[1],k*(1.15-v))}}
// 공성계: 등 뒤로 수묵화 같은 성문이 활짝 열려요.
export function gate(S,t,e){const a=smooth((t-e.t0)/.35)*(1-smooth((t-e.t1+.5)/.5));if(a<=0)return;const z=S.cam.z*S.scale(e.y)*1.08,X=S.X(e.x),Y=S.Y(e.y)-9*z,W1=hex('#4a4250'),W2=hex('#8d8278'),W3=hex('#c9bca4'),RF=hex('#352c3a');
 for(let j=0;j<176*z;j++)for(let i=-104*z;i<=104*z;i++){const u=i/z,v=j/z,q=abs(u),ar=q<27&&(v<48||(u/27)**2+((v-48)/20)**2<1);let c=0,o=.86;
  if(ar){c=q>21?INK:v<9?W3:v<11+4*sin(u*.2)?W2:PAPER;o=.95}
  else if(q<43&&q>=27&&v<54+(q-27)*.35){c=(q<29||q>41||v>52+(q-27)*.35||floor(v/9)%2&&v%9<1.4)?INK:hex('#6e3a2c');o=.98}
  else if(q<96&&v<86){const r=floor(v/10);c=v%10<1.2||((q+(r%2)*9)%18)<1.1?INK:q>93?INK:hash(floor((q+(r%2)*9)/18)*3.1+r*7.7)<.4?W1:W2;o=.8}
  else if(q<99&&v<96&&(v<89||floor((q+4)/12)%2)){c=v>94||v<87.4||((q+4)%12)<1.2?INK:W2;o=.85}
  else if(q<62&&v>=89&&v<118){c=(q%15.5)<3?INK:v<93||v>114?INK:hex('#6e3a2c');o=.85}
  else{const f=(v0,wd,hh)=>{const y=v-v0-(q/wd)**3*9;return y>=0&&y<hh&&q<wd-y*1.5?y:-1};let y=f(118,86,20);if(y<0)y=f(140,58,17);if(y>=0){c=y<2||y>18?INK:(q%6)<1.5?INK:RF;o=.95}else if(v>=136&&v<142&&q<44){c=q%11<2?INK:W1;o=.85}else if(v>=157&&v<161&&q<34){c=INK;o=.9}}
  if(!c)continue;const m=noise(i*1.3+90,j*1.6+30),fd=clamp(v/9)*(q>78?clamp((104-q)/20):1);S.dt(X+i,Y-j,c,a*o*fd*(m<.33?.62:1))}
 // 문 앞에 깔리는 안개
 for(let i=0;i<9;i++)puff(S,X+(i-4)*23*z+sin(t*.8+i)*8*z,Y-3*z,(13+5*hash(i))*z,PAPER,a*.42,i)}
// 불씨가 옮겨붙는 길: a에서 b로 포물선을 그려요.
export function leap(S,t,e){const u=(t-e.t0)/.42;if(u<0||u>1.25)return;const z=S.cam.z,x0=S.X(e.x0),y0=S.Y(e.y0)-52*z,x1=S.X(e.x1),y1=S.Y(e.y1)-50*z;for(let k=0;k<22;k++){const v=u-k*.022;if(v<0||v>1)continue;const x=lerp(x0,x1,v),y=lerp(y0,y1,v)-sin(v*PI)*70*z,r=(8.5-k*.33)*z*(1+.2*sin(t*30+k));S.disc(x+(hash(k+floor(t*24))-.5)*3*z,y,r,r,GLOW.burn[k<3?0:k<7?1:k<13?2:k<18?3:4],1.15-k*.035)}}
// 땅이 앞으로 갈라져 나가고 돌이 차례로 튀어 올라요.
export function fissure(S,t,e){const u=t-e.t0;if(u<0||u>1.7)return;const z=S.cam.z,N=16,p=smooth(u/.2),hot=1-smooth((u-.15)/.7),fd=1-smooth((u-1.1)/.6),d=e.dir,at=i=>[S.X(e.x+d*e.len*i/N),S.Y(e.y)+(i?(hash(i*3.7+e.t0)-.5)*(9+i*.7):0)*z];
 for(const[w,c,k]of[[11,INK,1],[6,hex('#7d1715'),hot],[3,hex('#ff8a4c'),hot]])for(let i=0;i<N*p;i++){const a=at(i),b=at(i+1),q=max(1,round(w*z*(1-i/N*.65)));if(k>0)S.line(a[0],a[1],b[0],b[1],c,q,k*fd*1.1);if(w>9&&i%2==0){const s=i%4?1:-1,l=(16+20*hash(i+e.t0))*z;S.line(a[0],a[1],a[0]+d*l,a[1]+s*l*.42,INK,max(1,round(4*z*(1-i/N*.5))),fd,.7)}}
 for(let i=0;i<26;i++){const r=hash(i*3.3+e.t0),q=hash(i*8.7+e.t0),T=u-.012*(i%13);if(T<0||T>.75)continue;const x=S.X(e.x+d*e.len*(i%13)/13)+(r-.5)*110*T*z,y=S.Y(e.y)-((190+170*q)*T-640*T*T)*z,s=(3+q*5.5)*z*(1-smooth((T-.35)/.4));if(y>S.Y(e.y)+5*z||s<1.6)continue;S.rect(x-1,y-1,s+2,s+2,INK);S.rect(x,y,s,s,i%3?hex('#8d6a48'):hex('#c79a5e'));S.rect(x,y,s*.5,s*.4,hex('#e0bd84'))}
 for(let i=0;i<8;i++)puff(S,S.X(e.x+d*e.len*(i+.5)/8),S.Y(e.y)-(4+34*u)*z,(9+20*u)*z,i%2?hex('#d9bd8a'):hex('#a98b5e'),p*(1-smooth(u/1))*1.1,i+e.t0)}
// 붓으로 그은 원: 무기가 도는 만큼 땅 위에 그어지고, 먹이 마르며 흩어져요. side<0 몸 뒤쪽 반, side>0 앞쪽 반. e={t0 긋기 시작, T 다 그은 때, x, y, dir, R, c 색 셋}
export function wheel(S,t,e,side){const u=(t-e.t0)/(e.T-e.t0),q=smooth((t-e.T-.1)/.42);if(u<0||q>=1)return;const z=S.cam.z*S.scale(e.y),X=S.X(e.x),Y=S.Y(e.y)-(e.h||7)*z,R=e.R*z*(1+.07*q),c=e.c,n=ceil(R*6.4),p=min(1,u*u*.35+u*.65);
 for(let i=0;i<=n*p;i++){const v=i/n,g=-v*TAU*1.04,s=sin(g);if(s*side<0)continue;const w=(5+17*sin(PI*min(1,v*.9+.14))**.8)*(.8+.35*noise(v*70,9))*z*(1-.35*q),x=X+e.dir*cos(g)*R,y=Y+s*R*.36,ux=e.dir*cos(g),uy=s*.6;for(let k=-w/2;k<=w/2;k+=.8){const d=abs(k)/w*2,m=noise(k*7/z+60,v*56);if(m<.16+.42*v+(d>.7?.1:0)+q*.9)continue;S.px(x+ux*k,y+uy*k,d>.74?INK:d>.42?c[2]:m>.72&&d<.3?c[0]:c[1])}}}
// 붓활: 창을 땅에 꽂아 둔 장수가 활을 쏠 때 두 손 사이에 먹으로 활을 그려요. e={t0 나타날 때, d 놓는 때까지, e 사라질 때까지}
export function inkBow(S,t,A,e){const u=t-e.t0,k=smooth(u/.14)*(1-smooth((u-e.e+.2)/.2));if(k<=0)return;const z=S.cam.z*S.scale(A.s.y),[lx,ly]=S.at(A,A.J.handl),[rx,ry]=S.at(A,A.J.handr),d=lx>=rx?1:-1,off=u>e.d,b=off?0:clamp(abs(lx-rx)/(34*z)),H=(31-5*b)*z,own=A.q.c=='bow',tx=own?0:lx-d*(6+9*b)*z,q=off?sin((u-e.d)*70)*4*z*Math.exp(-(u-e.d)*9):0,mx=off?tx+q:rx,my=off?ly:ry,C=TONE[A.code];
 if(!own)for(let i=0;i<=48;i++){const v=i/24-1,x=lerp(lx+d*4*z,tx,v*v),y=ly+v*H,w=(4.6-2.6*abs(v))*z;S.rect(x-w/2-1,y-1,w+2,3,INK,k);S.rect(x-w/2,y,w,1.4,abs(v)<.16?C[0]:C[1],k)}
 if(!own)for(const s of[-1,1])S.line(tx,ly+s*H,mx,my,PAPER,max(1,round(1.2*z)),k);if(!off&&u>.2){S.line(rx,ry,lx+d*20*z,ly+(ly-ry)*.3,INK,max(2,round(3.4*z)),k);S.line(rx,ry,lx+d*18*z,ly+(ly-ry)*.3,C[0],max(1,round(1.4*z)),k)}}
// 날 끝에 스치는 빛: 베기 직전에 잠깐
export function glint(S,t,A,e){const u=(t-e.t0)/.26;if(u<0||u>1)return;const[,[x,y],z]=bladeAt(S,A,t),l=(e.size||1)*17*z*sin(PI*Math.pow(u,.6)),w=max(2,round(3.4*z));for(const[a,b]of[[l,0],[0,l*1.25]]){S.line(x-a,y-b,x+a,y+b,INK,w+2,.8);S.line(x-a,y-b,x+a,y+b,PAPER,w,1.2)}S.disc(x,y,4*z*(1-u*.5),4*z*(1-u*.5),PAPER,1.2)}
// 큰 붓질: 갈라진 붓끝이 보이는 한 획. u=그어진 만큼(0~1)
export function brush(S,x0,y0,x1,y1,w,c,u,sd=0){const dx=x1-x0,dy=y1-y0,D=hypot(dx,dy),ux=dx/D,uy=dy/D;for(let i=0;i<D*u;i+=.8){const v=i/D,h=w*(.35+.65*sin(PI*min(1,v*1.25+.12))**.6)*(1+.12*sin(v*9+sd));for(let j=-h;j<=h;j+=.8){const n=noise(j*2.1+sd*31,v*46+sd*7),ed=abs(j)/h;if(n<.2+.5*v*v+(ed>.82?.22:0)&&v>.12)continue;S.px(x0+ux*i-uy*j+sin(v*3.1)*w*.4*uy,y0+uy*i+ux*j,c)}}}
// 마지막 승부: 화면 가장자리를 먹으로 눌러 둘에게 눈이 가게 해요.
let VG=null;export function vignette(S,k){const{w,h,fb}=S;if(!VG||VG.length!=w*h){VG=new Uint8Array(w*h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const u=(x/w-.5)*2,v=(y/h-.5)*2;VG[y*w+x]=round(150*smooth((hypot(u*.92,v*.98)-.62)/.75))}}for(let i=0;i<fb.length;i++){const v=VG[i];if(v<4)continue;const K=256-round(v*k),c=fb[i];fb[i]=(0xff000000|((c&0xff00ff)*K>>>8&0xff00ff)|((c&0xff00)*K>>>8&0xff00))>>>0}}
// 겁먹은 적 둘레의 떨림 선과 물음표 대신 쓰는 식은땀
export function dread(S,t,a,c,k){const z=S.cam.z*S.scale(a.s.y),o=a.J.head.o,[X,Y]=S.at(a,[o[0],o[1]+8]);for(let i=0;i<4;i++){const s=i%2?1:-1,x=X+s*(17+3*(i>>1))*z+sin(t*46+i)*1.4*z,y=Y+(6+i*4)*z;S.line(x,y,x,y+(10-i)*z,INK,max(1,round(3*z)),k);S.line(x,y,x,y+(10-i)*z,c,max(1,round(1.4*z)),k)}}
