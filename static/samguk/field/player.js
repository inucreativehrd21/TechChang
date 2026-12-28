// 전투 재생기: 서버 기록을 무대(Show)에 올리고 이름표·말풍선·체력·조작을 붙여요. 승부는 이미 서버가 정했고 여기서는 보여 주기만 해요.
// 기록: {map, units, ev, t, win} 한 판, 또는 대장전 {map, teams:[[{code,name,group}…],[…]], rounds:[{map, units, ev, …, at:[왼쪽 몇 번째, 오른쪽 몇 번째]}…], win}
import {Show} from './show.js';import {dots,INK,PAPER,RED,GOLD,hex} from './stage.js';import {clamp,lerp} from './rig.js';import {unpack} from './unpack.js';import {unpackMen} from './men.js';import {sealOf} from './art.js';import {cues} from './noise.js';import {seat} from './faces.js';
const{min,max,round,floor,abs}=Math,W0=640,H0=360,GREEN=hex('#a6e39a'),TYP=['창병','방패병','궁병'];
const STATE=[[128,'굳음','h'],[16,'의심','a'],[1,'화상','b'],[2,'약화','w'],[8,'버팀','f']];

// ── 그림 읽기. 한 번 읽은 장수와 전장은 화면을 닫을 때까지 들고 있어요. ──
const kept=new Map(),once=(key,make)=>{if(!kept.has(key))kept.set(key,make().catch(e=>{kept.delete(key);throw e}));return kept.get(key)};
const json=async url=>{const r=await fetch(url);if(!r.ok)throw Error(url);return r.json()};
const pixels=async url=>{const im=new Image();im.src=url;await im.decode();const c=Object.assign(document.createElement('canvas'),{width:im.width,height:im.height}),x=c.getContext('2d',{willReadFrequently:true});x.drawImage(im,0,0);return{px:new Uint32Array(x.getImageData(0,0,c.width,c.height).data.buffer),w:c.width,h:c.height}};
export const officer=(base,v,code)=>once('o'+code,async()=>{const[def,atlas]=await Promise.all([json(`${base}rigs/${code}.json?v=${v}`),pixels(`${base}rigs/${code}.webp?v=${v}`)]);return{def,atlas}});
export const ground=(base,v,name)=>once('m'+name,async()=>{const u=`${base}maps/${name}`,[d,a,b]=await Promise.all([json(`${u}.json?v=${v}`),pixels(`${u}.webp?v=${v}`),pixels(`${u}-props.webp?v=${v}`)]);return unpack(d,a.px,b.px)});
export const troops=(base,v)=>once('men',async()=>{const[d,p]=await Promise.all([json(`${base}maps/men.json?v=${v}`),pixels(`${base}maps/men.webp?v=${v}`)]);return unpackMen(d,p.px)});

// ── 1비트 글자: 숫자는 도트, 기술 이름은 붓글씨 ──
const DIG=['01110110111101111011110111101101110','00110011100011000110001100011001111','01110110110001100110011001100011111','01110110110001100110000111101101110','00011001110101110011111110001100011','11111110001111000011000111101101110','01110110001111011011110111101101110','11111000110011000110011000110001100','01110110111101101110110111101101110','01110110111101101111000111101101110','00000001100011011111001100011000000'];
const memo=new Map(),keep=(k,f)=>{let v=memo.get(k);if(!v)memo.set(k,v=f());return v};
const num=(n,k)=>keep('n'+n+'x'+k,()=>{const t=[...String(n)].map(c=>c=='+'?10:+c),w=(t.length*6-1)*k,h=7*k,d=new Uint8Array(w*h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=floor(x/k/6),a=floor(x/k)-i*6;if(a<5)d[y*w+x]=+DIG[t[i]][floor(y/k)*5+a]}return{w,h,d}});
const word=(t,size)=>keep(t+size,()=>{const f=`900 ${size}px Gungsuh,"Nanum Myeongjo","Noto Serif KR",serif`,c=document.createElement('canvas'),x=c.getContext('2d',{willReadFrequently:true});x.font=f;const w=c.width=Math.ceil(x.measureText(t).width)+4,h=c.height=round(size*1.3);x.font=f;x.textBaseline='middle';x.fillText(t,2,h/2+1);x.fillText(t,2.6,h/2+1);const q=x.getImageData(0,0,w,h).data,d=new Uint8Array(w*h);for(let i=0;i<w*h;i++)d[i]=q[i*4+3]>105?1:0;return{w,h,d}});
// 낙관: 붉은 도장에 한자를 새겨요. 네 글자는 오른쪽 위부터 세로로 읽어요.
function seal(S,han,x,y,sz,o){const n=han.length,c=n>3?2:1,r=Math.ceil(n/c),g=sz+3,w=c*g+5,h=r*g+5;for(let j=0;j<h;j++)for(let i=0;i<w;i++){if((i<1||i>=w-1)&&(j<1||j>=h-1))continue;const X=round(x-w/2)+i,Y=round(y-h/2)+j,p=i==2||i==w-3||j==2||j==h-3?PAPER:RED;o>=1?S.px(X,Y,p):S.dt(X,Y,p,o)}[...han].forEach((ch,k)=>{const a=floor(k/r),b=k%r;S.stamp(word(ch,sz),x+((c-1)/2-a)*g,y+(b-(r-1)/2)*g,PAPER,0,o)})}

