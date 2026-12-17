// User-controlled editorial rail: no fabricated popularity or automatic movement.
(()=>{
 const root=document.querySelector('.radar-section');
 if(!root)return;
 const tabs=[...root.querySelectorAll('[data-radar-tab]')];
 const panels=[...root.querySelectorAll('.radar-track')];
 const previous=root.querySelector('[data-radar-scroll="-1"]');
 const next=root.querySelector('[data-radar-scroll="1"]');
 const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)').matches;
 function current(){return panels.find(panel=>!panel.hidden)}
 function updateArrows(){const panel=current();if(!panel)return;previous.disabled=panel.scrollLeft<=2;next.disabled=panel.scrollLeft+panel.clientWidth>=panel.scrollWidth-3}
 function choose(tab){tabs.forEach(button=>{const selected=button===tab;button.setAttribute('aria-selected',selected);button.tabIndex=selected?0:-1});panels.forEach(panel=>{panel.hidden=panel.id!=='radar-'+tab.dataset.radarTab});current().scrollTo({left:0,behavior:'instant'});updateArrows()}
 tabs.forEach((tab,index)=>{tab.addEventListener('click',()=>choose(tab));tab.addEventListener('keydown',event=>{let i=index;if(event.key==='ArrowRight')i=(index+1)%tabs.length;else if(event.key==='ArrowLeft')i=(index-1+tabs.length)%tabs.length;else if(event.key==='Home')i=0;else if(event.key==='End')i=tabs.length-1;else return;event.preventDefault();choose(tabs[i]);tabs[i].focus()})});
 function move(direction){const panel=current();if(!panel)return;const item=panel.querySelector('.radar-product');const distance=item?item.getBoundingClientRect().width+parseFloat(getComputedStyle(panel).columnGap):panel.clientWidth;panel.scrollBy({left:direction*distance,behavior:reducedMotion?'instant':'smooth'})}
 previous.addEventListener('click',()=>move(-1));next.addEventListener('click',()=>move(1));
 panels.forEach(panel=>{panel.addEventListener('scroll',updateArrows,{passive:true});panel.addEventListener('keydown',event=>{if(event.target!==panel||!['ArrowRight','ArrowLeft'].includes(event.key))return;event.preventDefault();move(event.key==='ArrowRight'?1:-1)})});
 new ResizeObserver(updateArrows).observe(root);updateArrows();
})();
