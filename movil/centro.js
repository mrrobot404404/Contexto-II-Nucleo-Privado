"use strict";
(() => {
const $=sel=>document.querySelector(sel), main=$("#centro"), app=!!window.Nucleo;
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const names={independiente:"Sistema independiente",herramienta:"Inventario en Núcleo",infraestructura:"Infraestructura",proyecto:"Proyecto interno"};
const paths={
 independiente:"Coordina diseño y programación aquí. La operación y los datos pertenecen al sistema externo.",
 herramienta:"Usa el conteo, el catálogo y el Excel dentro de Núcleo.",
 infraestructura:"Prepara trabajo sobre equipos. No activa monitoreo ni mueve archivos.",
 proyecto:"Organiza una meta, su contexto y los pasos que faltan."};
const icons={independiente:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 herramienta:'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7 5l9 5',
 infraestructura:'M3 4h18v6H3z M3 14h18v6H3z M7 7h1 M7 17h1',
 proyecto:'M3 5h7l2 3h9v12H3z'};
const btn=(a,label,id="",cls="")=>'<button type="button" class="'+cls+'" data-c="'+a+'" data-id="'+esc(id)+'">'+esc(label)+'</button>';
const back=()=>btn("home","‹  Mis proyectos","","back");
const neat=t=>t.trim().replace(/\s+/g," ");
let offset=0, q="", peer="", remote=false, instanceId="",page="home",current=null,draft=null,locked=false, inbox=[];
let toastTimer;
function toast(t){const x=$("#toast"); x.hidden=false;x.textContent=t;clearTimeout(toastTimer);toastTimer=setTimeout(()=>x.hidden=true,4400);}
async function call(op,data={}){
 const body={op,p:current?.project.id||"inventario-2026",remote,...data};
 if(instanceId)body.instanceId=instanceId;
 return window.mesaSend(body);
}
function launch(view,id=""){
 sessionStorage.setItem("nucleo.ir",JSON.stringify({view,id,peer}));
 location.href="/movil/inicio.html";
}
function show(html,state){page=state; main.innerHTML=html;window.scrollTo(0,0);}
function tile(x){
 return '<button class="space" data-c="open" data-id="'+esc(x.id)+'"><span class="symbol"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[x.destino]+'"/></svg></span><span><small>'+names[x.destino]+'</small><strong>'+esc(x.title)+'</strong></span><span class="chev">›</span></button>';
}
async function home(){
 current=null;
 const list=await call("centro",{q,offset});instanceId=list.instanceId;
 show('<section class="hero"><span class="kicker">Espacio de trabajo</span><h1>¿Qué vamos a resolver?</h1><p>Empieza con una idea o continúa un proyecto.</p><div class="action">'+btn("new","＋ Nuevo proyecto","","primary")+btn("link","Conectar")+'</div><div class="orbit" aria-hidden="true"><i></i><i></i><i></i></div></section>'+
 '<div class="between"><h2>Mis proyectos</h2><small>'+ (remote?"En el servidor":app?"En el teléfono":"En esta PC")+'</small></div>'+
 '<form id="find" class="action"><input id="query" placeholder="Buscar proyecto" aria-label="Buscar proyecto" maxlength="90" value="'+esc(q)+'"><button>Buscar</button></form>'+
 '<div class="spaces">'+(list.rows.map(tile).join("")||'<p>Sin coincidencias.</p>')+'</div><div class="action">'+(q?btn("reset","Ver todos"):"")+(offset?btn("prev","Anterior"):"")+(list.more?btn("next","Siguiente"):"")+'</div>'+
 (app?btn("freepad","Abrir Freepad · Voz en el teléfono","","ghost"):"")+
 '<p class="sub">Elige un proyecto para consultar su avance, sus notas y el siguiente paso.</p>',"home");
}
function create(){
 show(back()+'<section class="card stack"><span class="kicker">Nuevo proyecto</span><h1>Cuéntame tu idea</h1><form id="propose" class="form"><label>¿Qué necesitas conseguir?<textarea id="idea" maxlength="800" rows="4" required placeholder="Por ejemplo, organizar los respaldos de la bodega"></textarea></label>'+(app?btn("dictate","Dictar idea"):"")+'<button class="primary">Organizar idea</button></form><small>La clasificación inicial utiliza reglas locales. Puedes ajustarla antes de crear el proyecto.</small></section><section id="proposal"></section>',"new");
}
async function suggest(idea,kind){
 const proposal=await call("orientar",{idea});
 draft={idea,p:crypto.randomUUID()};
 $("#proposal").innerHTML='<form class="card form" id="save"><label>Nombre<input required maxlength="100" id="title" value="'+esc(proposal.title)+'"></label><label>Dónde vivirá<select id="dest">'+Object.keys(names).map(k=>'<option value="'+k+'" '+(k===proposal.destino?"selected":"")+'>'+names[k]+'</option>').join("")+'</select></label><p id="path" class="sub">'+paths[proposal.destino]+'</p><label>Un paso por línea<textarea id="steps" rows="6" maxlength="3000">'+esc(proposal.steps.join("\n"))+'</textarea></label><button class="primary">Crear proyecto</button></form>';
 $("#proposal").scrollIntoView({block:"nearest"});
 $("#dest").onchange=()=>{$("#path").textContent=paths[$("#dest").value];$("#steps").value="";$("#steps").placeholder="Escribe los pasos para este tipo de proyecto";};
}
function detail(d,keep=false){
 const pos=window.scrollY;
 current=d;
 const p=d.project, inv=p.kind==="inventario", next=p.steps.find(i=>!i.done), n=p.steps.filter(i=>i.done).length;
 const plan=p.steps.map((x,i)=>'<button type="button" class="task '+(x.done?"done":"")+'" data-c="step" data-id="'+i+'" aria-pressed="'+x.done+'"><span>'+(x.done?"✓":"○")+'</span>'+esc(x.text)+'</button>').join("");
 show(back()+'<section class="hero detail"><span class="kicker">'+names[d.destino]+'</span><h1>'+esc(p.title)+'</h1><p>'+esc(p.idea)+'</p><small>'+esc(paths[d.destino])+'</small></section>'+
 (inv?'<div class="action">'+btn("count","Abrir inventario",p.id,"primary")+btn("project","Preparar catálogo",p.id)+'</div>'+btn("count","Practicar sin afectar el conteo","ensayo"):"")+
 '<section class="card stack"><span class="kicker">Siguiente paso</span><strong>'+esc(next?next.text:p.steps.length?"Plan completado":"Añade tu primer paso.")+'</strong><div class="action">'+btn("help","Preparar contexto","","primary")+(d.erp?btn("evidence","Evidencia ERP"):"")+'</div><div id="context" class="stack"></div><div id="evidence" class="stack"></div></section>'+
 '<section class="card stack"><div class="between"><h2>Plan de trabajo</h2><small>'+n+' de '+p.steps.length+'</small></div><progress value="'+n+'" max="'+(p.steps.length||1)+'"></progress>'+plan+
 '<form id="step" class="form"><input id="add" placeholder="Añadir un paso" aria-label="Añadir un paso" maxlength="400" required><button>Agregar paso</button></form></section>'+
 '<section class="card stack"><h2>Continuidad</h2><form id="note" class="form"><textarea id="memo" maxlength="600" rows="3" required placeholder="Anota una decisión, una evidencia o lo que falta."></textarea><button>Guardar nota</button></form><small>Últimas cinco notas del proyecto</small>'+d.notes.map(x=>'<div class="memo"><small>'+esc(x.fecha)+'</small><p>'+esc(x.texto)+'</p></div>').join("")+'</section>',"detail");
 if(keep) window.scrollTo(0,pos);
}
function help(){
 $("#context").innerHTML='<form class="form" id="ask"><label>¿Qué quieres resolver ahora?<input maxlength="320" id="focus" placeholder="Ej. revisar pagos a proveedores"></label><button>Ver lo que recibirá la IA</button></form><section id="brief" class="stack"></section>';
 $("#focus").focus();
}
let focus="";
async function brief(){
 focus=neat($("#focus").value);
 const x=await call("contexto",{focus});
 const text=[x.title,x.idea,x.ultima_nota?"Última nota · "+x.ultima_nota:"",...x.steps.map(t=>"• "+t),x.ajuste].filter(Boolean).join("\n");
 $("#brief").innerHTML='<small>Solo este proyecto · hasta tres pasos pendientes y la última nota. Sin expedientes ni archivos.</small><textarea readonly id="packet" rows="8"></textarea>'+btn("copy","Copiar contexto")+
 (app&&!remote?'<small>Para usar un modelo de la PC, abre Conectar y vincula una sesión de Proyectos.</small>':btn("ai","Proponer pasos con IA local","","primary"))+'<div class="stack" id="answers"></div>';
 $("#packet").value=text;
 $("#focus").oninput=()=>{$("#brief").innerHTML=""};
}
async function advise(model){
 $("#answers").textContent="Consultando el modelo local…";
 try{
 const res=await call("suggest",{acotado:true,change:focus,model});
 if(res.models){$("#answers").innerHTML='<small>Elige el modelo instalado</small>'+res.models.map(t=>btn("model",t,t)).join("");return}
 inbox=res.steps;
 $("#answers").innerHTML='<small>Propuesta de '+esc(res.model)+' · toca para incorporar</small>'+inbox.map((t,i)=>btn("accept","＋ "+t,i,"task")).join("");
 }catch(e){$("#answers").textContent=e.message;}
}
async function refs(){
 const res=await call("evidenciaERP");
 $("#evidence").innerHTML=res.refs.length?'<small>Referencias de GitHub · '+res.refs.length+' cambios. El listado no certifica su cierre.</small>'+res.refs.map(x=>'<div class="memo"><small>'+esc(x.fecha)+' · '+esc(x.sha.slice(0,7))+'</small><p>'+esc(x.resumen)+'</p>'+btn("ref","Copiar enlace",x.url,"back")+'</div>').join(""):'<p>Las referencias del ERP están en la computadora. Vincula Proyectos para consultarlas.</p>';
}
async function clip(text){
 try {await navigator.clipboard.writeText(text);toast("Copiado.");}catch{const area=document.createElement("textarea");area.value=text;main.prepend(area);area.select();toast("Texto seleccionado para copiar.");}
}
async function act(a,id){
 switch(a){
 case "home":return home();
 case "new":return create();
 case "link":return launch("link");
 case "freepad":return window.mesaSend({op:"other",which:"freepad"});
 case "count":case "project":return launch(a,id);
 case "open":return detail(await call("ficha",{p:id}));
 case "help":return help();
 case "evidence":return refs();
 case "ref":return clip(id);
 case "copy":return clip($("#packet").value);
 case "ai":case "model":return advise(id||undefined);
 case "accept":return detail(await call("pasoCentro",{rev:current.rev,texto:inbox[+id]}),true);
 case "step":return detail(await call("pasoCentro",{rev:current.rev,index:+id,done:!current.project.steps[+id].done}),true);
 case "dictate":{const heard=await window.mesaSend({op:"listen"}); if(heard.texts?.length)$("#idea").value=heard.texts[0];else toast("No se escuchó la idea.");return;}
 case "next":offset+=12;return home();
 case "prev":offset=Math.max(0,offset-12);return home();
 case "reset":offset=0;q="";return home();
 case "retry":return start();
 }}
async function submit(form){
 switch(form.id){
 case "find": q=neat($("#query").value);offset=0;return home();
 case "propose":return suggest(neat($("#idea").value));
 case "save":{
 if(neat($("#idea").value)!==draft.idea)throw Error("Vuelve a organizar la idea que editaste.");
 const steps=$("#steps").value.split("\n").map(neat).filter(Boolean);
 const d=await call("altaCentro",{...draft,title:neat($("#title").value),destino:$("#dest").value,steps});
 offset=0;q="";return detail(d);}
 case "step":return detail(await call("pasoCentro",{rev:current.rev,texto:neat($("#add").value)}),true);
 case "note":return detail(await call("notaCentro",{id:crypto.randomUUID(),texto:neat($("#memo").value)}),true);
 case "ask":return brief();
 }}
async function run(fn){if(locked)return;locked=true;main.setAttribute("aria-busy","true");try{await fn();}catch(e){toast(e.message);}finally{locked=false;main.removeAttribute("aria-busy");}}
document.addEventListener("click",ev=>{const x=ev.target.closest("[data-c]");if(x)run(()=>act(x.dataset.c,x.dataset.id));});
document.addEventListener("submit",ev=>{ev.preventDefault();run(()=>submit(ev.target));});
window.atrasNucleo=()=>{if(page==="home")return false;run(home);return true;};
async function start(){
 try{
  if(app){
   const link=await window.mesaSend({op:"linkInfo"});
   if(link.peer&&!link.workspace)return launch("count",link.p);
   remote=!!link.peer;peer=link.peer;instanceId=link.instanceId;
  }
  $("#where").textContent=remote?"Servidor":app?"Este teléfono":"Esta PC";
  await home();
 } catch(e){show('<section class="card stack"><h2>No se pudo abrir el espacio</h2><p>'+esc(e.message)+'</p>'+btn("retry","Reintentar")+btn("link","Revisar conexión")+'</section>',"error");}
}
run(start);
})();

