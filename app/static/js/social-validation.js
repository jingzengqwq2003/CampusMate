(function(root){
 'use strict';
 const length=s=>Array.from(String(s||'')).length;
 function avatar(file){if(!file||!file.name||!file.size)return file?.name?'头像文件不能为空。':'';if(file.size>2*1024*1024)return '头像不能超过2MB。';if(!/\.(png|jpe?g|gif|webp)$/i.test(file.name)||file.type&&!['image/png','image/jpeg','image/gif','image/webp'].includes(file.type))return '头像仅支持PNG、JPEG、GIF或WebP。';return ''}
 function registration(d){if(!/^[A-Za-z0-9_]{3,20}$/.test(String(d.account||'').trim()))return '账号须为3至20位字母、数字或下划线。';if(length(d.password)<6||length(d.password)>128)return '密码须为6至128位。';if(d.password!==d.confirm_password)return '两次输入的密码不一致。';if(length(String(d.nickname||'').trim())<1||length(String(d.nickname||'').trim())>30)return '昵称须为1至30个字符，不能只输入空格。';return avatar(d.avatar)}
 function profile(d){if(length(String(d.nickname||'').trim())<1||length(String(d.nickname||'').trim())>30)return '昵称须为1至30个字符，不能只输入空格。';return avatar(d.avatar)}
 const api={avatar,registration,profile};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.CampusValidation=api;
})(typeof window!=='undefined'?window:globalThis);
