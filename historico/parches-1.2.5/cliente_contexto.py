
from pathlib import Path
def rd(p): return Path(p).read_text(encoding='utf8')
def wr(p,s): Path(p).write_text(s,encoding='utf8')
def rep(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
p='movil/movil.js'
s=rd(p)
s=rep(s,'let heard = "", voiceMode = "count";','let heard = "", voiceMode = "count", familyScope = null;')
s=rep(s,'try { return await voiceNav(spoken); }','try { return await voiceNav(spoken, texts[0]); }')
s=rep(s,'  const list=ns.candidate ? btn("voiceConfirm","Confirmar "+ns.candidate.code,"check","primary") :','  const list=ns.candidate ? btn("voiceConfirm","Confirmar "+ns.candidate.code+(ns.quantity==null?"":" · "+ns.quantity+" piezas"),"check","primary") :')
a=s.index('async function voicePick');b=s.index('async function voiceNav',a)
s=s[:a]+'''async function voicePick(i) {
  if (!navState || !Number.isInteger(i) || !navState.rows[i-1]) return say("Esa opción no existe.");
  navState.candidate=navState.rows[i-1];
  const x=navState.candidate, q=navState.quantity;
  paintVoice();
  return say((q==null?"":q+" piezas de ")+x.code+(x.description?" · "+x.description:"")+". Confirma o cancela.");
}
async function voiceConfirm() {
  const ns=navState, x=ns?.candidate;
  if (!x) return say("Primero elige un resultado.");
  const mine=++navEpoch, identity=key();
  const state=await rpc("state");
  if (mine!==navEpoch || navState!==ns || identity!==key()) return;
  if (ns.revision!==state.project.revision) {
    navState=null; familyScope=null; clearOptions(); restoreDraft(); return say("Cambió el catálogo. Busca otra vez.");
  }
  const expected=ns.quantity ?? null;
  const ready=await rpc("read",expected===null?{photo:[x.code],zone}:{texts:[String(expected)],awaiting:x.code,zone});
  if (mine!==navEpoch || navState!==ns || identity!==key()) return;
  if (ready.code!==x.code || ready.quantity!==expected || ready.revision!==ns.revision)
    throw Error("Cambió la selección. Busca otra vez.");
  navState=null; pending=ready;
  clearOptions();
  if (expected!==null) {
    if (ready.prior!=null) {
      options(btn("sum","Sumar","plus","primary")+btn("correct","Corregir")+btn("no","Cancelar"));
      return say(x.code+": "+expected+" piezas. Ya hay "+ready.prior+". ¿Sumar o corregir?");
    }
    options(btn("yes","Guardar "+expected+" piezas","check","primary")+btn("no","Cancelar"));
    return say(x.code+": "+expected+" piezas. Pulsa Guardar para registrar.");
  }
  restoreDraft();
  return say(x.code+". ¿Cantidad?");
}
'''+s[b:]
s=rep(s,'async function voiceNav(op) {','async function voiceNav(op, raw = op) {')
s=rep(s,'  if (op==="confirmar") return voiceConfirm();','  if (op==="quitar filtro" || op==="todas las familias") { familyScope=null; navState=null; clearOptions(); restoreDraft(); return say("Sin filtro de familia."); }\n  if (op==="confirmar") return voiceConfirm();')
s=rep(s,'try { await voiceNav("buscar "+normalized(value)); }','try { await voiceNav("buscar "+normalized(value), "buscar "+value); }')
a=s.index('  const q=/^(?:buscar|busca|selecciona)');b=s.index('\n}\nasync function processInput',a)
s=s[:a]+'''  const identity=key();
  const state=await rpc("state");
  const scope=familyScope?.key===identity && familyScope?.revision===state.project.revision && Date.now()-familyScope.at<1800000 ? familyScope.family : "";
  const request=String(raw||"").trim();
  const result=await rpc("find",{key:request.slice(0,160),voice:true,family:scope,revision:state.project.revision});
  if (epoch!==navEpoch || key()!==identity || view!=="count") return;
  if (!result.context) return say("Esta computadora necesita el servidor nuevo para buscar con contexto.");
  familyScope=result.family?{key:identity,revision:result.revision,family:result.family,at:Date.now()}:null;
  navState={rows:result.matches.slice(0,5),revision:result.revision,quantity:result.quantity};
  const group=result.family==="bateria"?"Baterías y acumuladores. ":"";
  if (!navState.rows.length) { paintVoice(); return say(group+"Sin coincidencias. Prueba otra palabra o di Quitar filtro."); }
  if (result.total===1) return voicePick(1);
  paintVoice();
  return say(group+result.total+" coincidencias. "+navState.rows.map((x,i)=>(i+1)+": "+(x.description||x.code)).join(". ")+". Di Elegir y el número, o refina la búsqueda.");
'''+s[b:]
s=s.replace('IP de Tailscale de la PC<input name="ip" placeholder="100.x.x.x" required inputmode="decimal"','Dirección privada de la PC<input name="ip" placeholder="100.x.x.x o 100.x.x.x:18919" required inputmode="text"')
wr(p,s)
p='android/app/src/main/java/mx/conde/nucleo/ConteoNativo.java'
s=rd(p)
s=rep(s,'  JSONArray catalogMatches;','  JSONArray catalogMatches;\n  Integer proposedQuantity;\n  String familyKey="", familyScope="", familyRevision="", proposalRevision="";\n  long familyAt;')
s=rep(s,'    if (!catalogVoice(raw)) reply("Orden no reconocida. No registré nada.");','''    if (cmd.equals("quitar filtro") || cmd.equals("todas las familias")) {
      familyKey=""; clear(); reply("Sin filtro de familia."); return;
    }
    if (cmd.matches("confirmar|confirma|elige .*|elegir .*|cancelar|cancela") && catalogVoice(raw)) return;
    contextualCatalog(raw);''')
needle='  private void searchCatalog(String key) {'
assert needle in s
s=s.replace(needle,'''  private void contextualCatalog(String key) {
    if (key.isEmpty() || key.length()>160) {reply("Di un código o una descripción breve.");return;}
    String identity=p+"|"+peer, revision=state.optJSONObject("project").optString("revision");
    String scope=identity.equals(familyKey)&&revision.equals(familyRevision)&&System.currentTimeMillis()-familyAt<1800000 ? familyScope:"";
    clear();
    run(obj("op","find","key",key,"voice",true,"family",scope,"revision",revision), answer -> {
      if (!answer.optBoolean("context")) {reply("Actualiza el servidor de la PC para buscar con contexto.");return;}
      familyKey=identity;
      familyRevision=answer.optString("revision"); familyScope=answer.optString("family"); familyAt=System.currentTimeMillis();
      proposalRevision=familyRevision;
      proposedQuantity=answer.isNull("quantity")?null:answer.optInt("quantity");
      JSONArray found=answer.optJSONArray("matches");
      if (found==null || found.length()==0) {reply("Sin coincidencias. Prueba otra palabra o di Quitar filtro.");return;}
      catalogMatches=found;
      if(answer.optInt("total")==1){ chooseCatalog(0);return;}
      int limit=Math.min(5,found.length());
      StringBuilder say=new StringBuilder(familyScope.equals("bateria")?"Baterías y acumuladores. ":"");
      say.append(answer.optInt("total")).append(" coincidencias.");
      for(int i=0;i<limit;i++){
        JSONObject x=found.optJSONObject(i); if(x==null)continue;
        final int at=i;String label=x.optString("description");
        if(i<3) say.append(" Opción ").append(i+1).append(": ").append(label.isEmpty()?x.optString("code"):label).append(".");
        button(choices, (i+1)+". "+x.optString("code")+" · "+label,false,()->chooseCatalog(at));
      }
      button(choices,"Cancelar consulta",false,()->{clear();reply("Consulta cancelada.");});
      reply(say+" Di Elegir y el número, o refina la búsqueda.");
    });
  }

'''+needle)
s=rep(s,'    clear();\n    run(obj("op", "find", "key", key), answer -> {','    clear();\n    proposedQuantity=null; proposalRevision="";\n    run(obj("op", "find", "key", key), answer -> {')
s=rep(s,'    reply(catalogProposal.optString("code") + " · " + catalogProposal.optString("description")','    reply((proposedQuantity==null?"":proposedQuantity+" piezas de ")+catalogProposal.optString("code") + " · " + catalogProposal.optString("description")')
a=s.index('    clear();\n    String location = zone.getText()',s.index('  private void acceptCatalog'));b=s.index('\n  void option(',a)
s=s[:a]+'''    final Integer expected=proposedQuantity;
    final String expectedRevision=proposalRevision;
    clear();
    final String location=zone.getText().toString().trim();
    JSONObject request=expected==null?obj("op","read","photo",new JSONArray().put(code),"zone",location,"awaiting",""):
      obj("op","read","texts",new JSONArray().put(expected.toString()),"awaiting",code,"zone",location);
    run(request,result->{
      boolean quantityMatches=expected==null?result.isNull("quantity"):expected==result.optInt("quantity",-1);
      if (!code.equals(result.optString("code")) || !quantityMatches ||
          (!expectedRevision.isEmpty() && !expectedRevision.equals(result.optString("revision")))) {
        reply("Cambió la selección. Busca nuevamente."); return;
      }
      waiting=result;
      if (expected!=null) {
        if (result.isNull("prior")) { option("Guardar "+expected+" piezas","si"); option("Cancelar","no"); }
        else {option("Sumar","sumar");option("Corregir","corregir");option("Cancelar","no");}
        reply(code+" · "+expected+" piezas. Confirma en pantalla para guardar.");
      } else { option("Cambiar código","no"); reply(code+". ¿Cantidad? Todavía no se guardó un conteo."); }
    });
  }
'''+s[b:]
s=s.replace('100.x.x.x','100.x.x.x:18919')
wr(p,s)
p='android/app/build.gradle';s=rd(p)
wr(p,s.replace('versionCode 5','versionCode 6').replace('1.2.2-lab','1.2.3-lab'))
