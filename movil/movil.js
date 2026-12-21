"use strict";
const $ = (s) => document.querySelector(s);
const e = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const glyph = {
  plus: "M12 5v14M5 12h14",
  home: "M3 10l9-7 9 7v10H3zM9 20v-6h6v6",
  projects: "M3 6q0-2 2-2h5l2 3h7q2 0 2 2v10H3z",
  box: "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M8 4l9 5",
  link: "M3 4h18v13H3zM8 21h8M12 17v4",
  arrow: "M9 5l7 7-7 7",
  back: "M16 5l-7 7 7 7",
  mic: "M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0zM5 10a7 7 0 0 0 14 0M12 17v5M9 22h6",
  stop: "M5 5h14v14H5z",
  send: "M3 4l18 8-18 8 4-8zM7 12h14",
  cam: "M3 7h4l2-3h6l2 3h4v13H3zM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
  excel: "M5 2h10l4 4v16H5zM9 10l6 7M15 10l-6 7",
  file: "M12 15V3m-5 5 5-5 5 5M4 15v5h16v-5",
  spark:
    "M10 3l2.2 6.6L19 12l-6.8 2.4L10 21l-2.2-6.6L1 12l6.8-2.4zM19 2v6m-3-3h6",
  undo: "M8 5l-5 5 5 5M3 10h11a6 6 0 0 1 0 12",
  close: "M6 6l12 12M6 18 18 6",
  find: "M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0M15.5 15.5 22 22",
  check: "M5 12l5 5L20 6",
  tools: "M3 6h18M3 12h18M3 18h18M7 4v4M16 10v4M10 16v4",
};
const icon = (k) =>
  k
    ? `<svg aria-hidden="true" class="icon" viewBox="0 0 24 24"><path d="${glyph[k]}"/></svg>`
    : "";
const btn = (a, label, k, cls = "", id = "") =>
  `<button type="button" data-a="${a}" data-id="${e(id)}" class="${cls}">${icon(k)}${e(label)}</button>`;
const item = (a, text, help, k, id = "") =>
  `<button type="button" class="item" data-a="${a}" data-id="${e(id)}"><span class="tile">${icon(k)}</span><span class="grow">${e(text)}<small>${e(help)}</small></span>${icon("arrow")}</button>`;
const head = (label, sub) =>
  `<div class="stack" style="gap:6px"><span class="kicker">${e(sub)}</span><h1>${e(label)}</h1></div>`;
