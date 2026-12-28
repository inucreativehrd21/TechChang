// 짐승: 옆모습 뼈대 하나에 몸집·머리·무늬만 바꿔 말·범·사자·늑대·코끼리·나귀·소·양을 그려요. 뱀과 거북은 따로 그려요.
// 좌표는 몸통 가운데가 (0,0), u 앞, v 위. ph 는 달리는 박자(0~1).
import {hex,INK,PAPER,RED,GOLD} from './stage.js';import {lerp} from './rig.js';import {fill,band,bend,Pen} from './ink.js';
const{sin,cos,PI,max,min,floor}=Math,D=PI/180,X=s=>hex('#'+s);
// 다리의 네 순간(앞으로 뻗기, 딛기, 차기, 접기): 마디마다 아래에서 앞으로 잰 각
const FORE=[[36,52,46],[-4,6,0],[-32,-26,-50],[18,48,-62]],HIND=[[62,6,34],[30,-34,-2],[-8,-54,-44],[46,-58,-22]];
const cyc=(T,p)=>{p=((p%1)+1)%1*4;const i=floor(p),u=p-i,g=k=>T[(i+k+4)%4];return T[0].map((_,j)=>{const a=g(-1)[j],b=g(0)[j],c=g(1)[j],d=g(2)[j];return b+.5*u*(c-a+u*(2*a-5*b+4*c-d+u*(3*b-3*c+d-a)))})};
// kind: b 몸 획, n 목, h 머리, leg [앞다리 자리, 뒷다리 자리, 마디 길이, 굵기 셋], H 서 있을 때 몸통 높이, c 색 [몸, 그늘, 배]
const cat={b:[[-24,2,9.4],[-10,-.5,8.4],[7,0,9.6],[20,3,11]],n:[[18,5,10.4],[29,8,8.8]],leg:[[19,-4],[-23,0],[9,12,11],[14,12,12],[7.2,4.8,4],1],H:29};
const hoof={b:[[-21,3,11],[-7,-.5,9.6],[8,-1,10.4],[19,1.5,11.4]],n:[[18,6,9.6],[28,18,7],[36,29,5.2]],leg:[[17,-6],[-21,-2],[11,15,16],[15,15,16],[5.6,3.4,2.4],0],H:45};
export const KIND={
 horse:{...hoof,c:['7b4a2e','4b2b20','8f5c3a'].map(X),mane:X('241a1c'),hoof:INK},
 white:{...hoof,c:['f1ece0','b9b3ac','ffffff'].map(X),mane:X('cfc8c0'),hoof:X('4a4250')},
 black:{...hoof,c:['322b38','17121b','453c4e'].map(X),mane:X('120d14'),hoof:INK},
 iron:{...hoof,c:['3d3a46','201c26','55525f'].map(X),mane:X('120d14'),hoof:INK,arm:['8f97a3','5a606c','c7ced6'].map(X)},
 wind:{...hoof,c:['b4d2cb','76a09a','e2f1ea'].map(X),mane:X('f4f8f6'),hoof:X('4f7a74')},
 donkey:{...hoof,b:[[-18,2,9.5],[-6,-.5,8.6],[7,-.5,9],[16,1,9.4]],n:[[15,5,8],[23,13,6.2],[29,21,4.8]],leg:[[14,-5],[-18,-2],[9,12,12],[12,12,12],[4.8,3.1,2.3],0],H:36,c:['8d8a90','57545e','d9d2c4'].map(X),mane:X('3a3540'),hoof:INK,ear:15},
 tiger:{...cat,c:['d9943a','a86424','f7eccf'].map(X),line:INK},
 paletiger:{...cat,c:['f3efe4','b9b7b8','ffffff'].map(X),line:INK},
 lion:{...cat,c:['d9a441','a5702c','f6d280'].map(X),mane:X('a8281a'),mane2:X('dc6424')},
 wolf:{...cat,b:[[-19,1,6.6],[-7,-.5,6.8],[8,-.5,8],[17,1.5,8.6]],n:[[15,3,8],[23,9,6.8]],leg:[[16,-4],[-18,-1],[8,12,11],[11,11,12],[4.6,3.2,2.6],1],H:27,c:['5a6078','33384c','8d93a8'].map(X)},
 elephant:{b:[[-24,2,23],[-6,2,24],[14,3,23]],n:[[20,8,17],[33,10,15]],leg:[[17,-14],[-24,-12],[10,13,11],[12,12,11],[10,8.6,8.6],0],H:50,c:['7b7175','4e4649','a59ba0'].map(X),hoof:X('d9d2c4'),slow:.55},
 ox:{b:[[-22,2,12],[-6,1,12],[10,1,12.6],[20,3,12]],n:[[20,5,10],[28,8,8.4]],leg:[[17,-7],[-21,-6],[8,10,10],[8,10,10],[4.6,4,3.6],0],H:34,c:['a5702c','6d4a2c','c9a273'].map(X),hoof:INK,slow:.5},
 sheep:{b:[[-12,1,10],[0,1,11],[11,1,10]],n:[[12,4,6],[17,7,5]],leg:[[9,-6],[-11,-6],[5,6,6],[5,6,6],[2.6,2,1.8],0],H:20,c:['f4f0e6','c2bcb2','ffffff'].map(X),hoof:INK,face:X('3a3038')}};
