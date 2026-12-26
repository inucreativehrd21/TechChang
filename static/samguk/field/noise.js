// 전투 소리: 연출 시간표(Show)에서 언제 어떤 소리를 낼지 골라요. 소리를 내는 일은 재생기를 부른 쪽이 해요.
import {hash} from './stage.js';
// 고유 기술이 닿는 순간의 소리와 높낮이
const SIG={slash:['clash1',.85],multi:['clash2',.8],thrust:['clash0',1.1],charge:['impact1',.9],daggers:['loose',1.3],wave:['sweep',.7],volley:['loose',.85],snipe:['loose',1.1],fire:['impact0',.7],bolt:['impact2',.6],siege:['impact2',.5],ambush:['impact1',.8],bagua:['drop',.6],roar:['impact0',.5],moon:['drop',.8],poison:['sweep',.8]};
export function cues(W){
 const L=[],add=(t,n,v,r=1)=>L.push({t,n,v,r});
 for(const e of W.fx){const z=hash(e.t0*9.7+(e.b||0)),k=Math.floor(z*3);
  if(e.type=='lock'){add(e.t0,'clash2',.5,.8);add(e.t0+.05,'clash1',.36,1.1);add(e.end,'impact2',.42,.9)}
  else if(e.type=='spark'||e.type=='sparkOn')e.kind=='parry'?add(e.t0,'clash'+k,.2+.1*(e.big||1),.92+z*.2):add(e.t0,'impact'+k%2,e.big>1?.34:.22,.9+z*.25);
  else if(e.type=='arrow')add(e.t0,'loose',.24,.9+z*.2);
  else if(e.type=='land')add(e.t0,'impact2',.3*Math.min(1.3,e.size),.7);
  else if(e.type=='splash')add(e.t0,'sweep',.4,.55);
  else if(e.type=='art'&&e.one)add(e.t0+.6,'sweep',.3,1.25)}
 for(const h of W.holds)if(h.kind=='sig'){const[n,r]=SIG[W.A[h.on[0]].q.s]||['clash1',1];add(h.t,n,.5,r);add(h.t+.05,'impact2',.3,.8)}else if(h.kind=='rage'){add(h.t,'impact0',.6,.45);add(h.t+.06,'impact2',.4,.6)}
 for(const d of W.dead)if(d<1e8)add(d,'impact2',.45,.65);
 // 병사들: 날이 부딪치는 소리와 활시위 소리를 작게 깔아요. 진군할 때는 발굽 소리도 들려요.
 if(W.men){for(let k=0;k<6;k++)add(.25+k*.2,'hoof'+k%3,.2,.9);for(const m of W.men.men)for(const p of m.P)if(m.typ<2&&p[4]>0)add(p[4]+.2,'clash'+m.k%3,.07,.9+hash(p[4]+m.k)*.35);for(const s of W.men.shots)add(s.t0,'loose',.08,1.1)}
 // 한꺼번에 겹치는 소리는 가장 큰 것 하나만 남겨요.
 const out=[];for(const c of L.sort((a,b)=>a.t-b.t||b.v-a.v)){const q=out.findLast(q=>q.n.slice(0,4)==c.n.slice(0,4));if(!q||c.t-q.t>(c.v<.1?.16:.06))out.push(c);else if(c.v>q.v)Object.assign(q,c)}
 return out}
