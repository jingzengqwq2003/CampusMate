(()=>{
 const picker=document.querySelector('#theme-picker'),sheet=document.querySelector('#theme-stylesheet');
 const images=[...document.querySelectorAll('.brand-mascot img,.hero-nailong,.daily-mascot img,.reference-portrait img,.frog-card img')];
 const original=images.map(i=>({src:i.getAttribute('src'),alt:i.alt}));
 document.querySelector('.brand b').textContent='民大蛙友圈';const footerBrand=document.querySelector('footer b');if(footerBrand)footerBrand.textContent='民大蛙友圈';
 const texts=[];const walk=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 while(walk.nextNode()){const n=walk.currentNode;if(n.parentElement.closest('script,select,.brand b,footer b,#login-view'))continue;if(n.textContent.includes('蛙'))texts.push([n,n.textContent]);}
 const themes={naiwa:{name:'奶蛙',css:'/static/css/style.css'},nailong:{name:'奶龙',css:'/static/css/theme-nailong.css'},green:{name:'绿色',css:'/static/css/theme-green.css'}};
 function apply(key){const theme=themes[key]||themes.naiwa;key=themes[key]?key:'naiwa';sheet.href=theme.css;document.body.dataset.theme=key;picker.value=key;const loginPicker=document.querySelector('#login-theme');if(loginPicker)loginPicker.value=key;
 texts.forEach(([n,t])=>n.textContent=key==='nailong'?t.replaceAll('奶蛙','奶龙').replaceAll('蛙','龙'):key==='green'?t.replaceAll('奶蛙','校园伙伴').replaceAll('蛙','我'):t);
 const badge=document.querySelector('.live,.edition-badge');if(badge)badge.textContent=theme.name+'主题';
 images.forEach((img,i)=>{img.src=key==='nailong'?'/static/images/nailong-campus.png':original[i].src;img.alt=key==='nailong'?'奶龙校园主题形象':original[i].alt;});
 document.title='民大蛙友圈';try{localStorage.setItem('campusmate-theme',key)}catch{}
 }
 let saved='naiwa';try{saved=localStorage.getItem('campusmate-theme')||'naiwa'}catch{}apply(saved);picker.addEventListener('change',()=>apply(picker.value));document.querySelector('#login-theme')?.addEventListener('change',e=>apply(e.target.value));
})();
