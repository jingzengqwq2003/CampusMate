const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
let UID=null,displayName='',mainEpoch=0;
const days=['','星期一','星期二','星期三','星期四','星期五','星期六','星期日'];
let toastTimer,currentView='overview',activeModal=null,modalOpener=null,eventCategory='',pendingForm=false;
const revisions={};
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function toast(t){const e=$('#toast');e.textContent=t;e.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>e.classList.remove('show'),4000)}
async function api(url,opt={}){
 const version=mainEpoch,controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
 try{
  const r=await fetch(url,{...opt,headers:{'Content-Type':'application/json',...opt.headers},signal:controller.signal});
  if(r.status===404&&url.startsWith('/api/events/recommended')){const events=await api('/api/events?user_id='+UID);return events.map(e=>({...e,recommendation_unavailable:true}))}
  const d=await r.json().catch(()=>null);
  if(version!==mainEpoch)throw Object.assign(Error('旧账号请求已忽略'),{stale:true});
  if(r.status===401){window.CampusAccount?.expire();throw Error('请重新登录');}
  if(!r.ok)throw Error(d?.error||`请求失败（${r.status}），请稍后重试`);
  if(d===null)throw Error('服务返回了无法读取的数据，请重试');return d;
 }catch(e){if(e.name==='AbortError')throw Error('请求超时，请检查服务后重试');if(e instanceof TypeError)throw Error('无法连接服务，请检查网络或本机服务是否启动');throw e}finally{clearTimeout(timer)}
}
async function busy(button,label,action){
 if(button.disabled)return;const text=button.textContent;button.disabled=true;button.textContent=label;button.setAttribute('aria-busy','true');
 try{return await action()}finally{if(button.isConnected){button.disabled=false;button.textContent=text;button.removeAttribute('aria-busy')}}
}
function listState(target,text,retry,table=false){
 target.innerHTML=table?`<tr><td colspan="5"><div class="empty" role="status">${esc(text)}</div></td></tr>`:`<div class="empty" role="status">${esc(text)}</div>`;
 if(retry){const b=document.createElement('button');b.type='button';b.className='retry-button';b.textContent='重新加载';b.onclick=retry;target.querySelector('.empty').append(b)}
}
async function loadList(key,target,url,render,table=false){
 const revision=revisions[key]=(revisions[key]||0)+1;target.setAttribute('aria-busy','true');listState(target,'正在加载，请稍候…',null,table);
 try{const a=await api(url);if(revisions[key]!==revision)return;if(!Array.isArray(a))throw Error('列表数据格式不正确，请重试');render(a)}catch(e){if(revisions[key]===revision)listState(target,e.message,()=>reload(key),table)}finally{if(revisions[key]===revision)target.removeAttribute('aria-busy')}
}
function reload(key){return ({courses:loadCourses,matches:loadMatches,events:loadEvents,homePeople:loadHomePeople,homeEvents:loadHomeEvents}[key])()}
function view(id){
 if(!UID)return;document.dispatchEvent(new CustomEvent('campus:view',{detail:id}));
 currentView=id;$$('.view').forEach(x=>x.classList.toggle('active',x.id===id));$$('.nav').forEach(x=>{x.classList.toggle('active',x.dataset.view===id);if(x.dataset.view===id)x.setAttribute('aria-current','page');else x.removeAttribute('aria-current')});
 const titles={overview:document.body.dataset.theme!=='green'?`你好，${displayName} ☀`:`你好，${displayName} ✳`,schedule:'让课表成为发现空闲的起点。',matches:'找到时间和兴趣都合拍的人。',events:'校园里，总有值得一起参与的事。',notifications:'消息有回应，校园更温暖。',chat:'和你的搭子，聊聊下一次相约。',friends:'同频的人，值得成为好友。',profile:'让校园里的朋友更了解你。'};
 $('#page-title').textContent=titles[id];if(id==='overview'){dashboard();loadHomeDiscovery()}else if(id==='schedule')loadCourses();else if(id==='matches')loadMatches();else if(id==='events')loadEvents();
 window.scrollTo({top:0,behavior:'instant'});
}
$$('.nav').forEach(b=>b.onclick=()=>view(b.dataset.view));$$('[data-go]').forEach(b=>b.onclick=()=>view(b.dataset.go));
async function dashboard(){try{const d=await api('/api/dashboard');$('#users').textContent=d.users;$('#courses').textContent=d.courses;$('#events').textContent=d.events;$('#joins').textContent=d.registrations;$('#overview').querySelector('.dashboard-error')?.remove()}catch(e){if(e.stale)return;let box=$('.dashboard-error');if(!box){box=document.createElement('div');box.className='dashboard-error';$('#overview .stats').before(box)}box.textContent='概览加载失败：'+e.message;const b=document.createElement('button');b.textContent='重试';b.className='retry-button';b.onclick=dashboard;box.append(b)}}
async function loadCourses(){return loadList('courses',$('#course-list'),'/api/courses?user_id='+UID,a=>{
 $('#course-list').innerHTML=a.length?a.map(c=>`<tr><td><b>${esc(c.course_name)}</b></td><td>${esc(days[c.weekday]||'—')}</td><td>${esc(c.start_time)}–${esc(c.end_time)}</td><td>${esc(c.location||'—')}</td><td><button class="delete" data-del="${Number(c.id)}">删除</button></td></tr>`).join(''):'<tr><td colspan="5"><div class="empty">暂无课程，点击“添加课程”开始吧。</div></td></tr>';
 $$('[data-del]').forEach(b=>b.onclick=async()=>{
  const course=a.find(c=>String(c.id)===b.dataset.del);if(!await confirmAction(`删除“${course.course_name}”？`,'删除后需要重新添加，确认要继续吗？'))return;
  await busy(b,'删除中…',async()=>{try{await api('/api/courses/'+b.dataset.del,{method:'DELETE'});toast('课程已删除');await loadCourses();loadHomeDiscovery();dashboard()}catch(e){toast(e.message)}});
 });
 },true)}
