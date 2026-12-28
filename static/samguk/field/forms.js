// 고유 장수의 안무: 장수마다 고유 기술의 몸짓이 달라요. 맞는 때와 나아가는 거리는 규칙 그대로라 승부에는 영향이 없어요.
// 이어 쓰는 말(to, cut, leap, spin …)은 score.js 에 있어요. 시각은 모으기 시작부터 잰 초, do 는 몸에 딸린 효과예요.
import {hex,GOLD} from './stage.js';
const SNOW=['#f4f8f6','#c9d6dc'].map(hex),SMOKE=['#4a4250','#1c1520'].map(hex),EAR=hex('#a5764c');
// 패시브가 걸릴 때의 몸짓(동작은 actor.js 의 GEST). trail 은 패시브가 실린 한 방에, rush 는 달려 나가는 걸음에 잔상이 남아요.
export const GESTURE=Object.fromEntries(Object.entries({
 roar:'xiahoudun xuchu pangde zhangfei sunce dingfeng wenchou menghuo dongcheon gyebaek yukimura',
 brace:'caoren haozhao yanyan zhoutai huanggai gongsunzan milu yangmanchun shingen',
 raise:'caopi liubei wangping sunquan xusheng yuanshao mateng zhangjiao kimyusin goi himiko yisunsin gwanggaeto',
 point:'zhangliao xushu lukang zhangren',aim:'caocao tianfeng eulpaso',think:'guojia jushou guanlu',laugh:'zhonghui dongzhuo zhugeke jiaxu',
 heart:'lusu huatuo',look:'dengai simashi',snap:'chengyu chengong zhouyu huangyueying',fan:'xunyu luxun',
 beard:'guanyu simahui',veil:'diaochan',beckon:'eulji',
 trail:'xiahouyuan xuhuang zhanghe huangzhong fazheng weiyan madai guanping lumeng ganning taishici chengpu yanliang gaoshun huaxiong xurong seokuro gangamchan musashi yoshitsune kenshin zuoci',
 rush:'zhaoyun machao sunjian'}).flatMap(([k,v])=>v.split(' ').map(c=>[c,k])));
