export function requests({quests,d,btn,modal,stageNo}){
 const rows=Object.entries(quests).map(([key,q])=>{
  const {step,progress,done,recruited}=d.legends[key]
  const task=q.steps[step]
  const available=done&&!recruited
  const hint=key==='guanlu'&&step===2?'예언의 전투 '+stageNo(d.prophecy):q.hints[0]
  const count=task?.n>1?' · '+(progress.count||0)+'/'+task.n:''
  let action=''
  if(available&&d.points>=q.cost)action=btn('legend','서신 수락 · '+q.cost+'점',key,'primary wide')
  if(task?.side){
   action=key==='dongcheon'&&progress.day===d.day?'내일 다시 도전해요.':btn('side','현재 편성으로 출전',key,'soft wide')
   if(progress.team)action+='<small>첫 전투와 같은 순서로 편성해 주세요. 남은 병력 '+progress.hp.join(' · ')+'</small>'
  }
  if(key==='guanlu'&&step===1)action=btn('rumor','소문 듣기 · '+(d.rumors||0)+'/5',key,'soft wide')
  const label=recruited?'영입 완료':available?'열전 서신 · '+q.cost+'점':(step+1)+'/'+q.steps.length+'단계'
  return {rank:available?0:recruited?3:task?.side||step?1:2,html:
   '<section class="bond"><h3>'+q.names+'　<small>'+label+'</small></h3>'+
   (task?'<p>'+task.text+count+'</p><small>'+hint+'</small>':'')+action+'</section>'}
 })
 modal('열전 의뢰','<p class="tip">보유 영입점 '+d.points+'점 · 정규전과 재도전만 집계해요. 시공 기연은 20장 이후 열리는 가상 이야기예요.</p>'+
  btn('tab','객잔으로','객잔','soft wide')+rows.sort((a,b)=>a.rank-b.rank).map(r=>r.html).join(''))
}