const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
const button=(cls,text,fn,label)=>{const b=el('button',cls,text);b.type='button';if(label)b.setAttribute('aria-label',label);b.onclick=fn;return b};
// 바뀐 값만 화면에 적어요. 장면마다 다시 적으면 브라우저가 화면 배치를 다시 셈하느라 느려져요.
const tell=(o,k,v,write)=>{if(o[k]!==v){o[k]=v;write(v)}};

export class Player{
 constructor(host,{base,v='',onEnd=()=>{},sound=null}={}){Object.assign(this,{host,base,v,onEnd,sound,T:0,k:0,play:false,speed:1,cost:8,fps:60,seen:0,slow:0,wide:0,rounds:[],tags:[],slots:[]});
  const box=this.box=el('div','sgp'),hud=this.hud=el('div','sgp-hud'),side=n=>el('div','sgp-team '+n);this.L=side('l');this.R=side('r');const c=el('div','sgp-clock');this.sec=el('b',0,'0');this.where=el('small');c.append(this.sec,this.where);hud.append(this.L,c,this.R);
  const s=this.screen=el('div','sgp-screen');this.cv=Object.assign(el('canvas'),{width:1280,height:720});this.cv.setAttribute('role','img');this.cv.setAttribute('aria-label','전투 화면');this.layer=el('div','sgp-tags');this.layer.setAttribute('aria-hidden','true');this.wait=el('p','sgp-wait','장수를 부르고 있어요');s.append(this.cv,this.layer,this.wait);
  this.cx=this.cv.getContext('2d');this.cx.imageSmoothingEnabled=false;this.low=Object.assign(document.createElement('canvas'),{width:W0,height:H0});this.lx=this.low.getContext('2d');new ResizeObserver(()=>{if(this.fit()&&this.P&&!this.play)this.render(0)}).observe(this.cv);
  const ctl=el('div','sgp-ctl');this.bPlay=button('sgp-play','멈춤',()=>this.setPlay(!this.play));this.bFast=button('','1배',()=>{this.speed=this.speed==1?2:1;this.bFast.textContent=this.speed+'배'},'재생 속도');
  this.bar=Object.assign(el('input'),{type:'range',min:0,max:1000,value:0});this.bar.setAttribute('aria-label','재생 위치');this.bar.oninput=()=>{this.setPlay(false);this.seek(this.bar.value/1000*this.W.len)};
  this.calmed=matchMedia('(prefers-reduced-motion: reduce)').matches;this.bCalm=button('sgp-calm','움직임 줄이기',()=>{this.calmed=!this.calmed;this.bCalm.setAttribute('aria-pressed',this.calmed);if(this.W){this.W.calm=this.calmed;if(!this.play)this.seek(this.T)}});this.bCalm.setAttribute('aria-pressed',this.calmed);
  this.bEnd=button('sgp-skip','결과 보기',()=>this.finish(true));ctl.append(this.bPlay,this.bFast,this.bar,this.bCalm,this.bEnd);this.chips=el('div','sgp-rounds');box.append(hud,s,this.chips,ctl);host.replaceChildren(box);
  s.onclick=()=>this.rounds.length&&!this.over&&this.setPlay(!this.play)}