const day = (v) =>
  v
    ? new Date(v + "T12:00:00").toLocaleDateString("es-MX", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "";
const period = (t) =>
  [day(t.starts), day(t.ends)].filter(Boolean).join(" – ") || "Sin fechas";
const app = !!window.Nucleo,
  send = window.mesaSend,
  dialog = $("dialog"),
  orb = $("#orb"),
  seed = "inventario-2026",
  main = $("#main");
let p = seed,
  D,
  view = "home",
  remote = false,
  workspace = false,
  serverIdeas = false,
  embedded = false,
  peer = "",
  zone = "",
  live = false,
  pending = null,
  voiceRound = 0,
  timer,
  recognition = null,
  processing = false,
  zoneMemo = "",
  savedMessage = "",
  dirtyVoice = false,
  parked = null, activeCount = null, navState = null, navEpoch = 0;
const trail = [], drafts = new Map();
let heard = "", voiceMode = "count";
const familyScopes = new Map();
const familyFor = (identity = key(), revision = D?.project?.revision) => {
  const saved = familyScopes.get(identity);
  if (saved && saved.revision === revision && Date.now()-saved.at < 1800000) return saved;
  if (saved) familyScopes.delete(identity);
  return null;
};
const scopeFor = (identity, revision) => familyFor(identity, revision)?.family || "";
const familyLabel = (family,label) => label || (family === "bateria" ? "Baterías y acumuladores" : family);
const rpc = (op, v = {}) => send({ op, p, ...v, remote });
const key = () => [remote ? peer : "tel", p].join(".");
const get = (k) => localStorage.getItem("nucleo.movil." + k) || "";
const put = (k, v) => localStorage.setItem("nucleo.movil." + k, v);
function msg(s) {
  clearTimeout(timer);
  if (dialog.open) {
    $("#err").textContent = s;
    $("#err").hidden = false;
    return;
  }
  $("#toast").textContent = s;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 4000);
}
let modalBack = null;
function show(title, content, back = null) {
  modalBack = back;
  stopVoice();
  $("#panel").innerHTML =
    `<div class="between"><h2>${e(title)}</h2>${back ? btn("modalBack", "Atrás", null, "ghost") : ""}${btn("close", "Cerrar", "close", "ghost")}</div><div id="err" role="alert" class="warning" hidden></div>${content}`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function nav() {
  $("#where").textContent = remote
    ? workspace
      ? "Servidor"
      : "PC conectada"
    : parked
      ? "Sesión de PC en pausa"
      : app
      ? "Este teléfono"
      : embedded
        ? "Núcleo"
        : "Esta PC";
  $("#nav").innerHTML = [
    ["home", "Inicio", "home"],
    ["projects", "Proyectos de trabajo", "projects"],
    ["count", "Inventario", "box"],
    ["link", "Conectar", "link"],
  ]
    .map(([a, name, k]) =>
      btn(
        a,
        name,
        k,
        view === a || (a === "projects" && view === "project") ? "on" : "",
      ),
    )
    .join("");
}
function listProjects() {
  return `<section class="card list">${D.projects
    .filter((x) => x.id !== "ensayo")
    .map((t) =>
      item(
        "project",
        t.title,
        period(t),
        t.kind === "inventario" ? "box" : "projects",
        t.id,
      ),
    )
    .join("")}</section>`;
}
function home() {
  return `<section class="hero"><span class="kicker">Espacio de trabajo</span><h1>¿Qué vas a organizar?</h1><p>Cuéntame tu idea y armamos los pasos.</p><div class="row">${btn("new", "Nuevo proyecto", "plus", "primary")}${btn("idea", "Dictar idea", "mic")}</div></section>
 <div class="between"><h2>Listo para empezar</h2><span class="pill">Voz + Excel</span></div>
 <section class="card lead stack"><div class="row"><div class="tile">${icon("box")}</div><div><h2>${e(D.project.title)}</h2><small>${period(D.project)}</small></div></div>
 <p class="sub">${D.products.toLocaleString("es-MX")} códigos · ${e(D.project.catalog)}<br>${D.lines ? D.lines + (D.lines === 1 ? " partida registrada · " : " partidas registradas · ") + D.qty + (D.qty === 1 ? " pieza" : " piezas") : "Comprueba el catálogo antes del conteo."}</p>
 <div class="action">${btn("start", D.lines ? "Seguir contando" : "Abrir inventario", "mic", "primary", seed)}${btn("start", "Practicar", null, "", "ensayo")}</div>
 </section>
 <section class="card list">${item("project", "Preparar el inventario", "Fechas, catálogo y plan de conteo", "tools", seed)}
 ${remote ? item("link", "Servidor conectado", "Revisar la sesión o desconectar", "link") : item("link", "Conectar la computadora", "Ver el conteo y generar Excel en la PC", "link")}
 ${!remote && (app || embedded) ? item("centro", "Todos mis proyectos", "Volver a Núcleo", "spark") : ""}</section>`;
}
function projects() {
  return (
    head("Proyectos", "Tu espacio") +
    btn("new", "Nuevo proyecto", "plus", "primary") +
    listProjects() +
    btn("start", "Abrir práctica", "mic", "ghost", "ensayo")
  );
}
function project() {
  const t = D.project,
    inv = t.kind === "inventario";
  return (
    head(t.title, inv ? "Proyecto de inventario" : "Proyecto") +
    `<div class="between"><small>${period(t)}</small>${btn("dates", "Editar fechas", null, "ghost")}</div>
 <p>${e(t.idea)}</p>
 ${
   inv
     ? `<section class="card stack"><h2>${D.products.toLocaleString("es-MX")} códigos</h2><p class="sub">${e(t.catalog || "Carga una lista de códigos en el equipo que guardará el inventario.")}</p>
 ${reference(t)}
 <div class="action">${D.products ? btn("start", "Contar", "mic", "primary", p) : ""}${canImport() ? btn("import", D.products ? "Catálogo" : "Cargar catálogo", "file", D.products ? "" : "primary") : !D.products ? '<p class="sub">Carga el catálogo desde la PC que guarda este inventario y vuelve a abrir el conteo.</p>' : ""}</div></section>`
     : ""
 }
 ${workspace || serverIdeas ? btn("suggest", "Plan con IA local", "spark", "primary") : ""}
 <section class="card"><div class="between"><h2>Plan de trabajo</h2><span class="badge">${t.steps.filter((s) => s.done).length} / ${t.steps.length}</span></div>
 ${t.steps.map((s, i) => `<label class="check"><input type="checkbox" data-step="${i}" ${s.done ? "checked" : ""}>${e(s.text)}</label>`).join("")}
 <div class="action">${btn("addSteps", "Añadir pasos", "plus")}${btn("ask", "Con ChatGPT", "spark")}${t.steps.length ? btn("readPlan", "Leer resumen", null, "ghost") : ""}</div></section>
 ${embedded && !remote && !inv ? btn("queue", "Pasar los pasos a la cola", "send", "ghost") : ""}`
  );
}
function reference(t) {
  return t.catalog.startsWith("VEMSI · corte")
    ? `<small class="warning">Referencia histórica. Usa el archivo vigente para verificar altas posteriores.</small>`
    : "";
}
const canImport = () => !remote && p !== "ensayo" && !D.last;
function stats() {
  return [
    [D.count, "Códigos"],
    [D.qty, "Piezas"],
    [D.lines, "Partidas"],
  ]
    .map(
      ([a, b]) =>
        `<div><b>${a.toLocaleString("es-MX")}</b><small>${a === 1 ? b.slice(0, -1) : b}</small></div>`,
    )
    .join("");
}
function ledger(limit=5) {
  return (
    D.rows.slice(0,limit)
      .map(
        (r) =>
          `<div class="item"><div class="grow"><div class="sku">${e(r.code)}</div><small>${e(r.zone || "General")}${r.description ? " · " + e(r.description) : ""}</small></div><b class="green">${r.total} pzas.</b></div>`,
      )
      .join("") ||
    '<p class="sub" style="padding:20px 0">Aquí verás las últimas 50 partidas.</p>'
  );
}
function watching() {
  const w = D.watch;
  if (!w || app) return "";
  return `<section class="card stack" aria-live="polite"><div class="kicker">Consulta del teléfono · sin guardar</div><h2 class="sku">${e(w.code)}${w.quantity != null ? " · " + e(w.quantity) + " piezas" : ""}</h2><span>${e(w.description || "Código verificado")} · ${e(w.zone || "General")}</span><small>${w.prior == null ? "Sin conteo en esta ubicación" : "Ya hay " + e(w.prior) + " piezas aquí"}</small></section>`;
}
function count() {
  const t = D.project,
    trial = p === "ensayo";
  return `<div class="between"><div><div class="kicker">${trial ? "Práctica · datos separados" : remote ? "Compartido con PC" : app ? "Conteo en el teléfono" : "Conteo en esta PC"}</div><h2>${e(t.title)}</h2></div>${btn("more", "Opciones", "tools", "ghost")}</div>
 <div id="watch" ${D.watch ? "" : "hidden"}>${watching()}</div>
 <section class="stats" id="stats">${stats()}</section>
 <div class="counting"><section class="card stack">
 <div class="between"><span class="sub">Ubicación</span><input id="zone" aria-label="Ubicación" maxlength="50" placeholder="General" value="${e(zone)}"></div>
 <button data-a="bodega" class="primary mic" id="talk">${icon("mic")}<span>Conversar en bodega</span></button>
 <small id="tema" class="sub" aria-live="polite">${remote?"PC vinculada":"Este equipo"} · Di «chicotes del cero cero tres»</small>
 <details id="ensayar"><summary>Escribir una frase</summary><form id="dialogo"><div class="row"><input id="frase" maxlength="180" placeholder="El de freno de FT150" aria-label="Frase de bodega" autocomplete="off"><button type="submit" class="iconOnly primary" aria-label="Enviar frase">${icon("send")}</button></div></form></details>
 <button data-a="mic" class="mic" id="speak">${icon("mic")}<span>Dictar conteo</span><small>ES · MX</small></button>
 ${btn("aiFind", "Buscar con IA", "find", "ghost")}
 <div class="action" id="family-chip" hidden></div>
 <small id="heard" class="sub" aria-live="polite">${heard ? "Entendí: «" + e(heard) + "»" : "Aquí verás lo que entendió el dictado."}</small>
 <div id="feedback" class="stack"><div id="say" aria-live="polite">${trial ? "Prueba «LAB guion cero cero uno, cantidad doce»." : "Di el código y la cantidad de piezas."}</div><div class="action" id="choices" hidden></div></div>
 <form id="entry"><div class="row"><input id="line" maxlength="180" placeholder="Código y cantidad" aria-label="Código y cantidad" autocomplete="off" autocapitalize="characters"><button class="iconOnly primary" type="submit" aria-label="Registrar dictado">${icon("send")}</button></div></form>
 <div class="action">${app ? btn("camera", "Etiqueta", "cam") : ""}${btn("undo", "Deshacer", "undo")}</div>
 <small id="source">${D.products.toLocaleString("es-MX")} códigos · ${D.products?e(t.catalog):"Falta cargar el catálogo con descripciones"}</small>
 ${canImport() ? btn("import", "Actualizar catálogo", "file", "ghost") : ""}
 </section>
 <section class="stack"><button data-a="book" class="primary">${icon("excel")}Guardar copia de Excel</button><small id="fileStatus">${whereExcel()}</small><section class="card list" id="ledger">${ledger()}</section>
  <button type="button" data-a="history" class="ghost" ${D.rows.length>5?"":"hidden"}>${icon("box")}Ver historial</button>
  ${D.theoretical>0?btn("textExport","Exportar conciliación","file","ghost"):""}</section>
 </div>`;
}
function whereExcel() {
  return D.dirty
    ? "Conteo guardado. Excel se actualiza en segundo plano. Si está abierto, ciérralo o usa Guardar copia."
    : D.last
      ? "Excel actualizado en " +
        (remote ? "la PC" : app ? "la app" : "esta PC") +
        " · " +
        e(D.last.stamp)
      : "El libro se actualizará con cada conteo guardado.";
}
function refreshCount() {
  if (!$("#stats")) return;
  $("#watch").hidden = !D.watch;
  $("#watch").innerHTML = watching();
  $("#stats").innerHTML = stats();
  $("#source").textContent =
    D.products.toLocaleString("es-MX") + " códigos · " + D.project.catalog;
  $("#ledger").innerHTML = ledger();
  const history = $("[data-a=history]");
  if (history) history.hidden = D.rows.length <= 5;
  $("#fileStatus").innerHTML = whereExcel();
  if (!canImport() && $("[data-a=import]")) $("[data-a=import]").hidden = true;
}
function clearOptions() {
  if ($("#choices")) {
    $("#choices").hidden = true;
    $("#choices").innerHTML = "";
  }
}
function options(html) {
  if (!$("#choices")) return;
  $("#choices").hidden = false;
  $("#choices").innerHTML = html;
}
function returnBar() {
  if (view === "home" && !activeCount && !parked) return;
  main.insertAdjacentHTML("afterbegin", '<div class="action" role="navigation" aria-label="Navegación general">' +
    (view !== "home" ? btn("back", "Atrás") : "") +
    ((activeCount || parked) && view !== "count" ? btn("resume", parked ? "Volver al conteo de la PC" : "Volver al conteo activo", "box", "primary") : "") + "</div>");
}
function paintFamily() {
  const node = $("#family-chip");
  if (!node) return;
  const family = familyFor();
  node.hidden = !family;
  node.innerHTML = family ? btn("clearFamily", "Filtro: " + familyLabel(family.family, family.label) + " · Quitar", "close", "ghost") : "";
}
function restoreDraft() {
  if (get(key() + ".pending")) {
    feedback("Hay un envío sin acuse. Recupéralo antes de seguir.");
    options(btn("retry", "Recuperar folio", "undo", "primary"));
    return;
  }
  if (!pending) return;
  if (pending.undo) options(btn("yes","Sí, deshacer","undo") + btn("no","Cancelar"));
  else if (pending.quantity == null) {
    $("#line").placeholder = "Cantidad de " + pending.code;
    options(btn("no", "Cambiar código", "close"));
  } else if (pending.prior != null) options(btn("sum","Sumar") + btn("correct","Corregir") + btn("no","Cancelar"));
  else options(btn("yes","Confirmar","check") + btn("no","Cancelar"));
}
function draw() {
  nav();
  main.innerHTML = { home, projects, project, count }[view]();
  if (view === "home") $(".hero").append(orb);
  returnBar();
  if (view === "count") {
    const draft = drafts.get(key());
    if (draft) $("#line").value = draft.text || "";
    paintFamily();
    restoreDraft();
    $("#dialogo").onsubmit = async ev => {
      ev.preventDefault();
      const field = $("#frase"), text = field.value.trim();
      if (!text || processing) return;
      stopVoice();
      field.value="";
      try { await turnoBodega([text],1); } catch(err) { feedback(err.message); }
    };
    $("#zone").onchange = () => {
      stopVoice(); resetBodega();
      zone = $("#zone").value.trim().toUpperCase();
      $("#zone").value = zone;
      put(key() + ".zone", zone);
      // Un cambio de ubicación no cambia los datos del folio ya enviado.
      navState = null; ++navEpoch;
      cleanPending();
      restoreDraft();
    };
    $("#entry").onsubmit = async (ev) => {
      ev.preventDefault();
      const field = $("#line");
      const v = field.value.trim();
      if (!v || processing) return;
      stopVoice();
      field.value = "";
      resetBodega(); await processInput([v]);
    };
    if (get(key() + ".pending")) {
      feedback("Hay un envío sin acuse. Recupéralo antes de seguir.");
      options(btn("retry", "Recuperar folio", "undo", "primary"));
    }
  }
}
async function go(v, id, back = false, resume = false) {
  if (!back && v !== view) {
    trail.push({view, p, scoped:remote && !workspace});
    if (trail.length > 32) trail.shift();
  }
  if (view === "count" && D && $("#line")) {
    drafts.set(key(), {pending, revision:D.project.revision, text:$("#line").value, message:savedMessage});
  }
  const parkedResume = v === "count" && resume && parked && id === parked.p ? parked : null;
  const priorLink = {p, peer, remote, workspace, pending, navState};
  if (parkedResume) {
    ({p, peer} = parkedResume); remote = true; workspace = false;
  }
  if (remote && !workspace && v !== "count") {
    parked = {p, peer, title:D?.project?.title || "Conteo compartido"}; remote = false;
  }
  stopVoice(); resetBodega();
  navState = null; ++navEpoch; heard = "";
  pending = null;
  clearOptions();
  dialog.close();
  window.scrollTo(0, 0);
  if (v === "link") {
    view = "link";
    nav();
    await connectView(); returnBar();
    return;
  }
  if (!remote || workspace) {
    if (v === "home" || v === "projects") p = seed;
    if (v === "count")
      p =
        id ||
        (remote
          ? (D?.projects || []).find((x) => x.id === get(peer + ".lastCount"))
              ?.id
          : get("lastCount")) ||
        seed;
    if (v === "project") p = id || p;
  }
  let loaded;
  try {
    loaded = await rpc("state");
    if (parkedResume && !loaded.products) throw Error("Falta cargar el catálogo en la PC.");
  } catch (err) {
    if (parkedResume) {
      ({p, peer, remote, workspace, pending, navState} = priorLink);
      if (!back && trail.length) trail.pop();
    }
    throw err;
  }
  if (parkedResume) parked = null;
  D = loaded;
  const missingCatalog = v === "count" && !D.products;
  if (missingCatalog) {
    if (remote && !workspace) throw Error("Falta cargar el catálogo en la PC.");
    v = "project";
  }
  view = v;
  if (view === "count") {
    if ((!remote || workspace) && p !== "ensayo")
      put(remote ? peer + ".lastCount" : "lastCount", p);
    zone = get(key() + ".zone");
    activeCount = p;
    const x = drafts.get(key());
    if (x && x.revision === D.project.revision) pending = x.pending;
    else drafts.delete(key());
  }
  draw();
  if (missingCatalog) msg("No hay catálogo en este proyecto. " + (canImport() ? "Pulsa Cargar catálogo para continuar." : "Cárgalo en la PC que guarda el inventario."));
  if (view === "count" && drafts.get(key())?.message) feedback(drafts.get(key()).message);
}
function backDialog() {
  if (dialog.querySelector('form[data-busy="1"]')) return;
  if (modalBack) modalBack();
  else dialog.close();
}
async function backView() {
  if (dialog.open) { backDialog(); return; }
  const last = trail.pop();
  if (last) await go(last.view, last.p, true, last.scoped);
  else await go("home", null, true);
}
function dates(t) {
  return `<div class="two"><label>Inicio<input name="starts" type="date" value="${e(t.starts)}"></label><label>Fin<input name="ends" type="date" value="${e(t.ends)}"></label></div>`;
}
function onForm(fn) {
  const form = $("#panel form");
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    if (form.dataset.busy) return;
    form.dataset.busy = "1";
    try {
      await fn(new FormData(form));
    } catch (err) {
      msg(err.message);
    } finally {
      delete form.dataset.busy;
    }
  };
}
function create(initial = "", prior = null) {
  show(
    "Nuevo proyecto",
    `<form class="form"><label>¿Qué necesitas conseguir?<textarea rows="4" name="idea" maxlength="1400" required placeholder="Por ejemplo, comparar las ventas de diciembre por producto">${e(initial || get("draftIdea"))}</textarea></label>
 <div class="action">${btn("idea", "Dictar idea", "mic")}<button class="primary">Organizar idea</button></div>
 <p class="sub">Te propongo un plan inicial en el dispositivo. Puedes ajustarlo o pedir una segunda propuesta a ChatGPT.</p></form>`,
  );
  $("textarea").oninput = (ev) => put("draftIdea", ev.target.value);
  onForm((d) => {
    const idea = d.get("idea").trim().replace(/\s+/g, " ");
    if (!idea) throw Error("Escribe una idea.");
    const saved = prior?.idea === idea ? prior : null;
    let kind = saved?.kind || (/inventari|conteo|existencias|stock/i.test(idea)
      ? "inventario"
      : /compar|anal[ií]|investig|revisar|evaluar|medir/i.test(idea)
        ? "analisis"
        : /constru|hacer|program|entreg|desarroll|crear|diseñ/i.test(idea)
          ? "entrega"
          : "general");
    function plan(k) {
      const what = idea.slice(0, 130);
      return {
        inventario: [
          "Preparar un catálogo de códigos vigente",
          "Nombrar las ubicaciones y contar por zona",
          "Resolver duplicados y comprobar diferencias",
          "Guardar el Excel final del conteo",
        ],
        analisis: [
          "Delimitar la consulta y el periodo de «" + what + "»",
          "Reunir fuentes y definir las medidas comparables",
          "Identificar diferencias y las causas que se pueden comprobar",
          "Resumir hallazgos y decisiones pendientes",
        ],
        entrega: [
          "Definir el resultado esperado para «" + what + "»",
          "Preparar materiales y dependencias",
          "Construir una primera versión y probarla con un caso realista",
          "Corregir errores y entregar la versión probada",
        ],
        general: [
          "Aclarar qué resultado buscas con «" + what + "»",
          "Identificar recursos y obstáculos",
          "Ejecutar el primer paso posible",
          "Comprobar el resultado y registrar qué falta",
        ],
      }[k].join("\n");
    }
    show(
      "Revisa tu plan",
      `<form class="form"><label>Nombre<input name="title" required maxlength="100" value="${e(saved?.title ?? idea.slice(0, 65))}"></label>
  <label>Tipo de proyecto<select name="kind">${Object.entries({
    inventario: "Inventario por voz",
    analisis: "Análisis y comparación",
    entrega: "Crear o entregar algo",
    general: "Organización general",
  })
    .map(
      ([k, v]) =>
        `<option value="${k}" ${k === kind ? "selected" : ""}>${v}</option>`,
    )
    .join("")}</select></label>
  ${dates(saved || {})}<label>Pasos · uno por línea<textarea name="steps" required rows="6">${e(saved?.steps ?? plan(kind))}</textarea></label>
  <button class="primary">Crear proyecto</button></form>`,
      () => create(idea, {...Object.fromEntries(new FormData($("#panel form"))), idea}),
    );
    const t = $("[name=steps]");
    $("[name=kind]").onchange = (ev) => {
      if (t.value === plan(kind)) t.value = plan(ev.target.value);
      kind = ev.target.value;
    };
    const id = crypto.randomUUID();
    onForm(async (f) => {
      const body = {
        ...Object.fromEntries(f),
        idea,
        steps: lines(f.get("steps")),
        p: id,
        op: "create",
        remote,
      };
      await send(body);
      put("draftIdea", "");
      await go("project", id);
    });
  });
}
const lines = (s) =>
  s
    .split("\n")
    .map((v) => v.trim().replace(/^[-*•]\s*/, ""))
    .filter(Boolean);
