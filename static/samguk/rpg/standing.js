import {fighters,women} from './fighters.js?v=1'

// Standing pose in a 150px cell. The six original officers have hand-set
// shoulder and grip positions. The rest use the same centres as the saddle rig.
const joints={
 liubei:[75,109,59],guanyu:[75,121,59],zhangfei:[76,116,67],
 lubu:[77,114,65],zhaoyun:[78,112,64],caocao:[78,78,91]
}
const rigs=new WeakMap()
function rig(source,code){
 const base=document.createElement('canvas')
 base.width=base.height=150
 const pen=base.getContext('2d')
 pen.imageSmoothingQuality='high'
 pen.drawImage(source,0,0,150,150)
 const x=Math.round((fighters[code]?.[0]||192)*150/384)
 const short=women[code]||code.startsWith('_campaign_')||code==='caocao'||code==='liubei'
 const [neck,grip,hand]=joints[code]||[x,short?108:123,short?78:77]
 const shoulder=Math.min(46,neck-30)
 // Overlap at the belt and cuff, leaving the feet and ground shadow stationary.
 function part(points){
  const layer=document.createElement('canvas')
  layer.width=layer.height=150
  const c=layer.getContext('2d')
  c.beginPath()
  for(const [u,v] of points)c.lineTo(u,v)
  c.closePath();c.clip();c.drawImage(base,0,0)
  return layer
 }
 const lowSword=code==='caocao'
 const highSword=code==='liubei'
 const wrist=lowSword?94:short?grip+2:grip-14
 const cloak=part([[0,37],[shoulder+4,37],[shoulder+4,109],[shoulder-13,131],[shoulder-13,150],[0,150]])
 // Keep a lowered blade off the coat layer, including its tip.
 const bootEdge=lowSword?[[94,76],[94,104],[135,121],[150,121]]:
  short&&!highSword?[[wrist+1,76],[wrist+1,91],[150,women[code]?109:134]]:[[150,76]]
 const boots=part([[shoulder-14,150],[shoulder-14,128],[shoulder-6,76],...bootEdge,[150,150]])
 const top=short&&!highSword?150:wrist+2
 const torso=part([[0,0],[top,0],[top,hand-9],
  [short?wrist+2:150,hand-5],[short?wrist+2:150,87],[shoulder-6,87],[shoulder-6,43],[0,43]])
 const weapon=lowSword?part([[94,76],[150,76],[150,121],[135,121],[94,104]])
  :short&&!highSword?part([[wrist,hand-8],[150,hand-8],[150,women[code]?109:134],[wrist,91]])
  :part([[wrist,0],[150,0],[150,hand],[wrist,hand]])
 let seed=0
 for(const ch of code)seed=(seed*31+ch.charCodeAt(0))%997
 const frame=document.createElement('canvas')
 frame.width=frame.height=166
 return {short,neck,grip,hand,shoulder,boots,cloak,torso,weapon,seed,frame}
}

// One composited frame per visible sprite and tick, shared by the board and army.
export function standing(source,code,seconds,ready=0){
 let r=rigs.get(source)
 if(!r){r=rig(source,code);rigs.set(source,r)}
 const tick=Math.floor(seconds*15)
 if(tick===r.tick&&ready===r.ready)return r.frame
 r.tick=tick;r.ready=ready
 const {short,neck,grip,hand,shoulder,seed,frame}=r
 const t=tick/15,phase=seed*.13
 const breath=Math.sin(t*(1.8+seed%9*.08)+phase)
 const wind=Math.sin(t*3.2+phase)+.5*Math.sin(t*5.1+phase)
 const lift=Math.round(2*breath-ready*2)
 const lean=.026*Math.sin(t*1.55+phase)+ready*.046
 const c=frame.getContext('2d')
 c.setTransform(1,0,0,1,8,8)
 c.clearRect(-8,-8,166,166)
 c.imageSmoothingEnabled=false
 function pivot(layer,x,y,angle,dy){
  c.save()
  c.translate(x,y+dy);c.rotate(angle)
  c.drawImage(layer,-x,-y)
  c.restore()
 }
 pivot(r.cloak,shoulder,53,.072*wind+.04*ready,lift)
 c.drawImage(r.boots,0,0)
 pivot(r.torso,neck,83,lean,lift)
 pivot(r.weapon,grip,hand,.045*Math.sin(t*2.25+phase-.6)+(short?-.1:.08)*ready,
  Math.round(lift+(grip-neck)*lean))
 return frame
}