async function loadMatches(){return loadList('matches',$('#match-list'),`/api/matches?user_id=${UID}&min_overlap=${encodeURIComponent($('#threshold').value)}`,a=>{
 $('#match-list').innerHTML=a.length?a.map(u=>`<article class="person"><div class="person-head"><div class="person-icon">${esc(u.name?.[0]||'?')}</div><div><b>${esc(u.name)}</b><small>${esc(u.major)}</small></div><div class="score">${Math.round(u.total_score*100)}<small>综合匹配分 / 100</small></div></div><div class="metrics"><div><b>${esc(u.common_hours)}h</b><small>每周共同空闲</small></div><div><b>${Math.round(u.interest_score*100)}%</b><small>兴趣相似度</small></div><div><b>${Math.round(u.time_score*100)}%</b><small>时间匹配分</small></div></div><div class="chips">${u.interests.map(t=>`<span>${esc(t)}</span>`).join('')}</div><div class="reason">共同空闲：${u.common_slots.map(s=>esc(days[s.weekday])+' '+(s.intervals||[]).map(t=>esc(t.start_time)+'–'+esc(t.end_time)).join('、')+'（'+(s.overlap_minutes/60).toFixed(1)+'h）').join('、')||'暂无'}。${esc(u.match_reason||'综合分由时间分和兴趣分加权得到。')}</div><div class="match-actions"><small>先打个招呼，再一起出发。</small><button type="button" class="primary" data-match-friend="${Number(u.id)}" data-has-account="${u.account?'1':'0'}">＋ 添加好友</button></div></article>`).join(''):'<div class="empty">暂无符合条件的搭子，可以降低最低共同空闲时间。</div>';
 window.CampusSocial?.bindMatchButtons();
 })}
