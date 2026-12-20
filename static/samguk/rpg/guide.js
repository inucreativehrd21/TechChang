// Compact quick actions shared by the estate and the campaign menus.
const symbols={
 officer:'M4 12V9a8 8 0 0 1 16 0v3M2 12h20M5 12l-2 7 5 2v-9m8 0v9l5-2-2-7M9 18l3 4 3-4M12 3v5',
 inn:'M3 10h18l-4-5H7zM8 5V3h8v2M5 10v10h14V10M10 20v-6h4v6M3 21h18',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14M5 9l4 1M5 13l4 1M15 10l4-1M15 14l4-1',
 record:'M4 7v-4M4 7h4M4 7a9 9 0 1 1-1 9M10 8l6 4-6 4z',
 map:'M2 6l7-3 6 3 7-3v15l-7 3-6-3-7 3zM9 3v15M15 6v15',
 people:'M13 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0zM2 20v-2q1-4 7-4t7 4v2M16 5q6 3 0 6M18 14q4 1 4 5',
 league:'M5 22V3M5 4q4-2 8 0t8 0v10q-4 2-8 0t-8 0M2 22h7',
 reward:'M4 11v10h16V11M2 7h20v4H2zM12 7v14M12 7C3 7 4 1 8 2q3 1 4 5 1-4 4-5c4-1 5 5-4 5',
 next:'M8 5l7 7-7 7',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0zM9 9a3 3 0 1 1 5 2l-2 2v1M12 17v.1',
 home:'M3 10l9-7 9 7M5 9v12h14V9M10 20v-6h4v6',
}
export const icon=k=>'<svg class="game-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+symbols[k]+'"/></svg>'

export function activityBonus(account,d){
 return (account?.ready()||[]).reduce((sum,ok,i)=>sum+(ok&&!d.claimed.includes(i)?[60,40,40,20][i]:0),0)
}

export function navigation({d,btn,world,S,stageNo,account,bonds,cards=0}){
 const n=Math.min(d.level,S.length-1),finished=d.level>=S.length
 const ready=activityBonus(account,d)
 const bond=bonds.some(([,keys],i)=>!d.bonds?.includes(i)&&keys.every(k=>d.owned.includes(k)))
 const recruit=d.points>=100
 const note=cards?'객잔에서 돌파 카드 '+cards+'장 받기':finished?'전역 완료 · 다시 도전':n===0?'첫 승리로 노식 영입 가능':n===2&&world?'승리하면 수비대 등록 가능':'첫 승리 · 영입점 +'+(n%10===9?100:20)
 const item=(k,a,text,v='',dot='')=>btn(a,icon(k)+'<span>'+text+'</span>'+(dot?'<i class="ready-mark"><span class="visually-hidden">'+dot+'</span></i>':''),v,'nav-action')
 return '<nav class="village-nav" aria-label="영지 바로가기"><div class="destinations">'+
  item('officer','officers','장수')+
  item('inn','tab','객잔','객잔',cards?'돌파 카드 받기':recruit?'영입 가능':ready?'활동 보상 있음':'')+item('book','catalog','도감','',bond?'인연 보상 있음':'')+item('record','tab','기록','다시보기')+
  (world?item('map','world','천하도'):'')+item('people','social','친구')+item('league','league','연합')+'</div>'+
  '<div class="journey">'+btn('stages','<strong>'+stageNo(n)+'　'+S[n][0]+'</strong><small>'+note+'</small>',Math.floor(n/10),'journey-info')+
  btn('field',(finished?'전역 지도':n?'이어하기':'첫 출전')+icon('next'),n,'launch')+'</div></nav>'
}

export function guide({d,world,btn,stageNo,S}){
 const n=Math.min(d.level,S.length-1)
 const steps=[
  ['league','전역에서 첫 승리','기본 배치로 1-1에 출전해요. 첫 승리 보상 100점으로 노식을 영입할 수 있어요.','stage','전투 준비',n],
  ['inn','객잔에서 장수 영입','영입점 100점으로 장수 한 명을 만나요. 중복 영입으로 한계돌파 카드와 교환 도장을 받아요.','tab','객잔','객잔'],
  ['home','군량 수확과 내정','농장을 눌러 군량을 수확하고 병영을 강화해요. 병사는 접속하지 않아도 자동으로 충원돼요.','site','농장',3],
  ['book','도감과 인연','등용한 장수의 능력을 확인하고 인연을 완성하면 영입점을 받아요.','relations','인연',''],
  ['people','친구와 장안 토벌','친구의 지원 장수를 빌리거나 연합에 합류해 하루 한 번 장안을 공략해요.','league','연합','']
 ]
 if(world)steps.splice(2,0,['map','천하도에서 이웃 만나기','1-3을 마치고 수비대를 등록하면 교전이 열려요. 중립으로 남아도 전역은 계속할 수 있어요.','world','천하도',''])
 if(d.level)steps[0][1]=d.level>=S.length?'전역 다시보기':'전역 '+stageNo(n)+' 진행'
 if(d.level)steps[0][2]='장수를 끌어 배치하고, 장수를 누르면 공격 방향과 일기토 대표를 정할 수 있어요.'
 return '<div class="manual">'+steps.map(([k,title,text,a,cta,value])=>'<section>'+icon(k)+'<div><b>'+title+'</b><p>'+text+'</p></div>'+btn(a,cta,value,'soft')+'</section>').join('')+'</div>'
}
