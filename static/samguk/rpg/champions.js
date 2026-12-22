import {fighters,women} from './fighters.js?v=1'
// 512px cells. Saddle masks keep the coat and remove the standing weapon.
// Each grip is in the source cell, so the animated weapon pivots at the palm.
const designs={
 liubei:[0,261,357,212,[0,0,348,0,348,174,371,194,366,226,340,236,335,315,286,344,232,314,207,279,155,289,99,350,0,329]],
 guanyu:[1,254,401,201,[0,0,348,0,348,170,403,186,405,216,390,215,365,337,278,350,210,306,152,330,0,372]],
 zhangfei:[2,257,394,230,[0,0,375,0,375,204,398,214,398,249,356,265,338,312,274,354,165,335,94,318,0,351]],
 lubu:[3,260,389,222,[0,0,336,0,336,190,395,204,395,240,348,251,333,324,273,360,196,315,103,339,0,390]],
 zhaoyun:[4,257,383,218,[0,0,350,0,350,190,387,203,387,235,344,257,336,321,280,362,210,315,98,336,0,369]],
 caocao:[5,275,221,324,[0,0,450,0,450,310,367,350,311,358,239,314,182,343,0,390]]
}
const atlas=new Image()
let ready=false
const tiles=new Map()
export const championsReady=new Promise(resolve=>{
 atlas.onload=()=>{ready=true;resolve(true)}
 atlas.onerror=()=>resolve(false)
})
atlas.src=new URL('./champions.webp?v=1',import.meta.url).href

function tile(code,mounted){
 const key=code+(mounted?'-ride':'')
 if(tiles.has(key))return tiles.get(key)
 const [id,,,,outline]=designs[code]
 const c=document.createElement('canvas')
 c.width=c.height=512
 const pen=c.getContext('2d')
 if(mounted){
  pen.beginPath()
  for(let j=0;j<outline.length;j+=2)pen.lineTo(outline[j],outline[j+1])
  pen.closePath();pen.clip()
 }
 pen.drawImage(atlas,-512*(id%3),-512*Math.floor(id/3))
 // Cut low-alpha matte and cell dividers before sampling the small sprite.
 const pixels=pen.getImageData(0,0,512,512)
 for(let i=3;i<pixels.data.length;i+=4){
  pixels.data[i]=Math.max(0,(pixels.data[i]-152)*3)
 }
 pen.putImageData(pixels,0,0)
 tiles.set(key,c)
 return c
}

// Only decode the current formation and recent opponents. Keep the original
// six-person sheet for its hand-cut poses. A failed request uses the old art.
const loaded=new Map(), pending=new Map(), failed=new Set()
export function prepareOfficer(code){
 if(!Object.hasOwn(fighters,code)||failed.has(code))return null
 if(loaded.has(code)){
  const image=loaded.get(code)
  loaded.delete(code);loaded.set(code,image)
  return null
 }
 if(pending.has(code))return pending.get(code)
 const image=new Image()
 const request=new Promise(resolve=>{
  image.onload=()=>{
   pending.delete(code)
   if(loaded.size>=24)loaded.delete(loaded.keys().next().value)
   loaded.set(code,image)
   resolve(true)
  }
  image.onerror=()=>{pending.delete(code);failed.add(code);resolve(false)}
 })
 pending.set(code,request)
 const folder=code.startsWith('_campaign_')?'foes':Object.hasOwn(women,code)?'women':'men'
 image.src=new URL('./'+folder+'/'+code+'.webp?v=1',import.meta.url).href
 return request
}

export function illustration(code){
 if(loaded.has(code))return loaded.get(code)

 return ready&&Object.hasOwn(designs,code)?tile(code,false):null
}

export function champion(c,code,enemy){
 const source=illustration(code)
 if(!source)return false
 c.save()
 c.setTransform(enemy?-1:1,0,0,1,102,144)
 c.fillStyle='#29182e50';c.beginPath();c.ellipse(0,-3,45,6,0,0,Math.PI*2);c.fill()
 c.imageSmoothingEnabled=true
 c.imageSmoothingQuality='high'
 c.drawImage(source,-75,-146,150,150)
 c.restore()
 return true
}

export function horseman(c,code,x,y){
 if(!ready||!Object.hasOwn(designs,code))return null
 const [,axis,gx,gy]=designs[code]
 const scale=.117
 c.save()
 c.translate(x,y)
 c.imageSmoothingEnabled=true
 c.imageSmoothingQuality='high'
 c.drawImage(tile(code,true),-axis*scale,-348*scale,512*scale,512*scale)
 c.restore()
 return [x+(gx-axis)*scale,y+(gy-348)*scale]
}
