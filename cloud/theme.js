(()=>{
 const hero=document.querySelector('.hero');
 const stage=document.createElement('div');
 stage.id='stage';
 stage.innerHTML='<div id="art" aria-hidden="true"></div><div id="controls" hidden><button type="button" id="motion">Pause</button><button type="button" id="full">Full screen</button></div>';
 hero.append(stage);
 const source=document.querySelector('.city-cards'),photos=document.querySelector('#hero-photo');
 const page=document.querySelector('.topbar nav');
 let started=false;
 function sync(){
   const current=source.querySelector('[aria-pressed=true]')?.dataset.city||'dallas';
   const view=page.querySelector('[data-view].active')?.dataset.view||'overview';
   document.body.dataset.screen=view;
   if(document.body.dataset.city!==current)document.body.dataset.city=current;
   document.body.removeAttribute('aria-pressed');
   try{sessionStorage.setItem('civic-city',current)}catch{}
   if(view==='overview'&&!started){
     started=true;
     import('./city.js').catch(()=>{stage.hidden=true;photos.style.display='block'});
   }
 }
 const watch=new MutationObserver(sync);
 watch.observe(source,{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
 watch.observe(page,{subtree:true,attributes:true,attributeFilter:['class']});
 let city;
 try{city=sessionStorage.getItem('civic-city')}catch{}
 if(city==='chicago')source.querySelector('[data-city=chicago]')?.click();
 sync();
 for(const link of page.querySelectorAll('[data-view]'))link.addEventListener('click',()=>window.scrollTo(0,0));
})();
