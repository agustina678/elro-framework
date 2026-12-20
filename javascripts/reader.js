const video=document.querySelector('video');
if(video){
 const play=document.querySelector('#play'),seek=document.querySelector('#time');
 function loadFilm(){if(!video.src)video.src=video.dataset.src}
 function run(){loadFilm();video.play().catch(()=>play.textContent='Play')}
 play.onclick=()=>video.paused?run():video.pause();
 video.onclick=play.onclick;
 video.onplaying=()=>play.textContent='Pause';
 video.onpause=()=>play.textContent='Play';
 const chapters=[...document.querySelectorAll('[data-at]')];
 const film=video.parentElement,expand=document.querySelector('#expand');
 function jump(time){
   // Keep the chapter heading visible below the sticky navigation.
   const bounds=film.getBoundingClientRect();
   const top=document.querySelector('header').getBoundingClientRect().bottom+8;
   if(!film.classList.contains('expanded') && (bounds.top<top || bounds.bottom>innerHeight)){
     window.scrollBy(0,bounds.top-top);
   }
   loadFilm();
   video.currentTime=time;
   run();
 }
 chapters.forEach(b=>b.onclick=()=>jump(+b.dataset.at));
 video.ontimeupdate=()=>{
   seek.value=video.currentTime;
   const current=chapters.filter(b=>+b.dataset.at<=video.currentTime).pop();
   chapters.forEach(b=>b.setAttribute('aria-current',b===current?'time':'false'));
 };
 seek.oninput=()=>{loadFilm();video.currentTime=+seek.value};
 document.querySelector('#restart').onclick=()=>{loadFilm();video.currentTime=0;run()};
 function showExpanded(){
   expand.textContent=film.classList.contains('expanded')?'Exit full screen':'Full screen';
 }
 expand.onclick=()=>{
   film.classList.toggle('expanded');
   showExpanded();
 };
 document.addEventListener('keydown',e=>{
   if(e.key==='Escape'){film.classList.remove('expanded');showExpanded()}
 });
 function openChapter(){
   const from={'#ocean':11.9,'#demo':22,'#hotspots':26.3,'#attribution':30.8}[location.hash];
   if(from!==undefined) {
     jump(from);
     return true;
   }
   return false;
 }
 window.addEventListener('hashchange',openChapter);
 window.addEventListener('load',()=>{
   if(!openChapter()&&!matchMedia('(prefers-reduced-motion: reduce)').matches)run();
 });
}
const viewer=document.querySelector('#viewer'),picture=viewer.querySelector('img');
document.querySelectorAll('.enlarge').forEach(button=>button.onclick=()=>{
 const src=button.querySelector('img');
 picture.src=src.src;picture.alt=src.alt;picture.classList.remove('magnify');
 document.querySelector('#zoom').textContent='Zoom in';
 viewer.showModal();
});
document.querySelector('#close').onclick=()=>viewer.close();
picture.onclick=document.querySelector('#zoom').onclick=()=>{
 const large=picture.classList.toggle('magnify');
 document.querySelector('#zoom').textContent=large?'Fit figure':'Zoom in';
};
