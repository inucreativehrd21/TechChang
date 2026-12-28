// 새: 작은 입체 뼈대에 깃을 한 장씩 붓으로 그려요. 보는 방향(yaw)만 바꾸면 옆모습도, 날개를 편 앞모습도 같은 새예요.
// 좌표는 x 앞, y 위, z 옆(보는 사람 쪽이 +).
import {INK,PAPER,hash,hex} from './stage.js';import {clamp,lerp} from './rig.js';import {fill,band,bend,ball} from './ink.js';
const{sin,cos,PI,abs,max,min,round}=Math,L=a=>a.split(' ').map(c=>hex('#'+c));
// 깃 [뿌리 쪽, 끝], 덮깃 둘, 몸, 배, 목, 부리, 볏, 꽁지 [대, 눈 테, 눈]
export const PLUME={
 phoenix:{f:L('c4301c 5a1216'),v:L('e9b34b dc6424'),body:hex('#c4301c'),belly:hex('#f0ae48'),neck:hex('#e9b34b'),beak:hex('#f6d280'),crest:L('e9b34b c4301c'),tail:L('a8281a e9b34b 2c6e48')},
 hawk:{f:L('7a5a3c 2a1f1e'),v:L('b89766 8d6a48'),body:hex('#8d6a48'),belly:hex('#e6cf9f'),neck:hex('#a5764c'),beak:hex('#e9b34b')},
 crow:{f:L('2b2430 120d14'),v:L('453c4e 2b2430'),body:hex('#2b2430'),belly:hex('#453c4e'),neck:hex('#2b2430'),beak:hex('#6b6072')},
 crane:{f:L('f7eccf 1c1520'),v:L('ffffff f0e6cf'),body:hex('#f7f2e2'),belly:hex('#ffffff'),neck:hex('#f7f2e2'),beak:hex('#a5764c')}};
const rot=(o)=>{const cy=cos(o.yaw||0),sy=sin(o.yaw||0),cp=cos(o.pitch||0),sp=sin(o.pitch||0),cr=cos(o.roll||0),sr=sin(o.roll||0);
 return([x,y,z])=>{const y1=y*cr-z*sr,z1=y*sr+z*cr,x2=x*cp-y1*sp,y2=x*sp+y1*cp;return[x2*cy+z1*sy,y2-(z1*cy-x2*sy)*.34,z1*cy-x2*sy]}};
