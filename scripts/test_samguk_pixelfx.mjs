// node scripts/test_samguk_pixelfx.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {sheets} from '../static/samguk/rpg/fx/sheets/index.js'
import {weaponHit,prepareSheets,pixelStrike} from '../static/samguk/rpg/pixel-stage.js'
import {signature} from '../static/samguk/rpg/skill-show.js'
import {pick,warFx,motifOf} from '../static/samguk/rpg/war-fx.js'

for(const key of Object.keys(sheets)){
 const file=readFileSync(new URL('../static/samguk/rpg/fx/sheets/'+key+'.webp',import.meta.url))
 assert.equal(file.toString('ascii',8,12),'WEBP')
}

// Every v9 active pattern and duel skill has its own motif, never the theme fallback.
const rows=readFileSync(new URL('../community/samguk_skills.py',import.meta.url),'utf8')
const patterns=rows.slice(rows.indexOf('_ROWS = """')+11,rows.indexOf('"""',rows.indexOf('_ROWS = """')+11))
 .trim().split('\n').map(line=>line.split(' ')[2])
const duels=['혼전참','일격참','기원궁','쌍두혈','유성전','경기공','방호술','폐월참','비도선격','봉황술','옥룡참','쾌연환','강시대법','결정타']
const motifs=new Set()
for(const key of [...patterns,...duels]){
 const style=signature('',key)
 const m=pick(style,{})
 assert.ok(motifOf.has(style.key),'no motif for '+key)
 assert.ok(m.seal&&m.c,key)
 motifs.add(m.motif)
}
assert.ok(motifs.size>=20,'motif variety '+motifs.size)
// Officers keep their own look; equipped duel skills keep theirs whoever holds them.
assert.equal(pick(signature('참격','청룡언월'),{code:'guanyu'}).v,'dragon')
assert.equal(pick(signature('무쌍','방천무쌍'),{code:'lubu'}).seal,'無')
assert.equal(pick(signature('','옥룡참'),{code:'zhouyu'}).seal,'龍')
assert.equal(pick(signature('화공','적벽화공'),{code:'zhouyu'}).v,'wind')
assert.equal(pick(signature('참격','x'),{code:'npc',group:'wu'}).c,'#d8483a')

// Each motif draws only whole-pixel rectangles across its timeline.
const rects=[]
const ctx={save(){},restore(){},translate(){},scale(){},fillRect(x,y,w,h){rects.push([x,y,w,h])},set fillStyle(v){}}
for(const key of [...patterns,...duels])for(const t of [.2,.45,.5,.6,.8])
 warFx(ctx,signature('',key),{},[0,0],[60,10],t,1.2)
assert.ok(rects.length>1000)
assert.ok(rects.every(r=>r.every(Number.isInteger)))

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
prepareSheets(battle)
prepareSheets(battle)
assert.equal(loaded.length,1,'skills no longer load PixelFX sheets')
assert.ok(loaded[0].src.includes('thrust'))
const calls=[]
const context={save(){},translate(){},scale(){},restore(){},drawImage(...args){calls.push(args.slice(1,5))}}
const render=t=>pixelStrike(context,'thrust',20,15,false,t)
assert.equal(render(0),false)
loaded[0].complete=true
for(const t of [0,.7,-.4,0])assert.equal(render(t),true)
assert.deepEqual(calls[0],calls.at(-1))
prepareSheets({frames:[]})
assert.equal(render(0),false)
console.log('War FX motifs, PixelFX assets, timing, fallback and loading checks passed')