 async open(rec,{auto=true,right=false,verdict=true}={}){const turn=this.turn=(this.turn||0)+1;this.setPlay(false);this.over=false;this.rec=rec;this.won=!!rec.win!==right;this.verdict=verdict;this.rounds=rec.rounds||[rec];this.wait.hidden=false;this.wait.textContent='장수를 부르고 있어요';
  const codes=new Set((rec.teams||[]).flat().concat(this.rounds.flatMap(r=>r.units)).map(u=>u.rig||u.code)),war=this.rounds[0].units[0].typ!==undefined,res={};
  try{const[map,men]=await Promise.all([ground(this.base,this.v,rec.map||this.rounds[0].map),war?troops(this.base,this.v):null,...[...codes].map(async c=>{res[c]=await officer(this.base,this.v,c)})]);if(turn!=this.turn)return;res.men=men;this.map=map}
  catch(e){if(turn==this.turn)this.wait.textContent='전투 그림을 불러오지 못했어요. 결과 보기를 누르면 승패를 볼 수 있어요.';return}
  this.wait.hidden=true;this.W=new Show(res,this.map);this.W.S.word=word;this.W.calm=this.calmed;this.img=new ImageData(this.W.S.out,W0,H0);this.where.textContent=this.map.name||'';this.board();this.fit();
  this.chips.replaceChildren(...rec.rounds?this.rounds.map((r,k)=>button('',`${k+1}번째 대결`,()=>{this.over=false;this.round(k);this.setPlay(true)})):[]);this.chips.hidden=!rec.rounds;this.far=0;this.round(0);if(!this.raf){this.last=performance.now();const tick=now=>{this.raf=requestAnimationFrame(tick);this.tick(now)};this.raf=requestAnimationFrame(tick)}this.setPlay(auto)}
 // 그림의 너비. 바뀌면 말풍선 크기도 다시 재요.
 fit(){const w=this.cv.clientWidth;if(!w||w==this.wide)return false;this.wide=w;for(const g of this.tags)g.sw=0;return true}
 close(){this.turn++;cancelAnimationFrame(this.raf);this.raf=0;this.host.replaceChildren()}
 // 아직 보지 않은 대결은 단추도 숨겨서 결말이 미리 보이지 않게 해요.
 round(k){this.k=k;this.far=max(this.far,k);this.P=this.rounds[k];this.W.fight(this.P);if(this.sound)this.cues=cues(this.W);if(this.slow)this.quality(1);this.label();[...this.chips.children].forEach((b,i)=>{b.hidden=i>this.far;b.setAttribute('aria-pressed',i==k)});this.seek(0)}
 setPlay(v){if(v&&this.over){this.over=false;this.round(0)}this.play=v&&!!this.W;this.bPlay.textContent=this.play?'멈춤':this.over?'다시 보기':'재생'}
 seek(v){if(!this.W)return;this.T=clamp(v,0,this.W.len);this.t0=undefined;this.rang={};for(const g of this.tags)g.x=g.y=undefined;this.W.warm(this.T);this.render(0)}
 // 끝까지 봤거나 '결과 보기'를 눌렀을 때: 마지막 장면에서 멈추고 결과를 알려요.
 finish(skip){if(this.over)return;if(skip&&this.W){if(this.k!=this.rounds.length-1)this.round(this.rounds.length-1);this.seek(this.W.len)}this.over=true;this.setPlay(false);this.onEnd(this.rec)}
 // 느린 기기: 장수를 찍는 촘촘함과 옷자락 계산을 반으로 줄여요.
 quality(q){this.slow=q;this.W.S.R=dots(q?1:2);for(const a of this.W.A)a.p.hz=q?60:120;this.W.slow=q}
 tick(now){const s=(now-this.last)/1000;if(s<1/this.fps-.004)return;this.last=now;if(!this.play||document.hidden)return;const d=min(s,.25)*this.speed;this.T+=d;if(this.T>=this.W.len){this.T=this.W.len;if(this.k<this.rounds.length-1){this.round(this.k+1);return}this.render(d);this.finish();return}this.render(d)}
 render(dt){const a=performance.now(),r=this.W.frame(this.T,dt);if(dt>0&&this.sound)this.hear(r.t);this.overlay(r);this.lx.putImageData(this.img,0,0);this.cx.drawImage(this.low,0,0,1280,720);this.place(r);this.meters(r.t);if(dt>0&&++this.seen>12)this.pace(performance.now()-a)}
 // 한 장면에 걸린 시간을 보고 1초에 60장이나 30장으로 정해요. 30장도 벅차면 촘촘함을 낮춰요.
 pace(ms){const c=this.cost=lerp(this.cost,min(ms,60),.08);if(c>10)this.fps=30;else if(c<7)this.fps=60;if(c>20&&!this.slow){this.quality(1);this.cost=12}}

