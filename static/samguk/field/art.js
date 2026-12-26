// 고유 기술의 도트 효과: 전장 화면에서 쓰던 스물한 가지 효과(war-fx.js)를 무대의 점 판에 그대로 찍어요.
import {warFx,pick} from './war-fx.js';import {hex} from './stage.js';
const{min,max,round}=Math,KEY={slash:'참격',multi:'연환',thrust:'관통',charge:'선봉',volley:'교차사격',snipe:'저격',fire:'화공',bolt:'낙뢰',talisman:'부적',roar:'포효',siege:'공성',wave:'파도',wall:'성벽',shields:'방진',supply:'보급',bloom:'의형',bagua:'팔진',ambush:'매복',daggers:'비도',moon:'이간',poison:'마비산'};
const C=new Map(),col=s=>{let v=C.get(s);if(v===undefined)C.set(s,v=hex(s));return v};
// 캔버스 붓 흉내: war-fx 가 쓰는 만큼(옮기기, 늘리기, 네모 칠하기)만 있어요
const pen={S:null,x:0,y:0,kx:1,ky:1,c:0,save(){this.x=this.y=0;this.kx=this.ky=1},restore(){},translate(x,y){this.x+=x;this.y+=y},scale(a,b){this.kx*=a;this.ky*=b},set fillStyle(s){this.c=col(s)},
 fillRect(x,y,w,h){const a=this.x+x*this.kx,b=this.x+(x+w)*this.kx,l=round(min(a,b)),t=round(this.y+y*this.ky);this.S.rect(l,t,max(1,round(max(a,b))-l),max(1,round(this.y+(y+h)*this.ky)-t),this.c)}};
// 넓은 자리에 떨어지는 기술은 여러 곳에 조금씩 늦게 찍어요: [앞뒤, 위아래, 늦는 만큼]
const ONE=[[0,0,0]],SPOT={volley:[[0,0,0],[-78,-20,.03],[70,18,.06]],ambush:[[0,0,0],[-76,-18,.02],[72,18,.04]],poison:[[0,0,0],[-62,-20,.03],[60,18,.05]],bolt:[[0,0,0],[-92,-24,.06],[86,22,.11]],daggers:[[0,0,0],[-40,0,.05]]},SIZE={wave:3.3,bagua:3.8,siege:2.9,bolt:2.5,moon:2.6,wall:2.5};
export function art(S,t,e){const z=S.cam.z*S.scale(e.y),s=(SIZE[e.m]||2.2)*z,up=46*z;pen.S=S;for(const[dx,dy,dt]of e.one?ONE:SPOT[e.m]||ONE)warFx(pen,{key:KEY[e.m]},e.g,[S.X(e.fx),S.Y(e.fy)-up],[S.X(e.x+dx*e.dir),S.Y(e.y+dy)-up],.5+(t-e.h)/e.T-dt,s,{dir:e.dir,ground:up})}
export const sealOf=(m,g)=>pick({key:KEY[m]},g).seal;
// 장수의 획 색 셋: 밝은 획, 가운데, 먹
export function toneOf(g){const c=parseInt(pick({key:'참격'},g).c.slice(1),16),mix=(t,k)=>hex('#'+[16,8,0].map(s=>round((c>>s&255)*(1-k)+(t>>s&255)*k).toString(16).padStart(2,'0')).join(''));return[mix(0xfff6e2,.74),mix(0x1c1520,.12),mix(0x1c1520,.74)]}
