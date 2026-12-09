const assert=require('node:assert/strict'),fs=require('node:fs');
const v=require('./app/static/js/social-validation.js');let n=0;function check(name,fn){fn();console.log('PASS '+name);n++}
const valid={account:'campus_user',password:'secret123',confirm_password:'secret123',nickname:'同学'};
check('注册字段合法',()=>assert.equal(v.registration(valid),''));
check('短账号和非法账号被拒绝',()=>{assert.match(v.registration({...valid,account:'ab'}),/账号/);assert.match(v.registration({...valid,account:'a b'}),/账号/)});
check('密码长度与确认校验',()=>{assert.match(v.registration({...valid,password:'123'}),/密码/);assert.match(v.registration({...valid,confirm_password:'different'}),/不一致/)});
check('空格昵称和超长昵称被拒绝',()=>{assert.match(v.profile({nickname:'   '}),/昵称/);assert.match(v.registration({...valid,nickname:'字'.repeat(31)}),/昵称/)});
check('头像格式和大小校验',()=>{assert.equal(v.avatar({name:'photo.webp',type:'image/webp',size:1024}),'');assert.match(v.avatar({name:'file.svg',type:'image/svg+xml',size:100}),/支持/);assert.match(v.avatar({name:'photo.png',type:'image/png',size:2*1024*1024+1}),/2MB/);assert.match(v.avatar({name:'empty.png',type:'image/png',size:0}),/不能为空/)});
check('所有社交UI选择器存在',()=>{const html=fs.readFileSync('app/templates/index.html','utf8'),ids=new Set([...html.matchAll(/\bid="([^"]+)"/g)].map(x=>x[1]));for(const m of fs.readFileSync('app/static/js/social.js','utf8').matchAll(/\$\('#([a-zA-Z][\w-]*)/g))assert.ok(ids.has(m[1]),'Missing #'+m[1]);assert.ok(html.indexOf('id="delete-friend-dialog"')<html.indexOf('src="/static/js/social.js"'))});
check('私聊和活动聊天为不同真实接口',()=>{const s=fs.readFileSync('app/static/js/social.js','utf8');assert.ok(s.includes('/api/direct-conversations/'));assert.ok(!s.includes('sessionStorage'));assert.ok(s.includes('body:{text}'));assert.ok(s.includes('[403,404]'))});
console.log('TOTAL '+n+' PASS');