 // 지난 그림과 이번 그림 사이에 들어 있는 소리를 내요. 병사들 소리(din)는 작게 깔고, 비슷한 소리가 막 났으면 건너뛰어요.
 hear(t){const a=this.t0??t-.02;this.t0=t;for(const L of[this.cues,this.W.men?.din||[]])for(const c of L)if(c.t>a&&c.t<=t){const k=c.n.slice(0,4);if(c.v<.1&&c.t-this.rang[k]<.16)continue;this.rang[k]=c.t;this.sound(c.n,c.v,c.r)}}

 // ── 화면 글자 ── 기술 이름은 아래 양 끝, 패시브의 큰 글자와 승패는 위쪽이에요. 말과 짧은 알림은 머리 위에 붙여요.
 overlay(r){const W=this.W,S=W.S,t=r.t,U=this.P.units,big=this.wide<600?1:0;
  if(!r.flat)for(const n of W.nums){const u=(t-n.t)/.75;if(u<0||u>1)continue;n.k??=W.nums.filter(m=>m.i==n.i&&m.t<n.t&&n.t-m.t<.6).length;const a=W.A[n.i],p=a.posAt(n.t),m=num((n.plus?'+':'')+n.v,(n.small?2:3)+big),x=S.X(p.x)-a.dirAt(n.t+.02)*(26*S.cam.z+m.w/2),y=S.Y(p.y)-62*S.cam.z-(1-(1-u)**3)*16-n.k*(m.h+2);S.stamp(m,clamp(x,m.w/2+4,W0-4-m.w/2),clamp(y,m.h/2+4,H0-20),n.plus?GREEN:n.small?PAPER:GOLD,INK,u<.7?1:(1-u)/.3)}
  for(const s of W.says){if(t<s.t||t>s.end||r.night||s.kind=='tag'||s.kind=='talk')continue;const u=t-s.t,o=min(1,(s.end-t)/.2);
   if(s.kind=='sig'){const a=W.A[s.a],L=!U[s.a].side,m=word(U[s.a].art,34),k=1-(1-clamp(u/.16))**3,w=19,x=L?18+m.w/2-(1-k)*60:W0-18-m.w/2+(1-k)*60,y=322,han=sealOf(a.q.s,a.org);S.stamp(m,x,y,r.paper?RED:PAPER,INK,o);const q=L?x+m.w/2+w+4:x-m.w/2-w-4;if(han&&u>.14&&o==1){for(let j=-w;j<w;j++)for(let i=-w;i<w;i++)if(abs(i)+abs(j)<w*1.9)S.px(q+i,y+j,RED);S.stamp(word(han,26),q,y,PAPER,0)}
    if(s.cut&&t>s.end-.55){const v=clamp((t-s.end+.55)/.1);for(const[c,d]of[[INK,8],[RED,4]])S.line(x-m.w/2-6,y+10,lerp(x-m.w/2-6,x+m.w/2+6,v),lerp(y+10,y-10,v),c,d,1)}}
   else if(s.kind=='word'){const m=word(s.text,s.big?50:s.han?40:32),y=s.big?58:52,q=s.red?1-(1-clamp(u/.09))**3:1,x=W0/2-(1-q)*90;if(s.red){S.stamp(m,x+3,y+4,INK,INK,o);S.stamp(m,x,y,RED,PAPER,o)}else S.stamp(m,x,y,r.paper?RED:PAPER,INK,o);if(s.han&&u>.05)seal(S,s.han,x+m.w/2+30,y,s.big?17:15,o)}
   else if(s.kind=='glyph'&&s.text){const v=Math.sqrt(u/(s.end-s.t));S.stamp(word(s.text,round(lerp(s.s0,s.s1,v)/8)*8),S.X(s.x+s.vx*v),S.Y(s.y)-64*S.cam.z,PAPER,INK,o)}}
  if(this.verdict&&t>W.end+.1&&this.k==this.rounds.length-1)S.stamp(word(this.won?'승리':'패배',58),W0/2,58,this.won?GOLD:PAPER,INK,clamp((t-W.end-.1)/.25))}

