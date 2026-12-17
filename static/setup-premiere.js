'use strict';
(()=>{
 const section=document.querySelector('.setup-premiere');if(!section)return;
 const film=section.querySelector('[data-setup-background]'),toggle=section.querySelector('[data-setup-pause]'),label=toggle.querySelector('[data-setup-play-label]'),dialog=document.querySelector('#setup-film-dialog'),player=dialog.querySelector('[data-setup-player]'),motion=matchMedia('(prefers-reduced-motion: reduce)');
 let userPaused=motion.matches||Boolean(navigator.connection?.saveData),inView=true,request=0;
 film.muted=true;film.defaultMuted=true;
 const slides=[...section.querySelectorAll('[data-setup-slide]')],brandButtons=[...section.querySelectorAll('[data-setup-index]')],rotate=section.querySelector('[data-setup-rotate]'),deck=section.querySelector('.setup-artwork');
 const offers=[...section.querySelectorAll('.setup-offer')];
 let active=0,rotationPaused=motion.matches,rotationTimer,readingOffer=false;
 const delay=Number(deck.dataset.setupInterval)||2000;
 function paintRotation(){slides.forEach((slide,i)=>slide.hidden=i!==active);brandButtons.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===active)));section.style.setProperty('--setup-accent',slides[active].dataset.setupColor);rotate.setAttribute('aria-pressed',String(rotationPaused));rotate.setAttribute('aria-label',rotationPaused?'Reanudar carrusel de setups':'Pausar carrusel de setups');rotate.textContent=rotationPaused?'▷':'Ⅱ';const count=section.querySelector('.setup-slide-count');if(count)count.textContent=String(active+1).padStart(2,'0')+' / '+String(slides.length).padStart(2,'0')}
 function canRotate(){return !rotationPaused&&!readingOffer&&inView&&!document.hidden&&!dialog.open}
 function scheduleRotation(){clearTimeout(rotationTimer);if(!canRotate())return;rotationTimer=setTimeout(()=>{const next=(active+1)%slides.length,img=slides[next].querySelector('.setup-cutout');if(canRotate()&&img.complete&&img.naturalWidth)showSlide(next,false);else scheduleRotation()},delay)}
 function showSlide(index,manual=true){active=(index+slides.length)%slides.length;if(manual){rotationPaused=true;section.querySelector('[data-setup-slide-status]').textContent=slides[active].getAttribute('aria-label')}paintRotation();scheduleRotation();if(manual)deck.scrollIntoView({block:'center',behavior:motion.matches?'instant':'smooth'})}
 for(const offer of offers){
   const syncReading=()=>{readingOffer=offer.matches(':hover, :focus-within');scheduleRotation()};
   for(const event of ['pointerenter','pointerleave','focusin','focusout'])offer.addEventListener(event,()=>requestAnimationFrame(syncReading));
 }
 brandButtons.forEach((b,i)=>b.addEventListener('click',()=>showSlide(i)));
 section.querySelector('[data-setup-prev]')?.addEventListener('click',()=>showSlide(active-1));section.querySelector('[data-setup-next]')?.addEventListener('click',()=>showSlide(active+1));
 rotate.addEventListener('click',()=>{rotationPaused=!rotationPaused;paintRotation();scheduleRotation()});
 section.querySelector('.setup-floating-controls')?.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible')){rotationPaused=true;paintRotation();scheduleRotation()}});
 brandButtons.forEach((b,i)=>b.addEventListener('keydown',e=>{let next=i;if(e.key==='ArrowRight')next=(i+1)%slides.length;else if(e.key==='ArrowLeft')next=(i-1+slides.length)%slides.length;else if(e.key==='Home')next=0;else if(e.key==='End')next=slides.length-1;else return;e.preventDefault();showSlide(next);brandButtons[next].focus()}));
 let startX=0;deck.addEventListener('touchstart',e=>{startX=e.changedTouches[0].clientX},{passive:true});deck.addEventListener('touchend',e=>{const diff=e.changedTouches[0].clientX-startX;if(Math.abs(diff)>60)showSlide(active+(diff<0?1:-1))},{passive:true});
 slides.forEach(slide=>{const img=slide.querySelector('.setup-cutout');if(img.decode)img.decode().catch(()=>{})});paintRotation();

 function paint(){section.classList.toggle('is-paused',userPaused);toggle.setAttribute('aria-pressed',String(userPaused));toggle.setAttribute('aria-label',userPaused?'Reproducir animación de fondo':'Pausar animación de fondo');toggle.querySelector('span').textContent=userPaused?'▷':'Ⅱ';label.textContent=userPaused?'Reproducir fondo':'Pausar fondo'}
 async function sync(){scheduleRotation();const current=++request;paint();if(userPaused||!inView||document.hidden||dialog.open){film.pause();return}try{await film.play()}catch(error){if(current===request&&error.name!=='AbortError'){userPaused=true;paint()}}}
 toggle.addEventListener('click',()=>{userPaused=!userPaused;sync()});
 section.querySelector('[data-setup-watch]')?.addEventListener('click',()=>{dialog.showModal();sync();player.currentTime=0;player.play().catch(()=>{})});
 dialog.querySelector('[data-setup-close]').addEventListener('click',()=>dialog.close());
 dialog.addEventListener('close',()=>{player.pause();sync()});
 dialog.addEventListener('click',e=>{if(e.target!==dialog)return;const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dialog.close()});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)player.pause();sync()});
 motion.addEventListener('change',()=>{if(motion.matches){userPaused=true;rotationPaused=true;paintRotation()}sync()});
 if('IntersectionObserver'in window)new IntersectionObserver(entries=>{inView=entries[0].isIntersecting;sync()},{threshold:0}).observe(section);
 film.addEventListener('error',()=>{userPaused=true;paint();label.textContent='Video no disponible';toggle.disabled=true});sync();
})();