function assistant(change = "", models = [], selected = "") {
  const project = p;
  show(
    "Plan con IA local",
    `<form id="planner" class="form"><p class="sub">La computadora usa su modelo local con la idea, las fechas y los pasos de este proyecto. El catálogo y las cantidades quedan fuera de la consulta.</p>
 ${models.length ? `<label>Modelo<select name="model">${models.map((n) => `<option value="${e(n)}" ${n === selected ? "selected" : ""}>${e(n)}</option>`).join("")}</select></label>` : ""}
 <label>¿Qué te falta resolver?<textarea maxlength="600" rows="3" name="change" placeholder="Por ejemplo, organiza el conteo por pasillo en dos turnos">${e(change)}</textarea></label>
 <button class="primary">Proponer pasos</button><small id="progress"></small></form>`,
  );
  const form = $("#planner");
  onForm(async (f) => {
    const prompt = f.get("change"), model = f.get("model") || "";
    $("#progress").textContent = "Consultando la computadora…";
    const button = form.querySelector("button");
    button.disabled = true;
    let answer;
    try {
      answer = await rpc("suggest", { model, change: prompt });
    } finally {
      button.disabled = false;
      form.querySelector("#progress").textContent = "";
    }
    if (!dialog.open || !form.isConnected || project !== p) return;
    if (answer.models) return assistant(prompt, answer.models, model);
    show(
      "Revisa la propuesta",
      `<form class="form"><small>Modelo local · ${e(answer.model)}</small><label>Pasos editables<textarea rows="8" required name="steps">${e(answer.steps.join("\n"))}</textarea></label><button class="primary">Incorporar pasos</button></form>`,
      () => assistant(prompt, models, model),
    );
    onForm(addSteps);
  });
}