 // ── 머리 위 이름표와 말풍선 ── 작은 화면에서도 또렷하도록 그림 위에 글자로 얹어요.
 label(){this.tags=this.P.units.map(u=>{const d=el('div','sgp-tag '+(u.side?'r':'l')),cap=el('span','cap'),b=el('b',0,u.name),hp=el('span','hp'),i=el('i'),st=el('span','st'),say=el('p','sgp-say '+(u.side?'r':'l'));hp.append(i);cap.hidden=st.hidden=say.hidden=true;d.append(cap,b,hp,st);return{d,cap,i,st,say}});this.layer.replaceChildren(...this.tags.flatMap(g=>[g.d,g.say]))}
 raging(i,t){return this.W.rage.find(q=>q.i==i&&t>=q.t0&&t<q.t1)}
 place(r){const W=this.W,S=W.S,k=this.wide/W0,small=k<1,q=W.hp(r.t),on=[],W1=W0*k,H1=H0*k;
  this.tags.forEach((g,i)=>{const a=W.A[i],s=a.s,rg=this.raging(i,r.t),gone=!s||a.gone<r.t||a.wets?.some(w=>r.t>w[1]&&r.t<w[2]),off=gone||r.flat>0||r.fury>.3&&!rg||a.dead<r.t+.02||r.t>W.end;let c=null,talk=null;
   if(!gone&&!(r.flat>0))for(const m of W.says)if(m.i==i&&r.t>=m.t&&r.t<m.end){if(m.kind=='talk')talk=m;else if(m.kind=='tag'&&(!c||(m.pri||0)>=(c.pri||0)))c=m}
   tell(g,'off',off,v=>g.d.hidden=v);tell(g,'hush',!talk,v=>g.say.hidden=v);if(off&&!talk)return;
   const o=a.J.head.o,[x,y]=S.at(a,[o[0],o[1]+24]).map(v=>v*k);let w=38,h=18;
   if(!off){const v=q?q[i][2]/this.P.units[i].max:1,bt=W.bits(i,r.t);tell(g,'mood',rg?'rage':v<=.25?'low':'',m=>g.d.className=`sgp-tag ${this.P.units[i].side?'r':'l'} ${m}`);tell(g,'fill',(rg?(rg.t1-r.t)/(rg.t1-rg.t0):max(0,v)).toFixed(3),v=>g.i.style.transform=`scaleX(${v})`);
    const st=rg?[['u','불사 '+Math.ceil(rg.t1-r.t)]]:STATE.filter(s=>bt&s[0]&&(!small||s[0]==128)).slice(0,2).map(s=>[s[2],s[1]]),key=st.join();if(g.key!==key){g.key=key;g.st.hidden=!key;g.st.replaceChildren(...st.map(([c,t])=>el('em',c,t)))}
    const text=c?c.text+(c.han||''):'';if(g.text!==text){g.text=text;g.cap.hidden=!text;g.cap.className='cap'+(c?.pas?' pas p'+c.pas:'');g.cap.textContent=c?c.text:'';if(c?.han){const h=el('i',0,c.han);h.lang='zh-Hant';g.cap.append(h)}}
    const wide=c?.pas==2;w=max(38,text?text.length*(wide?small?13:19:12)+14:0);h=text?wide?46:36:18;on.push({g,x,y:max(h+4,y),w,h})}
   if(talk){if(g.line!==talk.text){g.line=talk.text;g.say.textContent=talk.text;g.sw=0}if(!g.sw){g.sw=g.say.offsetWidth;g.sh=g.say.offsetHeight}const{sw,sh}=g,X=clamp(x,sw/2+5,W1-sw/2-5),Y=max(sh+6+(this.verdict&&r.t>W.end&&this.k==this.rounds.length-1?88*k:0),y-(off?4:h+(small?4:8)));g.at=[X,Y,sw,sh,clamp(x-X,-sw/2+12,sw/2-12)]}else g.at=null});
  // 이름표가 겹치면 뒤에 선 쪽을 위로 올려요.
  on.sort((a,b)=>b.y-a.y).forEach((a,i)=>{for(const b of on.slice(0,i))if(abs(a.x-b.x)<(a.w+b.w)/2&&a.y>b.y-b.h&&a.y-a.h<b.y)a.y=b.y-b.h});
  const ease=(g,x,y)=>{g.x=lerp(g.x??x,x,abs((g.x??x)-x)>40?1:.5);g.y=lerp(g.y??y,y,abs((g.y??y)-y)>40?1:.5)};for(const{g,x,y}of on){ease(g,x,y);tell(g,'to',`translate(${g.x.toFixed(1)}px,${g.y.toFixed(1)}px)`,v=>g.d.style.transform=v)}
  // 말풍선 둘이 겹치면 나중 것을 위(자리가 없으면 아래)로 비켜요.
  const B=this.tags.filter(g=>g.at);B.forEach((g,i)=>{const a=g.at;for(const b of B.slice(0,i).map(g=>g.at))if(abs(a[0]-b[0])<(a[2]+b[2])/2+6&&abs(a[1]-b[1])<(a[3]+b[3])/2+6)a[1]=b[1]-b[3]-8>a[3]+4?b[1]-b[3]-8:min(H1-4,b[1]+a[3]+10);tell(g,'by',`translate(${(a[0]-a[2]/2).toFixed(1)}px,${(a[1]-a[3]).toFixed(1)}px)`,v=>g.say.style.transform=v);tell(g,'tail',a[4].toFixed(0)+'px',v=>g.say.style.setProperty('--tail',v))})}