function eventConflictNotice(e){
 if(!e.has_time_conflict)return '';
 const courses=Array.isArray(e.conflicting_courses)?e.conflicting_courses:[];
 return `<div class="course-conflict" role="note"><strong>⚠ 与你的课程时间冲突</strong><ul>${courses.map(c=>`<li>${esc(c.course_name)} · ${esc(c.start_time)}–${esc(c.end_time)}</li>`).join('')}</ul><small>请确认时间安排后再报名。</small></div>`;
}
function renderEvents(a){
 const filtered=eventCategory?a.filter(e=>e.category===eventCategory):a;
 $('#event-list').innerHTML=filtered.length?filtered.map(e=>{const cancelled=e.status==='cancelled',full=e.joined>=e.capacity;return `<article class="event"><span class="category">${esc(e.category)}</span><h3>${esc(e.title)}</h3><p>${esc(e.description||'暂未填写活动介绍')}</p><div class="event-meta">◷ ${esc(e.event_date)}　${esc(e.start_time)}–${esc(e.end_time)}<br>⌖ ${esc(e.location||'地点待定')}<br>♙ 发起人：${esc(e.creator_name)}　报名：${Number(e.joined)}/${Number(e.capacity)}</div>${eventConflictNotice(e)}${cancelled?`<p class="event-cancel-reason">取消原因：${esc(e.cancel_reason)}</p>`:''}<div class="event-bottom"><small>${cancelled?'活动已取消':full?'名额已满':'欢迎加入，一起参与'}</small>${e.creator_id===UID&&!cancelled?`<button class="cancel-event-button" data-cancel-event="${Number(e.id)}">取消整个活动</button>`:''}<button class="join ${e.joined_by_me?'yes':''}" data-event="${Number(e.id)}" data-joined="${e.joined_by_me?1:0}" ${cancelled||full&&!e.joined_by_me?'disabled':''}>${cancelled?'活动已取消':e.joined_by_me?'已报名 · 取消':full?'名额已满':'立即报名'}</button></div></article>`}).join(''):'<div class="empty">'+(eventCategory?'这个分类暂无活动，切换“全部”看看吧。':'暂无活动，发布第一个校园活动吧。')+'</div>';
 $$('[data-cancel-event]').forEach(b=>b.onclick=()=>{const e=a.find(x=>x.id===Number(b.dataset.cancelEvent));if(e)window.CampusAccount?.openCancel(e.id,e.title)});
 $$('[data-event]').forEach(b=>b.onclick=async()=>{await busy(b,b.dataset.joined==='1'?'取消中…':'报名中…',async()=>{try{const joined=b.dataset.joined==='1';await api(`/api/events/${b.dataset.event}/join`,{method:joined?'DELETE':'POST',body:JSON.stringify({user_id:UID})});toast(joined?'已取消报名':'报名成功');window.CampusAccount?.refresh();await loadEvents();loadHomeEvents();dashboard()}catch(e){toast(e.message);loadEvents()}})});
}
async function loadEvents(){const target=$('#event-list'),rev=revisions.events=(revisions.events||0)+1;listState(target,'正在加载，请稍候…');try{const [all,recommended]=await Promise.all([api('/api/events?user_id='+UID),api('/api/events/recommended?user_id='+UID+'&include_conflicts=1')]);if(rev!==revisions.events)return;const extra=new Map(recommended.map(e=>[e.id,e]));renderEvents(all.map(e=>({...e,...extra.get(e.id)})))}catch(e){if(rev===revisions.events)listState(target,e.message,loadEvents)}}

function selectCategory(category){eventCategory=category;$('#event-category').value=category;view('events')}
// 分类快捷入口与真实筛选条件保持一致。
const categoryBar=document.createElement('label');categoryBar.className='filter event-filter';categoryBar.textContent='活动分类';const categorySelect=document.createElement('select');categorySelect.id='event-category';categorySelect.setAttribute('aria-label','活动分类');['全部','学习','运动','兴趣','生活'].forEach((x,i)=>{const o=document.createElement('option');o.value=i?x:'';o.textContent=x;categorySelect.append(o)});categoryBar.append(categorySelect);$('#events .heading').after(categoryBar);categorySelect.onchange=()=>{eventCategory=categorySelect.value;loadEvents()};
$$('.daily-tags button').forEach((b,i)=>{const category=['运动','学习','兴趣'][i];b.onclick=()=>selectCategory(category)});
async function loadHomePeople(){return loadList('homePeople',$('#home-people'),'/api/matches?user_id='+UID+'&min_overlap=60',a=>{
 $('#home-people').innerHTML=a.length?a.slice(0,2).map((u,i)=>`<button class="preview-person" data-home-go="matches"><span class="preview-avatar tone-${i}">${esc(u.name?.[0]||'?')}</span><span class="preview-info"><b>${esc(u.name)}</b><small>${esc(u.major)}</small><span>${u.interests.slice(0,3).map(esc).join(' · ')}</span></span><span class="preview-score"><b>${Math.round(u.total_score*100)}<small>分</small></b><em>综合匹配 / 100</em></span></button>`).join(''):'<p class="subtle">暂无推荐，先完善你的课表吧。</p>';bindHome();
 })}
