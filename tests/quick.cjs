const {transformSync}=require("esbuild"),assert=require("node:assert/strict")
const src=require('fs').readFileSync("web/assist.ts","utf8")
const js=transformSync(src.slice(src.indexOf("export function quick")).replace('export function quick','function quick'),{loader:"ts"}).code
const quick=Function('groups','recipients',js+';return quick')({W2:[],W1:[]},['个人','宠物','家人','对象'])
const c={page:2,view:1,module:"W1"}
const a=quick("「19：00～19：30 给宠物买猫粮」",c)
assert.deepEqual(a,[{area:'shop',start:'19:00',end:'19:30',recipient:'宠物',title:'猫粮'}])
const b=quick("「下午2：00～3：30：整理书桌和书架」",{page:1,module:'W2'})
assert.equal(b[0].title,'整理书桌和书架')
assert.equal(b[0].start,'14:00');assert.equal(b[0].end,'15:30')
assert.throws(()=>quick('「14:00 读书」\n私人感想',c))
assert.equal(quick('「09:00 购买流程评测」',{page:1,module:'W2'})[0].area,undefined)
console.log('PASS')
