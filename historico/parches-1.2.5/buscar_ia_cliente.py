
from pathlib import Path
def rd(n):return Path(n).read_text(encoding='utf8')
def wr(n,s):Path(n).write_text(s,encoding='utf8')
def rep(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
n='movil/movil.js';s=rd(n);q=chr(36);t=chr(96)
def tpl(v):return v.replace('QQ',q).replace('BB',t)
s=rep(s,tpl('QQ{btn("voiceMic", "Navegar por voz", "mic", "ghost")}'),tpl('QQ{btn("aiFind", "Buscar con IA", "find", "ghost")}'))
s=rep(s,tpl('QQ{btn("find", "Buscar", "find")}QQ{btn("undo", "Deshacer", "undo")}'),tpl('QQ{btn("undo", "Deshacer", "undo")}'))
s=s.replace('Detener navegación','Detener dictado').replace('Navegar por voz','Hablar con IA')
a=s.index('function paintVoice()');b=s.index('async function voicePick',a)
s=s[:a]+tpl(r'''function paintVoice() {
  if (!navState) { clearOptions(); return; }
  const ns=navState;
  const label=ns.engine==="ollama" ? "Qwen local · en la PC" :
    ns.engine==="catalogo" ? (remote?"Catálogo de la PC · sin intervención del modelo":"Catálogo de este teléfono") :
    (remote?"Consulta el catálogo de la PC":"Conecta tu PC para usar Qwen");
  const list=ns.candidate ? btn("voiceConfirm","Confirmar "+ns.candidate.code+(ns.quantity==null?"":" · "+ns.quantity+" piezas"),"check","primary") :
    ns.rows.map((x,i)=>btn("voicePick",(i+1)+". "+x.code+(x.description?" · "+x.description:""),"box","",i+1)).join("");
  options(BB<div class="stack"><strong>Buscar con IA</strong><small class="sub">QQ{e(label)}</small>
   <form id="voiceFind" class="form"><label>¿Qué buscas?<input name="query" maxlength="160" required placeholder="Ej. baterías de motoneta"></label><button type="submit" class="primary">Consultar</button></form>
   <div class="action">QQ{btn("voiceMic","Hablar con IA","mic","ghost")}QQ{btn("voiceCancel","Cerrar búsqueda","close")}</div>
   <div class="action">QQ{list}</div></div>BB);
  QQ("#voiceFind").onsubmit=async ev=>{
    ev.preventDefault();
    if(processing || live) return;
    const raw=String(new FormData(ev.target).get("query")||"").trim();
    if(!raw) return;
    try {await routeDictation("nav",[raw],null);}
    catch(err){feedback(err.message);}
  };
}
async function openAiSearch() {
  if(pending?.quantity!=null || pending?.undo) return say("Confirma o cancela tu conteo pendiente antes de buscar.");
  if(live) stopVoice();
  navState=navState || {rows:[],revision:D.project.revision};
  paintVoice();
  feedback("Dime qué buscas por código o descripción.");
}
''')+s[b:]
a=s.index('  if (op==="abrir buscar" || op==="") {');b=s.index('  const identity=key();',a)
s=s[:a]+'''  if (op==="abrir buscar" || op==="buscar" || op==="") return openAiSearch();
'''+s[b:]
s=rep(s,'revision:result.revision,quantity:result.quantity};','revision:result.revision,quantity:result.quantity,engine:result.engine};')
s=s.replace('Toca Hablar con IA y di Elegir, seguido del número.','Elige una opción o sigue preguntando.')
s=rep(s,'    else if (a === "voiceMic") await toggleMic("nav");','    else if (a === "voiceMic") await toggleMic("nav");\n    else if (a === "aiFind") await openAiSearch();')
s=s.replace('Usa Hablar con IA para buscar, elegir, confirmar o cancelar.','Abre Buscar con IA y escribe o dicta tu consulta.')
wr(n,s)
n='android/app/src/main/java/mx/conde/nucleo/ConteoNativo.java';s=rd(n)
s=rep(s,'          navMic = button(panel, "Navegar por voz", false, () -> startDictation(true));','          navMic = button(panel, "Buscar con IA", false, this::openAiSearch);')
a=s.index('          btn("Buscar en catálogo", () -> {');b=s.index('          btn(\n              "Leer etiqueta"',a)
s=s[:a]+s[b:]
a=s.index('  private void contextualCatalog(')
s=s[:a]+'''  private void openAiSearch() {
    if (busy) return;
    if (waiting!=null && (!waiting.isNull("quantity")||waiting.has("undo"))) {
      reply("Confirma o cancela tu conteo pendiente antes de buscar.");return;
    }
    if (live) detener();
    EditText text=new EditText(a);
    text.setSingleLine(true);text.setHint("Ej. baterías de motoneta");
    new AlertDialog.Builder(a).setTitle("Buscar con IA")
      .setMessage(peer.isEmpty()?"Catálogo de este teléfono. Conecta tu PC para usar Qwen.":"Escribe o habla. Te mostraré coincidencias para confirmar.")
      .setView(text).setNegativeButton("Cerrar",null)
      .setNeutralButton("Hablar",(dlg,w)->a.handler.post(()->startDictation(true)))
      .setPositiveButton("Consultar",(dlg,w)->routeNav(text.getText().toString().trim()))
      .show();
  }

'''+s[a:]
s=rep(s,'  private void contextualCatalog(String key) {','  private void contextualCatalog(String key) {\n    if (waiting!=null && (!waiting.isNull("quantity")||waiting.has("undo"))) {reply("Confirma o cancela tu conteo pendiente antes de buscar.");return;}')
s=rep(s,'      proposedQuantity=answer.isNull("quantity")?null:answer.optInt("quantity");','      proposedQuantity=answer.isNull("quantity")?null:answer.optInt("quantity");\n      button(choices,answer.optString("engine").equals("ollama")?"Qwen local · nueva consulta":"Catálogo · nueva consulta",false,this::openAiSearch);')
s=rep(s,'    button(choices, "Confirmar código", true, this::acceptCatalog);','    button(choices, "Confirmar código", true, this::acceptCatalog);\n    button(choices, "Seguir hablando con IA", false, this::openAiSearch);')
s=s.replace('navMic.setText("Navegar por voz")','navMic.setText("Buscar con IA")')
s=rep(s,'      reply("Toca Navegar por voz y di Buscar seguido de un código o descripción.");','      reply("Puedes decir o escribir un código o descripción.");')
wr(n,s)
n='android/app/build.gradle';s=rd(n);wr(n,s.replace('versionCode 7','versionCode 8').replace('1.2.4-lab','1.2.5-lab'))