async function loadHomeEvents(){return loadList('homeEvents',$('#home-events'),'/api/events/recommended?user_id='+UID,a=>{
 $('#home-events').innerHTML=a.length?a.slice(0,3).map((e,i)=>`<button class="preview-event recommended-event" data-home-go="events" data-home-category="${esc(e.category)}"><span class="event-stamp stamp-${i}">${esc(e.category)}<small>${esc(e.event_date.slice(5).replace('-',' / '))}</small></span><span class="preview-info"><b>${esc(e.title)}</b><small>${esc(e.location||'地点待定')} · ${esc(e.start_time)}</small><span class="recommendation-badge">${e.recommendation_unavailable?'校园活动':'推荐度 '+Math.round(Number(e.recommendation_percent)||0)+'%'}</span><span class="recommendation-reason">${esc(e.recommendation_unavailable?'智能推荐暂未启用，当前展示普通活动。':e.recommendation_reason||'暂无推荐理由')}</span></span><span class="preview-arrow">↗</span></button>`).join(''):'<p class="subtle">暂无适合你的推荐活动，去活动广场看看吧。</p>';bindHome();
 })}
function bindHome(){$$('[data-home-go]').forEach(b=>b.onclick=()=>b.dataset.homeGo==='events'?selectCategory(b.dataset.homeCategory||''):view(b.dataset.homeGo))}
function loadHomeDiscovery(){return Promise.all([loadHomePeople(),loadHomeEvents()])}
function formError(form,text){const box=form.querySelector('.form-error');box.textContent=text;box.hidden=!text;box.setAttribute('aria-live','polite')}
$$('.modal').forEach((f,i)=>{f.setAttribute('role','dialog');f.setAttribute('aria-modal','true');const title=f.querySelector('h2');title.id='form-title-'+i;f.setAttribute('aria-labelledby',title.id);const box=document.createElement('p');box.className='form-error';box.hidden=true;box.setAttribute('role','alert');f.querySelector('.wide').before(box);f.addEventListener('input',()=>formError(f,''))});
function open(id){if(activeModal)return;activeModal=$('#'+id);modalOpener=document.activeElement;formError(activeModal.querySelector('form'),'');activeModal.classList.add('show');$('main').inert=true;$('.sidebar').inert=true;document.body.style.overflow='hidden';activeModal.querySelector('input,select,textarea').focus()}
function close(force=false){if(pendingForm&&!force)return;if(!activeModal)return;activeModal.classList.remove('show');activeModal=null;$('main').inert=false;$('.sidebar').inert=false;document.body.style.overflow='';modalOpener?.focus()}
const eventLocation=$('#event-form input[name=location]');eventLocation.required=true;eventLocation.maxLength=100;
$('#add-course').onclick=()=>open('course-modal');$('#add-event').onclick=()=>open('event-modal');$$('[data-close]').forEach(b=>{b.setAttribute('aria-label','关闭弹窗');b.onclick=()=>close()});$$('.shade').forEach(x=>x.onclick=e=>{if(e.target===x)close()});
document.addEventListener('keydown',e=>{if(!activeModal)return;if(e.key==='Escape'){e.preventDefault();close()}if(e.key==='Tab'){const focusable=[...activeModal.querySelectorAll('button,input,select,textarea,[tabindex="0"]')].filter(x=>!x.disabled);const first=focusable[0],last=focusable[focusable.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});
function validateForm(d,event=false){
 const name=event?d.title:d.course_name;if(!name||!name.trim())return event?'请填写活动名称，不能只输入空格。':'请填写课程名称，不能只输入空格。';
 if(!d.start_time||!d.end_time)return '请选择开始时间和结束时间。';if(d.end_time<=d.start_time)return '结束时间必须晚于开始时间，请调整后再保存。';
 if(event){if(!d.location||!d.location.trim())return '请填写活动地点，不能只输入空格。';if(!d.event_date)return '请选择活动日期。';if(!Number.isInteger(Number(d.capacity))||Number(d.capacity)<1||Number(d.capacity)>1000)return '人数上限必须是 1 到 1000 之间的整数。'}return '';
}
async function submitForm(e,isEvent){e.preventDefault();if(pendingForm)return;const f=e.target,d=Object.fromEntries(new FormData(f));for(const k of Object.keys(d))if(typeof d[k]==='string')d[k]=d[k].trim();const error=validateForm(d,isEvent);if(error){formError(f,error);return}const b=f.querySelector('.wide');if(isEvent){d.creator_id=UID;d.capacity=Number(d.capacity)}else{d.user_id=UID;d.weekday=Number(d.weekday)}
 pendingForm=true;const closers=[...f.querySelectorAll('[data-close]')];closers.forEach(x=>x.disabled=true);
 try{await busy(b,isEvent?'发布中…':'保存中…',async()=>{await api(isEvent?'/api/events':'/api/courses',{method:'POST',body:JSON.stringify(d)})});f.reset();close(true);toast(isEvent?'活动发布成功':'课程添加成功');window.CampusAccount?.refresh();if(isEvent){eventCategory=d.category;$('#event-category').value=eventCategory;await loadEvents()}else {await loadCourses();loadHomeDiscovery()}dashboard()}catch(x){formError(f,x.message)}finally{pendingForm=false;closers.forEach(x=>x.disabled=false)}
}
$('#course-form').onsubmit=e=>submitForm(e,false);$('#event-form').onsubmit=e=>submitForm(e,true);$('#threshold').onchange=loadMatches;
function confirmAction(title,description){return new Promise(resolve=>{
 const dlg=document.createElement('dialog');dlg.className='confirm-dialog';dlg.innerHTML=`<h2></h2><p></p><div class="confirm-actions"><button type="button" class="cancel-confirm">保留课程</button><button type="button" class="primary approve-confirm">确认删除</button></div>`;dlg.querySelector('h2').textContent=title;dlg.querySelector('p').textContent=description;dlg.setAttribute('aria-label',title);document.body.append(dlg);let done=false;function end(v){if(done)return;done=true;dlg.close();dlg.remove();resolve(v)}dlg.querySelector('.cancel-confirm').onclick=()=>end(false);dlg.querySelector('.approve-confirm').onclick=()=>end(true);dlg.addEventListener('cancel',e=>{e.preventDefault();end(false)});dlg.showModal();dlg.querySelector('.cancel-confirm').focus();
 })}
// 精确说明排序和每周口径，避免用户把每周累计时长理解为单次时段。
$('#matches .heading p').textContent='按每周累计共同空闲时长筛选，再按时间与兴趣加权后的综合分排序。';$('#matches .filter').firstChild.textContent='每周最低共同空闲';$('#toast').setAttribute('role','status');$('#toast').setAttribute('aria-live','polite');function paintIdentity(user){if(!user)return;displayName=user.nickname||user.name;$('.profile b').textContent=displayName;$('#profile-role').textContent=user.role+' · '+user.account;for(const target of [$('.profile i'),$('.header-avatar')]){target.textContent=displayName[0];if(user.avatar_url?.startsWith('/api/avatars/')){const image=document.createElement('img');image.src=user.avatar_url;image.alt=displayName+'的头像';image.onerror=()=>target.textContent=displayName[0];target.replaceChildren(image)}}if(currentView==='overview')$('#page-title').textContent='你好，'+displayName+' ☀'}
window.CampusMain={view,setUser(user){const next=user?.id??null;if(UID===next){paintIdentity(user);return}mainEpoch++;Object.keys(revisions).forEach(k=>revisions[k]++);close(true);UID=next;displayName=user?.nickname||user?.name||'';eventCategory='';$('#event-category').value='';$('#home-people').innerHTML='';$('#home-events').innerHTML='';$('#course-list').innerHTML='';$('#match-list').innerHTML='';$('#event-list').innerHTML='';if(user){paintIdentity(user);view('overview')}},refreshEvents(){if(!UID)return;loadHomeDiscovery();dashboard();if(currentView==='events')loadEvents()}};
