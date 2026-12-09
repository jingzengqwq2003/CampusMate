const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('app/static/js/community-preview.js','utf8');
const elements=new Map();
function element(key){if(!elements.has(key))elements.set(key,{hidden:false,value:'',textContent:'',reset(){}});return elements.get(key)}
const context=vm.createContext({window:{CampusMain:{setUser(){}}},document:{body:{classList:{remove(){}}},querySelector:element,querySelectorAll:()=>[]},console,AbortController,setTimeout,clearTimeout,fetch:()=>{throw Error('unexpected fetch')},Error,TypeError});
vm.runInContext(source.slice(source.indexOf("'use strict';"),source.indexOf("$('#preview-login').onsubmit"))+';globalThis.subject={request,busy,clearSession};',context);
const {request,busy,clearSession}=context.subject;let count=0;
async function test(name,fn){await fn();console.log('PASS '+name);count++}
(async()=>{
await test('携带同源Cookie且消息请求只包含text',async()=>{let sent;context.fetch=async(u,o)=>{sent=o;return {ok:true,status:201,json:async()=>({message:{id:1}})}};await request('/api/conversations/1/messages',{method:'POST',body:{text:'hello'}});assert.equal(sent.credentials,'same-origin');assert.deepEqual(JSON.parse(sent.body),{text:'hello'})});
await test('未登录响应切回登录并保留提示',async()=>{context.fetch=async()=>({ok:false,status:401,json:async()=>({error:'请先登录'})});await assert.rejects(request('/api/notifications'),/请先登录/);assert.equal(element('#login-view').hidden,false);assert.match(element('#login-error').textContent,/登录已失效/)});
await test('错误密码401不触发全局会话清理',async()=>{element('#login-error').textContent='unchanged';context.fetch=async()=>({ok:false,status:401,json:async()=>({error:'账号或密码错误'})});await assert.rejects(request('/api/auth/login',{allow401:true}),/账号或密码错误/);assert.equal(element('#login-error').textContent,'unchanged')});
await test('退出后的旧请求不会被当成成功',async()=>{let release;context.fetch=()=>new Promise(r=>release=r);const task=request('/api/conversations');clearSession();release({ok:true,status:200,json:async()=>[]});await assert.rejects(task,e=>e.stale===true)});
await test('重复发送被阻止且失败后按钮恢复',async()=>{let release,calls=0;const button={disabled:false,dataset:{},textContent:'发送'};const task=busy(button,'发送中',()=>{calls++;return new Promise(r=>release=r)});button.disabled=false;await busy(button,'发送中',()=>calls++);assert.equal(calls,1);release();await task;assert.equal(button.disabled,false);assert.equal(button.dataset.pending,undefined);await assert.rejects(busy(button,'发送中',async()=>{throw Error('network')}),/network/);assert.equal(button.textContent,'发送')});
await test('非JSON及网络错误有可读提示',async()=>{context.fetch=async()=>({ok:true,status:200,json:async()=>{throw Error('bad')}});await assert.rejects(request('/api/events'),/无法读取/);context.fetch=async()=>{throw new TypeError('offline')};await assert.rejects(request('/api/events'),/无法连接后端/)});
await test('请求超时可中止',async()=>{context.setTimeout=(fn,ms)=>setTimeout(fn,ms===12000?10:ms);context.fetch=(_,o)=>new Promise((_,reject)=>o.signal.addEventListener('abort',()=>{const e=new Error('abort');e.name='AbortError';reject(e)}));await assert.rejects(request('/api/events'),/请求超时/);context.setTimeout=setTimeout});
await test('FormData头像上传不覆盖浏览器boundary',async()=>{context.FormData=FormData;const form=new FormData();form.set('nickname','测试昵称');let sent;context.fetch=async(u,o)=>{sent=o;return {ok:true,status:200,json:async()=>({user:{id:1}})}};await request('/api/users/me',{method:'PATCH',body:form});assert.equal(sent.body,form);assert.equal(Object.keys(sent.headers).length,0)});
console.log('TOTAL '+count+' PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