export const FORMS={
 // ── 크게 베기(1.42초에 닿고 44 나아가요) ──
 // 방덕 백마결사: 가슴을 두 번 두드리고, 높이 뛰어올라 내리찍어요
 pangde:s=>s.to(.14,'wide','spread',{lf:10,lu:-4,lr:16}).to(.22,'tall','spread',{lf:2,lu:3,lr:-20}).to(.3,'wide','spread',{lf:10,lu:-4,lr:16}).to(.42,'tall','spread',{lf:-4,lu:4,lr:-24}).to(.68,'sink','over').leap(1.42,{x:46,h:78}).cut(1.42).hold(1.86).guard(2.4)
  .do('dustAt',.7,{dx:-10,n:8,spread:50}).do('land',1.44,{size:1.1,dx:70}).do('markAt',1.44,{kind:'crack',size:1,dx:84}),
 // 엄안 불굴의 절개: 창을 짚고 가슴을 편 채 버티다가, 느리고 무겁게 내려 베요
 yanyan:s=>s.plant(.28,{b:'tall',wx:16}).hold(.76,{lean:-13,hp:-20}).to(.9,'stand','port').to(1.22,'coil','over',{py:-2,lean:-10}).cut(1.42,{x:44,r:10}).hold(1.8).to(2.02,'tall','port').guard(2.4)
  .do('dustAt',.29,{dx:16,n:7,spread:30}).do('markAt',.29,{kind:'crack',size:.45,dx:16,a0:.5}).do('land',1.44,{size:.9,dx:74}).do('markAt',1.45,{kind:'scar',size:54,dx:96}),
 // 정봉 설중단병: 눈밭을 미끄러지듯 낮게 파고들며 세 번 베어요
 dingfeng:s=>s.to(.14,'sink','wind').sweep(.4,{x:18,hb:{py:-16,lean:24},ha:{py:-17,lean:24}}).swipe(.82,{x:16,hb:{py:-16,lean:26},ha:{py:-16,lean:18}}).to(1.14,'sink','tail',{py:-25,lean:32}).rise(1.42,{x:10,ha:{lean:-14}}).hold(1.84).guard(2.4)
  .do('dustAt',.36,{dx:-8,n:9,spread:46,big:1.3,c:SNOW,dir:-1}).do('dustAt',.78,{dx:-6,n:9,spread:46,big:1.3,c:SNOW,dir:-1}).do('dustAt',1.4,{dx:46,n:14,spread:64,big:1.7,c:SNOW}).do('ghosts',1.3,{d:.2}),
 // 안량 백마돌격: 칼을 땅에 끌며 달려 나가, 올려 베고 되돌려 내리쳐요
 yanliang:s=>s.to(.16,'coil','tail').dash(.72,30,{w:'tail',n:3}).rise(.86,{x:4}).to(1.24,'tall','over',{py:4,lean:-16}).cut(1.42,{x:10}).hold(1.86).guard(2.4)
  .do('dustAt',.3,{dx:-30,n:6,spread:30,dir:-1}).do('dustAt',.5,{dx:-30,n:6,spread:34,dir:-1}).do('dustAt',.68,{dx:-26,n:7,spread:40,dir:-1}).do('markAt',.86,{kind:'scar',size:44,dx:50,a0:.4}).do('land',1.44,{size:.8,dx:70}).do('markAt',1.45,{kind:'scar',size:58,dx:96}),
 // 화웅 관문맹격: 관문을 부수듯 같은 자리를 세 번, 갈수록 크게 내리쳐요
 huaxiong:s=>s.to(.22,'coil','over').cut(.46,{x:8}).to(.66,'coil','over').cut(.88,{x:8}).to(1.2,'tall','over',{py:5,lean:-20}).cut(1.42,{x:28,ha:{py:-23,lean:34}}).hold(1.92).guard(2.4)
  .do('land',.48,{size:.45,dx:70}).do('jolt',.48,{a:2}).do('land',.9,{size:.65,dx:70}).do('jolt',.9,{a:3}).do('markAt',.9,{kind:'crack',size:.6,dx:80,a0:.5}).do('land',1.44,{size:1.25,dx:74}).do('markAt',1.44,{kind:'crack',size:1.35,dx:84}),
 // 계백 황산벌 결사: 칼을 얼굴 앞에 세워 예를 올리고, 온몸으로 한 바퀴 돌아 베어요
 gyebaek:s=>s.to(.24,'stand','port',{gf:12,gu:4,gr:0,el:90,hp:16,lean:4}).hold(.72,{hp:20}).to(.92,'sink','wind').spin(1.42,{x:44,tilt:14}).to(1.8,'kneel','down').hold(2).guard(2.42)
  .do('glint',.56,{}).do('wheel',1,{d:.44,R:112}).do('dustAt',1.4,{dx:20,n:12,spread:90,big:1.4}),
 // 조비 건안의 검: 시를 읊듯 등을 돌렸다가, 돌아서며 단번에 그어요
 caopi:s=>s.turn(.42,150,'stand','hug',{hp:-8}).hold(.98,{hp:-14}).to(1.2,'sink','wind',{yaw:150}).sweep(1.42,{x:44,w:.1}).to(1.72,'open','past',{lean:-9}).hold(2).guard(2.42)
  .do('ghosts',1.24,{d:.22}).do('markAt',1.45,{kind:'scar',size:56,dx:90}),
 // 사마사 철군정진: 상한 눈을 움켜쥐었다가, 부릅뜨고 내리그어요
 simashi:s=>s.to(.24,'bow','back',{lf:15,lu:13,lr:12,hp:22}).add(.4,{lean:6,hp:6}).add(.56,{lean:-7,hp:-8}).add(.7,{lean:5,hp:6}).to(.96,'tall','over',{lf:-6,lu:-2,lr:-24}).hold(1.24).cut(1.42,{x:44}).hold(1.9).guard(2.42)
  .do('glint',1.1,{}).do('dustAt',1.44,{dx:60,n:10,spread:60,big:1.4}).do('markAt',1.45,{kind:'scar',size:60,dx:92}),
 // 손권 강동결단: 칼을 뽑아 들고 숨을 고른 뒤, 탁자 모서리를 자르듯 한 번에 내리쳐요
 sunquan:s=>s.to(.2,'stand','hug').to(.46,'tall','high',{lf:-14,lu:4,lr:-10}).hold(.8).to(1.02,'coil','over',{lean:-13}).hold(1.28).cut(1.42,{x:44}).to(1.78,'stand','aim',{lean:4,hp:-8}).hold(2.02).guard(2.42)
  .do('glint',.9,{}).do('land',1.44,{size:.6,dx:80}).do('markAt',1.45,{kind:'scar',size:64,dx:92}),
 // ── 몰아치기(1.62초, 52) ──
 // 전위 쌍극난무: 내려치고 올려치고, 크게 한 바퀴 돌아 다시 내려쳐요
 dianwei:s=>s.cut(.44,{x:12}).rise(.8,{x:10}).to(.94,'coil','wind').spin(1.32,{x:16}).to(1.46,'coil','over').cut(1.62,{x:14}).hold(2.06).guard(2.55)
  .do('land',.46,{size:.6,dx:66}).do('jolt',.46,{a:2.5}).do('wheel',.96,{d:.36,R:112}).do('land',1.64,{size:1.2,dx:70}).do('markAt',1.64,{kind:'crack',size:1.1,dx:80}),
 // 종회 검각진군: 발맞춰 행군하듯 세 걸음을 내디디며 찔러요
 zhonghui:s=>s.to(.2,'tall','back').stab(.42,{x:12}).to(.72,'tall','back').stab(.94,{x:12}).to(1.3,'tall','back',{lean:-12}).stab(1.62,{x:28,r:26}).hold(2.1).guard(2.55)
  .do('dustAt',.42,{dx:20,n:6,spread:30}).do('dustAt',.94,{dx:20,n:6,spread:30}).do('dustAt',1.6,{dx:0,n:10,spread:54,big:1.3}).do('ghosts',1.5,{d:.16}).do('pierceAt',1.56,{}),
 // 손책 소패왕의 기세: 뛰어들어 베고, 쉬지 않고 휘두르다 다시 솟구쳐 찔러요
 sunce:s=>s.to(.12,'sink','over').leap(.52,{x:20,h:58}).cut(.52).rise(.78,{x:4}).sweep(1.02,{x:4}).to(1.16,'sink','back').leap(1.62,{x:24,h:52,w:'back'}).stab(1.62).hold(2.08).guard(2.55)
  .do('dustAt',.54,{dx:40,n:9,spread:50,big:1.3}).do('jolt',.54,{a:3}).do('ghosts',.6,{d:.5}).do('dustAt',1.18,{dx:-14,n:8,spread:40}).do('land',1.64,{size:1,dx:50}).do('pierceAt',1.56,{}),
 // 우에스기 겐신 차가리의 진: 수레바퀴처럼 쉬지 않고 돌며 나아가고, 끝나면 칼을 세워 합장해요
 kenshin:s=>s.to(.14,'stand','port').spin(1.62,{n:3,x:52,tilt:12,py:-8,lean:8}).to(2,'stand','port',{gf:13,gu:3,el:90,hp:18}).hold(2.2).guard(2.56)
  .do('wheel',.2,{d:.46,R:96}).do('wheel',.68,{d:.46,R:104}).do('wheel',1.14,{d:.48,R:116}).do('dustAt',.7,{dx:0,n:8,spread:80}).do('dustAt',1.2,{dx:0,n:8,spread:90}),
 // 방통 연환계: 사슬을 엮듯 좌우로 돌리고, 머리 위로 크게 돌려 후려쳐요
 pangtong:s=>s.twirl(.44,1.5,{o:{yaw:64}}).twirl(.86,-1.5,{o:{yaw:40}}).whirl(1.36,1.5).sweep(1.62,{x:52}).hold(2.1).guard(2.56)
  .do('swirl',.5,{}).do('wheel',.92,{d:.42,R:66,h:112}).do('dustAt',1.62,{dx:50,n:10,spread:60,big:1.3}),
 // 미야모토 무사시 이천일류: 두 칼로 엇갈려 긋고, 정수리를 노려 내리쳐요. 끝나면 칼을 늘어뜨리고 서요
 musashi:s=>s.to(.24,'wide','spread').hold(.5).swipe(.72,{x:14}).sweep(.98,{x:14}).to(1.2,'tall','over',{lean:-14}).hold(1.44).cut(1.62,{x:24}).to(1.96,'stand',0,{gf:6,gu:-21,gr:12,el:-58,az:0,lf:6,lu:-27,lr:-6}).hold(2.2).guard(2.56)
  .do('glint',1.3,{}).do('ghosts',.62,{d:.42}).do('markAt',1.65,{kind:'scar',size:58,dx:86}),
 // ── 돌격(0.98초에 닿고 150 밀고 나가요) ──
 // 장합 교변의 진: 물러서는 척 뛰어 빠졌다가, 허를 찔러 파고들어요
 zhanghe:s=>s.to(.1,'sink','port').leap(.36,{x:-34,h:20,w:'port',b:{lean:-20}}).to(.46,'sink','back',{lean:20}).dash(.9,112,{n:3,b:{lean:36}}).stab(.98,{x:30,go:40}).hold(1.4).guard(1.86)
  .do('dustAt',.38,{dx:-6,n:7,spread:36,dir:1}).do('dustAt',.52,{dx:-24,n:9,spread:46,dir:-1,big:1.3}).do('ghosts',.56,{d:.5}).do('pierceAt',.92,{}),
 // 허저 호치분격: 범처럼 웅크렸다가 어깨로 들이받고, 두 손으로 내리쳐요
 xuchu:s=>s.to(.2,'wide','spread',{py:-20,lean:20,hp:-22}).to(.34,'sink','hug',{lean:34}).dash(.8,104,{w:'hug',b:{lean:40,yaw:60}}).to(.88,'coil','over').cut(.98,{x:10,go:34}).hold(1.44).guard(1.88)
  .do('dustAt',.36,{dx:-20,n:8,spread:40,dir:-1}).do('dustAt',.6,{dx:-24,n:9,spread:50,dir:-1,big:1.3}).do('jolt',.8,{a:3}).do('land',1,{size:1.3,dx:66}).do('markAt',1,{kind:'crack',size:1.1,dx:70}).set({how:{near:'slam'}}),
 // 등애 음평기습: 몸을 말아 벼랑을 굴러 내려온 뒤, 일어나며 올려 베어요
 dengai:s=>s.to(.12,'sink','hug').roll(.72,88).to(.82,'sink','drop').rise(.98,{x:22,go:40}).to(1.34,'open','high').guard(1.88)
  .do('dustAt',.2,{dx:0,n:7,spread:36}).do('dustAt',.42,{dx:-10,n:8,spread:40,dir:-1}).do('dustAt',.64,{dx:0,n:9,spread:46,big:1.3}).do('markAt',.7,{kind:'scar',size:40,dx:20,a0:.4}),
 // 강유 북벌의 뜻: 꺾여도 다시, 세 번 잇달아 나아가며 찔러요
 jiangwei:s=>s.to(.12,'coil','back').stab(.3,{x:30}).to(.46,'coil','back').stab(.62,{x:34}).to(.8,'coil','back',{lean:-6}).stab(.98,{x:44,r:26,go:42}).hold(1.44).guard(1.88)
  .do('dustAt',.3,{dx:-16,n:6,spread:34,dir:-1}).do('dustAt',.62,{dx:-16,n:8,spread:40,dir:-1}).do('dustAt',.96,{dx:-18,n:11,spread:54,dir:-1,big:1.4}).do('ghosts',.84,{d:.24}).do('pierceAt',.92,{}),
 // 위연 자오곡기습: 적의 머리 위로 공중제비를 넘어 내리찍어요
 weiyan:s=>s.to(.2,'sink','tail').leap(.98,{x:108,h:88,w:'over',tum:360}).cut(.98,{go:42}).hold(1.42).guard(1.88)
  .do('dustAt',.22,{dx:-10,n:9,spread:50,big:1.3}).do('ghosts',.4,{d:.5}).do('land',1,{size:1.1,dx:60}).do('markAt',1,{kind:'crack',size:1,dx:70}).set({how:{near:'slam',lead:.4}}),
 // 마대 서량복병: 땅에 엎드려 숨을 죽이다가, 눈 깜짝할 사이에 스쳐 지나며 베어요
 madai:s=>s.to(.16,'fold','hug',{py:-27,hp:30}).hold(.66,{lean:63}).dash(.92,112,{n:2,e:1.1,b:{lean:42}}).swipe(.98,{x:18,go:20,w:.05}).to(1.3,'side','tail',{yaw:-14}).hold(1.46).guard(1.88)
  .do('glint',.46,{size:.8}).do('dustAt',.7,{dx:-20,n:10,spread:60,dir:-1,big:1.4}).do('ghosts',.7,{d:.36}).do('markAt',1.02,{kind:'scar',size:56,dx:40}),
 // 관평 번성돌파: 아버지처럼 칼을 크게 한 바퀴 돌리고 달려 나가 옆으로 쓸어요
 guanping:s=>s.twirl(.42,-1,{o:{yaw:70,tw:20}}).to(.5,'sink','tail').dash(.9,96,{w:'tail',n:3}).to(.92,0,'wind').sweep(.98,{x:18,go:36}).hold(1.44).guard(1.88)
  .do('dustAt',.54,{dx:-26,n:8,spread:44,dir:-1}).do('dustAt',.76,{dx:-26,n:8,spread:46,dir:-1,big:1.3}).do('wheel',.72,{d:.27,R:104}),
 // 정보 강동선봉: 창을 가로로 세워 막으며 한 걸음씩 밀고 들어가, 틈이 나자 찔러요
 chengpu:s=>s.to(.14,'wide','port',{lean:12}).dash(.68,66,{w:'port',n:4,h:7,tail:12,e:1,b:{lean:16,hp:-10,yaw:44}}).to(.82,'coil','back').stab(.98,{x:46,r:26,go:38}).hold(1.44).guard(1.88)
  .do('dustAt',.3,{dx:10,n:4,spread:22}).do('dustAt',.5,{dx:10,n:4,spread:22}).do('dustAt',.96,{dx:-16,n:9,spread:46,dir:-1}).do('pierceAt',.92,{}),
 // 동탁 서량철기: 땅을 구르며 다가와 배로 밀어붙이고 크게 휩쓸어요
 dongzhuo:s=>s.to(.08,'wide','over').stomp(.26,{x:16}).to(.27,'sink','over',{lean:12}).to(.4,'tall','over').stomp(.52,{x:16,f:'r'}).to(.53,'sink','over',{lean:12}).dash(.88,60,{w:'wind',n:3,b:{lean:-4,py:-8,hp:-6}}).sweep(.98,{x:24,go:34}).to(1.3,'wide','spread',{lean:-12,hp:-18}).hold(1.48).guard(1.88)
  .do('land',.27,{size:.5,dx:20}).do('jolt',.27,{a:2.5}).do('land',.53,{size:.65,dx:20}).do('jolt',.53,{a:3.5}).do('dustAt',.74,{dx:-20,n:9,spread:50,dir:-1,big:1.4}).do('dustAt',1,{dx:40,n:12,spread:80,big:1.6}),
 // 문추 연진강습: 달려가며 솟구쳐, 매처럼 창끝부터 내리꽂아요
 wenchou:s=>s.to(.14,'sink','back').dash(.44,46,{n:2}).leap(.98,{x:66,h:74,w:'high',b:{lean:14}}).stab(.98,{go:40,hb:{el:-24,gu:2},ha:{el:-24}}).hold(1.42).guard(1.88)
  .do('dustAt',.46,{dx:-10,n:9,spread:46,big:1.3}).do('ghosts',.6,{d:.36}).do('land',1,{size:1,dx:60}).do('markAt',1,{kind:'crack',size:.8,dx:70}).set({how:{lead:.36}}),
 // 마등 양주기병: 말을 달리듯 껑충껑충 뛰어, 옆구리에 낀 창을 휘둘러요
 mateng:s=>s.to(.12,'sink','back').leap(.38,{x:40,h:24,w:'back',b:{lean:8}}).to(.44,'sink','back').leap(.72,{x:50,h:32,w:'back',b:{lean:8}}).to(.84,'sink','wind').sweep(.98,{x:20,go:38}).to(1.36,'tall','rest').hold(1.5).guard(1.88)
  .do('dustAt',.4,{dx:0,n:7,spread:40}).do('dustAt',.74,{dx:0,n:9,spread:50,big:1.3}).do('ghosts',.46,{d:.3}).do('dustAt',1,{dx:40,n:10,spread:70,big:1.4}),
 // 광개토왕 사방정벌: 동서남북을 차례로 베며 나아가고, 칼을 하늘로 치켜들어요
 gwanggaeto:s=>s.to(.12,'coil','wind').spin(.62,{x:50,tilt:20}).to(.76,'coil','over').cut(.98,{x:56,r:24,go:40}).to(1.36,'tall','high',{lean:-12}).hold(1.52).guard(1.88)
  .do('wheel',.14,{d:.44,R:118}).do('dustAt',.6,{dx:0,n:8,spread:80}).do('land',1,{size:1.1,dx:64}).do('burst',1.36,{size:.8}),
 // 미나모토노 요시쓰네 절벽의 역습: 벼랑에서 뛰어내리듯 까마득히 솟아 떨어져요
 yoshitsune:s=>s.to(.14,'sink','tail',{py:-28}).leap(.98,{x:112,h:136,w:'high',b:{yaw:64,tw:16}}).cut(.98,{go:36,ha:{py:-24,lean:30}}).hold(1.42).guard(1.88)
  .do('dustAt',.17,{dx:-6,n:10,spread:54,big:1.4}).do('ghosts',.24,{d:.72}).do('land',1,{size:1.35,dx:50}).do('markAt',1,{kind:'crack',size:1.3,dx:56}).set({how:{near:'slam',hurt:'hit_slam',lead:.4}}),
 // 사나다 유키무라 최후의 돌격: 땅에 붙을 듯 낮게 내달려 거듭 찔러요
 yukimura:s=>s.to(.14,'sink','back',{py:-28,lean:42,hp:-32}).dash(.62,80,{n:3,h:8,b:{lean:48,hp:-38}}).stab(.7,{x:8,w:.04}).to(.78,'dart','back').stab(.86,{x:8,w:.04}).to(.92,'dart','back').stab(.98,{x:14,w:.05,go:40}).hold(1.44).guard(1.88)
  .do('dustAt',.2,{dx:-24,n:10,spread:60,dir:-1,big:1.4}).do('ghosts',.2,{d:.76}).do('dustAt',.5,{dx:-24,n:10,spread:60,dir:-1,big:1.4}).do('pierceAt',.92,{}),
 // ── 꿰뚫기(1.1초, 60) ──
 // 마초 서량돌격: 창을 한 바퀴 돌려 겨누고, 말이 솟구치듯 앞발을 들었다가 온몸으로 꿰뚫어요
 machao:s=>s.twirl(.4,-1,{o:{yaw:66}}).to(.5,'coil','back').knee('l',.7,{x:20,h:26,p:18}).to(.72,'tall','back',{px:-12,lean:-16}).step('l',.72,.84,24).to(.84,'sink','back',{lean:24}).dash(1.04,22,{n:2}).stab(1.1,{x:38,r:28,w:.05}).hold(1.52).guard(1.9)
  .do('dustAt',.84,{dx:6,n:8,spread:40}).do('dustAt',1.04,{dx:-22,n:10,spread:56,dir:-1,big:1.4}).do('ghosts',.88,{d:.3}).do('pierceAt',1.03,{}),
 // ── 기세 날리기: 1.4초에 닿지만 물결이 가는 동안을 빼고 0.98초에 휘둘러요(제자리) ──
 // 서황 장구직입: 도끼를 땅에 끌고 성큼성큼 들어가, 땅을 뒤집듯 퍼 올려요
 xuhuang:s=>s.to(.16,'coil','tail',{px:-12}).dash(.58,40,{w:'tail',n:2,e:1.1,h:9}).to(.8,'sink','drop',{lean:34}).rise(.98,{x:4,ha:{lean:-16,py:2}}).hold(1.66).guard(2.34)
  .do('dustAt',.22,{dx:-30,n:6,spread:30,dir:-1}).do('markAt',.34,{kind:'scar',size:40,dx:-20,a0:.4}).do('dustAt',.42,{dx:-30,n:7,spread:36,dir:-1}).do('markAt',.58,{kind:'scar',size:40,dx:-10,a0:.4}).do('land',1,{size:.9,dx:50}).do('dustAt',1,{dx:60,n:14,spread:70,big:1.8}),
 // 감녕 백기야습: 방울을 쥐고 살금살금 숨어들다가, 단번에 뛰어올라 베어요
 ganning:s=>s.to(.12,'sink','hug',{lean:36}).dash(.48,24,{w:'hug',n:3,h:4,tail:6,e:1,b:{lean:40,hp:-30}}).to(.55,'sink','over').leap(.98,{x:26,h:60}).cut(.98).hold(1.6).guard(2.34)
  .do('glint',.34,{size:.6}).do('dustAt',.57,{dx:-8,n:8,spread:44,big:1.2}).do('ghosts',.6,{d:.36}).do('land',1,{size:.9,dx:64}),
 // 동천왕 환도성 결사: 등 뒤의 성을 한 번 돌아보고, 되돌아서며 온 힘으로 내리쳐요
 dongcheon:s=>s.turn(.26,158,'tall','port',{hp:-12}).hold(.5).turn(.74,0,'coil','over').stomp(.86,{x:8}).step('r',.86,.97,-12).cut(.98,{x:4,foot:0}).hold(1.64).guard(2.34)
  .do('dustAt',.86,{dx:20,n:8,spread:44}).do('jolt',.86,{a:2.5}).do('land',1,{size:1.1,dx:64}).do('markAt',1,{kind:'crack',size:.9,dx:74}),
 // 석우로 우로의 진격: 머리 위로 창을 크게 돌리며 한 발을 구르고, 옆으로 휩쓸어요
 seokuro:s=>s.whirl(.54,1.5).stomp(.68,{x:10}).to(.78,'coil','wind').sweep(.98,{x:8,r:14}).hold(1.64).guard(2.34)
  .do('wheel',.1,{d:.42,R:66,h:112}).do('land',.7,{size:.55,dx:20}).do('jolt',.7,{a:2.5}).do('dustAt',.98,{dx:46,n:12,spread:80,big:1.5}),
 // 을지문덕 살수대첩: 물을 가두듯 칼을 천천히 들어 올려 멈췄다가, 둑을 트듯 쏟아 내려요
 eulji:s=>s.to(.16,'sink','drop').to(.52,'tall','high',{gu:20,py:4,lean:-14,hp:-24}).hold(.82,{py:3,lean:-17}).cut(.98,{x:10,ha:{py:-26,lean:34}}).hold(1.72).guard(2.38)
  .do('glint',.62,{}).do('land',1,{size:1.4,dx:60}).do('dustAt',1,{dx:60,n:16,spread:110,big:1.7,c:SNOW}),
 // 사마의 고평릉의 계책: 병든 늙은이처럼 지팡이에 매달려 콜록이다가, 허리를 펴고 내리쳐요
 simayi:s=>s.to(.12,'bow','plant',{lean:42,hp:30,lf:22,lu:-6,lr:8}).add(.22,{lean:9,py:-4}).add(.3,{lean:-7,py:3}).add(.4,{lean:9,py:-4}).add(.48,{lean:-6,py:3}).to(.66,'tall','high',{lean:-13,hp:-20}).hold(.84).cut(.98,{x:10}).hold(1.64).guard(2.34)
  .do('burst',.64,{size:.7}).do('land',1,{size:.8,dx:60}),
 // 법정 한중기책: 부채로 입을 가리고 웃음을 참다가, 손목을 꺾어 아래에서 올려 부쳐요
 fazheng:s=>s.to(.16,'stand','hug',{gf:14,gu:7,gr:2,lean:8,hp:14}).add(.26,{py:-3,lean:5}).add(.36,{py:3,lean:-5}).add(.46,{py:-3,lean:5}).add(.56,{py:3,lean:-5}).to(.8,'sink','drop',{yaw:84}).rise(.98,{x:8}).to(1.34,'stand','spread',{lean:-6,hp:-8}).hold(1.8).guard(2.34)
  .do('ghosts',.86,{d:.2}).do('dustAt',1,{dx:50,n:9,spread:50,big:1.3}),
 // ── 쏟아붓기: 1.3초에 쏟아지고, 1.06초에 신호하거나 쏴요(제자리) ──
 // 하후돈 발시담정: 눈에 박힌 화살을 뽑아 삼키고, 부릅떠 부르짖으며 내리쳐요
 xiahoudun:s=>s.to(.14,'bow','spread',{lf:15,lu:14,lr:12,lean:24}).add(.22,{lean:5}).to(.34,'tall','spread',{lf:6,lu:8,lr:-26,lean:-18,hp:-26}).to(.52,'tall','spread',{lf:17,lu:12,lr:11,lean:-14,hp:-30}).hold(.66).to(.86,'sink','over').cut(1.06,{x:12}).hold(1.56).guard(2.08)
  .do('burst',.32,{size:.75}).do('jolt',.34,{a:3}).do('roar',.68,{d:.34}).do('land',1.08,{size:1,dx:64}),
 // 태사자 신궁연사: 창을 땅에 꽂고 활을 뽑아, 잇달아 세 대를 쏴요
 taishici:s=>s.plant(.16,{wx:-16,wz:2,b:'stand',o:{onL:0,lf:10,lu:-10,lr:2}}).shoot(.24,'nock').shoot(.38,'draw').shoot(.43,'loose').shoot(.52,'nock').shoot(.67,'draw').shoot(.72,'loose').shoot(.81,'nock').shoot(1,'draw',{lean:-6}).shoot(1.06,'loose',{lean:-7}).hold(1.56).guard(2.08)
  .do('dustAt',.17,{dx:-16,n:5,spread:20}).do('bow',.18,{d:.24,e:.32}).do('bow',.44,{d:.27,e:.35}).do('bow',.73,{d:.32,e:.9}),
 // 공손찬 백마의종: 말이 앞발을 들듯 몸을 일으켰다가, 땅을 박차며 앞을 가리켜요
 gongsunzan:s=>s.to(.12,'sink','back').knee('l',.36,{x:22,h:34,p:20}).to(.38,'tall','high',{px:-10,lean:-20,hp:-18,frp:22}).hold(.58).step('l',.58,.72,26).to(.74,'sink','over',{lean:24}).cut(1.06,{x:14,w:.2,hb:{el:4},ha:{gf:27,gu:-3,gr:3,el:2,az:-4,hR:-10,hL:-32}}).hold(1.6).guard(2.08)
  .do('land',.73,{size:.7,dx:24}).do('jolt',.73,{a:3}).do('dustAt',.74,{dx:20,n:9,spread:50,big:1.3}).do('dustAt',1.06,{dx:0,n:8,spread:46,dir:-1}),
 // 장임 낙봉파복병: 무릎을 꿇고 숨어 손을 들었다가, 일어나며 손을 내리쳐 신호해요
 zhangren:s=>s.to(.16,'kneel','hug').hold(.3).to(.44,'kneel','hug',{onL:0,lf:2,lu:25,lr:-4,lean:4,hp:-10}).hold(.8,{lu:26}).to(.94,'tall','spread',{lf:-2,lu:27,lr:-8}).to(1.06,'dart','spread',{lf:30,lu:0,lr:2,gf:-4,gr:22,el:60}).hold(1.6).guard(2.08)
  .do('dustAt',.16,{dx:0,n:6,spread:30}).do('dustAt',1.06,{dx:20,n:9,spread:50,big:1.3}),
 // 이순신 학익진: 학처럼 한 발로 서서 두 날개를 펼쳤다가, 양쪽에서 감싸 조여요
 yisunsin:s=>s.to(.14,'sink','hug').knee('l',.38,{x:8,h:30,p:34}).to(.4,'tall','spread',{gf:2,gu:12,gr:32,el:60,az:70,lf:0,lu:12,lr:-32,lean:-6,hp:-10}).add(.54,{gu:-7,lu:-7,py:-2}).add(.7,{gu:8,lu:8,py:3}).step('l',.76,.9,24).to(.9,'coil','wind').sweep(1.06,{x:10,w:.1}).hold(1.6).guard(2.08)
  .do('wheel',.74,{d:.34,R:116}).do('dustAt',.9,{dx:22,n:8,spread:44}),
 // 강감찬 귀주대첩: 손을 들어 바람을 재고, 지팡이를 돌려 바람을 바꾼 뒤 앞으로 몰아쳐요
 gangamchan:s=>s.to(.2,'tall','plant',{lf:4,lu:22,lr:-14,hp:-24}).hold(.36).whirl(.86,1.5,{z:-3}).cut(1.06,{x:12,w:.14}).hold(1.6).guard(2.08)
  .do('swirl',.36,{}).do('wheel',.4,{d:.46,R:60,h:110}).do('dustAt',1.06,{dx:50,n:12,spread:80,big:1.5}),
 // 하후연 천리질주: 달리면서 쏘고, 또 달리면서 쏘고, 멈춰 서서 한 대를 더 쏴요
 xiahouyuan:s=>s.shoot(.08,'nock',{b:'sink'}).step('r',.04,.2,18).step('l',.17,.32,34).shoot(.28,'draw',{px:14}).shoot(.33,'loose',{px:18}).shoot(.44,'nock',{px:22}).step('r',.36,.52,6).step('l',.48,.64,30).shoot(.62,'draw',{px:14}).shoot(.67,'loose',{px:14}).shoot(.78,'nock',{px:8,b:'sink'}).shoot(1,'draw',{px:4,lean:-8}).shoot(1.06,'loose',{px:2,lean:-9}).hold(1.54,{px:2}).guard(2.08)
  .do('bow',.09,{d:.23,e:.3}).do('bow',.42,{d:.24,e:.32}).do('bow',.76,{d:.29,e:.7}).do('dustAt',.2,{dx:-14,n:6,spread:34,dir:-1}).do('dustAt',.52,{dx:-14,n:6,spread:34,dir:-1}).do('ghosts',.08,{d:.5}),
 // ── 저격(1.4초에 닿고 1.22초에 놓아요) ──
 // 황충 정군산 일시: 칼을 꽂아 두고 흰 수염을 쓸어내린 뒤, 숨을 멈추고 끝까지 당겨 한 대를 쏴요
 huangzhong:s=>s.plant(.18,{wx:-22,wz:-4,b:'tall',o:{onL:0,lf:17,lu:6,lr:12}}).to(.34,'stand',0,{onL:0,lf:16,lu:-12,lr:12,hp:-10}).shoot(.48,'nock').shoot(.8,'draw').hold(1.16,{lean:-7,py:-7}).shoot(1.22,'loose',{lean:-8}).hold(1.68).guard(2.2)
  .do('dustAt',.19,{dx:-22,n:5,spread:20}).do('bow',.38,{d:.82,e:1.4}).do('dustAt',1.23,{dx:20,n:8,spread:46,big:1.2}),
 // ── 불길(1.28초, 제자리) ──
 // 황개 고육계: 무릎을 꿇고 매를 견디다가, 벌떡 일어나 불을 휘둘러요
 huanggai:s=>s.to(.14,'kneel','hug',{lean:26,hp:26}).add(.23,{lean:14,px:4}).add(.32,{lean:-10,px:-4}).add(.44,{lean:16,px:4}).add(.54,{lean:-10,px:-4}).hold(.64).to(.9,'tall','over',{lean:-16,hp:-22}).cut(1.18,{x:12}).hold(1.8).guard(2.5)
  .do('dustAt',.23,{dx:-10,n:5,spread:26}).do('jolt',.23,{a:1.6}).do('dustAt',.44,{dx:-10,n:5,spread:26}).do('jolt',.44,{a:1.6}).do('burst',.82,{size:.8}).do('land',1.2,{size:.8,dx:60}),
 // 황보숭 장사화공: 갈대밭 양쪽에 불을 놓듯 낮게 두 번 훑고, 앞으로 크게 내리쳐요
 huangfusong:s=>s.to(.14,'sink','wind').sweep(.38,{x:4,hb:{py:-20,lean:26},ha:{py:-20,lean:26}}).swipe(.7,{x:4,hb:{py:-20,lean:26},ha:{py:-12}}).to(.98,'tall','high',{lean:-14}).cut(1.18,{x:8,w:.12}).hold(1.8).guard(2.5)
  .do('dustAt',.38,{dx:50,n:8,spread:44}).do('dustAt',.7,{dx:50,n:8,spread:44}).do('markAt',.4,{kind:'burn',size:60,dx:60,a0:.4}).do('markAt',.72,{kind:'burn',size:60,dx:76,a0:.4}),
 // 다케다 신겐 풍림화산: 바람처럼 돌고, 숲처럼 멈추고, 불처럼 찌르고, 산처럼 버텨 서요
 shingen:s=>s.spin(.34,{x:0,tilt:10,end:0}).to(.4,'stand','port').hold(.6).stab(.74,{x:14,w:.08}).to(.94,'tall','high').knee('l',1.02,{x:18,h:26,p:10}).step('l',1.04,1.17,12).to(1.18,'wide',0,{ga:1,gw:0,wx:16,wz:17,wy:s.wy,el:90,az:0,edge:0,hR:2,hL:-12,onR:1,onL:1}).hold(1.86).guard(2.5)
  .do('wheel',.04,{d:.3,R:108}).do('pierceAt',.68,{}).do('land',1.19,{size:1.3,dx:14}).do('markAt',1.19,{kind:'crack',size:1.2,dx:14}),
 // 육손 이릉화계: 꿈쩍 않고 때를 기다리다가, 몸을 한 바퀴 돌려 부채로 불길을 일으켜요
 luxun:s=>s.to(.2,'stand','hug',{gf:14,gu:2}).hold(.58).to(.7,'sink','wind').spin(1.18,{x:0,tilt:26,py:-6,lean:6}).to(1.48,'tall','high',{lean:-12,hp:-14}).hold(1.86).guard(2.5)
  .do('glint',.4,{size:.7}).do('wheel',.76,{d:.42,R:100}).do('burst',1.16,{size:.8}),
 // ── 낙뢰(1.5초, 제자리) ──
 // 장각 황천당립: 두 팔을 치켜들고 하늘에 부르짖으며 떨다가, 지팡이로 땅을 내리찍어요
 zhangjiao:s=>s.to(.24,'bow','port',{hp:26}).to(.6,'tall','high',{lf:4,lu:26,lr:-6,lean:-16,hp:-30,py:3}).add(.74,{lean:4,gu:-4,lu:-4}).add(.86,{lean:-5,gu:5,lu:5}).add(.98,{lean:4,gu:-4,lu:-4}).add(1.1,{lean:-5,gu:5,lu:5}).hold(1.32).to(1.5,'kneel','plant',{lf:18,lu:-10,lr:0,lean:26,hp:20}).hold(2.1).guard(2.68)
  .do('swirl',.5,{}).do('burst',1.06,{size:.7}).do('land',1.5,{size:1,dx:22}).do('markAt',1.5,{kind:'crack',size:.8,dx:22}),
 // ── 공성: 1.3초에 닿고, 돌이 나는 동안을 빼고 0.96초쯤 휘둘러요(제자리) ──
 // 학소 진창철벽: 발석거의 지렛대를 당기듯 온몸으로 끌어내렸다가, 놓으며 튕겨 내려요
 haozhao:s=>s.to(.14,'dart','high',{lean:12}).to(.58,'coil','tail',{px:-14,py:-16,lean:-22,hp:6}).hold(.8,{lean:-26,px:-17}).cut(.96,{x:10,w:.1}).hold(1.66).guard(2.26)
  .do('dustAt',.34,{dx:-16,n:5,spread:24}).do('dustAt',.56,{dx:-16,n:6,spread:28}).do('jolt',.8,{a:1.6}).do('dustAt',.96,{dx:30,n:10,spread:56,big:1.4}),
 // 서서 파진지계: 진의 빈틈을 위아래로 콕콕 짚어 보고, 숨을 고른 뒤 한가운데를 찔러요
 xushu:s=>s.to(.1,'coil','back').stab(.22,{r:8,hb:{el:24,gu:4,px:12},ha:{el:24,gu:4,px:14}}).to(.34,'coil','back').stab(.46,{r:8,hb:{el:-22,gu:-8,px:12},ha:{el:-22,gu:-8,px:14}}).to(.62,'tall','back',{lean:-12}).hold(.86).stab(1.02,{x:10,r:26}).hold(1.66).guard(2.26)
  .do('glint',.21,{size:.6}).do('glint',.45,{size:.6}).do('glint',.76,{}).do('pierceAt',.95,{}),
 // 손견 강동맹호: 두 팔을 벌려 범처럼 부르짖고, 발을 구르며 덮쳐 휩쓸어요
 sunjian:s=>s.to(.12,'sink','hug',{lean:30}).to(.28,'tall','spread',{lean:-18,hp:-24,py:3}).hold(.58,{lean:-20}).to(.68,'sink','wind').leap(1.06,{x:14,h:34,w:'wind',b:{lean:-4}}).sweep(1.06).hold(1.66).guard(2.26)
  .do('roar',.28,{d:.38}).do('jolt',.3,{a:3}).do('dustAt',.7,{dx:0,n:9,spread:50}).do('land',1.08,{size:1.1,dx:40}),
 // ── 매복(1.1초, 제자리) ──
 // 서영 변수매복: 물가에 납작 엎드려 있다가, 용수철처럼 튀어 오르며 올려 베어요
 xurong:s=>s.to(.18,'fold','drop',{py:-26,gf:14}).hold(.66,{lean:64}).to(.76,'sink','drop',{py:-28}).leap(1.04,{x:16,h:30,w:'drop',b:{lean:10}}).rise(1.04,{foot:0}).to(1.36,'open','high').hold(1.56).guard(1.98)
  .do('dustAt',.2,{dx:0,n:6,spread:34}).do('dustAt',.78,{dx:0,n:12,spread:60,big:1.5}).do('ghosts',.78,{d:.28}),
 // 맹획 칠종칠금: 창을 머리 위로 휘휘 돌리며 으름장을 놓고, 덤벼들어 땅째로 내리쳐요
 menghuo:s=>s.to(.08,'wide','over').whirl(.7,2,{b:'wide',z:-2}).to(.84,'coil','over',{lean:-14}).cut(1.06,{x:16,ha:{py:-24,lean:36}}).hold(1.5).guard(1.98)
  .do('wheel',.14,{d:.5,R:66,h:110}).do('land',1.08,{size:1.15,dx:64}).do('markAt',1.08,{kind:'crack',size:1.1,dx:74}),
 // 유유 거짓 항복: 무기를 뉘고 엎드려 비는 척하다가, 품에서 뽑듯 솟구쳐 찔러요
 yuyu:s=>s.to(.2,'kneel','hug',{lean:40,hp:38,gu:-18}).add(.4,{lean:10}).add(.54,{lean:-8}).hold(.84,{lean:46}).to(.94,'sink','back',{lean:30}).stab(1.08,{x:26,r:24,w:.08}).hold(1.52).guard(1.98)
  .do('glint',.8,{}).do('ghosts',.94,{d:.22}).do('pierceAt',1.01,{}),
 // 가후의 모략: 관심 없는 듯 돌아서서 부채를 부치다가, 뒤로 돌며 매섭게 부쳐요
 jiaxu:s=>s.turn(.28,150,'stand','port',{hy:120}).add(.42,{gu:4,el:16}).add(.56,{gu:-4,el:-16}).add(.68,{gu:4,el:16}).to(.84,'sink','wind',{yaw:150}).sweep(1.04,{x:10,w:.1}).to(1.36,'stand','past',{lean:-4}).hold(1.6).guard(1.98)
  .do('ghosts',.88,{d:.2}).do('dustAt',1.04,{dx:46,n:9,spread:54,big:1.3}),
 // 진궁 하비기책: 덫의 줄을 당기듯 부채를 끌어 올렸다가, 손을 탁 놓아 내리쳐요
 chengong:s=>s.to(.16,'sink','down',{lean:26}).to(.62,'tall','high',{lf:10,lu:16,lr:6,lean:-12,py:2}).hold(.88,{lean:-15}).cut(1.04,{x:8,w:.1}).to(1.36,'stand','hug').hold(1.6).guard(1.98)
  .do('glint',.7,{size:.8}).do('dustAt',1.06,{dx:56,n:10,spread:60,big:1.4}),
 // ── 진법(1.62초, 제자리) ──
 // 여몽 백의도강: 흰옷 입은 장사꾼처럼 굽신굽신 걸어가다가, 허리를 펴고 숨긴 칼을 돌려 내리쳐요
 lumeng:s=>s.to(.14,'bow','hug',{lean:32,hp:26}).dash(.74,30,{w:'hug',n:4,h:4,tail:6,e:1,b:{lean:32,hp:24,yaw:46}}).to(.9,'tall','port',{lean:-12}).twirl(1.32,1,{o:{yaw:60}}).to(1.44,'coil','over').cut(1.6,{x:8}).hold(2.3).guard(3)
  .do('burst',.88,{size:.8}).do('land',1.62,{size:.9,dx:64}),
 // 조조 관도기습: 껄껄 웃고 망토를 휘날리며 돌아, 칼끝으로 적의 곳간을 가리켜요
 caocao:s=>s.to(.18,'tall','spread',{lean:-14,hp:-26}).add(.28,{lean:5,hp:6}).add(.38,{lean:-6,hp:-7}).add(.48,{lean:5,hp:6}).add(.58,{lean:-5,hp:-6}).to(.7,'coil','wind').spin(1.2,{x:0,tilt:24,py:-5,lean:2}).to(1.4,'tall','high',{lean:-12}).stab(1.6,{x:10,r:18,w:.1,ha:{el:4,px:16,py:-8,lean:10}}).hold(2.4).guard(3)
  .do('wheel',.76,{d:.44,R:100}).do('glint',1.36,{}).do('burst',1.6,{size:.7}),
 // 곽가 십승십패: 마른기침을 하다가, 조목조목 짚듯 부채를 세 번 꺾고 단언하듯 내리쳐요
 guojia:s=>s.to(.14,'bow','hug',{lf:13,lu:12,lr:10,lean:20}).add(.24,{lean:10,py:-4}).add(.32,{lean:-7,py:3}).add(.42,{lean:10,py:-4}).add(.52,{lean:-7,py:3}).swipe(.74,{x:4}).sweep(.94,{x:4}).swipe(1.14,{x:4}).to(1.4,'tall','high',{lean:-12}).cut(1.6,{x:4}).hold(2.3).guard(3)
  .do('dustAt',.74,{dx:40,n:4,spread:24}).do('dustAt',.94,{dx:40,n:4,spread:24}).do('dustAt',1.14,{dx:40,n:4,spread:24}).do('burst',1.6,{size:.75}),
 // 순유 십이기책: 부채로 앞에 원을 그리고, 거꾸로 또 그리고, 머리 위로 크게 그려 진을 펼쳐요
 xunyou:s=>s.twirl(.44,1,{o:{yaw:40}}).twirl(.86,-1,{o:{yaw:62}}).whirl(1.4,1.5).cut(1.6,{x:6,w:.12}).to(1.96,'stand','port').hold(2.4).guard(3)
  .do('swirl',.7,{}).do('wheel',.92,{d:.48,R:60,h:110}).do('burst',1.6,{size:.75}),
 // 좌자 변화의 술: 연기 속으로 사라졌다가, 허공에서 거꾸로 돌아 나타나 지팡이를 꽂아요
 zuoci:s=>s.to(.2,'sink','hug',{lean:30,vl:0}).to(.28,0,0,{vl:1}).to(.58,'sink','hug',{px:-30,vl:1}).to(.68,'sink','over',{px:-30,vl:0}).leap(1.44,{x:0,h:66,w:'high',tum:-360,b:{lean:0}}).to(1.6,'wide','plant',{lf:20,lu:6,lr:-10}).hold(2.3).guard(3)
  .do('dustAt',.2,{dx:0,n:16,spread:44,big:2.6,c:SMOKE}).do('dustAt',.64,{dx:-20,n:14,spread:40,big:2.4,c:SMOKE}).do('ghosts',.8,{d:.5}).do('land',1.46,{size:.8,dx:10}),
 // ── 이간·비도·침·부적 ──
 // 초선 이간계: 소매를 끌며 두 바퀴를 천천히 돌고, 어깨 너머로 돌아봐요
 diaochan:s=>s.to(.14,'stand','wind',{lf:-6,lu:6,lr:-28}).spin(1.06,{n:2,x:0,tilt:34,py:0,lean:-4,end:0,far:{lf:0,lu:10,lr:-30}}).turn(1.32,120,'tall','spread',{hy:-20,lean:-8,lf:4,lu:20,lr:-16}).hold(1.8,{hy:-24}).guard(2.28)
  .do('swirl',.24,{}).do('wheel',.4,{d:.6,R:80}),
 // 축융 비도난무: 몸을 낮춰 한 바퀴 돌며 비도를 뽑고, 두 번 잇달아 흩뿌려요
 zhurong:s=>s.to(.08,'sink','hug').spin(.44,{x:0,tilt:8,end:0}).to(.54,'coil','back',{lf:-10,lu:14,lr:-20,yaw:20,tw:-16}).to(.62,'dart','back',{lf:30,lu:4,lr:2,yaw:56,tw:12}).to(.72,'coil','back',{lf:-10,lu:16,lr:-20,yaw:20,tw:-16}).to(.8,'deep','back',{lf:30,lu:0,lr:4,yaw:58,tw:14}).hold(1.3).guard(1.78)
  .do('wheel',.1,{d:.32,R:78}).do('dustAt',.46,{dx:0,n:7,spread:44}).do('ghosts',.48,{d:.34}),
 // 화타 마비산: 지팡이를 짚고 맥을 짚듯 고개를 숙였다가, 소매에서 침을 뽑아 튕겨요
 huatuo:s=>s.to(.18,'bow','plant',{lf:24,lu:-8,lr:6,lean:20}).hold(.42).to(.62,'coil','plant',{lf:-4,lu:10,lr:-22,yaw:30,tw:-10,lean:-6}).to(.8,'dart','plant',{lf:31,lu:5,lr:4,yaw:58,tw:12}).hold(1.4).guard(2)
  .do('dustAt',.82,{dx:16,n:5,spread:26}),
 // 우길 부수의 도: 지팡이를 꽂고 허공에 부적을 쓰듯 손을 휘저은 뒤, 손바닥으로 밀어 띄워요
 yuji:s=>s.to(.16,'wide','plant',{lf:20,lu:14,lr:-4}).to(.3,0,0,{lf:24,lu:-6,lr:14}).to(.44,0,0,{lf:22,lu:14,lr:14}).to(.58,0,0,{lf:24,lu:-6,lr:-8}).to(.76,'coil','plant',{lf:4,lu:4,lr:-6,lean:-2,px:3,tw:12}).to(.94,'dart','plant',{lf:31,lu:6,lr:2}).hold(1.6).guard(2.08)
  .do('swirl',.4,{}).do('dustAt',.95,{dx:14,n:6,spread:30}),
 // ── 성벽(1.2초, 제자리) ──
 // 조인 번성철벽: 창을 앞으로 한 바퀴 돌리고, 두 발을 구르며 땅 깊이 박아 버텨요
 caoren:s=>s.twirl(.5,1,{o:{yaw:60}}).to(.86,'tall','high',{lean:-12,gu:20}).plant(1.18,{wx:16}).add(1.26,{py:-5,lean:3}).hold(1.72).guard(2.08)
  .do('land',1.19,{size:1.2,dx:14}).do('markAt',1.19,{kind:'crack',size:1.1,dx:14}).do('jolt',1.19,{a:3}),
 // 서성 의성계: 붓으로 성벽을 그리듯 왼쪽에서 오른쪽으로 길게 훑고, 두 팔을 벌려 펼쳐 보여요
 xusheng:s=>s.to(.16,'sink','wind').to(.7,'side','past',{az:-50}).ink(.2,.7).to(.84,'sink','hug').to(1.18,'tall','spread',{lean:-10,lu:8,hp:-14}).hold(1.72).guard(2.08)
  .do('dustAt',.3,{dx:20,n:7,spread:50}).do('dustAt',.5,{dx:50,n:7,spread:50}).do('burst',1.18,{size:1}),
 // 제갈각 동흥의 진: 둑 위로 훌쩍 물러 뛰어올라, 칼을 꽂고 내려다봐요
 zhugeke:s=>s.to(.12,'sink','port').leap(.52,{x:-26,h:40,w:'port'}).to(.66,'sink','high').leap(1.04,{x:26,h:52,w:'high'}).plant(1.18,{wx:14}).hold(1.72,{hp:14}).guard(2.08)
  .do('dustAt',.54,{dx:0,n:7,spread:40}).do('land',1.18,{size:1.1,dx:14}).do('markAt',1.18,{kind:'crack',size:.8,dx:14}),
 // 양만춘 안시성 수성: 무너지는 성문을 창으로 떠받치고 버티다가, 발을 구르며 번쩍 밀어 올려요
 yangmanchun:s=>s.to(.16,'wide','bar',{py:-12}).add(.32,{py:-8,gu:-5,lean:3}).add(.46,{py:4,gu:3,lean:-2}).add(.62,{py:-7,gu:-5,lean:4}).hold(.9).step('l',.94,1.1,26).to(1.18,'tall','bar',{gu:32,py:3,lean:-6,hp:-18}).hold(1.72).guard(2.08)
  .do('dustAt',.32,{dx:-10,n:5,spread:26}).do('dustAt',.62,{dx:-10,n:6,spread:30}).do('jolt',.62,{a:1.6}).do('land',1.12,{size:1.1,dx:26}).do('jolt',1.12,{a:3}),
 // 정욱 연주사수: 적은 군사로도 태연히 부채질하다가, 부채를 접어 땅을 딱 가리켜요
 chengyu:s=>s.to(.18,'stand','port',{lean:-4}).add(.32,{gu:4,el:18}).add(.46,{gu:-4,el:-18}).add(.6,{gu:4,el:18}).add(.74,{gu:-4,el:-18}).to(.94,'tall','over').cut(1.18,{x:0,hb:{py:-6},ha:{py:-9,lean:14,el:-60}}).hold(1.72).guard(2.08)
  .do('burst',1.18,{size:.9}).do('dustAt',1.18,{dx:36,n:7,spread:36}),
 // ── 방진(1.1초, 제자리) ──
 // 왕평 한중방진: 북을 치듯 창자루로 땅을 세 번 울려 발을 맞춰요
 wangping:s=>s.plant(.26,{b:'stand'}).to(.42,'tall',0,{wy:s.wy+16}).plant(.56,{b:'stand'}).to(.76,'tall',0,{wy:s.wy+22,lean:-12}).plant(1.08,{b:'wide'}).hold(1.6).guard(1.98)
  .do('land',.27,{size:.4,dx:10}).do('land',.57,{size:.55,dx:10}).do('jolt',.57,{a:1.5}).do('land',1.09,{size:1,dx:10}).do('jolt',1.09,{a:3}),
 // 주태 결사호위: 몸을 던져 앞을 막아서고, 흉터투성이 가슴을 펴 두 팔을 벌려요
 zhoutai:s=>s.to(.12,'sink','back').leap(.5,{x:30,h:26,w:'back',b:{lean:6}}).to(.6,'sink','hug',{py:-26}).hold(.76).to(1.08,'wide','spread',{lean:-14,hp:-20,lr:-32,gr:32,lu:6,py:-6}).hold(1.6).guard(1.98)
  .do('ghosts',.14,{d:.34}).do('dustAt',.52,{dx:10,n:9,spread:50,big:1.3}).do('burst',1.08,{size:1}),
 // 고순 함진영: 말없이 한 걸음, 또 한 걸음. 줄을 맞춘 뒤 창을 앞으로 뉘어 세워요
 gaoshun:s=>s.to(.14,'stand','port',{lean:0}).stomp(.34,{x:14}).to(.36,'stand','port').stomp(.6,{x:8,f:'r'}).to(.62,'stand','port').hold(.84).to(1.08,'wide','aim',{lean:12,py:-15}).ink(.9,1.1).hold(1.6).guard(1.98)
  .do('dustAt',.34,{dx:20,n:5,spread:26}).do('jolt',.34,{a:1.4}).do('dustAt',.6,{dx:0,n:5,spread:26}).do('jolt',.6,{a:1.4}).do('land',1.09,{size:.8,dx:20}),
 // 밀우 목숨의 맹세: 무릎을 꿇고 가슴에 손을 얹어 맹세한 뒤, 떨쳐 일어나 막아서요
 milu:s=>s.to(.2,'kneel','aim',{ga:1,gw:0,wx:20,wz:14,wy:s.wy,el:90,az:0,hR:2,onL:0,lf:13,lu:-4,lr:14,hp:24,lean:16}).hold(.56).to(.8,'tall','high',{lean:-12}).plant(1.08,{wx:18}).hold(1.6).guard(1.98)
  .do('burst',.36,{size:.5}).do('land',1.09,{size:1,dx:16}).do('markAt',1.09,{kind:'crack',size:.8,dx:16}),
 // ── 북돋우기(1.3초, 제자리) ──
 // 조운 장판단기: 적진으로 뛰쳐나가 한 번 휘젓고, 품에 안은 아이를 감싸듯 돌아와 창을 치켜들어요
 zhaoyun:s=>s.to(.08,'sink','back').dash(.34,56,{n:2}).sweep(.44,{x:8,w:.05}).to(.56,'sink','hug',{onL:0,lf:14,lu:-8,lr:14}).leap(.96,{x:-64,h:34,w:'hug',b:{onL:0,lf:14,lu:-8,lr:14}}).to(1.28,'tall','high',{onL:0,lf:14,lu:-8,lr:14,lean:-12}).hold(1.8,{lf:14}).guard(2.28)
  .do('ghosts',.1,{d:.9}).do('dustAt',.1,{dx:-20,n:9,spread:50,dir:-1,big:1.3}).do('wheel',.3,{d:.16,R:110}).do('dustAt',.98,{dx:0,n:8,spread:44}).do('burst',1.28,{size:.9}),
 // 육항 서릉방위: 손차양을 하고 멀리 살핀 뒤, 창을 꽂고 앞을 가리켜 자리를 잡아 줘요
 lukang:s=>s.to(.2,'tall','spread',{lf:16,lu:16,lr:8,lean:4,hp:-6}).add(.4,{yaw:-22,hy:-26}).add(.64,{yaw:30,hy:36}).plant(.92,{wx:-14,wz:14,b:'stand',o:{onL:0,lf:8,lu:-4,lr:-4}}).to(1.28,'dart',0,{onL:0,lf:31,lu:5,lr:0}).hold(1.8).guard(2.28)
  .do('land',.93,{size:.6,dx:-14}).do('burst',1.28,{size:.9}),
 // 원소 사세삼공: 턱을 치켜들고 거드름을 피우며 칼을 천천히 올려, 모두를 굽어봐요
 yuanshao:s=>s.to(.2,'tall','hug',{onL:0,lf:2,lu:-26,lr:-16,hp:-22}).hold(.44,{hp:-26}).to(.84,'tall','spread',{lean:-14,hp:-24,lu:6}).to(1.28,'tall','high',{onL:0,lf:-4,lu:8,lr:-32,lean:-14,hp:-20,py:4}).hold(1.84).guard(2.28)
  .do('swirl',.6,{}).do('glint',1.24,{}).do('burst',1.28,{size:1.1}),
 // 김유신 삼국일통: 칼을 받들어 하늘에 빌고, 별빛이 내린 칼을 높이 들어요
 kimyusin:s=>s.to(.22,'kneel','port',{gf:18,gu:6,el:90,hp:20}).hold(.62,{hp:26}).to(.76,'kneel','port',{gf:16,gu:14,hp:-20}).to(1.28,'tall','high',{gu:22,py:4,lean:-12,hp:-24}).hold(1.84).guard(2.28)
  .do('glint',.46,{}).do('glint',1.1,{size:1.4}).do('burst',1.28,{size:1.1}),
 // 유비 도원의 맹세: 무릎을 꿇어 절하고, 일어나 칼을 하늘로 들어 맹세해요
 liubei:s=>s.to(.24,'kneel','port',{lf:20,lu:0,lr:14}).to(.44,'kneel','port',{lf:20,lu:-6,lr:14,lean:38,hp:38}).hold(.62).to(.8,'kneel','port',{lf:20,lu:2,lr:14}).to(1.28,'tall','high',{lf:-6,lu:12,lr:-26,lean:-10}).hold(1.84).guard(2.28)
  .do('swirl',.9,{}).do('burst',1.28,{size:1}),
 // 히미코 귀도의 신탁: 거울을 들듯 두 손을 모아 느리게 한 바퀴 돌고, 하늘을 우러러 신탁을 받아요
 himiko:s=>s.to(.16,'stand','high',{lf:14,lu:18,lr:8,hp:-10}).spin(.92,{x:0,tilt:4,py:0,lean:-6,end:0,far:{gf:14,gu:18,gr:6,lf:14,lu:18,lr:6}}).to(1.08,'kneel','high',{lf:12,lu:20,lr:8,hp:-26}).to(1.28,'tall','high',{lf:0,lu:24,lr:-18,hp:-30,py:4}).hold(1.84).guard(2.28)
  .do('swirl',.4,{}).do('burst',1.28,{size:1}),
 // 노숙 강동대계: 지팡이로 땅에 천하를 셋으로 나누는 금을 긋고, 짚고 서서 손을 펼쳐요
 lusu:s=>s.to(.16,'sink','down',{az:44,el:-34}).to(.4,'cut','down',{az:-8,lean:20}).to(.52,'cut','down',{az:-34,lean:22}).to(.74,'low','down',{az:20,el:-24,lean:26}).to(1.02,'stand','plant',{lf:10,lu:-6,lr:0}).to(1.28,'tall','plant',{lf:28,lu:4,lr:-14}).hold(1.84).guard(2.28)
  .do('markAt',.4,{kind:'scar',size:60,dx:56,a0:.5}).do('markAt',.72,{kind:'scar',size:70,dx:66,a0:.5}).do('dustAt',.4,{dx:56,n:5,spread:40}).do('dustAt',.72,{dx:60,n:5,spread:40}).do('burst',1.28,{size:.9}),
 // 사마휘 수경의 천거: "좋지, 좋아." 고개를 끄덕이고 껄껄 웃으며, 손바닥을 펴 인재를 소개해요
 simahui:s=>s.to(.18,'stand','plant',{lf:16,lu:0,lr:12}).add(.32,{hp:16,lean:5}).add(.44,{hp:-16,lean:-5}).add(.58,{hp:16,lean:5}).add(.7,{hp:-22,lean:-12}).add(.8,{py:-3,lean:4}).add(.9,{py:3,lean:-4}).to(1.28,'open','plant',{lf:26,lu:4,lr:-18,lean:-4,hp:-12}).hold(1.84).guard(2.28)
  .do('swirl',.86,{}).do('burst',1.28,{size:.8}),
 // 관로 천문점복: 하늘을 우러러 지팡이로 별자리를 잇고, 짚은 별을 땅으로 끌어내려요
 guanlu:s=>s.to(.2,'tall','high',{hp:-34,lean:-12}).to(.38,'tall','high',{el:112,gu:22,hp:-34,lean:-12}).to(.56,'tall','high',{el:58,gu:20,hp:-34,lean:-10}).to(.72,'tall','high',{el:96,gu:26,hp:-34,lean:-14}).hold(.9).to(1.28,'dart','aim',{lf:-6,lu:6,lr:-26}).ink(1.06,1.3).hold(1.84).guard(2.28)
  .do('glint',.3,{size:.8}).do('glint',.5,{size:.8}).do('glint',.72,{size:1.1}).do('burst',1.28,{size:.9}),
 // 고이 율령반포: 지팡이를 쿵쿵 짚어 조용히 시키고, 두루마리를 펴듯 팔을 벌려 읽어요
 goi:s=>s.to(.12,'tall','plant',{wy:s.wy+14,lf:18,lu:-4,lr:8}).to(.24,'stand','plant',{lf:18,lu:-4,lr:8}).to(.42,'tall','plant',{wy:s.wy+16,lf:18,lu:-4,lr:8}).to(.54,'stand','plant',{lf:18,lu:-4,lr:8}).hold(.7).to(1.02,'stand','plant',{lf:24,lu:6,lr:-26,hp:12}).to(1.28,'tall','plant',{lf:20,lu:16,lr:-20,hp:-14}).hold(1.84).guard(2.28)
  .do('land',.25,{size:.35,dx:21}).do('jolt',.25,{a:1.2}).do('land',.55,{size:.45,dx:21}).do('jolt',.55,{a:1.6}).do('burst',1.28,{size:.9}),
 // 전풍 지구지계: 안 된다고 고개를 저으며 부채로 손바닥을 치다가, 기다리라고 손을 들어 막아요
 tianfeng:s=>s.to(.18,'stand','hug',{lf:20,lu:-10,lr:10}).add(.3,{hy:-24,gu:5}).add(.42,{hy:40,gu:-5}).add(.54,{hy:-40,gu:5}).add(.66,{hy:24,gu:-5}).to(.86,'coil','over').to(1.28,'wide','high',{lf:31,lu:8,lr:0,lean:-2}).hold(1.84).guard(2.28)
  .do('dustAt',.42,{dx:0,n:4,spread:20}).do('burst',1.28,{size:.9}),
 // 저수 하북장계: 하북 땅을 펼쳐 보이듯 부채를 끝에서 끝으로 천천히 휘두르고, 높이 들어요
 jushou:s=>s.to(.2,'coil','wind',{lean:-2}).to(.72,'side','past',{lean:4,az:-50,py:-5}).ink(.24,.74).to(.94,'sink','hug').to(1.28,'tall','high',{lf:-6,lu:8,lr:-26,lean:-10}).hold(1.84).guard(2.28)
  .do('swirl',.8,{}).do('burst',1.28,{size:.9}),
 // ── 보급(1.2초, 제자리) ──
 // 순욱 왕좌지재: 향을 피우듯 고요히 절하고, 두 손으로 부채를 받들어 올려요
 xunyu:s=>s.to(.3,'bow','port',{lf:18,lu:-6,lr:12,lean:34}).hold(.56).to(.8,'stand','port',{lf:18,lu:2,lr:12}).to(1.18,'tall','high',{gf:18,gu:18,lf:18,lu:16,lr:10,hp:-18}).hold(1.72).guard(2.08)
  .do('swirl',.6,{}).do('burst',1.18,{size:.9}),
 // 을파소 진대법: 곳간의 곡식을 퍼 주듯 왼쪽으로, 오른쪽으로 손을 크게 뿌려요
 eulpaso:s=>s.to(.14,'sink','port',{lf:10,lu:-24,lr:10}).to(.36,'dart','port',{lf:26,lu:10,lr:-16}).to(.54,'sink','port',{lf:10,lu:-24,lr:10}).to(.78,'dart','port',{lf:30,lu:12,lr:6}).to(.92,'sink','port',{lf:10,lu:-24,lr:10}).to(1.18,'open','spread',{lf:16,lu:18,lr:-20}).hold(1.72).guard(2.08)
  .do('dustAt',.36,{dx:50,n:8,spread:50,c:[GOLD,EAR]}).do('dustAt',.78,{dx:60,n:8,spread:56,c:[GOLD,EAR]}).do('burst',1.18,{size:.9}),
 // 황월영 목우유마: 태엽을 감듯 칼을 빙글빙글 돌리고, 나무 소를 떠밀어 보내요
 huangyueying:s=>s.to(.12,'sink','hug',{lean:22}).twirl(.62,2,{b:'sink',z:-10}).to(.76,'coil','back',{lf:6,lu:-6,lr:4}).step('l',.8,.96,30).to(.98,'dart','back',{lf:31,lu:-4,lr:4,lean:18}).to(1.18,'stand','high',{lf:-4,lu:10,lr:-22}).hold(1.72).guard(2.08)
  .do('dustAt',.98,{dx:36,n:10,spread:54,big:1.4}).do('burst',1.18,{size:.8}),
};
