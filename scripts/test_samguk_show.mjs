// Run with Node 22+. Timings are in replay time, independent of playback speed.
import assert from 'node:assert/strict'
import {choreography,position,signature,hitStart} from '../static/samguk/rpg/skill-show.js'

const frames=[{hits:[]},{hits:[
 {src:1,dst:3,skill:'적벽화공',pattern:'화공'},
 {src:1,dst:4,effect:'화공',pattern:'화공'},
 {src:5,dst:4,aid:true,skill:'번성철벽',pattern:'성벽'}
]}]
const duel={
 pair:[1,5],winner:0,gear:['쾌연환','방호술'],health:[80,0],opening:[],
 exchanges:[{health:[80,0],strikes:[
  {src:0,tags:['쾌연환','방호술']},{src:0,tags:['방호술']}
 ]}]
}
const replay={frames,duel,version:9}
const original=structuredClone(replay)
const tracks=choreography(replay)
assert.deepEqual(replay,original)
assert.deepEqual(tracks[-1].cues.map(c=>[c.slot,c.title]),[[1,'쾌연환'],[5,'방호술']])
assert.deepEqual(tracks[1].cues.map(c=>[c.slot,c.style.type]),[[1,'flame'],[5,'guard']])
assert.equal(tracks[0].duration,3050)
const combo=[{skill:'청룡언월'},{skill:'분전'},...Array(12).fill({})]
assert.ok(hitStart(1,combo)>hitStart(0,combo)+.245/2)
assert.ok(Math.abs(hitStart(combo.length-1,combo)-.75)<1e-9)
for(const track of [tracks[-1],tracks[1]]){
 let previous=0
 for(let ms=0;ms<=track.duration;ms+=5){
  const {phase,cue}=position(track,ms/track.duration)
  assert.ok(phase>=previous-1e-10&&phase<=1)
  if(cue)assert.equal(phase,cue.at/track.length)
  previous=phase
 }
 assert.equal(position(track,1).phase,1)
}
const dead={health:[0,60],strikes:[{src:1,tags:[],fall:false}]}
const undead={...duel,winner:null,gear:['강시대법','폐월참'],exchanges:[dead,dead]}
const titles=d=>choreography({...replay,duel:d})[-1].cues.map(c=>c.title)
assert.deepEqual(titles(undead),['강시대법'])
assert.deepEqual(titles({...undead,opening:[[1,'폐월참']]}),['폐월참'])
assert.deepEqual(titles({...undead,exchanges:[{...dead,strikes:[{src:1,tags:['옥룡참'],fall:true}]}]}),['옥룡참'])
assert.deepEqual(titles({...duel,opening:[[1,'봉황술 · 공격']],exchanges:[{health:[60,0],strikes:[]}]}),['봉황술 · 공격','결정타'])
assert.equal(choreography({frames,version:8})[1].cues.length,0)
assert.equal(signature('','봉황술 · 방어').type,'flame')
console.log('Skill replay checks passed')
