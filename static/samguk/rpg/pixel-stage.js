import {sheets} from './fx/sheets/index.js?v=1'
import {signature} from './skill-show.js?v=1'

const families={
 edge:'sword-slash',cross:'double-slash',guard:'divine-shield',bloom:'heal',
 bolt:'lightning-strike',flame:'flame-pillar',rain:'star-fall',seal:'hex-sigil',
 tide:'wave-crash',rush:'thrust'
}
const special={
 혼전참:'heavy-cleave',일격참:'crit-hit',기원궁:'star-fall',쌍두혈:'double-slash',
 유성전:'lightning-strike',경기공:'divine-shield',방호술:'shield-block',폐월참:'hex-sigil',
 비도선격:'dagger-flurry',봉황술:'feather-burst',옥룡참:'sword-slash',쾌연환:'double-slash',
 강시대법:'resurrection',결정타:'crit-hit',
 참격:'jade-cleave',무쌍:'heavy-cleave',결전:'crit-hit',대표격:'crit-hit',배수:'crit-hit',
 포효:'ground-slam',공성:'ground-slam',파진:'ground-slam',함진:'ground-slam',
 이간:'hex-sigil',강탈:'dark-explosion',매복타:'dark-explosion',함정:'dark-explosion',
 비도:'dagger-flurry',후열침투:'dagger-flurry',잠입:'dagger-flurry',
 관통:'thrust',단병:'thrust',저격:'thrust',마비산:'zap-hit',파편:'zap-hit',
 구출:'feather-burst',정화타:'feather-burst',신탁:'feather-burst',동맹:'divine-shield',
 북벌:'heavy-cleave',정복:'heavy-cleave',분전:'sword-slash'
}
export const sheetFor=style=>special[style.key]||families[style.type]
export function weaponHit(h,role){
 if(h.block||h.parry||h.damage===0)return 'shield-block'
 if(h.retaliation)return 'parry'
 return role==='궁병'?'blunt-hit':role==='창병'?'thrust':'sword-slash'
}

// Hold only the sheets for this battle. A failed image never blocks the replay.
const images=new Map()
export function prepareSheets(battle,tracks){
 const needed=new Set()
 if(battle.duel){
  needed.add('parry')
  if(battle.duel.winner!==null)needed.add('heavy-landing')
  for(const cue of tracks[-1]?.cues||[])needed.add(sheetFor(cue.style))
 }
 for(const f of battle.frames)for(const h of f.hits||[]){
  if(h.skill||h.pattern&&h.effect||h.duelShot)needed.add(sheetFor(signature(h.pattern,h.skill||h.effect)))
  else if(!h.effect&&!h.aid)needed.add(weaponHit(h,battle.roles[h.src]))
 }
 for(const [key,img] of images)if(!needed.has(key)||(img.complete&&!img.naturalWidth))images.delete(key)
 for(const key of needed)if(!images.has(key)&&sheets[key]){
  const img=new Image()
  img.decoding='async'
  img.src=new URL('./fx/sheets/'+key+'.webp?v=1',import.meta.url).href
  images.set(key,img)
 }
}

// Negative age is anticipation. Frame "contact" always lands on the damage tick.
// All coordinates are in the arena's 384-wide world, never screen pixels.
export function pixelStrike(ctx,key,x,y,flip,age,size=1,alpha=1){
 const img=images.get(key)
 if(!img?.naturalWidth||!img.complete)return false
 const [ox,oy,scale,contact]=sheets[key]
 if(age<=-1||age>=1||(!contact&&age<0))return true
 const w=img.naturalWidth/5,h=img.naturalHeight/4
 const index=Math.round(contact+age*(age<0?contact:19-contact))
 const width=scale*size
 ctx.save()
 ctx.translate(Math.round(x),Math.round(y))
 ctx.scale((flip!==(key==='shield-block')?-1:1)*width,width)
 ctx.imageSmoothingEnabled=false
 ctx.globalAlpha=alpha*Math.min(1,(1-age)*4,(1+age)*5)
 ctx.drawImage(img,index%5*w,Math.floor(index/5)*h,w,h,-ox,-oy,w,h)
 ctx.restore()
 return true
}
