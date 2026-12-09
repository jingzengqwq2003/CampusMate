const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('app/static/js/app.js','utf8');

const prefix=source.slice(0,source.indexOf("\n$$('.nav').forEach"));
const validation=source.slice(source.indexOf('function validateForm('),source.indexOf('async function submitForm('));
const context=vm.createContext({console,AbortController,Error,TypeError,document:{querySelector(){return null}},setTimeout,clearTimeout,fetch:()=>{throw Error('unexpected fetch')}});
vm.runInContext(prefix+validation+source.slice(source.indexOf('function eventConflictNotice('),source.indexOf('function renderEvents('))+';globalThis.subject={api,busy,loadList,validateForm,esc,eventConflictNotice};',context);
const {api,busy,loadList,validateForm,esc,eventConflictNotice}=context.subject,results=[];
async function test(name,fn){await fn();results.push({name,result:'PASS'});console.log('PASS '+name)}
const valid={course_name:'测试课',start_time:'14:00',end_time:'15:40'};
(async()=>{
await test('空格课程名被拒绝',()=>assert.match(validateForm({...valid,course_name:'   '}),/不能只输入空格/));
await test('时间倒置被拒绝',()=>assert.match(validateForm({...valid,start_time:'16:00'}),/结束时间必须晚于开始时间/));
await test('时间相等被拒绝',()=>assert.match(validateForm({...valid,end_time:'14:00'}),/结束时间必须晚于开始时间/));
await test('正常课程通过校验',()=>assert.equal(validateForm(valid),''));
await test('活动人数为0被拒绝',()=>assert.match(validateForm({...valid,title:'测试活动',location:'图书馆',event_date:'2026-12-11',capacity:0},true),/整数/));
await test('活动人数为小数被拒绝',()=>assert.match(validateForm({...valid,title:'测试活动',location:'图书馆',event_date:'2026-12-11',capacity:1.5},true),/整数/));
await test('正常活动通过校验',()=>assert.equal(validateForm({...valid,title:'测试活动',location:'图书馆',event_date:'2026-12-11',capacity:1},true),''));
await test('活动地点为空被拒绝',()=>assert.match(validateForm({...valid,title:'测试活动',event_date:'2026-12-11',capacity:1,location:''},true),/请填写活动地点/));
await test('活动地点纯空格被拒绝',()=>assert.match(validateForm({...valid,title:'测试活动',event_date:'2026-12-11',capacity:1,location:'   '},true),/不能只输入空格/));
await test('课程地点仍可选填',()=>assert.equal(validateForm({...valid,location:''}),''));
await test('HTML特殊字符转义',()=>assert.equal(esc('<img onerror="x">'),'&lt;img onerror=&quot;x&quot;&gt;'));
await test('接口成功响应正常读取',async()=>{context.fetch=async()=>({ok:true,json:async()=>({ok:1})});assert.equal((await api('/test')).ok,1)});
await test('接口错误保留服务提示',async()=>{context.fetch=async()=>({ok:false,status:400,json:async()=>({error:'模拟校验失败'})});await assert.rejects(api('/test'),/模拟校验失败/)});
await test('非JSON响应有可读错误',async()=>{context.fetch=async()=>({ok:true,json:async()=>{throw Error('bad json')}});await assert.rejects(api('/test'),/无法读取的数据/)});
await test('断线提示可读',async()=>{context.fetch=async()=>{throw new TypeError('fetch failed')};await assert.rejects(api('/test'),/无法连接服务/)});
await test('请求超时可中止',async()=>{context.setTimeout=(fn,ms)=>setTimeout(fn,ms===12000?10:ms);context.fetch=(_,o)=>new Promise((_,reject)=>o.signal.addEventListener('abort',()=>{const e=new Error('abort');e.name='AbortError';reject(e)}));await assert.rejects(api('/test'),/请求超时/);context.setTimeout=setTimeout});
function button(){return {disabled:false,textContent:'保存课程',isConnected:true,setAttribute(){},removeAttribute(){}}}
await test('重复点击仅执行一次且恢复按钮',async()=>{const b=button();let count=0,release;const p=busy(b,'保存中…',()=>{count++;return new Promise(r=>release=r)});assert.equal(b.disabled,true);assert.equal(b.textContent,'保存中…');await busy(b,'保存中…',()=>count++);assert.equal(count,1);release();await p;assert.equal(b.disabled,false);assert.equal(b.textContent,'保存课程')});
await test('失败后恢复按钮',async()=>{const b=button();await assert.rejects(busy(b,'保存中…',async()=>{throw Error('fail')}),/fail/);assert.equal(b.disabled,false);assert.equal(b.textContent,'保存课程')});
await test('慢旧请求不会覆盖新筛选结果',async()=>{const target={innerHTML:'',setAttribute(){},removeAttribute(){}};const pending={},rendered=[];context.fetch=url=>new Promise(resolve=>pending[url]=resolve);const old=loadList('race',target,'/old',x=>rendered.push(x[0]));const fresh=loadList('race',target,'/new',x=>rendered.push(x[0]));pending['/new']({ok:true,json:async()=>['new']});await fresh;pending['/old']({ok:true,json:async()=>['old']});await old;assert.deepEqual(rendered,['new'])});
await test('无课程冲突不显示警告',()=>assert.equal(eventConflictNotice({has_time_conflict:false}),''));
await test('冲突课程详情转义',()=>{const h=eventConflictNotice({has_time_conflict:true,conflicting_courses:[{course_name:'<script>',start_time:'08:00',end_time:'09:40'}]});assert.match(h,/08:00–09:40/);assert.match(h,/&lt;script&gt;/);assert.ok(!h.includes('<script>'))});
await test('推荐接口未合并时退回普通列表',async()=>{context.fetch=async url=>url.startsWith('/api/events/recommended')?{status:404,ok:false}:{status:200,ok:true,json:async()=>[{id:1}]};const a=await api('/api/events/recommended?user_id=1');assert.equal(a[0].recommendation_unavailable,true)});
console.log('TOTAL '+results.length+' PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
