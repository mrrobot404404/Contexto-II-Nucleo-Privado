"use strict";
const $ = (s) => document.querySelector(s),
  esc = (v) =>
    String(v ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
const icon = (k) =>
  `<svg class="i" aria-hidden="true"><use href="#i-${k}"/></svg>`;
const btn = (a, k, label, cls = "", id = "") =>
  `<button type="button" class="${cls}" data-action="${a}" data-id="${esc(id)}">${icon(k)}${esc(label)}</button>`;
const opt = (k, v, sel) =>
  `<option value="${esc(k)}" ${k === sel ? "selected" : ""}>${esc(v)}</option>`;
const money = (n) =>
  new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN" }).format(
    n / 100,
  );
const short = (id) => id?.slice(0, 8).toUpperCase(),
  dt = (x) =>
    x
      ? new Date(x).toLocaleString("es-MX", {
          dateStyle: "short",
          timeStyle: "medium",
        })
      : "—";
const names = {
  recibida: "Recibida",
  pendiente: "Recibida",
  en_curso: "En curso",
  terminada: "Terminada",
  fallida: "Fallida",
  cancelada: "Cancelada",
};
const routes = {
  auto: "Automática",
  visual: "Freefall · nota visual",
  plan_visual: "Freefall MCP · ensayo local",
  ejecucion: "Redacción y análisis",
  planeacion: "Planeación",
  despacho: "Despacho de texto",
  faro: "Faro · reglas locales",
  faro_ia: "Faro · Ollama N04",
  faro_visual: "Faro · Ollama + Freefall",
};
const kinds = {
  decision: "Decisión",
  procedimiento: "Procedimiento",
  requisito: "Requisito",
  evidencia: "Evidencia",
};
const rels = {
  depende_de: "Depende de",
  sustituye_a: "Sustituye a",
  demuestra: "Demuestra",
  contradice: "Contradice",
};
const pages = {
  inicio: ["Inicio", "layout-dashboard"],
  tareas: ["Tareas", "list-checks"],
  contexto: ["Contexto", "network"],
  proyectos: ["Proyectos de tareas", "layers"],
  motores: ["Motores", "cpu"],
  medidas: ["Métricas", "chart-no-axes-combined"],
};
const key = "nucleo.2.",
  ro = !!window.NUCLEO_SNAPSHOT,
  dialog = $("#dialog"),
  faro = "Revisar las decisiones del caso Faro";
const get = (k) => {
    try {
      return localStorage.getItem(key + k);
    } catch {
      return null;
    }
  },
  put = (k, v) => {
    try {
      if (v === null) localStorage.removeItem(key + k);
      else localStorage.setItem(key + k, v);
      return true;
    } catch {
      return false;
    }
  };
let state = window.NUCLEO_SNAPSHOT || null,
  page,
  project = "",
  timer,
  viewing = "",
  seq = 0,
  online = true,
  pending = null;
const list = () => state.tasks.filter((t) => !project || t.project === project),
  current = () => list().find((t) => t.status === "en_curso");
const projectName = () => project || Object.keys(state.projects)[0] || "Faro";
const task = (id) => state.tasks.find((t) => t.id === id);
const newest = (p) => [
  ...new Map(
    state.nodes.filter((n) => p === n.project).map((n) => [n.id, n]),
  ).values(),
];
const replaced = (n, all) =>
  all.some(
    (m) =>
      m.active && m.links.some((l) => l.rel === "sustituye_a" && l.id === n.id),
  );
const projects = () =>
  Object.keys(state.projects).sort((a, b) => a.localeCompare(b, "es"));
const heroRows = () => list().filter((t) => t.status === "terminada");
function theme(v) {
  document.documentElement.dataset.theme = v;
  $("#theme").innerHTML = icon(v === "dark" ? "sun" : "moon");
  put("theme", v);
}
theme(get("theme") === "light" ? "light" : "dark");
$("#theme").onclick = () =>
  theme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
