
from pathlib import Path
def load(n): return Path(n).read_text(encoding='utf-8')
def save(n,s): Path(n).write_text(s,encoding='utf-8')
def rep(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
j='movil/movil.js'
s=load(j)
s=rep(s,'let heard = "";','let heard = "", voiceMode = "count";')
s=rep(s,'<span>Iniciar dictado</span><small>ES · MX</small></button>','<span>Dictar conteo</span><small>ES · MX</small></button>\n \${btn("voiceMic", "Navegar por voz", "mic", "ghost")}'.replace('\\$','$'))
s=rep(s,'  live = false;\n  voiceRound++;','  live = false;\n  voiceMode = "count";\n  voiceRound++;')
a=s.index('function micStatus(hint)'); b=s.index('async function toggleMic()',a)
s=s[:a]+'''function micStatus(hint) {
  const mic = $("#speak"), counting = live && voiceMode === "count";
  if (mic) {
    mic.classList.toggle("live", counting);
    mic.innerHTML = icon(counting ? "stop" : "mic") +
      '<span>' + (counting ? "Detener conteo" : "Dictar conteo") + '</span><small>' +
      e(counting ? hint || "Escuchando" : "ES · MX") + '</small>';
  }
  for (const nav of document.querySelectorAll('[data-a="voiceMic"]')) {
    const active = live && voiceMode === "nav";
    nav.classList.toggle("live", active);
    nav.innerHTML = icon(active ? "stop" : "mic") + (active ? "Detener navegación" : "Navegar por voz");
  }
}
'''+s[b:]
s=rep(s,'async function toggleMic() {\n  if (live) {\n    stopVoice();\n    return;\n  }\n  if (processing) return;\n  live = true;','async function toggleMic(mode = "count") {\n  if (live) { stopVoice(); return; }\n  if (processing) return;\n  if (mode === "count" && navState) return say("Confirma o cancela la búsqueda con Navegar por voz.");\n  voiceMode = mode;\n  live = true;')
s=rep(s,'        await processInput(r.texts, r.confidence);','        await routeDictation(mode, r.texts, r.confidence);\n        if (mode === "nav") return;')
s=rep(s,'if (++missed >= 3)', 'if (++missed >= (mode === "nav" ? 1 : 3))')
a=s.index('function activation(text)'); b=s.index('function paintVoice()',a)
s=s[:a]+'''async function routeDictation(mode, texts, confidence) {
  if (mode !== "nav") return processInput(texts, confidence);
  const spoken = normalized(texts?.[0]);
  if (!spoken) return say("No entendí la orden. No registré nada.");
  processing = true;
  try { return await voiceNav(spoken); }
  finally { processing = false; }
}
'''+s[b:]
s=rep(s,'  if (op==="confirmar") return voiceConfirm();','  if (op==="inicio" || op==="ir al inicio") return go("home");\n  if (op==="atras") return backView();\n  if (op==="confirmar") return voiceConfirm();')
s=rep(s,'</button></form>\' + btn("voiceCancel","Cancelar","close"));','</button></form>\' + btn("voiceMic","Navegar por voz","mic","ghost") + btn("voiceCancel","Cancelar","close"));')
s=s.replace('Di tu frase y luego buscar descripción y el producto.','Toca Navegar por voz y di Buscar descripción y el producto.').replace('Di tu frase y elegir, seguido del número.','Toca Navegar por voz y di Elegir, seguido del número.')
a=s.index('    if (!photo) {\n      const intents='); b=s.index('    if (get(key() + ".pending"))',a)
s=s[:a]+'    if (navState) return await say("Primero confirma o cancela la selección con Navegar por voz.");\n'+s[b:]
s=rep(s,'<label>Frase para órdenes de voz<input id="activation" maxlength="48" placeholder="Sin configurar"></label><p class="sub">Di tu frase al inicio y luego buscar descripción, elegir, confirmar o cancelar.</p>','<p class="sub">Usa Navegar por voz para buscar, elegir, confirmar o cancelar. Usa Dictar conteo para cantidades.</p>')
a=s.index('  $("#activation").value ='); b=s.index('  for (const k of ["confirm"',a)
s=s[:a]+'  if (app) dialog.querySelector(".body")?.insertAdjacentHTML("afterbegin", btn("voiceConfig", "Configurar reconocimiento", "mic"));\n'+s[b:]
# Preserve the recognition settings button inside the options template directly.
s=rep(s,'<p class="sub">Usa Navegar por voz para buscar, elegir, confirmar o cancelar. Usa Dictar conteo para cantidades.</p>', '<p class="sub">Usa Navegar por voz para buscar, elegir, confirmar o cancelar. Usa Dictar conteo para cantidades.</p>\${app ? btn("voiceConfig","Configurar reconocimiento","mic") : ""}'.replace('\\$','$'))
s=s.replace('  if (app) dialog.querySelector(".body")?.insertAdjacentHTML("afterbegin", btn("voiceConfig", "Configurar reconocimiento", "mic"));\n','')
s=rep(s,'    } else if (a === "mic") await toggleMic();','    } else if (a === "mic") await toggleMic("count");\n    else if (a === "voiceMic") await toggleMic("nav");')
s=s.replace('    try { const r=await send({op:"voiceActivation"}); put("activation",r.phrase || ""); } catch {}\n','')
save(j,s)
j='android/app/src/main/java/mx/conde/nucleo/ConteoNativo.java'
s=load(j)
s=rep(s,'  Button mic;','  Button mic, navMic;')
s=rep(s,'  boolean live, busy, counting, home, workspace;','  boolean live, busy, counting, home, workspace, voiceNavigation;')
s=rep(s,'    mic = null;','    mic = null; navMic = null;')
assert s.count('btn("Frase de activación", a::activationConfig);')==2
s='\n'.join(l for l in s.split('\n') if 'btn("Frase de activación", a::activationConfig);' not in l)
a=s.index('          mic =\n              button(');b=s.index('          heard = text(',a)
s=s[:a]+'''          mic = button(panel, "Dictar conteo", true, () -> startDictation(false));
          navMic = button(panel, "Navegar por voz", false, () -> startDictation(true));
'''+s[b:]
s=s.replace('Di el código y la cantidad. También puedes decir Inicio o Atrás.','Di el código y la cantidad con Dictar conteo.')
a=s.index('  static String commandAfterActivation(');b=s.index('  private boolean dispatchNavigation',a)
s=s[:a]+s[b:]
a=s.index('    read(words, photo, confirm, false);'); b=s.index('    String awaiting =',a)
s=s[:a]+'''    if (catalogMatches != null || catalogProposal != null) {
      reply("Confirma o cancela la búsqueda antes de dictar el conteo.");
      return;
    }
'''+s[b:]
s=rep(s,'.compile("(?iu)^[¡¿\\\\s]*(?:busca|buscar|consulta|consultar)(?:\\\\s+(?:en el cat[aá]logo|en cat[aá]logo|el c[oó]digo|c[oó]digo))?\\\\s+(.+?)\\\\s*$")','.compile("(?iu)^[¡¿\\\\s]*(?:busca|buscar|consulta|consultar)(?:\\\\s+(?:en el cat[aá]logo|en cat[aá]logo|el c[oó]digo|c[oó]digo|descripci[oó]n))?\\\\s+(.+?)\\\\s*$")')
s=rep(s,'    if (catalogMatches == null && catalogProposal == null) return false;\n    if (raw.matches','    if (raw.matches')
s=rep(s,'    reply(catalogProposal != null ? "Di confirmar o cancelar."\n        : "Di el número de la opción, por ejemplo, elige uno. O di cancelar.");\n    return true;','    return false;')
a=s.index('  void reply(String msg)'); b=s.index('  void listen()',a)
s=s[:a]+'''  void startDictation(boolean navigation) {
    if (live) { detener(); return; }
    if (busy) return;
    if (!navigation && (catalogMatches != null || catalogProposal != null)) {
      reply("Confirma o cancela la búsqueda antes de dictar el conteo.");
      return;
    }
    voiceNavigation = navigation;
    live = true;
    epoch++;
    if (heard != null) heard.setText("Aquí verás lo que entendió el dictado.");
    misses = 0;
    listen();
  }

  void reply(String msg) {
    if (notice != null) notice.setText(msg);
    if (!live) return;
    if (voiceNavigation) {
      live = false;
      voiceNavigation = false;
      epoch++;
      if (mic != null) mic.setText("Dictar conteo");
      if (navMic != null) navMic.setText("Navegar por voz");
      send(obj("op", "speak", "text", msg), (v,e) -> {});
      return;
    }
    int gen = epoch;
    send(obj("op", "speak", "text", msg),
      (v,e) -> a.handler.postDelayed(() -> { if (gen == epoch) listen(); }, 500));
  }

  private void routeNav(String raw) {
    if (dispatchNavigation(raw)) return;
    String cmd = normalizedWord(raw).replaceAll("^[.!?¡¿]+|[.!?¡¿]+$", "").trim();
    if (cmd.equals("abrir buscar") || cmd.equals("buscar")) {
      reply("Toca Navegar por voz y di Buscar seguido de un código o descripción.");
      return;
    }
    if (!catalogVoice(raw)) reply("Orden no reconocida. No registré nada.");
  }

'''+s[b:]
s=rep(s,'    mic.setText("Detener dictado");','    if (voiceNavigation) navMic.setText("Detener navegación");\n    else mic.setText("Detener conteo");')
s=rep(s,'            if (++misses >= 3) {','            if (++misses >= (voiceNavigation ? 1 : 3)) {')
s=rep(s,'          read(texts, null, answer.optDouble("confidence", -1) < .72, true);','          if (voiceNavigation) routeNav(raw);\n          else read(texts, null, answer.optDouble("confidence", -1) < .72);')
s=rep(s,'    if (mic != null) mic.setText("Iniciar dictado");','    voiceNavigation = false;\n    if (mic != null) mic.setText("Dictar conteo");\n    if (navMic != null) navMic.setText("Navegar por voz");')
save(j,s)
j='android/app/build.gradle'
s=load(j).replace('versionCode 4','versionCode 5').replace('1.2.1-lab','1.2.2-lab')
save(j,s)
