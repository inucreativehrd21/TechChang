// 고유 장수의 상징: 고유 기술에 장수마다 다른 그림이 함께 나와요. 관우의 청룡(stage.js)처럼 이야기에서 따온 짐승과 물건이에요.
// 규칙과는 무관해요. 기술이 끊기면(win) 그림도 바로 흩어져요.
import {smooth} from './rig.js';import {Scene} from './scene.js';import {MELEE} from './signs-melee.js';import {FAR} from './signs-far.js';import {AID} from './signs-aid.js';
export const SIGN={...MELEE,...FAR,...AID};
// 그리기: side<0 장수들 뒤, side>0 장수들 앞. 그림에 가린 장수는 비쳐 보이게 점을 솎아요. 기술이 끊기면 짧게 흩어져요
export function sign(S,t,e,side){const g=SIGN[e.k],k=t>e.win?1-(t-e.win)/.14:1;if(k<=0||t>e.end)return;S.see=.32;(e.ally?g.ally:g.draw)(new Scene(S,t,e,side<0,k*(1-smooth((t-e.end+.28)/.28))));S.see=0}
