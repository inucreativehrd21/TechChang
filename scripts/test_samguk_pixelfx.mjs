// node scripts/test_samguk_pixelfx.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {sheets} from '../static/samguk/rpg/fx/sheets/index.js'
import {sheetFor,weaponHit,prepareSheets,pixelStrike} from '../static/samguk/rpg/pixel-stage.js'
import {signature,choreography} from '../static/samguk/rpg/skill-show.js'

for(const key of Object.keys(sheets)){
 const file=readFileSync(new URL('../static/samguk/rpg/fx/sheets/'+key+'.webp',import.meta.url))
 assert.equal(file.toString('ascii',8,12),'WEBP')
}
const skills=['혼전참','일격참','기원궁','쌍두혈','유성전','경기공','방호술','폐월참','비도선격','봉황술 · 공격','옥룡참','쾌연환','강시대법']
for(const name of skills)assert.ok(sheets[sheetFor(signature('',name))],name)
assert.equal(weaponHit({damage:0},'창병'),'shield-block')
assert.equal(weaponHit({damage:3,retaliation:true},'방패병'),'parry')
assert.equal(weaponHit({damage:3},'창병'),'thrust')
const loaded=[]
globalThis.Image=class {
 constructor(){loaded.push(this)}
 naturalWidth=500
 naturalHeight=400
 complete=false
}
const battle={version:9,roles:['창병'],frames:[{hits:[{src:0,skill:'청룡언월',pattern:'참격'},{src:0,damage:2}]}]}
const tracks=choreography(battle)
prepareSheets(battle,tracks)
prepareSheets(battle,tracks)
assert.equal(loaded.length,2)
assert.ok(loaded[0].src.includes('jade-cleave'))
const calls=[]
const context={save(){},translate(){},scale(){},restore(){},drawImage(...args){calls.push(args.slice(1,5))}}
const render=t=>pixelStrike(context,'jade-cleave',20,15,false,t)
assert.equal(render(0),false)
loaded[0].complete=true
for(const t of [0,.7,-.4,0])assert.equal(render(t),true)
assert.deepEqual(calls[0],[300,100,100,100])
assert.deepEqual(calls[0],calls.at(-1))
prepareSheets({frames:[]},[])
assert.equal(render(0),false)
console.log('PixelFX asset, timing, fallback and loading checks passed')