function leg(p,at,A,Ln,R,c,hf,paw,g=1){let[u,v]=at;const P=[[u,v,R[0]*g]];for(let i=0;i<3;i++){const a=A[i]*D;u+=sin(a)*Ln[i];v-=cos(a)*Ln[i];P.push([u,v,(R[min(2,i+1)]+(paw&&i==2?.6:0))*g])}p.part(c,bend(P,2));const e=P[3],q=P[2],m=Math.hypot(e[0]-q[0],e[1]-q[1])||1,x=(e[0]-q[0])/m,y=(e[1]-q[1])/m;if(paw)p.part(c,[[e[0],e[1],R[2]*1.05],[e[0]+3.6,e[1]-.6,R[2]*.95]]);else if(R[2]>7){for(const t of[-4.6,0,4.6])p.in(hf,{o:[e[0]+t+1.4,e[1]-5.4,2,2.4]})}else p.part(hf,[[e[0],e[1],R[2]*1.05],[e[0]+x*3.4+.6,e[1]+y*3.4,R[2]*1.35]]);return e}
// 짐승 한 마리. (x,y) 는 몸통 가운데의 화면 자리. o: k 크기, d 보는 쪽, ph 박자, rot 몸 기울기, pose [앞다리 박자, 뒷다리 박자](달리지 않을 때), a 솎기, roar 벌린 입 0~1, head 고개, tack 안장 색 둘, rider 기수
export function beast(S,x,y,o){const K=KIND[o.kind],{k=1,d=1,ph=0,a=1}=o,p=new Pen(S,x,y,k,{d,rot:o.rot||0,a}),[c,sh,lt]=o.c||K.c,[fA,hA,fL,hL,R,paw]=K.leg,sl=K.slow||1,pose=o.pose,g=paw?.06:.13,hf=K.hoof||c,cat=paw,amp=T=>sl<1?T.map((v,i)=>v*sl):T,f1=amp(cyc(FORE,pose?pose[0]:ph+.52)),f2=amp(cyc(FORE,pose?pose[0]+(o.odd??.06):ph+.52+g)),h1=amp(cyc(HIND,pose?pose[1]:ph)),h2=amp(cyc(HIND,pose?pose[1]+(o.odd??.06):ph+g)),w=q=>sin(ph*2*PI+q),hd=o.head||0,el=o.kind=='elephant',ox=o.kind=='ox',sp=o.kind=='sheep';
 // 먼 쪽 다리와 꼬리
 leg(p,[fA[0]+2,fA[1]+1],f2,fL,R,sh,sh,paw,.95);leg(p,[hA[0]+3,hA[1]+1],h2,hL,R,sh,sh,paw,.95);
 const b0=K.b[0];if(cat){const T=o.kind=='wolf'?[[b0[0]-6,3,3],[b0[0]-15,5+2*w(0),5],[b0[0]-26,1+3*w(-.6),4.6],[b0[0]-34,-2+4*w(-1),1.6]]:[[b0[0]-6,3,2.8],[b0[0]-17,1+3*w(0),2.6],[b0[0]-28,9+5*w(-.7),2.5],[b0[0]-35,20+6*w(-1.3),2.7],[b0[0]-29,28+5*w(-1.6),2.4]];p.part(c,bend(T,4));if(K.line)for(const i of[6,9,12,14])p.in(INK,bend(T,4).slice(i,i+2).map(q=>[q[0],q[1],q[2]*1.02]));if(o.kind=='lion'){const e=T.at(-1);p.part(K.mane,[[e[0]-1,e[1]-3,3],[e[0]+2,e[1]+3,5],[e[0]+6,e[1]+7,1.5]])}}
 else if(el||ox)p.part(sh,bend([[b0[0]-b0[2]+2,8,1.8],[b0[0]-b0[2]-4,-4+w(0)*2,1.5],[b0[0]-b0[2]-3+w(-.5)*3,-17,1.8]],3));
 else if(!sp){const f=o.flow??1;p.part(K.mane,bend([[b0[0]-8,8,2.6],[b0[0]-19,9+3*w(0),4.6],[b0[0]-32*f-3,3+5*w(-.7),4.4],[b0[0]-45*f-3,-3+6*w(-1.3),1]],4));p.in(o.c?c:sh,bend([[b0[0]-12,8,.8],[b0[0]-20,8+3*w(0),1],[b0[0]-32*f,2+5*w(-.7),.8]],3))}
 // 몸통과 목
 const nk=K.n.map((q,i)=>[q[0],q[1]+hd*i*.5,q[2]]),e=nk.at(-1);
 if(sp){const F=[];for(let i=0;i<9;i++){const g=i/9*2*PI;F.push({o:[cos(g)*14,1+sin(g)*7+(i%2),6.4]})}p.part(c,...F,{o:[0,1,15,9]});for(let i=0;i<7;i++){const u=-13+i*4.4,v=3+sin(i*2.1)*5;p.in(sh,bend([[u-2,v,.7],[u,v-2,.8],[u+2,v,.7]],2))}}
 else{p.part(c,bend(K.b,3),bend([K.b.at(-1),...nk],3));p.in(lt,bend(K.b.map(q=>[q[0]*.9,q[1]-q[2]*.56,q[2]*.34]),2));p.in(sh,bend(K.b.map(q=>[q[0]*.86-1,q[1]-q[2]*.9,q[2]*.16+.4]),2))}
 if(K.line)for(let i=0;i<9;i++){const u=-29+i*5.8,t=i%2,r=lerp(10,12.6,i/8);p.in(INK,bend([[u+1,r,1.7],[u-1.6-t,4,1.8],[u+1.4,-1.4-t*3,.7]],2))}
 if(ox&&o.wood){for(const v of[-6,0,6])p.in(sh,[[-31,v+2,.8],[30,v+2,.8]]);for(const u of[-20,-4,12])p.in(INK,[[u,12,.6],[u,-10,.6]])}
 // 갑옷(개마)
 if(K.arm||o.arm){const A=o.arm||K.arm,q=[[-33,8],[-24,15],[-4,12.5],[14,14.5],[26,15],[31,4],[27,-13],[10,-15],[-8,-14],[-26,-14],[-33,-6]];p.part(A[1],{p:q});for(let j=0;j<5;j++)for(let i=0;i<11;i++){const u=-29+i*5.6+(j%2)*2.8,v=11-j*5.4;if(u>27-(j>3?2:0)||u<-30)continue;p.in(A[0],{o:[u,v-.4,2.1,2.2]});p.in(A[2],{o:[u-.5,v+.8,1,.8]})}p.in(RED,bend(q.slice(0,5).map(([u,v])=>[u,v-1,1.2]),2));p.part(A[1],bend(nk.map(q=>[q[0]-.5,q[1]-.5,q[2]*.94]),2));for(let i=0;i<4;i++){const u=i/3.4,m=lerp(nk[0][0],e[0],u),v=lerp(nk[0][1],e[1],u);p.in(A[0],[[m-4,v+3.4,1.5],[m+4.4,v-2.6,1.5]])}}
 else if(o.tack&&!cat&&!sp){const[t1,t2]=o.tack,top=K.b[1][1]+K.b[1][2];p.part(t1,{p:[[-13,top+3],[8,top+3],[11,top-9],[5,top-15],[-12,top-14],[-15,top-6]]});p.in(t2,[[-13,top-10,1.1],[9,top-11,1.1]],[[-12,top-1,.9],[8,top-1,.9]]);p.in(t1,bend([[9,top-6,1.4],[20,-2,1.4],[28,4,1.4]],2),bend([[-13,top-6,1.4],[-26,2,1.4],[-31,4,1.4]],2))}
 // 갈기
 if(K.mane&&!cat)for(let i=0;i<8;i++){const u=i/7,m=lerp(nk[0][0]-3,e[0]+2,u),v=lerp(nk[0][1]+7,e[1]+4,u)+hd*.2,l=(o.kind=='donkey'?5:11)+3*sin(i*1.9),r=o.flow??1;p.part(K.mane,bend([[m,v,2.2],[m-l*.55*r,v+2+w(i*.6)*1.4,2.1],[m-l*r,v-1+w(i*.6-.6)*2.4,.6]],2))}
 // 가까운 다리
 leg(p,[hA[0],hA[1]],h1,hL,R,c,hf,paw);leg(p,[fA[0],fA[1]],f1,fL,R,c,hf,paw);
 if(K.line)for(const[A,f]of[[hA,h1],[fA,f1]]){const m=f[0]*D;for(const v of[2,7,11.6])p.in(INK,bend([[A[0]+sin(m)*v-6.4,A[1]-cos(m)*v+1,1.2],[A[0]+sin(m)*v-1,A[1]-cos(m)*v-.6,1.1],[A[0]+sin(m)*v+3,A[1]-cos(m)*v+.6,.5]],2))}
 else if(!sp)p.in(c,[[hA[0]-1,hA[1]+3,R[0]*1.25],[hA[0]+2,hA[1]-2,R[0]*.95]],[[fA[0]-1,fA[1]+4,R[0]*1.05],[fA[0],fA[1],R[0]*.9]]);
 const q=p.sub(e[0],e[1]+hd,{rot:(o.nod||0),d:o.turn?-1:1});head(q,o,K,c,sh,lt,w);if(o.rider)rider(p,o,K,w);return p}
