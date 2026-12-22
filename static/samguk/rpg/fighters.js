import {foes} from './foes.js?v=1'
import {men} from './men.js?v=1'

// Head centre, crown margin, mantle colour and mounted weapon in 384-unit space.
export const women={
 zhenji:[185,5,'#562568','sword'],
 xinxianying:[183,10,'#15564c','sword'],
 caiyan:[184,11,'#475889','sword'],
 wangyi:[191,0,'#1c3464','spear'],
 daqiao:[185,4,'#ad493a','sword'],
 xiaoqiao:[180,5,'#982954','sword'],
 sunshangxiang:[186,4,'#892131','glaive'],
 diaochan:[186,4,'#702158','sword'],
 zhurong:[181,2,'#842c22','axe'],
 huangyueying:[184,4,'#19545d','spear'],
 himiko:[186,1,'#912835','sword'],
}
export const fighters={...men,...women,...foes}
