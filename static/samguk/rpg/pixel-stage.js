import {sheets} from './fx/sheets/index.js?v=1'
// 기술 연출은 war-fx.js 가 그린다. PixelFX 시트는 평타·막기·일기토 합·낙마 먼지에만 쓴다.
export function weaponHit(h,role){
 if(h.block||h.parry||h.damage===0)return 'shield-block'
 if(h.retaliation)return 'parry'
 return role==='궁병'?'blunt-hit':role==='창병'?'thrust':'sword-slash'
}

// Hold only the sheets for this battle. A failed image never blocks the replay.
const images=new Map()
export function prepareSheets(battle){
 const needed=new Set()
 if(battle.duel){
  needed.add('parry')
  if(battle.duel.winner!==null)needed.add('heavy-landing')
 }
 for(const f of battle.frames)for(const h of f.hits||[])
  if(!h.skill&&!h.effect&&!h.aid&&!h.duelShot)needed.add(weaponHit(h,battle.roles[h.src]))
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