function guide() {
  const t = D.project;
  const prompt =
    "Ayúdame a organizar este proyecto. " +
    t.title +
    ". Objetivo: " +
    t.idea +
    ". Fechas: " +
    period(t) +
    ". Adapta el plan a la idea. Devuelve un máximo de 12 acciones concretas, una por línea, en orden. Indica cómo comprobar el resultado y evita pasos de gestión innecesarios. No des por realizada ninguna acción.";
  show(
    "Organizar con ChatGPT",
    `<p class="sub">Se comparte solo este texto cuando tú elijas enviarlo. Vuelve aquí y pega los pasos que quieras incorporar.</p><textarea rows="5" id="prompt">${e(prompt)}</textarea>
 <div class="action">${btn("copy", "Copiar texto", "file")}${app ? btn("chat", "Abrir ChatGPT", "spark", "primary") : ""}</div>
 <form class="form"><label>Respuesta · un paso por línea<textarea rows="4" required name="steps"></textarea></label><button class="primary">Incorporar pasos</button></form>`,
  );
  onForm(addSteps);
}
async function addSteps(f) {
  await rpc("plan", { steps: lines(f.get("steps")) });
  await go("project", p);
}
function feedback(s) {
  savedMessage = s;
  if ($("#say")) $("#say").textContent = s;
}
async function say(s, audio = s, explicit = false) {
  feedback(s);
  if (!live && !dirtyVoice && !explicit) return;
  if (!audio || get("silent") === "1") return;
  if (app) {
    if (!(await send({ op: "speak", text: audio })))
      msg("Audio no disponible. Revisa el texto.");
  } else if (window.speechSynthesis) {
    await new Promise((ok) => {
      const u = new SpeechSynthesisUtterance(audio);
      u.lang = "es-MX";
      u.onend = u.onerror = ok;
      speechSynthesis.speak(u);
      setTimeout(ok, 9000);
    });
  } else if (explicit) msg("Audio no disponible. Revisa el texto.");
}
function showHeard(value) {
  heard=String(value ?? "").trim().slice(0,180);
  const panel=$("#heard");
  if(panel) panel.textContent=heard ? "Entendí: «"+heard+"»" : "Aquí verás lo que entendió el dictado.";
}
let ideaActive = false;
async function listen() {
  if (app) return send({ op: "listen" });
  const R = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!R) throw Error("Usa el dictado del teclado o la aplicación Android.");
  return new Promise((resolve, reject) => {
    recognition = new R();
    recognition.lang = "es-MX";
    recognition.continuous = false;
    recognition.maxAlternatives = 3;
    recognition.onresult = (event) =>
      resolve({
        texts: Array.from(event.results[0], (x) => x.transcript),
        confidence: event.results[0][0].confidence,
      });
    recognition.onerror = (event) =>
      event.error === "no-speech"
        ? resolve({})
        : reject(Error("Revisa el permiso de voz o usa el teclado."));
    recognition.onend = () => resolve({});
    recognition.start();
  });
}
function stopVoice() {
  live = false;
  voiceMode = "count";
  voiceRound++;
  dirtyVoice = false;
  if (app) send({ op: "stop" }).catch(() => {});
  else {
    if (recognition) recognition.abort();
    window.speechSynthesis?.cancel();
  }
  micStatus();
}
window.pararVoz = stopVoice;
function micStatus(hint) {
  const mic = $("#speak"), counting = live && voiceMode === "count";
  const talk=$("#talk"), speaking=live && voiceMode==="bodega";
  if (talk) {
    talk.classList.toggle("live",speaking);
    talk.innerHTML=icon(speaking?"stop":"mic")+"<span>"+(speaking?"Pausar conversación":"Conversar en bodega")+"</span>";
  }
  if (mic) {
    mic.classList.toggle("live", counting);
    mic.innerHTML = icon(counting ? "stop" : "mic") +
      '<span>' + (counting ? "Detener conteo" : "Dictar conteo") + '</span><small>' +
      e(counting ? hint || "Escuchando" : "ES · MX") + '</small>';
  }
  for (const nav of document.querySelectorAll('[data-a="voiceMic"]')) {
    const active = live && voiceMode === "nav";
    nav.classList.toggle("live", active);
    nav.innerHTML = icon(active ? "stop" : "mic") + (active ? "Detener dictado" : "Hablar con IA");
  }
}
async function toggleMic(mode = "count") {
  if (live) { stopVoice(); return; }
  if (processing) return;
  if (mode === "count" && navState) return say("Confirma o cancela la búsqueda con Hablar con IA.");
  if(mode==="bodega" && (pending || navState || get(key()+".pending"))) {
    restoreDraft(); return msg("Termina o recupera la captura anterior.");
  }
  if(mode!=="bodega") resetBodega();
  voiceMode = mode;
  live = true;
  showHeard("");
  const round = ++voiceRound;
  let missed = 0;
  try {
    while (live && round === voiceRound && view === "count") {
      micStatus();
      const r = await listen();
      if (!live || round !== voiceRound) return;
      if (!r.texts?.length) {
        if (++missed >= (mode === "nav" ? 1 : 3)) {
          if (!heard && $("#heard")) $("#heard").textContent="No se recibió ninguna transcripción.";
          feedback("Dictado en pausa por silencio.");
          return;
        }
      } else {
        missed = 0;
        micStatus("Procesando");
        showHeard(r.texts[0]);
        await routeDictation(mode, r.texts, r.confidence);
        if (mode === "nav") return;
      }
      await new Promise((ok) => setTimeout(ok, 460));
    }
  } catch (err) {
    if (round === voiceRound) {
      feedback(err.message);
      if (!heard && $("#heard")) $("#heard").textContent="No se recibió ninguna transcripción.";
    }
  } finally {
    if (round === voiceRound) stopVoice();
  }
}
function spoken(code) {
  return code
    .split("")
    .map((x) => (x === "-" ? "guion" : x === "." ? "punto" : x))
    .join(" ");
}
function cleanPending() {
  pending = null;
  clearOptions();
  if ($("#line")) $("#line").placeholder = "Código y cantidad";
}
async function commit(body) {
  const k = key() + ".pending";
  const stored = get(k);
  if (stored && JSON.parse(stored).id !== body.id)
    throw Error("Recupera primero el envío pendiente.");
  if (!stored && D?.instanceId)
    body = { ...body, instanceId: D.instanceId };
  if (body.instanceId && body.instanceId !== D?.instanceId)
    throw Error("Recupera el folio en el inventario y equipo de origen.");
  put(k, JSON.stringify(body));
  try {
    D = await rpc(body.op, body);
  } catch (err) {
    if (
      /Cambió|desconocido|no válido|Ya existe|verificar|conflicto|último conteo|entera|cantidad|catálogo/i.test(
        err.message,
      )
    ) {
      put(k, "");
      cleanPending();
    } else {
      options(btn("retry", "Recuperar folio", "undo", "primary"));
      stopVoice();
    }
    throw err;
  }
  put(k, "");
  cleanPending();
  refreshCount();
  const receipt = D.receipt;
  const matching = receipt?.id === body.id && receipt.code === body.code &&
    receipt.zone === body.zone;
  if (body.op === "undo") return say("Deshacer confirmado.", "Deshecho.");
  const sum = matching && Number.isInteger(receipt.total) ? receipt.total :
    body.action === "Sumar" ? null : body.quantity;
  if (sum === null) return say("Suma guardada para " + body.code + ". Consulta el total en el inventario.");
  return say(
    body.code +
      " · " +
      sum +
      (sum === 1 ? " pieza" : " piezas") +
      (body.zone ? " · " + body.zone : "") +
      (D.dirty ? " · Excel pendiente" : " · Guardado"),
    spoken(body.code) + ", " + sum + ".",
  );
}
async function save(action = "Conteo") {
  if (!pending || pending.quantity == null) throw Error("Falta una cantidad.");
  const { code, quantity, zone, seq, revision } = pending;
  await commit({
    id: crypto.randomUUID(),
    op: "save",
    code,
    quantity,
    zone,
    seq,
    action,
    revision,
  });
}
async function command(c) {
  if (c === "pausa") {
    stopVoice();
    return;
  }
  if (c === "repetir") return say(savedMessage || "Repite el código.");
  if (c === "total") return say(D.qty + " piezas en " + D.count + " códigos.");
  if (c === "no") {
    cleanPending();
    return say("Cancelado. Di otro código.", "Cancelado.");
  }
  if (c === "deshacer") {
    if (!D.last || D.last.op === "Deshacer")
      return say("No hay una captura para deshacer.");
    pending = { undo: D.last.seq };
    options(
      btn("yes", "Sí, deshacer", "undo", "primary") + btn("no", "Cancelar"),
    );
    return say("¿Deshacer " + D.last.code + "?", "¿Deshacer el último?");
  }
  if (c === "si" && pending?.undo)
    return commit({ op: "undo", seq: pending.undo, id: crypto.randomUUID() });
  if (c === "si" && pending?.quantity != null && pending.prior == null)
    return save();
  if (pending?.quantity != null && pending.prior != null) {
    if (c === "sumar" || c === "corregir")
      return save(c === "sumar" ? "Sumar" : "Corregir");
    return say("¿Sumar o corregir?");
  }
  return say("Di código y cantidad.");
}
const normalized = (x) => String(x || "").normalize("NFD").replace(/\p{M}/gu,"").toLowerCase()
  .replace(/[^\p{L}\p{N}]+/gu," ").trim();