function head(q,o,K,c,sh,lt,w){const kind=o.kind,r=o.roar||0,dk=K.face||c;
 if(kind=='elephant'){const t=o.trunk??.3,T=bend([[14,-4,7],[22,-12,5.4],[24+8*t,-24+16*t,4.6],[22+20*t+w(0)*2,-36+34*t,3.8],[30+16*t+w(-.5)*3,-42+52*t,2.8]],4);q.part(c,T);for(let i=3;i<T.length-2;i+=2)q.in(sh,[[T[i][0]-T[i][2]*.7,T[i][1]-.5,.7],[T[i][0]+T[i][2]*.7,T[i][1]+.5,.7]]);q.part(PAPER,bend([[10,-9,2.6],[20,-14,2.4],[30,-9,.8]],3));q.part(c,{o:[2,1,16,15]});q.in(lt,{o:[7,7,6,4]});q.part(sh,{p:[[-6,10],[-17,12+w(1)*2],[-24,0+w(1)*3],[-19,-14+w(1)*2],[-8,-13],[-2,-2]]});q.in(c,{p:[[-7,7],[-15,9+w(1)*2],[-20,0+w(1)*3],[-16,-9+w(1)*2],[-8,-9],[-4,-1]]});q.in(PAPER,{o:[9,3,1.8]});q.in(INK,{o:[9.4,3,1.1]});if(o.tack)q.part(o.tack[0],{p:[[-4,15],[8,14],[13,7],[8,8],[2,11]]});return}
 if(kind=='tiger'||kind=='paletiger'||kind=='lion'){const li=kind=='lion',tuft=(m,g,l,s,u=2,v=2)=>q.part(m,bend([[u+cos(g)*5,v+sin(g)*5,s],[u+cos(g)*l*.62-2,v+sin(g)*l*.62,s*1.05],[u+cos(g)*l-7-3*w(g*2),v+sin(g)*l*.92-1,.7]],3));
  // 갈기(사자)와 볼 털: 바람에 뒤로 날려요
  if(li){for(let i=0;i<10;i++)tuft(K.mane,(62+i*24)*D,23+4*sin(i*2.3),4.4);for(let i=0;i<9;i++)tuft(K.mane2,(76+i*24)*D,16+3*sin(i*1.7),3.4)}
  // 벌린 입: 아래턱, 입속, 송곳니
  if(r>0){q.part(c,bend([[2,-5,5],[9,-9-3*r,4.2],[15,-10-6*r,3]],2));q.in(X('8e1f1a'),{p:[[6,-3],[20,-2],[17,-9-6*r],[7,-9-2*r]]});q.in(PAPER,{p:[[14.6,-8-6*r],[16.6,-3.4-5*r],[18,-8-5.4*r]]})}
  q.part(c,{o:[2.6,3,9.8,8.8]},bend([[6,2.4,7],[13,.4,5.6],[17.4,-.8,4.4]],2));for(const u of[-3,4.6]){q.part(u<0?sh:c,{o:[u,11.4,3.1,3.3]});q.in(INK,{o:[u+.3,11.6,1.5]})}
  q.in(lt,{o:[16.4,-2.6,4.6,2.6]},{o:[3,-4,6,2.6]});if(!li)for(let i=0;i<3;i++)q.part(lt,bend([[1-i*1.6,-3+i*3,2.4],[-5-i,-6.4+i*3.4,2],[-11-i,-8+i*4+w(i)*.8,.6]],2));
  q.in(X('5a1216'),{p:[[18.6,3.4],[22.6,1.6],[20,-.8]]});if(r>0)q.in(PAPER,{p:[[16.6,-3.4],[18.6,-9.4],[20.4,-3]]},{p:[[10.4,-3.6],[11.6,-7],[13,-3.6]]});else q.in(INK,bend([[21,-2.4,.8],[16,-5,.9],[10,-4.4,.8]],2));
  q.in(PAPER,{o:[11,4,2.6,1.7]});q.in(GOLD,{o:[11.6,3.9,1.8,1.5]});q.in(INK,{o:[12.2,3.8,.9,1.4]},bend([[5.6,8.4,1.5],[10,6.6,1.6],[14.6,3.8,1]],2));
  if(K.line)q.in(INK,[[2,12,1.3],[4,8.4,.8]],[[-2.4,10,1.3],[.4,7,.8]],[[8,9.6,1.1],[8.6,7.6,.7]],[[-6,5.4,1.4],[-1,4.4,.7]],[[-6,1,1.3],[-1.6,1.2,.7]],[[4,-.6,1.1],[7.4,-2.4,.7]],[[3,2.6,1],[6.6,1.4,.7]]);return}
 if(kind=='wolf'){if(r>0){q.part(sh,[[8,-4,3.4],[19,-6-5*r,2.2]]);q.in(X('8e1f1a'),{p:[[8,-1],[21,0],[19,-4-4*r]]});q.in(PAPER,{p:[[18,-4-5*r],[19.6,-1-4*r],[16,-4-4*r]]})}q.part(c,{o:[4,2,8,7]},[[8,1,5.4],[22,-1,2.8]]);q.part(c,{p:[[-3,7],[-1,17],[4,8]]},{p:[[3,7],[7,16],[9,7]]});q.in(sh,{p:[[4.6,8],[6.8,13],[7.8,8]]});q.in(lt,[[8,-2,2.4],[19,-2.4,1.5]]);q.in(INK,{o:[24,.4,1.8]});if(r>0)q.in(PAPER,{p:[[19,-2],[20,-5.4],[17,-2.6]]});q.in(GOLD,{o:[9.6,4,2.1,1.7]});q.in(INK,{o:[10.2,4,1,1.4]},[[6.4,6.6,.9],[12,6,.9]]);return}
 if(kind=='sheep'){q.part(dk,{o:[3,0,4.6,4]},[[4,-1,3.6],[9,-4,2.6]]);q.part(c,{o:[0,4,4.4,3.4]});q.part(X('c9a273'),bend([[0,2,1.8],[-4,-1,1.8],[-2,-5,1.6],[2,-4,1]],3));q.in(PAPER,{o:[5,0,1.1]});return}
 if(kind=='ox'){q.part(c,{o:[4,0,8.4,7.6]},[[8,-2,6],[16,-6,5]]);for(const s of[-1,1])q.part(PAPER,bend([[2+s*3,6,2.4],[4+s*7,12,2.2],[9+s*5,17,.8]],3));q.in(INK,{o:[9,1,1.4]},{o:[18,-5,1.1]});if(o.wood)q.in(sh,[[0,-5,.7],[12,-8,.7]],[[3,4,.7],[10,2,.7]]);return}
 // 말과 나귀
 const L=kind=='donkey'?.84:1,ear=K.ear||8.6;q.part(dk,bend([[0,0,5.6*L],[8*L,-5,4.7*L],[17*L,-12,3.4*L],[19.6*L,-14.4,3.1*L]],3));q.in(lt,[[16*L,-12.4,1.9*L],[19.6*L,-15,1.9*L]]);for(const s of[0,3.4])q.part(s?dk:sh,{p:[[-2.6+s,3],[-1+s-(ear>10?3:0),4+ear],[1.8+s,3.4]]});
 if(K.arm||o.arm){const A=o.arm||K.arm;q.part(A[0],{p:[[-1,5.6],[5,3],[14*L,-6],[18*L,-11],[13*L,-13],[4,-6],[-3,-1]]});q.in(A[2],[[2,2,.9],[12*L,-7,.9]]);q.part(RED,bend([[0,8,1.6],[-4,14,2],[-11,15,.8]],3))}
 q.in(PAPER,{o:[6*L,-2.4,1.7*L]});q.in(INK,{o:[6.5*L,-2.5,1.1*L]},{o:[19.4*L,-12.6,.8]});if(o.tack){const t=o.tack[0];q.in(t,[[2*L,-7,1],[8*L,.4,1]],[[12.4*L,-13,1],[17*L,-7.6,1]],[[6*L,-3.4,.8],[14.6*L,-10.4,.8]])}
 if(r>0){q.in(X('8e1f1a'),{p:[[13*L,-13],[20*L,-16],[17*L,-18-2*r]]})}}
