/* Motor común de los tutoriales. Necesita GSAP (cargado antes).

   Un caso llama a  iniciar(escenas)  con una lista de objetos:
     { eyebrow, title, lead, where, build(tl) }
   «build» crea las piezas con box()/path() y las anima en la línea de tiempo tl.
   Coordenadas del escenario: 1000 × 560; debajo de la cabecera queda libre de
   y = 140 a y = 530. */

const ANCHO=1000, ALTO=560;
const NS='http://www.w3.org/2000/svg';
/* [color fuerte, color suave] */
const COLORES={a:['#0E8C7F','#DDF2EF'],b:['#C77A0A','#FBEBD2'],c:['#7B4CC9','#ECE3FA'],d:['#C23E64','#F9E0E7'],
  e:['#2F5BD3','#E0E8FB'],f:['#3E8E41','#E3F2E3'],g:['#56657A','#E6EAF0']};
const fmt=(v,dec)=>v.toFixed(dec).replace('.',',');
const draw={strokeDashoffset:0,duration:.45,ease:'power2.inOut'};
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;

document.body.insertAdjacentHTML('afterbegin',`
<div id="viewport"><div id="stage">
  <svg id="links" viewBox="0 0 ${ANCHO} ${ALTO}" aria-hidden="true"></svg>
  <div class="head" aria-live="polite"><div id="eyebrow"></div><h1 id="title"></h1><p id="lead"></p></div>
  <div id="where"></div>
</div></div>
<nav>
  <button id="prev" aria-label="Escena anterior">‹</button>
  <div id="dots"></div>
  <button id="next" aria-label="Escena siguiente">›</button>
</nav>`);

const stage=document.getElementById('stage'), svg=document.getElementById('links'), vp=document.getElementById('viewport');

/* El escenario ocupa todo el ancho, sin pasar de lo que cabe en la pantalla */
function fit(){
  const w=vp.clientWidth; if(!w)return;
  const tope=Math.max(1,(screen.availHeight-300)/ALTO);
  const s=Math.max(.3,Math.min((w-12)/ANCHO,tope));
  vp.style.height=(ALTO*s+10)+'px';
  stage.style.transform=`translate(${(w-ANCHO*s)/2}px,5px) scale(${s})`;
}

/* ---------- Piezas ---------- */
function box(cls,html,x,y,w,h,col,extra){
  const d=document.createElement('div');d.className='n '+cls;d.innerHTML=html||'';
  if(col){d.style.setProperty('--c',COLORES[col][0]);d.style.setProperty('--cs',COLORES[col][1]);}
  stage.appendChild(d);gsap.set(d,Object.assign({x,y,width:w,height:h},extra||{}));return d;
}
/* Línea que se dibuja con tl.to(linea, draw) */
function path(d,col){
  const p=document.createElementNS(NS,'path');p.setAttribute('d',d);p.style.stroke=COLORES[col][0];
  svg.appendChild(p);const L=p.getTotalLength();
  p.style.strokeDasharray=L;p.style.strokeDashoffset=L;
  return p;
}
/* Número que cuenta desde 0 */
function counter(el,to,tl,at,dec=1,dur=.8){
  const o={v:0};tl.to(o,{v:to,duration:dur,ease:'power1.out',onUpdate:()=>el.textContent=fmt(o.v,dec)},at);
}

/* ---------- Navegación ---------- */
let cur=-1, tl=null, scenes=[];

function go(i){
  i=Math.max(0,Math.min(scenes.length-1,i));
  if(tl)tl.kill();
  gsap.killTweensOf(stage.querySelectorAll('.n'));
  stage.querySelectorAll('.n').forEach(n=>n.remove());svg.innerHTML='';
  cur=i;const s=scenes[i];
  const head=['eyebrow','title','lead'].map(id=>document.getElementById(id));
  head[0].textContent=s.eyebrow;head[1].textContent=s.title;head[2].textContent=s.lead;
  document.getElementById('where').textContent=s.where||'';
  [...document.getElementById('dots').children].forEach((d,k)=>d.classList.toggle('on',k===i));
  document.getElementById('prev').disabled=i===0;
  document.getElementById('next').disabled=false;
  tl=gsap.timeline({onComplete:()=>{document.getElementById('next').disabled=i===scenes.length-1;}});
  tl.fromTo(head,{opacity:0,y:8},{opacity:1,y:0,duration:.4,stagger:.06},0);
  s.build(tl);
  if(reduce)tl.progress(1);
}
/* Primer toque: termina la animación en marcha. Segundo: escena siguiente. */
function next(){ if(tl&&tl.progress()<1){tl.progress(1);return;} go(cur+1); }
function prev(){ go(cur-1); }

function iniciar(escenas){
  scenes=escenas;
  const dots=document.getElementById('dots');
  scenes.forEach((s,i)=>{const d=document.createElement('i');d.title=s.title;d.onclick=()=>go(i);dots.appendChild(d);});
  document.getElementById('next').addEventListener('click',next);
  document.getElementById('prev').addEventListener('click',prev);
  addEventListener('keydown',e=>{
    if(e.target.closest('button')&&e.key===' ')return;
    if(e.key==='ArrowRight'||e.key===' '){e.preventDefault();next()}
    if(e.key==='ArrowLeft')prev();
  });
  let sx=0,sy=0;
  vp.addEventListener('pointerdown',e=>{sx=e.clientX;sy=e.clientY});
  vp.addEventListener('pointerup',e=>{
    const dx=e.clientX-sx, dy=e.clientY-sy;
    if(e.target.closest('[data-action="restart"]')){go(0);return;}
    if(Math.abs(dx)>40&&Math.abs(dx)>Math.abs(dy)){dx<0?next():prev();return;}
    if(Math.abs(dx)<10&&Math.abs(dy)<10){const r=stage.getBoundingClientRect();(e.clientX-r.left)<r.width*.2?prev():next();}
  });
  new ResizeObserver(fit).observe(vp);
  fit();
  go(0);
}