function toast(message) {
  clearTimeout(timer);
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 4000);
}
function show(name, html, id = "") {
  viewing = id;
  $("#modal").innerHTML =
    `<div class="between"><h2 id="caption">${esc(name)}</h2><button type="button" data-action="close" class="icon" aria-label="Cerrar">${icon("x")}</button></div><div id="error" role="alert" class="message bad" hidden></div>${html}`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function problem(message) {
  if (!dialog.open) return toast(message);
  $("#error").textContent = message;
  $("#error").hidden = false;
  dialog.scrollTop = 0;
}
function file(name, data, type = "application/json") {
  if (window.Nucleo) {
    const bytes = new TextEncoder().encode(
      typeof data === "string" ? data : JSON.stringify(data, null, 2),
    );
    let content = "";
    for (let i = 0; i < bytes.length; i += 15000)
      content += String.fromCharCode(...bytes.subarray(i, i + 15000));
    window.mesaSend({ op: "saveFile", name, data: btoa(content) }).then(
      () => toast("Archivo guardado"),
      (e) => toast(e.message),
    );
    return;
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(
      [typeof data === "string" ? data : JSON.stringify(data, null, 2)],
      { type },
    ),
  );
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
}
async function api(path, data) {
  if (ro) return;
  const n = ++seq;
  const r = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "X-Nucleo": "1", "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  const response = await r.json();
  if (!r.ok) {
    const err = new Error(response.error || "Solicitud rechazada.");
    err.status = r.status;
    throw err;
  }
  if (n !== seq) return response;
  const before = state;
  online = true;
  state = response;
  if (
    JSON.stringify(before) !== JSON.stringify(state) ||
    $("#notice").dataset.down
  )
    render();
  if (
    dialog.open &&
    viewing &&
    task(viewing) &&
    before?.tasks.find((t) => t.id === viewing)?.status !== task(viewing).status
  )
    detail(viewing);
  return response;
}
async function poll() {
  if (ro) return;
  try {
    await api("state");
  } catch {
    online = false;
    $("#notice").hidden = false;
    $("#notice").dataset.down = "1";
    $("#notice").textContent =
      "Sin conexión con el servicio. " +
      (state
        ? "Se muestra el último estado recibido."
        : "Abre Núcleo desde el lanzador de la carpeta.");
    if (!state)
      $("#body").textContent =
        "El tablero necesita su servicio local para ejecutar tareas.";
  }
  setTimeout(
    poll,
    state?.tasks.some(
      (t) => t.status === "en_curso" || t.status === "pendiente",
    )
      ? 950
      : 3200,
  );
}
function item(t) {
  const ico =
    {
      visual: "mouse-pointer-2",
      faro_visual: "mouse-pointer-2",
      faro: "file-text",
      faro_ia: "file-text",
      planeacion: "layers",
      despacho: "send",
    }[t.role] || "message-square-text";
  return `<button class="item" data-action="detail" data-id="${t.id}"><span class="tile">${icon(ico)}</span><span class="grow"><span class="cut">${esc(t.text)}</span><span class="meta">${esc(t.project)} · ${esc(t.assignment?.motor || routes[t.role])} · ${t.status === "pendiente" ? esc(t.reason) : t.status === "fallida" ? esc(t.code) : short(t.id)}</span></span><span class="badge ${t.status}">${names[t.status]}</span>${icon("chevron-right")}</button>`;
}
function rows(ts) {
  return ts.length
    ? `<div class="card list">${ts.map(item).join("")}</div>`
    : `<div class="card empty"><div class="tile">${icon("inbox")}</div><h3>Sin tareas en esta vista</h3><p>Las tareas recibidas aparecerán aquí.</p>${ro ? "" : btn("new", "plus", "Nueva tarea", "ghost")}</div>`;
}
function bar(title, html = "") {
  return `<div class="bar"><h2>${esc(title)}</h2>${html}</div>`;
}
function home() {
  const all = list(),
    done = heroRows(),
    waiting = all.filter((t) => t.status === "pendiente"),
    next = state.queue.map(task).find((t) => all.includes(t)),
    active = current();
  const last = done
    .slice()
    .sort((a, b) =>
      String(b.proof?.utc).localeCompare(String(a.proof?.utc)),
    )[0];

  const title = ro
    ? "Freefall en Núcleo"
    : state.paused
      ? "Cola en pausa"
      : active
        ? "Tarea en curso"
        : next
          ? "Siguiente en cola"
          : waiting.length
            ? "En espera de recursos"
            : last
              ? "Cola al día"
              : "Todo listo para probar";
  const text = ro
    ? "Ensayo con Freefall y datos ficticios. Los fallos se provocaron para comprobar la recuperación."
    : active || next
      ? esc((active || next).text.slice(0, 98))
      : waiting.length
        ? esc(waiting[0].reason)
        : last
          ? "Último resultado · " + esc(last.text.slice(0, 95))
          : "Prueba un lote de tres tareas en Faro. Freefall escribirá dos notas en una pantalla ficticia.";
  const free =
    all.find((t) => t.proof?.visual && t.role === "faro_visual") ||
    all.find((t) => t.proof?.visual && t.text === "Informe de prueba listo") ||
    all.find((t) => t.proof?.visual);
  $("#introCopy").innerHTML =
    `<div class="kicker"><span class="dot"></span> Núcleo · Laboratorio</div><h1>${esc(title)}</h1><p>${text}</p>
 <div class="actions">${ro ? (free ? btn("detail", "circle-play", "Ver Freefall", "primary", free.id) : "") : btn("demo", "circle-play", "Probar lote Faro", "primary")}
 ${ro ? btn("go", "receipt-text", "Ver tareas", "", "tareas") : btn("pause", state.paused ? "play" : "pause", state.paused ? "Reanudar" : "Pausar cola")}</div>`;
  const stats = [
    ["en_curso", "En curso", "activity"],
    ["pendiente", "En espera", "clock-3"],
    ["terminada", "Terminadas", "circle-check"],
    ["fallida", "Fallidas", "circle-alert"],
  ];
  const side = state.motors
    .filter((m) => m.active)
    .map(
      (m) =>
        `<div class="between line"><div><h3>${esc(m.name)}</h3><small>${esc(m.model || "Sin modelo")}</small></div><span class="badge ${m.available ? "ok" : "warn"}">${m.available ? (m.kind === "mcp" ? "Configurado" : "Listo") : "Sin conexión"}</span></div>`,
    )
    .join("");
  return `<section class="stats">${stats.map(([id, text, ic]) => `<button data-action="filter" data-id="${id}" class="stat"><span class="between">${text}<span class="${id}">${icon(ic)}</span></span><b>${all.filter((t) => t.status === id).length}</b></button>`).join("")}</section>
 <section class="split"><div>${bar("Actividad reciente", btn("go", "arrow-right", "Ver todo", "ghost", "tareas"))}
 ${rows(all.slice(0, 6))}</div><div>${bar("Motores", btn("go", "sliders-horizontal", ro ? "Ver motores" : "Configurar", "ghost", "motores"))}
 <div class="card">${side || "Sin motores activos"}</div>
 ${bar("Siguiente tarea")}${next ? rows([next]) : `<div class="card dim">${state.paused ? "Despacho detenido." : waiting.length ? "Ninguna tarea elegible. Abre una tarea para consultar el motivo." : "No hay tareas en cola."}</div>`}
 </div></section>`;
}
function tasks() {
  const search = $("#search").value.trim().toLocaleLowerCase("es"),
    status = $("#status").value;
  const ts = list().filter(
    (t) =>
      (!status || status === t.status) &&
      [
        t.id,
        t.text,
        t.project,
        t.assignment?.model,
        t.assignment?.motor,
        t.result,
      ]
        .join(" ")
        .toLocaleLowerCase("es")
        .includes(search),
  );
  return (
    bar(
      ts.length + " tareas",
      ro ? "" : btn("new", "layers", "Cargar lote", "ghost"),
    ) + rows(ts)
  );
}
function motors() {
  return (
    bar("Motores locales") +
    `<div class="grid">${state.motors
      .map((m) => {
        const trials = state.tasks.filter(
          (t) => t.assignment?.id === m.id && t.status === "terminada",
        ).length;
        return `<section class="card stack"><div class="row"><span class="tile">${icon(m.kind === "visual" ? "mouse-pointer-2" : "cpu")}</span><h2 class="grow">${esc(m.name)}</h2><span class="badge ${m.active ? (m.available ? "ok" : "warn") : "dim"}">${m.active ? (m.available ? (m.kind === "mcp" ? "Configurado" : "Listo") : "En espera") : "Apagado"}</span></div>
 <div><small>Modelo</small><h3>${esc(m.model || "Sin seleccionar")}</h3></div>
 <p class="dim">${esc(m.reason || (m.kind === "visual" ? "Pantalla ficticia de Faro. Sin acceso al ratón o teclado reales." : m.kind === "mcp" ? "Solo escritorio de prueba. Estado de la conexión sujeto al acuse del servidor." : m.kind === "fixed" ? "Clasifica decisiones del acta congelada mediante reglas locales." : m.roles.map((r) => routes[r]).join(" · ")))}</p>
 <div class="between"><small>${trials} terminadas</small>${ro ? "" : btn("motor", "settings-2", "Configurar", "", m.id)}</div></section>`;
      })
      .join("")}</div>` +
    bar("Alcance") +
    `<p class="dim">El despacho solo prepara texto. Freefall usa un guion o elige coordenadas con un modelo de visión de Ollama. Los modelos de nube y el gasto están desactivados.</p>`
  );
}
function motor(id) {
  const m = state.motors.find((x) => x.id === id),
    models = [...new Set([m.model, ...m.models].filter(Boolean))];
  show(
    m.name,
    `<form id="motor"><label class="check"><input type="checkbox" name="active" ${m.active ? "checked" : ""}>Motor activo</label>
 <label>Modelo<select name="model">${models.length ? models.map((s) => opt(s, s === "fake:faro" ? "Guion local · fake:faro" : s, m.model)).join("") : opt("", "Sin modelos instalados")}</select></label>
 ${m.kind === "local" ? `<div class="fieldset"><small>Capacidades</small>${["ejecucion", "planeacion", "despacho"].map((k) => `<label class="check"><input type="checkbox" name="roles" value="${k}" ${m.roles.includes(k) ? "checked" : ""}>${routes[k]}</label>`).join("")}</div>` : ""}
 <p class="dim">${esc(m.reason || "Los cambios se aplican a las tareas pendientes.")}</p><button class="primary">Guardar motor</button></form>`,
  );
  submit("#motor", async (d) => {
    await api("motors", {
      id,
      active: d.has("active"),
      model: d.get("model"),
      roles: m.kind === "local" ? d.getAll("roles") : m.roles,
    });
  });
}
function projectCards() {
  return (
    bar(
      "Límites por proyecto",
      ro ? "" : btn("project", "plus", "Proyecto", "ghost"),
    ) +
    `<div class="grid">${
      projects()
        .filter((p) => !project || p === project)
        .map((p) => {
          const info = state.projects[p];
          return `<section class="card stack"><div class="between"><h2>${esc(p)}</h2>${ro ? "" : btn("project", "settings-2", "Editar", "ghost", p)}</div>
 <div class="between"><span class="dim">Presupuesto de referencia</span><strong>${money(info.budget)} MXN</strong></div>
 <div class="between"><span class="dim">Gasto autorizado</span><strong class="ok">$0.00 MXN</strong></div>
 <div class="between"><span class="dim">Cuota de contexto</span><strong>${info.context_bytes.toLocaleString("es-MX")} bytes</strong></div>
 <div class="actions">${btn("projectTasks", "inbox", "Tareas", "", "" + p)}${btn("map", "network", "Contexto", "", p)}</div></section>`;
        })
        .join("") ||
      '<p class="dim">Crea un proyecto o escribe su nombre al cargar el primer lote.</p>'
    }</div>`
  );
}
function editProject(p) {
  const info = state.projects[p] || { budget: 0, context_bytes: 12000 };
  show(
    p ? "Editar límites" : "Nuevo proyecto",
    `<form id="project"><label>Proyecto<input required maxlength="120" name="project" value="${esc(p)}" ${p ? "readonly" : ""}></label>
 <label>Presupuesto de referencia en MXN<input type="number" required step="0.01" min="0" name="budget" value="${(info.budget / 100).toFixed(2)}"></label>
 <label>Cuota de contexto en bytes<input required type="number" min="0" max="2147483647" name="quota" value="${info.context_bytes}"></label>
 <p class="dim">El presupuesto sirve para planear. El límite de gasto del laboratorio sigue en $0.00 MXN.</p><button class="primary">Guardar proyecto</button></form>`,
  );
  submit("#project", async (d) =>
    api("projects", {
      project: d.get("project"),
      budget: Math.round(Number(d.get("budget")) * 100),
      context_bytes: Number(d.get("quota")),
    }),
  );
}
function submit(selector, fn) {
  $(selector).onsubmit = async (e) => {
    e.preventDefault();
    const form = e.target;
    if (form.dataset.busy) return;
    const data = new FormData(form);
    form.dataset.busy = "1";
    try {
      await fn(data);
      dialog.close();
    } catch (err) {
      problem(err.message);
    } finally {
      delete form.dataset.busy;
    }
  };
}

function context() {
  const p = projectName(),
    all = newest(p),
    lookup = (id) => all.find((x) => x.id === id);
  const head = bar(
    "Mapa de contexto",
    ro ? "" : btn("node", "plus", "Nuevo nodo", "ghost"),
  );
  const top = `<div class="actions">${ro ? "" : btn("import", "arrow-up", "Importar") + (all.length ? btn("export", "download", "JSONL", "", p) : "")}</div>`;
  const nodes = all
    .map(
      (
        n,
      ) => `<article class="card stack" id="n${n.id}"><div><div class="between"><span class="kicker">${kinds[n.kind]} · V${n.version}</span><span class="badge ${n.active && !replaced(n, all) ? "ok" : "dim"}">${!n.active ? "Archivado" : replaced(n, all) ? "Sustituido" : "Vigente"}</span></div>
 <h3>${esc(n.title)}</h3><p class="dim">${esc(n.summary)}</p></div>
 ${n.links.map((e) => `<a class="edge" data-action="focus" data-id="${e.id}" href="#n${e.id}">${rels[e.rel]} → ${esc(lookup(e.id)?.title)}</a>`).join("")}
 <small>${esc(n.source)} · ${esc(n.revision)}</small><div class="actions">${btn("history", "history", "Versiones", "ghost", n.id)}${ro ? "" : btn("node", "git-branch", "Nueva versión", "ghost", n.id)}</div></article>`,
    )
    .join("");
  return (
    head +
    `<div class="stack">${top}<p class="dim">Las decisiones vigentes y sus dependencias acompañan cada tarea de texto de este proyecto. Puedes agregar fuentes por tarea.</p>
 <div class="node-map">${nodes || '<div class="card empty">Sin nodos todavía. Añade una decisión con la fuente y su versión.</div>'}</div></div>`
  );
}
function editNode(id) {
  const p = projectName(),
    nodes = newest(p),
    n = nodes.find((x) => x.id === id) || {},
    v = (n.version || 0) + 1;
  show(
    n.id ? "Nueva versión · " + v : "Nuevo nodo",
    `<form id="node">
 <div class="grid"><label>Proyecto<input name="project" required maxlength="120" value="${esc(p)}" readonly></label><label>Tipo<select name="kind">${Object.entries(
   kinds,
 )
   .map(([k, v]) => opt(k, v, n.kind))
   .join("")}</select></label></div>
 <label>Título<input name="title" maxlength="120" required value="${esc(n.title)}"></label><label>Resumen<textarea name="summary" maxlength="3000" required>${esc(n.summary)}</textarea></label>
 <div class="grid"><label>Fuente<input name="source" maxlength="240" required value="${esc(n.source)}" placeholder="Acta de prueba"></label><label>Versión de la fuente<input name="revision" maxlength="80" required value="${esc(n.revision)}" placeholder="v1"></label></div>
 ${nodes
   .filter((x) => x.id !== id)
   .map(
     (x) =>
       `<label>${esc(x.title)}<select name="rel${x.id}">${opt("", "Sin relación")}${Object.entries(
         rels,
       )
         .map(([k, v]) => opt(k, v, n.links?.find((l) => l.id === x.id)?.rel))
         .join("")}</select></label>`,
   )
   .join("")}
 <label class="check"><input type="checkbox" name="active" ${n.active !== false ? "checked" : ""}>Vigente</label><button class="primary">Guardar versión</button></form>`,
  );
  const nodeId = n.id || crypto.randomUUID();
  submit("#node", async (d) => {
    const links = nodes
      .filter((x) => d.get("rel" + x.id))
      .map((x) => ({ id: x.id, rel: d.get("rel" + x.id) }));
    await api("nodes", {
      id: nodeId,
      version: v,
      project: p,
      active: d.has("active"),
      kind: d.get("kind"),
      title: d.get("title"),
      summary: d.get("summary"),
      source: d.get("source"),
      revision: d.get("revision"),
      links,
    });
  });
}
function metrics() {
  const rows = list().filter(
      (t) => t.assignment && ["terminada", "fallida"].includes(t.status),
    ),
    groups = new Map();
  for (const t of rows) {
    let k = t.assignment.motor + " · " + t.assignment.model;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(t);
  }
  return (
    bar("Resultados por motor", btn("metrics", "download", "Datos")) +
    `<div class="grid">${
      [...groups]
        .map(([k, ts]) => {
          const times = ts
            .map((t) => t.latency_ms)
            .filter(Number.isFinite)
            .sort((a, b) => a - b);
          const done = ts.filter((t) => t.status === "terminada").length,
            rate = done / ts.length,
            tokens = ts.filter(
              (t) => t.proof?.usage?.prompt_eval_count != null,
            );
          return `<div class="card stack"><h3>${esc(k)}</h3><div class="between"><span class="dim">${done} de ${ts.length} terminadas</span><b>${Math.round(rate * 100)} %</b></div><div class="meter"><b style="width:${rate * 100}%"></b></div>
 <div class="between"><small>Latencia p50 / p95</small><b>${times.length ? [0.5, 0.95].map((q) => times[Math.ceil(times.length * q) - 1] + " ms").join(" / ") : "Sin medir"}</b></div>
 <div class="between"><small>Tokens de entrada registrados</small><b>${tokens.length ? tokens.reduce((s, t) => s + t.proof.usage.prompt_eval_count, 0) : "Sin medición"}</b></div></div>`;
        })
        .join("") || '<div class="card empty">Todavía no hay resultados.</div>'
    }</div>
 ${bar("Interpretación")}<p class="dim">La latencia incluye el procesamiento local. El tiempo de los guiones ficticios no mide la velocidad de una IA. Cada grupo corresponde a sus propias tareas.</p>`
  );
}
function detail(id) {
  const t = task(id);
  if (!t) return;
  const v = t.proof?.visual;
  show(
    "Tarea · " + short(id),
    `<div class="stack">
 <div><div class="between"><span class="badge ${t.status}">${names[t.status]}</span><small>Prioridad ${esc(t.priority)}</small></div>
 <h2 style="margin:10px 0">${esc(t.text)}</h2><p class="dim">${esc(t.project)} · ${esc(routes[t.role])}</p></div>
 ${t.reason ? `<p class="result">${esc(t.reason)} ${esc(t.code)}</p>` : ""}
 ${
   v
     ? `<div class="preview"><img alt="Mesa ficticia de Faro" src="assets/mesa.jpg"><span id="note" class="note">${esc(v.saved)}</span><span id="pin" class="pin" hidden></span></div>
 <div class="between"><small>Freefall ${esc(v.version)} · simulación</small>${btn("replay", "circle-play", "Reproducir", "", id)}</div>`
     : ""
 }
 ${t.result ? `<h3>Resultado</h3><div class="result">${esc(t.result)}</div>${btn("speakResult", "circle-play", "Leer resultado", "ghost", id)}` : ""}
 <h3>Recorrido</h3><div class="timeline">${t.trace
   .map(
     (step) => `<div><strong>${names[step.status]}</strong>
 <p class="meta">${dt(step.utc)} ${esc(step.motor)} ${esc(step.model)} ${step.visual_model ? " · " + esc(step.visual_model) : ""} ${step.latency_ms != null ? " · " + step.latency_ms + " ms" : ""}</p></div>`,
   )
   .join("")}</div>
 ${t.manifest?.nodes.length ? `<div><h3>Fuentes utilizadas</h3>${t.manifest.nodes.map((n) => `<p class="meta">${esc(state.nodes.find((x) => x.id === n.id && x.version === n.version)?.title)} · v${n.version} · ${esc(n.source)} / ${esc(n.revision)}</p>`).join("")}</div>` : ""}
 <div class="result"><div class="kicker">Acuse local</div><div class="mono">${t.id}<br>${esc(t.receipt?.received_at)}<br>${esc(t.receipt?.receiver)}</div>
 ${t.proof ? `<small>SHA-256 del resultado</small><div class="mono">${esc(t.proof.result_sha256)}</div>` : ""}</div>
 <div class="actions">${btn("download", "download", "Descargar ficha", "", id)}
 ${t.status === "pendiente" && !ro ? btn("cancel", "x", "Retirar de la cola", "ghost", id) : ""}</div></div>`,
    id,
  );
}
async function replay(id) {
  const pin = $("#pin"),
    el = $("#note");
  el.textContent = "";
  for (const step of task(id).proof.visual.events) {
    if (!dialog.open || viewing !== id) return;
    if (step.kind === "click") {
      pin.hidden = false;
      pin.style.left = (100 * step.x) / 640 + "%";
      pin.style.top = (100 * step.y) / 388 + "%";
    } else el.textContent += step.text;
    await new Promise((r) =>
      setTimeout(r, Math.min(500, 3200 / task(id).proof.visual.events.length)),
    );
  }
  pin.hidden = true;
}
async function sendBatch(tasks) {
  const response = await api("batch", { tasks });
  if (
    !tasks.every((t) =>
      response.tasks.some((x) => x.receipt?.request_id === t.id),
    )
  )
    throw Error("Falta confirmar el acuse de una tarea.");
  pending = null;
  put("pending", null);
  put("draft", null);
  project = "";
  $("#status").value = "";
  $("#search").value = "";
  render();
  toast("Recibidas por Núcleo · " + tasks.length);
}
function fresh(
  text,
  role,
  project,
  priority = "normal",
  nodes = [],
  target = "auto",
) {
  return {
    id: crypto.randomUUID(),
    text,
    role,
    project,
    priority,
    nodes,
    target,
  };
}
async function demo() {
  if (pending) return create();
  const p = "Faro";
  pending = [
    fresh("Ensayo de captura 01", "visual", p, "alta"),
    fresh(faro, "faro", p),
    fresh("Informe de prueba listo", "visual", p, "baja"),
  ];
  put("pending", JSON.stringify(pending));
  await sendBatch(pending);
}
function create() {
  if (pending) {
    show(
      "Comprobar recepción",
      `<div class="stack"><p>Hay un lote de ${pending.length} tarea(s) sin confirmación del navegador. Reenviar conserva los mismos folios.</p><div class="result">${esc(pending.map((x) => x.text).join("\n"))}</div><div class="actions">${btn("resend", "refresh-cw", "Recuperar acuses", "primary") + btn("forget", "x", "Olvidar copia local")}</div></div>`,
    );
    return;
  }
  let draft = {};
  try {
    draft = JSON.parse(get("draft") || "{}");
  } catch {}
  const p = draft.project || projectName();
  show(
    "Nueva tarea o lote",
    `<form id="batch">
 <div class="grid"><label>Proyecto<input name="project" list="projects" maxlength="120" required value="${esc(p)}"></label>
 <datalist id="projects">${projects()
   .map((v) => opt(v, v))
   .join("")}</datalist>
 <label>Prioridad<select name="priority">${["normal", "alta", "baja"].map((k) => opt(k, k[0].toUpperCase() + k.slice(1), draft.priority)).join("")}</select></label></div>
 <label>Ruta de trabajo<select name="role">${Object.entries(routes)
   .filter(
     ([k]) => k !== "plan_visual" || state.motors.some((m) => m.kind === "mcp"),
   )
   .map(([k, v]) => opt(k, v, draft.role))
   .join("")}</select></label>
 <p class="dim" id="hint"></p>
 <label id="writing">Una tarea por línea<textarea name="text" rows="5" placeholder="Visual: Nota de prueba&#10;Planear el ensayo de mañana">${esc(draft.text)}</textarea></label>
 <label id="destination">Motor de texto<select name="target">${opt("auto", "Primer motor disponible") + opt("ollama", "Ollama", draft.target) + opt("ollama-alterno", "Ollama alterno", draft.target) + opt("pair", "Comparar ambos · 2 tareas por línea", draft.target)}</select></label>
 <div id="sources"></div><small id="batchHelp">Puedes mezclar proyectos y prioridades con el formato Proyecto | alta | tarea. Usa alta, normal o baja.</small><small id="counter"></small>
 <button class="primary">${icon("send")} Enviar a la cola</button></form>`,
  );
  const form = $("#batch"),
    e = form.elements;
  function inputs() {
    const role = e.role.value,
      fixed = role.startsWith("faro"),
      visual = ["visual", "plan_visual"].includes(role),
      hidden = visual || fixed;
    $("#writing").hidden = fixed;
    $("#batchHelp").hidden = fixed;
    $("#destination").hidden = visual || role === "faro";
    $("#hint").textContent = fixed
      ? role === "faro"
        ? "Revisa el acta ficticia de Faro mediante reglas locales."
        : role === "faro_visual"
          ? "Ollama identifica las decisiones abiertas de Faro. Si coinciden con el acta, Freefall escribe la respuesta en la pantalla ficticia."
          : "Usa el conector N04 con un modelo instalado en Ollama. La fuente es el acta fija de Faro."
      : role === "plan_visual"
        ? "El servidor Freefall local puede leer la pantalla. Usa solo un escritorio ficticio. Se solicita un plan sin aplicar entradas."
        : visual
          ? "Cada línea se escribe como una nota en la pantalla ficticia de Faro. Máximo 300 caracteres."
          : "Usa “Visual:” para una nota en Freefall. El resto se dirige al motor de texto local.";
    const nodes = newest(e.project.value.trim());
    $("#sources").innerHTML = hidden
      ? ""
      : nodes
          .filter(
            (n) => n.kind !== "decision" && n.active && !replaced(n, nodes),
          )
          .map(
            (n) =>
              `<label class="check"><input name="node" type="checkbox" value="${n.id}" ${draft.nodes?.includes(n.id) ? "checked" : ""}>${esc(n.title)}</label>`,
          )
          .join("");
  }
  function save() {
    const d = new FormData(form);
    draft = { ...Object.fromEntries(d), nodes: d.getAll("node") };
    const safe =
      !/(bearer |password|api[_-]?key|contraseña|token\s*[:=]|sk-)/i.test(
        draft.text + " " + draft.project,
      );
    if (!safe) put("draft", null);
    const choices = e.role.value.startsWith("faro")
      ? [faro]
      : e.text.value
          .split("\n")
          .map((x) => x.trim())
          .filter(Boolean);
    const count = choices.reduce(
      (n, line) =>
        n +
        (e.target.value === "pair" &&
        !["visual", "plan_visual", "faro"].includes(e.role.value) &&
        !(
          e.role.value === "auto" &&
          /^(visual|freefall|nota)\s*:/i.test(
            line.replace(/^[^|]+\|\s*(alta|normal|baja)\s*\|\s*/i, ""),
          )
        )
          ? 2
          : 1),
      0,
    );
    $("#counter").textContent =
      count +
      " / 100 tareas · " +
      (safe && put("draft", JSON.stringify(draft))
        ? "Borrador local"
        : "Solo en memoria");
  }
  inputs();
  save();
  form.oninput = (ev) => {
    if (["project", "role"].includes(ev.target.name)) inputs();
    save();
  };
  submit("#batch", async (d) => {
    const role = d.get("role"),
      p = d.get("project").trim();
    const lines = role.startsWith("faro")
      ? [faro]
      : d
          .get("text")
          .split("\n")
          .map((l) => l.trim())
          .filter(Boolean);
    if (!p || !lines.length || lines.length > 100)
      throw Error("Indica el proyecto y de 1 a 100 tareas.");
    if (
      /(bearer |password|api[_-]?key|contraseña|token\s*[:=]|sk-)/i.test(
        d.get("text") + " " + p,
      )
    )
      throw Error("Usa datos ficticios sin credenciales.");
    const pair =
      d.get("target") === "pair" &&
      !["visual", "plan_visual", "faro"].includes(role);
    if (pair) {
      const engines = state.motors.filter(
        (m) => m.kind === "local" && m.available && m.active,
      );
      if (engines.length !== 2 || engines[0].model === engines[1].model)
        throw Error(
          "Configura dos modelos distintos y activos en Motores para comparar.",
        );
    }
    const items = lines.flatMap((line) => {
      const parts = line.match(/^([^|]+)\|\s*(alta|normal|baja)\s*\|(.+)$/i);
      if (parts && !role.startsWith("faro")) line = parts[3].trim();
      const name = parts ? parts[1].trim() : p,
        priority = parts ? parts[2].toLowerCase() : d.get("priority");
      if (!name || !line) throw Error("Falta texto o proyecto en el lote.");
      const fixed =
        role === "faro" ||
        ["visual", "plan_visual"].includes(role) ||
        (role === "auto" && /^(visual|freefall|nota)\s*:/i.test(line));
      const destinations = fixed
        ? ["auto"]
        : pair
          ? ["ollama", "ollama-alterno"]
          : [d.get("target")];
      return destinations.map((dest) =>
        fresh(
          line,
          role,
          name,
          priority,
          fixed || role.startsWith("faro") || name !== p
            ? []
            : d.getAll("node"),
          dest,
        ),
      );
    });
    if (items.length > 100)
      throw Error(
        "El lote incluye más de 100 tareas contando las comparaciones.",
      );
    if (pending) {
      await sendBatch(pending);
      return;
    }
    pending = items;
    put("pending", JSON.stringify(items));
    try {
      await sendBatch(items);
    } catch (err) {
      if (![400, 403, 409].includes(err.status)) {
        create();
      } else {
        pending = null;
        put("pending", null);
      }
      throw err;
    }
  });
}

function render() {
  if (!state) return;
  $("#nav").innerHTML = Object.entries(pages)
    .map(
      ([id, [name, ic]]) =>
        `<a href="#${id}" ${id === page ? 'class="active" aria-current="page"' : ""}>${icon(ic)}${name}</a>`,
    )
    .join("");
  $("#title").textContent = pages[page][0];
  const filter = $("#filter"), scoped = page === "contexto";
  const names = projects(), selected = scoped ? projectName() : project;
  const options = scoped && !names.includes(selected) ? [selected,...names] : names;
  filter.setAttribute("aria-label", scoped ? "Proyecto de contexto" : "Filtrar por proyecto");
  filter.innerHTML = (scoped ? "" : opt("", "Todos", selected)) +
    options.map((name) => opt(name, name, selected)).join("");
  filter.value = selected;
  $("#intro").hidden = page !== "inicio";
  $("#tools").hidden = page !== "tareas";
  $("#add").hidden = ro;
  $("#connection").innerHTML =
    `<div class="row"><span class="dot ${ro ? "purple" : "ok"}"></span>${ro ? "Lectura local" : "Servicio local"}</div><small>${esc(state.storage)} · $0 MXN</small>`;
  const note = ro
    ? "Ensayo guardado · PostgreSQL y Chromium reales. Ollama simulado."
    : state.problem ||
      (state.mode === "solo-recepcion"
        ? "Solo recepción · Las tareas no se ejecutarán."
        : pending
          ? "Lote sin confirmar · Abre Nueva tarea para recuperar los acuses."
          : state.paused
            ? "Cola en pausa · Las tareas en curso pueden terminar."
            : "");
  $("#notice").textContent = note;
  $("#notice").hidden = !note;
  delete $("#notice").dataset.down;
  $("#body").innerHTML = {
    inicio: home,
    tareas: tasks,
    motores: motors,
    proyectos: projectCards,
    contexto: context,
    medidas: metrics,
  }[page]();

}
function go(p) {
  page = Object.hasOwn(pages, p) ? p : "inicio";
  if (location.hash !== "#" + page) location.hash = page;
  render();
  window.scrollTo(0, 0);
}
window.onhashchange = () => go(location.hash.slice(1));
$("#search").oninput = $("#status").onchange = render;
$("#filter").onchange = (e) => {
  project = e.target.value;
  render();
};
$("#add").setAttribute("aria-label", "Nueva tarea");
document.addEventListener("click", async (event) => {
  const b = event.target.closest("[data-action]");
  if (!b) return;
  event.preventDefault();
  if (!state) return;
  const a = b.dataset.action,
    id = b.dataset.id;
  b.disabled = true;
  try {
    switch (a) {
      case "go":
        if (id === "tareas") {
          $("#status").value = "";
          $("#search").value = "";
        }
        go(id);
        break;
      case "detail":
        detail(id);
        break;
      case "replay":
        await replay(id);
        break;
      case "speakResult": {
        const text = task(id)?.result;
        if (typeof text !== "string" || !text.trim()) break;
        if (window.Nucleo && typeof window.mesaSend === "function") {
          if (!(await window.mesaSend({op:"speak", text}))) throw Error("Audio no disponible. El resultado sigue en pantalla.");
        } else if (window.speechSynthesis && typeof SpeechSynthesisUtterance !== "undefined") {
          window.speechSynthesis.cancel();
          const utterance = new SpeechSynthesisUtterance(text);
          utterance.lang = "es-MX";
          utterance.onerror = (event) => {
            if (!["interrupted","canceled"].includes(event.error)) problem("Audio no disponible. El resultado sigue en pantalla.");
          };
          window.speechSynthesis.speak(utterance);
        } else throw Error("Audio no disponible. El resultado sigue en pantalla.");
        break;
      }
      case "download":
        file("Nucleo-" + short(id) + ".json", task(id));
        break;
      case "close":
        dialog.close();
        break;
      case "filter":
        $("#status").value = id;
        $("#search").value = "";
        go("tareas");
        break;
      case "projectTasks":
        project = id;
        $("#status").value = "";
        $("#search").value = "";
        go("tareas");
        break;
      case "map":
        project = id;
        go("contexto");
        break;
      case "focus":
        document.getElementById("n" + id)?.scrollIntoView({ block: "center" });
        document
          .querySelectorAll(".highlight")
          .forEach((x) => x.classList.remove("highlight"));
        document.getElementById("n" + id)?.classList.add("highlight");
        break;
      case "metrics":
        file(
          "Nucleo-metricas.json",
          list().map((t) => ({
            id: t.id,
            status: t.status,
            role: t.role,
            assignment: t.assignment,
            latency_ms: t.latency_ms,
            usage: t.proof?.usage,
            cost_minor: t.proof?.cost_minor,
          })),
        );
        break;
      case "history":
        show(
          "Versiones",
          state.nodes
            .filter((n) => n.id === id)
            .reverse()
            .map(
              (n) =>
                `<div class="line"><h3>${esc(n.title)} · v${n.version}</h3><p>${esc(n.summary)}</p><small>${esc(n.source)} · ${esc(n.revision)}</small></div>`,
            )
            .join(""),
        );
        break;
      default:
        if (ro) return;
        if (a === "new") create();
        if (a === "project") editProject(id);
        if (a === "node") editNode(id);
        if (a === "motor") motor(id);
        if (a === "demo") await demo();
        if (a === "resend") {
          await sendBatch(pending);
          dialog.close();
        }
        if (a === "forget") {
          pending = null;
          put("pending", null);
          create();
        }
        if (a === "pause") await api("control", { paused: !state.paused });
        if (a === "cancel") {
          await api("control", { cancel: id });
          dialog.close();
        }
        if (a === "export") {
          const r = await fetch("/api/context/" + encodeURIComponent(id));
          if (!r.ok) throw Error("No se pudo exportar.");
          file("Nucleo-contexto.jsonl", await r.text(), "application/x-ndjson");
        }
        if (a === "import") {
          show(
            "Importar contexto",
            '<form id="import"><label>Paquete JSONL<input type="file" name="file" accept=".jsonl" required></label><button class="primary">Importar versiones</button></form>',
          );
          submit("#import", async (d) =>
            api("import", { jsonl: await d.get("file").text() }),
          );
        }
    }
  } catch (err) {
    problem(err.message);
  } finally {
    b.disabled = false;
  }
});
try {
  if (!ro) pending = JSON.parse(get("pending") || "null");
} catch {}
go(location.hash.slice(1));
if ($("#returnHome")) {
  $("#returnHome").hidden = ro;
  $("#returnHome").textContent = "‹ Proyectos de trabajo e inventario";
}
if (!ro) poll();