// 기수: 투구와 갑옷만 먹으로. o.rider={c 옷 색, pole 창 각도, flag 깃발 색}
function rider(p,o,K,w){const R=o.rider,b=K.b[1][1]+K.b[1][2]+2+w(.8)*1.2,c=R.c;if(R.cape)p.part(R.cape,bend([[-6,b+19,3],[-16,b+16+w(0)*2,5],[-27,b+11+w(-.7)*4,4],[-36,b+8+w(-1.2)*5,1]],3));p.part(c,bend([[1,b,6.5],[2,b+9,6.4],[5,b+18,5.4]],2));p.part(X('3a3038'),[[3,b+2,4],[9,b-8,3],[7,b-15,2.6]]);p.in(X('8f97a3'),[[-2,b+12,1],[8,b+13,1]],[[-2,b+7,1],[8,b+8,1]]);p.part(X('e6c49a'),{o:[8,b+25,4.2]});p.part(X('8f97a3'),{p:[[2.6,b+25],[3.4,b+30],[8,b+33],[12.4,b+29],[13,b+26]]});p.part(RED,[[7,b+33,1.4],[2,b+38+w(0),1.8],[-4,b+37+w(-.8),.7]]);
 const g=(R.pole??-8)*D,u0=10,v0=b+13;if(R.pole!==null){const P=(l)=>[u0+cos(g)*l,v0+sin(g)*l];p.part(X('8a5a2b'),[[...P(-30),1.1],[...P(46),1.1]]);p.part(PAPER,{p:[P(58),[P(47)[0]-sin(g)*3,P(47)[1]+cos(g)*3],[P(47)[0]+sin(g)*3,P(47)[1]-cos(g)*3]]});if(R.flag){const f=P(38);p.part(R.flag,{p:[f,[f[0]-20,f[1]+4+w(0)*3],[f[0]-22,f[1]-9+w(-.8)*3],[f[0]-2,f[1]-11]]})}}p.part(c,[[4,b+17,3.4],[u0,v0,2.6]])}
