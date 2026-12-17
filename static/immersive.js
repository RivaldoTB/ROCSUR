'use strict';
(()=>{
 const scene=document.querySelector('.immersive');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 if(scene){
  const colors=[...scene.querySelectorAll('[data-rgb-color]')],video=scene.querySelector('video'),toggle=scene.querySelector('.scene-video-toggle');let enabled=false;
  function color(value,persist=false){if(!['cyan','violet','orange','off'].includes(value))value='cyan';scene.dataset.rgb=value;colors.forEach(b=>b.setAttribute('aria-pressed',b.dataset.rgbColor===value));if(persist){try{localStorage.setItem('rocsur-scene-rgb',value)}catch{}}}
  function paintVideo(){const play=enabled&&!reduced.matches&&!document.hidden;scene.classList.toggle('video-playing',play);if(play){video.play().catch(()=>{enabled=false;video.pause();scene.classList.remove('video-playing');toggle.setAttribute('aria-pressed','false');toggle.setAttribute('aria-label','Reproducir fondo animado');notify('No se pudo iniciar el video. Puedes volver a intentarlo.')})}else video.pause();toggle.setAttribute('aria-pressed',enabled);toggle.setAttribute('aria-label',enabled?'Detener fondo animado':'Reproducir fondo animado');toggle.innerHTML=(enabled?'Ⅱ':'▷')+' <span>Fondo animado</span>'}
  try{color(localStorage.getItem('rocsur-scene-rgb'))}catch{color('cyan')}
  colors.forEach(button=>button.addEventListener('click',()=>{enabled=false;paintVideo();color(button.dataset.rgbColor,true)}));
  toggle.addEventListener('click',()=>{if(reduced.matches)return;enabled=!enabled;if(enabled&&!video.getAttribute('src')){video.src=video.dataset.src;video.load()}paintVideo()});
  // Hover pauses slide changes, while the separate video button controls the background.
  const pause=scene.querySelector('[data-campaign-pause]');pause.addEventListener('click',()=>{if(pause.getAttribute('aria-pressed')==='true'){enabled=false;paintVideo()}});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)video.pause();else if(enabled)video.play().catch(()=>{})});
  reduced.addEventListener('change',()=>{if(reduced.matches){enabled=false;paintVideo()}});
  video.addEventListener('error',()=>{enabled=false;paintVideo()});
 }
 const featured=document.querySelector('.cinema-featured');
 if(featured){const nav=document.createElement('div');nav.className='featured-nav';nav.setAttribute('aria-label','Desplazar productos destacados');for(const [direction,label,text] of [[-1,'Destacados anteriores','←'],[1,'Siguientes destacados','→']]){const button=document.createElement('button');button.type='button';button.setAttribute('aria-label',label);button.textContent=text;button.addEventListener('click',()=>{const panel=featured.querySelector('[role=tabpanel]:not([hidden])');panel.scrollBy({left:direction*panel.clientWidth,behavior:reduced.matches?'instant':'smooth'})});nav.append(button)}featured.querySelector('.section-heading').append(nav)}
})();