const numbers = {uno:1,una:1,dos:2,tres:3,cuatro:4,cinco:5};
let bodegaID="";
function resetBodega(){
  if(!bodegaID) return;
  bodegaID="";
  if($("#tema")) $("#tema").textContent=(remote?"PC vinculada":"Este equipo")+" · Di el producto y su terminación";
  if(!pending && !navState && !get(key()+".pending")) clearOptions();
}
async function turnoBodega(texts,confidence) {
  if(processing || view!=="count") return;
  if(get(key()+".pending") || pending || navState) {
    stopVoice(); restoreDraft(); msg("Termina o recupera la captura anterior."); return;
  }
  processing=true;
  const dialog=bodegaID ||= crypto.randomUUID(), round=voiceRound, origin=key(), where=zone;
  try {
    showHeard(texts[0]);
    const r=await rpc("conversar",{dialog,texts:texts.slice(0,5),zone,instanceId:D.instanceId,
      doubt:confidence!=null && confidence>=0 && confidence<.72, strict:get("confirm")==="1"});
    if(round!==voiceRound || view!=="count" || bodegaID!==dialog || origin!==key() ||
        where!==zone || $("#zone").value.trim().toUpperCase()!==where) return;
    clearOptions();
    if(r.stop) { stopVoice(); resetBodega(); feedback(r.say); return; }
    $("#tema").textContent=(remote?"PC vinculada":"Este equipo")+" · "+(r.familia||"Sin familia elegida");
    if(r.ready){
      if(r.ready.zone!==where || !r.ready.code || !Number.isInteger(r.ready.quantity)) throw Error("Verifica la ubicación y repite.");
      pending=r.ready;
      await save(r.action);
      return;
    }
    const choices=(r.options||[]).map((x,i)=>btn("bReply",(i+1)+". "+x.code+" · "+x.description,"box","","opción "+(i+1))).join("");
    const ok=r.say.includes("¿Confirmas?")?btn("bReply","Sí","check","primary","sí"):"";
    const repeat=r.say.includes("¿Sumar")?btn("bReply","Sumar","plus","","sumar")+btn("bReply","Corregir","check","","corregir"):"";
    const hint=r.total>5?"<small>Primeras 5 de "+e(r.total)+". Di tipo o modelo.</small>":
      (r.options && !r.engine?"<small>Di la opción, refina con el modelo o pide «ayúdame a elegir» en la PC.</small>":"");
    const label=r.code?'<b>'+e(r.code)+' · '+e(r.description)+'</b>':"";
    options('<div class="stack">'+label+hint+'<div class="action result-actions">'+choices+'</div><div class="action">'+ok+repeat+btn("bReply","Cancelar","close","","cancelar")+'</div></div>');
    await say(r.say);
  } finally { processing=false; }
}
async function routeDictation(mode, texts, confidence) {
  if(mode==="bodega") return turnoBodega(texts,confidence);
  if (mode !== "nav") return processInput(texts, confidence);
  const spoken = normalized(texts?.[0]);
  if (!spoken) return say("No entendí la orden. No registré nada.");
  processing = true;
  try { return await voiceNav(spoken, texts[0]); }
  finally { processing = false; }
}
function paintVoice() {
  if (!navState) { clearOptions(); return; }
  const ns=navState;
  const label=ns.engine==="ollama" ? "Qwen local · en la PC" :
    ns.engine==="catalogo" ? (remote?"Catálogo de la PC · sin intervención del modelo":"Catálogo de este teléfono") :
    (remote?"Consulta el catálogo de la PC":"Conecta tu PC para usar Qwen");
  const list=ns.candidate ? btn("voiceConfirm","Confirmar "+ns.candidate.code+(ns.quantity==null?"":" · "+ns.quantity+" piezas"),"check","primary") :
    ns.rows.map((x,i)=>btn("voicePick",(i+1)+". "+x.code+(x.description?" · "+x.description:""),"box","",i+1)).join("");
  options(`<div class="stack"><strong>Buscar con IA</strong><small class="sub">${e(label)}</small>
   <form id="voiceFind" class="form"><label>¿Qué buscas?<input name="query" maxlength="160" value="${e(ns.query||"")}" required placeholder="Ej. baterías de motoneta"></label><button type="submit" class="primary">Consultar</button></form>
   <div class="action">${btn("voiceMic","Hablar con IA","mic","ghost")}${btn("voiceCancel","Cerrar búsqueda","close")}</div>
   ${Number.isFinite(ns.total) && ns.total>ns.rows.length ? `<small role="status">Mostrando ${ns.rows.length} de ${ns.total}. Refina la búsqueda para ver otros resultados.</small>` : ""}
   <div class="action result-actions">${list}</div></div>`);
  $("#voiceFind").onsubmit=async ev=>{
    ev.preventDefault();
    if(processing || live) return;
    const raw=String(new FormData(ev.target).get("query")||"").trim();
    if(!raw) return;
    processing = true;
    try {await voiceNav("",raw,true);}
    catch(err){feedback(err.message);}
    finally { processing = false; }
  };
}
async function openAiSearch() {
  if (get(key() + ".pending")) { restoreDraft(); return; }
  if(pending?.quantity!=null || pending?.undo) return say("Confirma o cancela tu conteo pendiente antes de buscar.");
  if(live) stopVoice();
  navState=navState || {rows:[],revision:D.project.revision};
  paintVoice();
  feedback("Dime qué buscas por código o descripción.");
}
async function voicePick(i) {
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
    navState=null; familyScopes.delete(identity); paintFamily(); clearOptions(); restoreDraft(); return say("Cambió el catálogo. Busca otra vez.");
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
async function voiceNav(op, raw = op, queryOnly = false) {
  if (get(key() + ".pending")) { restoreDraft(); return; }
  const epoch=++navEpoch;
  if (!queryOnly) {
  if (dialog.open) dialog.close();
  if (["volver","cancelar"].includes(op)) {
    navState=null; clearOptions(); restoreDraft(); return say("Volvemos al conteo.");
  }
  if (op==="inicio" || op==="ir al inicio") return go("home");
  if (op==="atras") return backView();
  if (op==="quitar filtro" || op==="todas las familias") { familyScopes.delete(key()); paintFamily(); navState=null; clearOptions(); restoreDraft(); return say("Sin filtro de familia."); }
  if (op==="confirmar") return voiceConfirm();
  const choice=/^elegir (\w+)$/.exec(op);
  if (choice) return voicePick(numbers[choice[1]] ?? Number(choice[1]));
  if (op==="abrir buscar" || op==="buscar" || op==="") return openAiSearch();
  }
  const identity=key();
  const state=await rpc("state");
  const scope=scopeFor(identity,state.project.revision);
  const request=String(raw||"").trim();
  const result=await rpc("find",{key:request.slice(0,160),voice:true,family:scope,revision:state.project.revision});
  if (epoch!==navEpoch || key()!==identity || view!=="count") return;
  if (!result.context) return say("Esta computadora necesita el servidor nuevo para buscar con contexto.");
  if (result.family) familyScopes.set(identity,{revision:result.revision,family:result.family,label:typeof result.familyLabel==="string" ? result.familyLabel : "",at:Date.now()});
  else familyScopes.delete(identity);
  paintFamily();
  navState={rows:result.matches.slice(0,5),revision:result.revision,quantity:result.quantity,engine:result.engine,total:result.total,query:request};
  const group=result.family?familyLabel(result.family,result.familyLabel)+". ":"";
  if (!navState.rows.length) { paintVoice(); return say(group+"Sin coincidencias. Prueba otra palabra o di Quitar filtro."); }
  if (result.total===1) return voicePick(1);
  paintVoice();
  return say(group+result.total+" coincidencias. "+navState.rows.map((x,i)=>(i+1)+": "+(x.description||x.code)).join(". ")+". Di Elegir y el número, o refina la búsqueda.");

}
async function processInput(texts, confidence = null, photo = null) {
  if (processing) return;
  processing = true;
  try {
    if (navState) return await say("Primero confirma o cancela la selección con Hablar con IA.");
    if (get(key() + ".pending")) {
      options(btn("retry", "Recuperar folio", "undo", "primary"));
      throw Error("Recupera el envío pendiente.");
    }
    let read;
    try {
      read = await rpc("read", {
        texts,
        photo,
        zone,
        awaiting: pending?.quantity == null ? pending?.code || "" : "",
      });
    } catch (error) {
      cleanPending();
      throw error;
    }
    if (read.command) return await command(read.command);
    pending = read;
    const { quantity: q, code, prior, description } = read;
    clearOptions();
    if (q == null) {
      $("#line").placeholder = "Cantidad de " + code;
      options(btn("no", "Cambiar código", "close"));
      return await say(
        code + (description ? " · " + description : "") + ". ¿Cantidad?",
        spoken(code) + ". ¿Cantidad?",
      );
    }
    if (prior != null) {
      options(
        btn("sum", "Sumar", "plus", "primary") +
          btn("correct", "Corregir") +
          btn("no", "Cancelar"),
      );
      return await say(
        code + " · Hay " + prior + ", dictaste " + q + ". ¿Sumar o corregir?",
        "Hay " + prior + ". ¿Sumar " + q + " o corregir?",
      );
    }
    if (
      get("confirm") === "1" ||
      (confidence != null &&
        (confidence < 0.72 || !Number.isFinite(confidence)))
    ) {
      options(
        btn("yes", "Confirmar", "check", "primary") + btn("no", "Cancelar"),
      );
      return await say(
        code + " · " + q + ". ¿Confirmas?",
        spoken(code) + ", " + q + ". ¿Confirmas?",
      );
    }
    await save();
  } catch (err) {
    await say(err.message);
  } finally {
    processing = false;
  }
}
async function connectView() {
  const top = head("Conectar", "Tu espacio de trabajo");
  if (remote || parked) {
    main.innerHTML =
      top +
      `<section class="card stack"><h2>${e(parked?.title || D?.project?.title)}</h2><p>${parked ? "Sesión en pausa" : "Sesión activa"} con ${e(parked?.peer || peer)}. El Excel se actualiza en la PC. Los proyectos del teléfono permanecen separados.</p>${workspace ? btn("home", "Proyectos del servidor", "projects", "primary") : btn("resume", "Volver al conteo", "box", "primary")}${!workspace && remote ? btn("rememberPc","Recordar esta PC","link") : ""}${btn("bye", "Desconectar", "close")}${app && remote && workspace ? '<div id="workspace-models"><strong>Modelos de la PC</strong><p class="sub">Consultando disponibilidad…</p></div>' : ""}</section>`;
    const modelBox=$("#workspace-models");
    if (app && remote && workspace && modelBox) {
      let status;
      try { status=await rpc("workspaceStatus"); } catch {}
      if (view==="link" && remote && workspace && modelBox===$("#workspace-models")) {
        const rows=status?.origin==="pc" && Array.isArray(status.models) ? status.models : [];
        const note=({
          ready:"Consulta de solo lectura.",
          "no-models":"La PC no tiene modelos disponibles.",
          "not-configured":"La PC no tiene configurada la consulta de modelos.",
          offline:"La PC no confirmó su disponibilidad."
        })[status?.status] || "No se pudo comprobar la disponibilidad de la PC.";
        modelBox.innerHTML=`<strong>Modelos de la PC</strong><p class="sub">${e(note)}</p>` +
          (rows.length ? "<ul>"+rows.map(model=>`<li>${e(model.name)} · ${model.available?"Disponible":"No disponible"}</li>`).join("")+"</ul>" : "");
      }
    }
    return;
  }
  if (app) {
    let known=[]; try { known=await send({op:"rememberedList"}); } catch {}
    main.innerHTML =
      top +
      `<section class="card stack"><h2>Inventario en la computadora</h2>${known.length ? `<p class="sub">Equipos guardados</p>${known.map(x=>`<div class="action">${btn("choosePc","Conectar a "+x.peer,"link","primary",x.peer)}${btn("forgetPc","Olvidar","close","ghost",x.peer)}</div>`).join("")}` : ""}
  <p class="sub">Abre el módulo de PC. En Conectar, comparte el inventario. Usa Tailscale en ambos equipos.</p>
  <form id="pair" class="form"><label>Dirección privada de la PC<input name="ip" placeholder="100.x.x.x o 100.x.x.x:18919" required inputmode="text" value="${e(get("ip"))}"></label>
  <label>Código de 8 dígitos<input name="code" required inputmode="numeric" pattern="[0-9]{8}" maxlength="8" autocomplete="off"></label>
  <button class="primary">Vincular inventario</button></form><small>Se abre el proyecto compartido. Tus capturas locales no se envían.</small></section>
  <div class="card list">
  ${item("nativo", "Conteo nativo", "Pantalla sencilla para contar sin la vista web", "box")}
  ${item("tv", "Escritorio remoto", "Abrir TeamViewer si ya está instalado", "link")}</div>`;
    $("#pair").onsubmit = async (ev) => {
      ev.preventDefault();
      const data = Object.fromEntries(new FormData(ev.target));
      try {
        const r = await send({ op: "pair", ...data });
        peer = r.peer;
        workspace = r.workspace === true;
        p = r.p;
        remote = true;
        put("ip", peer);
        await go(workspace ? "home" : "count");
      } catch (err) {
        if (remote) await connectView();
        msg(err.message);
      }
    };
    return;
  }
  const info = await send({ op: "pairInfo" });
  embedded = !!info.embedded;
  if (embedded && !info.escritorio) {
    main.innerHTML =
      top +
      `<section class="card stack"><p>El módulo instalado en Núcleo guarda sus archivos en el servicio local. Usa el lanzador independiente de inventario para compartir por Tailscale.</p>${btn("lab", "Abrir tablero", "spark", "primary")}</section>`;
    return;
  }
  const inv = D.projects.filter((t) => t.kind === "inventario");
  main.innerHTML =
    top +
    `<section class="card stack"><h2>Conectar teléfono</h2>
 ${
   info.ip
     ? `<p>IP privada · ${e(info.ip)}</p>${info.remembered ? btn("revokeRemembered","Revocar equipos guardados","close","ghost") : ""}
 ${
   info.p
     ? `<h3>${info.workspace ? "Todos los proyectos" : e(inv.find((t) => t.id === info.p)?.title)}</h3>
 ${info.active ? '<span class="green">Teléfono conectado</span>' : `<h1 data-pair>${e(info.code)}</h1><small>Válido durante 5 minutos. Escríbelo en la app del teléfono.</small>`}
 <div class="action">${btn("start", "Ver conteo", "box", "primary", info.p)}${btn("pairStop", "Cerrar sesión", "close")}</div>`
     : `<label>Proyecto<select id="sharep">${inv.map((t) => `<option value="${t.id}" ${t.id === p ? "selected" : ""}>${e(t.title)}</option>`).join("")}</select></label>
 ${btn("pairStart", "Compartir este inventario", "link", "primary")}
 <div class="rule"></div><h3>Modo servidor</h3><p class="sub">Permite al teléfono consultar y editar todos los proyectos de esta carpeta, capturar inventarios y pedir propuestas a la IA local. Una sola vinculación durante la sesión.</p>
 ${btn("pairWorkspace", "Compartir proyectos", "projects")}`
 }`
     : "<p>Tailscale no está disponible en esta PC. El modo local funciona. Conecta Tailscale y reinicia el módulo para vincular el teléfono.</p>"
 }
 <div class="rule"></div><small>Carpeta de Excel en la PC</small><p>${e(info.folder)}</p>${btn("open", "Abrir carpeta en Windows", "projects")}</section>`;
}
async function book(format="xlsx") {
  if (!["xlsx","csv","json"].includes(format)) return;
  const r = await rpc("book", format === "xlsx" ? {} : {format});
  const mime = format === "csv" ? "text/csv;charset=utf-8" : format === "json"
    ? "application/json" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
  if (app) await send({ op: "saveFile", name: r.name, data: r.data });
  else {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([Uint8Array.from(atob(r.data), (c) => c.charCodeAt(0))], {
        type: mime,
      }),
    );
    link.download = r.name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 3000);
  }
  const label = format === "xlsx" ? "Excel" : format.toUpperCase();
  msg(app ? "Copia de " + label + " guardada." : "Descarga de " + label + " iniciada.");
}
function importer(draft = null) {
  show(
    "Actualizar catálogo",
    `<p class="sub">Elige un archivo CSV o XLSX. En la primera hoja usa la columna Código o SKU como texto. Descripción es opcional. El catálogo queda fijo desde el primer movimiento.</p>
 <form class="form"><input aria-label="Catálogo" type="file" name="file" accept=".csv,.xlsx" ${draft ? "" : "required"}>${draft ? "<p>Archivo conservado: "+e(draft.name)+"</p>" : ""}
 <label>Hoja del Excel (opcional; primera visible por omisión)<input name="sheet" maxlength="31" autocomplete="off" value="${e(draft?.sheet||"")}"></label>
 <label class="check"><input type="checkbox" name="ignore_presence" ${draft?.ignore_presence?"checked":""}>Ignorar columna de presencia y cargar todos los códigos</label>
 <label class="check"><input type="checkbox" name="theoretical" ${draft?.theoretical?"checked":""}>Usar la columna de existencia teórica para conciliar, si está identificada</label>
 <button class="primary">Revisar códigos</button></form>`,
  );
  onForm(async (f) => {
    const file = f.get("file"), name = file?.name || draft?.name || "";
    if (!name) throw Error("Elige un archivo de catálogo.");
    if (file?.size > 5000000) throw Error("Usa un archivo de hasta 5 MB.");
    const data = file?.name ? await new Promise((ok, no) => {
      const x = new FileReader();
      x.onload = () => ok(x.result.split(",")[1]);
      x.onerror = () => no(Error("No se pudo abrir el archivo."));
      x.readAsDataURL(file);
    }) : draft.data;
    const sheet=String(f.get("sheet")||"");
    if (sheet && !/\.xlsx$/i.test(name)) throw Error("La selección de hoja solo aplica a Excel.");
    const source = { name, data,
      ...(sheet ? {sheet} : {}),
      ...(f.has("ignore_presence") ? {ignore_presence:true} : {}),
      ...(f.has("theoretical") ? {theoretical:true} : {}),
    };
    const r = await rpc("catalog", source);
    show(
      "Cargar catálogo",
      `<p>${e(name)}${r.sheet ? " · "+e(r.sheet) : ""}</p><h2>${r.preview} códigos únicos</h2><small>${e(r.examples.join(" · "))}</small>
  ${source.ignore_presence ? "<p>Se importarán todos los códigos sin filtrar por presencia.</p>" : ""}
  ${source.theoretical ? "<p>Existencia teórica identificada en "+(r.theoretical ?? 0)+" códigos. No modifica las cantidades contadas.</p>" : ""}
  <form class="form"><button class="primary">Usar este catálogo</button></form>`,
      () => importer(source),
    );
    onForm(async () => {
      await rpc("catalog", { ...source, apply: r.revision });
      await go("count", p);
    });
  });
}
function find() {
  show(
    "Buscar código",
    `<input type="search" autocomplete="off" id="lookup" placeholder="Código o descripción" aria-label="Búsqueda"><div id="hits"></div>`,
  );
  const input = $("#lookup");
  let n = 0;
  input.oninput = async () => {
    const query = ++n;
    try {
      const term = input.value.trim();
      if (!term) { $("#hits").textContent = "Escribe un código o descripción."; return; }
      const r = await rpc("find", { key: term });
      if (n !== query || $("#lookup") !== input || !$("#hits")) return;
      $("#hits").innerHTML =
        r.matches
          .map((x) =>
            item(
              "pick",
              x.code,
              (x.description ? x.description + " · " : "") +
                (x.locations ? x.total + " contadas" : "Sin conteo"),
              "box",
              x.code,
            ),
          )
          .join("") || "<p>Sin coincidencias.</p>";
      if (r.matches.length === 25) $("#hits").insertAdjacentHTML("afterbegin", "<p class=\"sub\">Hasta 25 resultados. Refina la búsqueda para encontrar otros códigos.</p>");
    } catch (err) {
      msg(err.message);
    }
  };
  input.oninput();
  input.focus();
}
function more() {
  show(
    "Opciones de conteo",
    `<p class="sub">Abre Buscar con IA y escribe o dicta tu consulta. Usa Dictar conteo para cantidades.</p>${app ? btn("voiceConfig","Configurar reconocimiento","mic") : ""}<label class="check"><input id="confirm" type="checkbox" ${get("confirm") === "1" ? "checked" : ""}>Pedir «sí» antes de cada alta</label>
 <label class="check"><input id="silent" type="checkbox" ${get("silent") === "1" ? "checked" : ""}>Silenciar respuestas habladas</label>
 <p class="sub">Di «código», luego el código y «cantidad doce», o dicta el código y la cantidad por separado. También puedes decir «sumar», «corregir», «deshacer», «repetir», «total» y «pausa».</p>
 <small>El dictado se activa por turnos y usa el servicio de reconocimiento de Android. Puede requerir internet. Conserva la app abierta mientras cuentas.</small>
 ${!remote && p !== "ensayo" ? btn("project", "Ver el plan del proyecto", "projects", "", p) : ""}${btn("link", "Conexión de PC", "link")}`,
  );
  for (const k of ["confirm", "silent"])
    $("#" + k).onchange = (ev) => put(k, ev.target.checked ? "1" : "0");
}
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-a]");
  if (!b) return;
  const a = b.dataset.a,
    id = b.dataset.id;
  if (!["mic","bodega"].includes(a)) b.disabled = true;
  try {
    if (processing && !["mic","bodega"].includes(a)) {
      msg("Espera a que termine la captura.");
      return;
    }
    if(bodegaID && ["aiFind","more","camera","undo","find","import","book","pick"].includes(a)){stopVoice();resetBodega();}
    if (a === "centro") {
      if (processing || pending || (view==="count" && get(key()+".pending"))) { msg("Termina o recupera la captura antes de salir."); return; }
      stopVoice(); location.href="/movil/centro.html"; return;
    }
    if (["home", "projects", "count", "project", "link"].includes(a))
      await go(a, id);
    else if (a === "start") await go("count", id);
    else if (a === "resume") await go("count", parked?.p || activeCount || p, false, true);
    else if (a === "back") await backView();
    else if (a === "readPlan") {
      const steps = D.project.steps;
      const left = steps.filter(step => !step.done);
      const summary = D.project.title + ". " + (steps.length-left.length) + " de " + steps.length + " pasos terminados. " +
        (left.length ? "Pendientes: " + left.slice(0,5).map(step => step.text).join(". ") +
          (left.length>5 ? ". Hay " + (left.length-5) + " más en el plan." : ".") : "No quedan pasos pendientes.");
      msg(summary);
      await say(summary, summary, true);
    }
    else if (a === "voiceConfig") await send({op:"voiceConfig"});
    else if (a === "voicePick") await voicePick(Number(id));
    else if (a === "voiceConfirm") await voiceConfirm();
    else if (a === "clearFamily") await voiceNav("quitar filtro");
    else if (a === "voiceCancel") { navState=null; ++navEpoch; clearOptions(); restoreDraft(); feedback("Consulta cancelada."); }
    else if (a === "modalBack") backDialog();
    else if (a === "close") dialog.close();
    else if (a === "new") create();
    else if (a === "dates") {
      show(
        "Fechas del proyecto",
        `<form class="form">${dates(D.project)}<button class="primary">Guardar fechas</button></form>`,
      );
      onForm(async (f) => {
        await rpc("dates", Object.fromEntries(f));
        await go("project", p);
      });
    } else if (a === "idea") {
      if (ideaActive) return;
      ideaActive = true;
      if (!dialog.open) create();
      const prev = $("textarea").value;
      $("#err").textContent = "Escuchando tu idea…";
      $("#err").hidden = false;
      try {
        const r = await listen();
        if (!r.texts?.length) throw Error("No oí la idea. Intenta otra vez.");
        const idea = (prev + " " + r.texts[0]).trim();
        put("draftIdea", idea);
        if (dialog.open) create(idea);
      } finally {
        ideaActive = false;
      }
    } else if (a === "addSteps") {
      show(
        "Añadir pasos",
        '<form class="form"><label>Una acción por línea<textarea name="steps" rows="6" required></textarea></label><button class="primary">Añadir</button></form>',
      );
      onForm(addSteps);
    } else if (a === "suggest") assistant();
    else if (a === "ask") guide();
    else if (a === "chat") await send({ op: "chat", text: $("#prompt").value });
    else if (a === "copy") {
      const t = $("#prompt");
      t.focus();
      t.select();
      if (!document.execCommand("copy"))
        await navigator.clipboard.writeText(t.value);
      msg("Texto copiado.");
    } else if (a === "queue") {
      const t = D.project;
      const tasks = await Promise.all(
        t.steps.map(async (s, i) => {
          const v = Array.from(
            new Uint8Array(
              await crypto.subtle.digest(
                "SHA-256",
                new TextEncoder().encode(p + "|" + i + "|" + s.text),
              ),
            ),
          )
            .slice(0, 16)
            .map((x) => x.toString(16).padStart(2, "0"))
            .join("");
          const id = [
            v.slice(0, 8),
            v.slice(8, 12),
            v.slice(12, 16),
            v.slice(16, 20),
            v.slice(20),
          ].join("-");
          return s.done
            ? null
            : {
                id,
                text: s.text,
                project: t.title,
                role: "auto",
                priority: "normal",
              };
        }),
      );
      const data = { tasks: tasks.filter(Boolean) };
      if (!data.tasks.length) throw Error("No hay pasos abiertos.");
      if (app) await send({ op: "lab", path: "batch", data });
      else {
        const r = await fetch("/api/batch", {
          method: "POST",
          body: JSON.stringify(data),
          headers: { "X-Nucleo": "1", "Content-Type": "application/json" },
        });
        if (!r.ok) throw Error("No se confirmó el lote.");
      }
      msg("Pasos recibidos. Las tareas de texto requieren un modelo local.");
    } else if (a === "bodega") await toggleMic("bodega");
    else if (a === "bReply") {stopVoice(); await turnoBodega([id],1);}
    else if (a === "mic") await toggleMic("count");
    else if (a === "voiceMic") await toggleMic("nav");
    else if (a === "aiFind") await openAiSearch();
    else if (a === "more") more();
    else if (a === "find") find();
    else if (a === "pick") {
      dialog.close();
      cleanPending();
      await processInput([id]);
    } else if (a === "import") importer();
    else if (a === "camera") {
      stopVoice();
      cleanPending();
      feedback("Procesando etiqueta…");
      try {
        const photo = await send({ op: "photo" });
        dirtyVoice = true;
        await processInput([], null, photo);
      } catch (err) {
        feedback(err.message);
      } finally {
        dirtyVoice = false;
      }
    } else if (["no", "yes", "undo", "sum", "correct", "retry"].includes(a)) {
      if (processing) return;
      processing = true;
      try {
        stopVoice();
        if (a === "retry") {
          const body = JSON.parse(get(key() + ".pending"));
          if (body) await commit(body);
        } else
          await command(
            {
              yes: "si",
              no: "no",
              sum: "sumar",
              correct: "corregir",
              undo: "deshacer",
            }[a],
          );
      } finally {
        processing = false;
      }
    } else if (a === "book") {
      stopVoice();
      await book();
    } else if (a === "history") {
      show("Últimas partidas", '<section class="card list">' + ledger(50) + '</section>');
    } else if (a === "textExport") {
      show("Exportar conciliación", '<p>Copia de consulta; no modifica el inventario.</p><div class="action">' +
        btn("textDownload", "Guardar CSV", "file", "", "csv") +
        btn("textDownload", "Guardar JSON", "file", "", "json") + '</div>');
    } else if (a === "textDownload") {
      dialog.close();
      await book(id);
    } else if (a === "rememberPc") {
      await send({op:"rememberPc"});msg("PC guardada. La próxima vez elígela en Conectar.");
    } else if (a === "choosePc") {
      const r=await send({op:"choosePc",peer:id});
      peer=r.peer; p=r.p; workspace=false; remote=true; put("ip",peer);
      await go("count");
    } else if (a === "forgetPc") {
      if(window.confirm("¿Olvidar este equipo y revocar el permiso guardado?")) {
        await send({op:"forgetPc",peer:id}); await connectView();
      }
    } else if (a === "revokeRemembered") {
      if(window.confirm("¿Revocar los equipos guardados y cerrar la sesión?")) {
        await send({op:"revokeRemembered"}); await connectView();
      }
    } else if (a === "pairStart" || a === "pairWorkspace") {
      await send({
        op: "pairStart",
        p: a === "pairWorkspace" ? seed : $("#sharep").value,
        workspace: a === "pairWorkspace",
      });
      await connectView();
    } else if (a === "pairStop") {
      await send({ op: "pairStop" });
      await connectView();
    } else if (a === "bye") {
      try {
        await send({ op: "bye" });
      } finally {
        remote = false;
        parked = null; activeCount = null; trail.length = 0; drafts.clear(); familyScopes.clear();
        workspace = false;
        peer = "";
        p = seed;
        await go("home");
      }
    } else if (a === "open") {
      const v = await send({ op: "open" });
      msg(v.folder);
    } else if (a === "lab") {
      stopVoice();
      location.href = app ? "/index.html" : "/";
    } else if (a === "nativo") {
      const hasPending = Object.keys(localStorage).some(k =>
        k.startsWith("nucleo.movil.") && k.endsWith(".pending") && localStorage.getItem(k));
      if (hasPending) throw Error("Recupera los folios pendientes antes de cambiar a conteo nativo.");
      await send({ op: "native" });
    } else if (a === "tv" || a === "v2") await send({ op: "other", which: a });
  } catch (err) {
    msg(err.message);
  } finally {
    b.disabled = false;
  }
});
document.addEventListener("change", async (ev) => {
  const i = ev.target.dataset.step;
  if (i !== undefined) {
    try {
      D = await rpc("step", { at: Number(i), done: ev.target.checked });
      draw();
    } catch (err) {
      msg(err.message);
      ev.target.checked = !ev.target.checked;
    }
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stopVoice();
});
window.atrasNucleo = () => {
  if (dialog.open) {
    backDialog();
    return true;
  }
  if (live) {
    stopVoice();
    return true;
  }
  if (view !== "home" || trail.length) {
    backView().catch((err) => msg(err.message));
    return true;
  }
  return false;
};
setInterval(async () => {
  if (!app && view === "link" && !document.hidden && $("[data-pair]")) {
    try {
      const info = await rpc("pairInfo");
      if (
        view === "link" &&
        $("[data-pair]") &&
        info.code !== $("[data-pair]").textContent
      )
        await connectView();
    } catch (err) {
      msg(err.message);
    }
    return;
  }
  if (
    document.hidden ||
    dialog.open ||
    processing ||
    view !== "count" ||
    (app && !remote)
  )
    return;
  const id = p;
  try {
    const next = await rpc("state");
    if (
      !processing &&
      id === p &&
      view === "count" &&
      (next.last?.seq !== D.last?.seq ||
        next.dirty !== D.dirty ||
        JSON.stringify(next.watch) !== JSON.stringify(D.watch) ||
        next.project.revision !== D.project.revision)
    ) {
      D = next;
      refreshCount();
      if (!live && !pending && D.last)
        feedback(
          D.last.code +
            " · " +
            (D.last.total ?? "Retirado") +
            " · " +
            (D.last.zone || "General"),
        );
    }
  } catch (err) {
    if (!live) feedback(err.message);
  }
}, 2600);
(async () => {
  if (app) {
    const pair = await send({ op: "linkInfo" });
    if (pair.peer) {
      p = pair.p;
      peer = pair.peer;
      workspace = pair.workspace === true;
      remote = true;
    }
  } else {
    const info = await send({ op: "pairInfo" });
    embedded = !!info.embedded;
    serverIdeas = info.escritorio || !embedded;
  }
  try {
    let target = {};
    try { target=JSON.parse(sessionStorage.getItem("nucleo.ir")||"{}");sessionStorage.removeItem("nucleo.ir"); } catch {}
    if(remote && !workspace) await go("count");
    else if(target.view==="link") await go("link");
    else if(["count","project"].includes(target.view) && target.id && (target.peer||"")===peer) await go(target.view,target.id);
    else await go("home");
  } catch (err) {
    if (remote) await go("link");
    throw err;
  }
})().catch((err) => {
  if (!remote) main.textContent = "No se pudo abrir la mesa. " + err.message;
  else msg(err.message);
});