// 몸통 가운데가 땅에서 떨어진 높이
export const tall=kind=>KIND[kind].H;
// 뱀: 길(점들)을 따라 몸이 이어져요. P=[[x,y]…] 머리부터, k 굵기, c [등, 무늬, 배]
export function snake(S,P,k,{c=['4b5a34','22281c','c9c08a'].map(X),a=1,open=0,d=1,hood=0}={}){if(P.length<4)return;const n=P.length,r=i=>{const u=i/(n-1);return(u<.08?3.2+u*18:4.7*Math.pow(1-u,.55)+.5)*k},B=P.map((p,i)=>[p[0],p[1],r(i)]);fill(S,band(B,max(1,k*1.1)),INK,a);fill(S,band(B),c[0],a);
 for(let i=2;i<n-2;i++){const p=P[i],q=P[i+1],m=Math.hypot(q[0]-p[0],q[1]-p[1])||1,x=-(q[1]-p[1])/m,y=(q[0]-p[0])/m,s=y>0?1:-1,R=r(i);if(i%3==0)fill(S,band([[p[0]-x*R*.7*s,p[1]-y*R*.7*s,.9*k],[(p[0]+q[0])/2+x*R*.3*s,(p[1]+q[1])/2+y*R*.3*s,.9*k]]),c[1],a);fill(S,band([[p[0]+x*R*.66*s,p[1]+y*R*.66*s,R*.3],[q[0]+x*R*.66*s,q[1]+y*R*.66*s,R*.3]]),c[2],a)}
 const h=P[0],b=P[min(3,n-1)],g=Math.atan2(h[1]-b[1],(h[0]-b[0])*d),p=new Pen(S,h[0],h[1],k,{d,rot:-g,a});if(open>0){p.part(c[2],[[2,-2,2.6],[11,-4-6*open,1.8]]);p.in(X('8e1f1a'),{p:[[2,1],[13,2],[11,-3-5*open]]});p.in(PAPER,{p:[[11,2],[12,-3],[9.6,1.4]]},{p:[[8,1.4],[8.8,-2.4],[6.6,1]]})}else p.in(RED,bend([[12,-1,.7],[17,-1,.7],[21,1,.5]],2),[[17,-1,.6],[20.6,-3,.5]]);
 p.part(c[0],[[-3,.4,4.2],[4,1.4,5],[13,1+open*2,2.6]]);p.in(c[1],[[-2,3.4,1],[6,4.4,1]]);p.in(GOLD,{o:[6,2.8,1.7]});p.in(INK,{o:[6.4,2.8,.7,1.5]})}