// o: kind 깃 색, k 크기(화면 점), d 보는 쪽, yaw 앞에서 보기(PI/2), pitch 고개, flap 날개 높이(라디안), fold 접은 정도 0~1, reach 목 뻗기 0~1,
//    lag 날개 끝이 늦게 따라오는 각, tail(i,q) 꽁지깃 i 의 q(0~1) 지점 화면 좌표(없으면 짧은 꽁지), a 솎기, legs 다리
export function bird(S,X,Y,o){const{k,d=1,kind='phoenix',flap=0,fold=0,reach=0,lag=0,a=1,size=1}=o,c=PLUME[kind],R=rot(o),w=max(1,k*1.1),P=p=>{const q=R(p);return[X+q[0]*k*d,Y-q[1]*k]},B=(pts,n=3)=>bend(pts.map(([x,y,z,r])=>[...P([x,y,z]),r*k]),n),part=(col,...Q)=>{for(const q of Q)fill(S,band(q,w),INK,a);for(const q of Q)fill(S,band(q),col,a)},put=(col,q)=>fill(S,band(q),col,a);
 const crane=kind=='crane',N=crane?10:kind=='phoenix'?11:9;
 const wing=s=>{const f=flap,up=(L,g)=>[0,sin(g)*L,cos(g)*L*s],sw=fold*1.25,at=[5,3.5,2.6*s],L1=13,L2=15,go=(p,L,g,b)=>{const u=up(L,g);return[p[0]-sin(b)*L,p[1]+u[1]*cos(b),p[2]+u[2]*cos(b)]},e=go(at,L1,f+.2*(1-fold),sw*.9-.25),h=go(e,L2,f-lag*.6-.05,sw+.1),J=[at,e,h],on=u=>{const q=u*2,i=min(1,q|0),m=q-i;return[0,1,2].map(j=>lerp(J[i][j],J[i+1][j],m))},F=[];
  for(let i=0;i<N;i++){const u=i/(N-1),r=on(min(1,u*1.12)),g=f-lag*(.5+u),out=Math.pow(u,1.5),b=lerp(1.5,sw*.75+.28-(u>.8?(u-.8)*1.4:0),out),l=(lerp(15,31,Math.pow(u,.8))-(u>.86?(u-.86)*46:0))*(1-.2*fold)*(crane?1.12:1),m=go(r,l*.55,g-.06,b+.05),t=go(r,l,g-lag*.5+.1,b+.16);F.push([r,m,t,u])}
  // 바깥 깃부터 안쪽 깃까지 겹쳐요
  for(let i=N-1;i>=0;i--){const[r,m,t,u]=F[i],q=B([[...r,2.1],[...m,2.5],[...t,.9]]);part(c.f[0],q);const n=q.length,tip=crane?u>.42?.42:1:kind=='phoenix'?.7:.6;if(tip<1)put(c.f[1],q.slice(round(n*tip)));if(kind=='phoenix'&&u>.2)put(c.v[1],q.slice(round(n*.42),round(n*.42)+2))}
  for(let i=N-1;i>=0;i--){const[r,m]=F[i],q=B([[...r,2.2],[...[0,1,2].map(j=>lerp(r[j],m[j],.72)),1.7]],1);part(c.v[i%2],q)}
  part(c.body,B([[...at,3.4],[...e,2.8],[...h,1.9]]));put(c.v[0],B([[...at,1.2],[...e,1.3],[...h,.8]]))};
 const far=R([0,0,1])[2]>=0?-1:1;wing(far);
 const TL=o.tail?[...Array(o.plumes||5).keys()].sort((p,q)=>abs(q-((o.plumes||5)-1)/2)-abs(p-((o.plumes||5)-1)/2)):[];
 for(const i of TL){const q=[];for(let j=0;j<=16;j++){const v=j/16,p=o.tail(i,v);q.push([p[0],p[1],(v<.72?1.5+.9*sin(v*4.2):lerp(1.6,1.1,(v-.72)/.28))*k*size])}
  const e=q.at(-1),b=q[13],m=Math.hypot(e[0]-b[0],e[1]-b[1])||1,ux=(e[0]-b[0])/m,uy=(e[1]-b[1])/m,eye=(l0,l1,r)=>[[e[0]-ux*l0*k,e[1]-uy*l0*k,.5*k],[e[0]-ux*l0*.35*k,e[1]-uy*l0*.35*k,r*.72*k],[e[0]+ux*l1*k,e[1]+uy*l1*k,r*k]].map(p=>[p[0],p[1],p[2]*size]);
  for(let j=4;j<13;j+=2){const p=q[j],n=q[j+1],m=Math.hypot(n[0]-p[0],n[1]-p[1])||1;for(const s of[-1,1]){const t=[n[0]-(n[1]-p[1])/m*s*4.6*k*size,n[1]+(n[0]-p[0])/m*s*4.6*k*size];fill(S,band([[p[0],p[1],1.1*k+.6],[...t,.5*k+.5]]),INK,a);fill(S,band([[p[0],p[1],.9*k],[...t,.4*k]]),j%4?c.f[0]:c.v[1],a)}}
  part(c.tail[0],q);put(c.v[0],q.slice(1,13).map(p=>[p[0],p[1],p[2]*.34]));part(c.tail[1],eye(10,1.4,3.7));put(c.tail[2],eye(4.6,1.6,2.4));put(INK,eye(1,1.8,1.2))}
 if(!o.tail)for(let i=-2;i<=2;i++){const q=B([[-11,0,i*.8,2],[-20,-1-abs(i)*.4,i*3,2.3],[-28,-2,i*4.6,1.2]]);part(i%2?c.f[1]:c.f[0],q)}
 if(o.legs)for(const s of o.legs>2?[-1,0,1]:[-1,1]){const g=s*2.2;part(c.beak,B([[-3+s,-4,g,1],[-6+s*3,-10,g,.8],[-3+s*3.4,-15,g,.8]],2));for(const f of[-2,0,3])put(INK,B([[-3+s*3.4,-15,g,.6],[-3+s*3.4+f,-18,g,.5]],1))}
 const n0=lerp(1,0,reach),nk=crane?[[10,3,0,3],[lerp(22,17,n0),lerp(4,10,n0),0,1.7],[lerp(33,21,n0),lerp(5,20,n0),0,1.5],[lerp(43,27,n0),lerp(6,25,n0),0,2.1]]:kind=='phoenix'?[[9,3.4,0,4.4],[lerp(18,15.5,n0),lerp(4,9,n0),0,3],[lerp(26,18,n0),lerp(5,16,n0),0,2.3],[lerp(33,24,n0),lerp(5.5,21,n0),0,2.7]]:[[9,3,0,4.6],[14,lerp(3.4,5,n0),0,4],[18,lerp(3.6,6,n0),0,3.8]],hd=nk.at(-1),lk=o.look||0,R2=rot({yaw:(o.yaw||0)*(1-lk),pitch:(o.pitch||0)*(1-lk),roll:o.roll}),n00=nk[0].slice(0,3),PH=p=>{const q=R2([p[0]-n00[0],p[1]-n00[1],p[2]]),b=P(n00);return[b[0]+q[0]*k*d,b[1]-q[1]*k]},BH=(pts,n=3)=>bend(pts.map(([x,y,z,r])=>[...(lk?PH:P)([x,y,z]),r*k]),n),PP=lk?PH:P;
 part(c.body,B([[-13,-.4,0,2.6],[-5,.6,0,6],[5,1.6,0,6.4],[11,3.4,0,4.2]]),BH(nk));put(c.belly,B([[-7,-2.6,0,1.8],[2,-2.6,0,2.6],[9,.2,0,2.2]]));put(c.neck,BH(nk.map((p,i)=>[p[0],p[1],p[2],p[3]*(i?.86:.5)])));
 if(kind=='phoenix'){for(let i=1;i<nk.length-1;i++)put(c.f[0],BH([[nk[i][0]-1.6,nk[i][1]-1,0,.6],[nk[i][0]+1.8,nk[i][1]+.6,0,.6]],1));for(let i=0;i<3;i++){const t=[hd[0]-5-i*3.4,hd[1]+6.4-i*2.6+n0*2,0];part(c.crest[1],BH([[hd[0]-1,hd[1]+2,0,.9],[hd[0]-3-i,hd[1]+5-i,0,.8],[...t,.6]],2));const e=PP(t);fill(S,ball(e[0],e[1],1.7*k+w*.8),INK,a);fill(S,ball(e[0],e[1],1.7*k),c.crest[0],a)}}
 if(crane){const e=PP([hd[0]+.4,hd[1]+1.8,0]);fill(S,ball(e[0],e[1],1.9*k),hex('#c4301c'),a);put(INK,BH([[nk[2][0],nk[2][1],0,.9],[lerp(nk[2][0],hd[0],.6),lerp(nk[2][1],hd[1],.6),0,1.1]],1))}
 const bl=crane?13:kind=='phoenix'?7.5:6.4,b0=PP([hd[0]+1.4,hd[1]+1.8,0]),b1=PP([hd[0]+1.4+bl,hd[1]-(crane?1:kind=='phoenix'?2.4:2.8),0]),b2=PP([hd[0]+1.2,hd[1]-1.8,0]),b3=PP([hd[0]+1+bl*.62,hd[1]+(crane?.4:1),0]);fill(S,band([[b0[0],b0[1],w],[b3[0],b3[1],w],[b1[0],b1[1],w*.9]]),INK,a);fill(S,band([[b2[0],b2[1],w],[b1[0],b1[1],w*.9]]),INK,a);fill(S,[b0,b3,b1,b2],c.beak,a);
 const ey=PP([hd[0]+.9,hd[1]+.7,abs(cos(o.yaw||0))*1]);fill(S,ball(ey[0],ey[1],1.25*k),kind=='crow'?hex('#e9b34b'):PAPER,a);fill(S,ball(ey[0]+.3*k*d,ey[1],max(.55,.72*k)),INK,a);
 wing(-far)}
// 흩날리는 깃털 하나. g 는 뒤집힌 정도
export function plume(S,x,y,k,g,c,a=1){const q=[];for(let i=0;i<=5;i++){const v=i/5-.5;q.push([x+cos(g)*v*13*k+sin(g)*sin(v*3)*1.6*k,y+sin(g)*v*13*k-cos(g)*sin(v*3)*1.6*k,(2.5*cos(v*2.7)+.3)*k*max(.35,abs(cos(g*1.7)))])}fill(S,band(q,max(.8,k)),INK,a);fill(S,band(q),c,a);fill(S,band(q.slice(1,5).map(p=>[p[0],p[1],.3*k])),INK,a*.7)}
export const wave=(t,i=0)=>sin(t*2*PI+i*1.7);export {hash,clamp};