 // ── 위쪽 체력 칸 ──
 board(){const U=this.rec.teams?this.rec.teams.map((T,s)=>T.map(u=>({...u,side:s}))):[0,1].map(s=>this.P0(s));this.slots=[];for(const[s,host]of[[0,this.L],[1,this.R]]){host.replaceChildren();this.slots.push(U[s].map(u=>{const men=u.typ!==undefined,d=el('div','sgp-man '+(s?'r':'l')),c=el('i','face'),[x,y]=seat(u.rig||u.code),bar=el('div','sgp-bar'),lag=el('i','lag'),hp=el('i','hp'),n=men?el('small',0,TYP[u.typ]+' '):null,m=men?el('span'):null;c.style.setProperty('--c',x);c.style.setProperty('--r',y);c.setAttribute('aria-hidden','true');bar.setAttribute('role','meter');bar.setAttribute('aria-label',`${u.name} ${men?'남은 병사':'체력'}`);bar.setAttribute('aria-valuemin',0);bar.setAttribute('aria-valuemax',100);bar.setAttribute('aria-valuenow',100);bar.append(lag,hp);d.append(c,el('b',0,u.name),bar);if(n){n.append(m);d.append(n)}host.append(d);return{d,hp,lag,bar,m,v:1,l:1}}))}this.hud.classList.toggle('relay',!!this.rec.teams)}
 P0(s){return this.rounds[0].units.filter(u=>u.side==s)}
 meters(t){const W=this.W,q=W.hp(t),U=this.P.units,at=this.P.at;if(document.activeElement!=this.bar||this.play)tell(this,'mark',round(this.T/W.len*200)*5,v=>this.bar.value=v);
  for(const s of[0,1]){const mine=U.map((u,i)=>i).filter(i=>U[i].side==s);this.slots[s].forEach((o,k)=>{const i=at?k==at[s]?mine[0]:-1:mine[k],rg=i>=0?this.raging(i,t):null,v=i<0?+(k>at[s]):rg?(rg.t1-t)/(rg.t1-rg.t0):q?max(0,q[i][2])/U[i].max:1,l=v>o.v||abs(v-o.l)<.004?v:lerp(o.l,v,.09);
   tell(o,'mood',rg?'rage':v<=0?'out':i<0?'bench':v<=.25?'low':'',m=>o.d.className=`sgp-man ${s?'r':'l'} ${m}`);tell(o,'l',l,x=>o.lag.style.transform=`scaleX(${x})`);tell(o,'v',v,x=>o.hp.style.transform=`scaleX(${x})`);tell(o,'part',round(v*100),x=>o.bar.setAttribute('aria-valuenow',x));if(o.m)tell(o,'men',q?max(0,q[i][2]):U[i].max,n=>o.m.textContent=n.toLocaleString()+'명')})}
  tell(this,'left',max(0,floor(W.rule(t))),n=>this.sec.textContent=n+'초')}
}