// 거북: 등딱지가 큰 지구전의 짐승
export function tortoise(S,x,y,k,{d=1,ph=0,a=1,c=['5a6b46','33402b','c9b98a'].map(X),in:tuck=0}={}){const p=new Pen(S,x,y,k,{d,a}),w=q=>sin(ph*2*PI+q),L=1-tuck;for(const[u,s]of[[-17,0],[18,1]])p.part(c[1],[[u+2,4,4.6],[u+5+w(s*3)*3*L,-7*L,4]]);p.part(c[2],bend([[20,7,5],[30*L+4,12*L+2+w(0)*.6,4.4],[38*L+2,17*L-1+w(0)*.8,5.2]],3));p.in(INK,{o:[40*L+2,18.6*L,1.2]});p.in(c[1],[[42*L,14*L,.7],[37*L,14*L,.7]]);
 for(const[u,s]of[[-22,1],[13,0]])p.part(c[2],[[u,4,5.2],[u+2+w(s*3)*4*L,-8*L,4.6]]);p.part(c[2],{o:[0,5,29,6]});const Q=[];for(let i=0;i<=18;i++){const g=PI*i/18;Q.push([cos(g)*28,6+sin(g)*25])}p.part(c[0],{p:Q});
 const hexa=(u,v,r)=>{const P=[];for(let i=0;i<=6;i++){const g=i/6*2*PI;P.push([u+cos(g)*r,v+sin(g)*r*.82,.8])}p.in(c[1],P)};for(const[u,v,r]of[[0,21,8.4],[-14,16,7],[14,16,7],[-21,9,5.4],[21,9,5.4],[-7,10,6],[7,10,6]])hexa(u,v,r);p.in(hex('#8fa06a'),{o:[-3,24,3.4,1.6]},{o:[-15,18,2.6,1.4]});p.in(c[1],[[-27,6,1.2],[27,6,1.2]])}
