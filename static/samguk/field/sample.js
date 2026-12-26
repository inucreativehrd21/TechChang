// 기술 보기: 장수 한 명이 상대에게 고유 기술을 한 번 쓰는 짧은 기록을 만들어요. 전투와 같은 Show.fight() 로 그려요.
import {CAST} from './styles.js';import {SIG} from './show.js';
// 시전자와 상대의 거리(규칙의 go 와 같은 값), 밀려나는 거리
const GO={slash:131,multi:157,charge:205,thrust:170,daggers:240,wave:230,volley:330,snipe:380,fire:230,bolt:330,siege:330,ambush:330,bagua:330,roar:130,moon:330,poison:330};
export function sample(u,foe,style,map='wuzhang'){const k=style.s,d=GO[k]||150,aid=SIG[k].aid,Y=452,x0=600-d/2,x1=600+d/2,c=CAST[k],t0=.9,h=+(t0+c).toFixed(2),end=h+2.6,hp=1000,U=[{...u,side:0,slot:0,far:0,max:hp},{...foe,side:1,slot:0,far:0,max:hp},...(aid?[{...foe,side:0,slot:1,far:0,max:hp}]:[])],ev=[];
 for(let t=0;t<=end;t+=.2)ev.push([+t.toFixed(1),'pos',U.map((q,i)=>i==0?[x0,Y,1,hp,0]:i==1?[x1,Y,-1,t<h?hp:760,0]:[x0-20,Y+62,1,t<h?620:760,0])]);
 ev.push([t0,'cast',0,1,h,x1,Y,x0,Y]);if(aid)ev.push([h,'aid',0,[[0,0],[2,140]]]);ev.push([h,'sig',0,1,[[1,aid?90:240,0,x1,Y]],x1,Y]);
 return{map,zoom:1.05,seed:7,t:end,win:true,units:U,ev:ev.sort((a,b)=>a[0]-b[0])}}
