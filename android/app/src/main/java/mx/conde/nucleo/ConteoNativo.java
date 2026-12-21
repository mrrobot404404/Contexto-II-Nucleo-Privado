package mx.conde.nucleo;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.InputType;
import android.util.Base64;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.function.Consumer;
import org.json.*;

/** Vista accesible sin WebView. Reutiliza el motor, el guardado y los permisos de Principal. */
final class ConteoNativo {
  final Principal a;
  static final int INK = 0xfff6f4ff,
      DIM = 0xffc7c2d9,
      LILA = 0xffbba6ff,
      TILE = 0xff282538,
      PRIMARY = 0xff6e42d8;
  static final String BASE = "inventario-2026";
  LinearLayout panel, choices;
  TextView notice, stats, rows, heard;
  EditText input, zone;
  Button mic, navMic;
  JSONObject state, waiting, catalogProposal;
  JSONArray catalogMatches;
  Integer proposedQuantity;
  String familyKey="", familyScope="", familyRevision="", proposalRevision="";
  long familyAt;
  String p = BASE, peer = "";
  String activeCount = "", activeTitle = "", activePeer = "", screen = "";
  boolean activeFromProject;
  final Map<String, String[]> localDrafts = new HashMap<>();
  boolean live, busy, counting, home, workspace, voiceNavigation;
  int epoch, misses;

  ConteoNativo(Principal a) {
    this.a = a;
  }

  int dp(int value) {
    return Math.round(value * a.getResources().getDisplayMetrics().density);
  }

  JSONObject obj(Object... values) {
    JSONObject data = new JSONObject();
    try {
      for (int i = 0; i < values.length; i += 2) data.put((String) values[i], values[i + 1]);
    } catch (JSONException e) {
      throw new IllegalArgumentException(e);
    }
    return data;
  }

  void send(JSONObject b, Principal.Callback cb) {
    a.route(
        b,
        a
        .new Reply(
            (val, err) -> {
              if (a.simple == this) cb.onResult(val, err);
            }));
  }

  void run(JSONObject b, Consumer<JSONObject> success) {
    if (busy) return;
    busy = true;
    try {
      if (!b.has("p")) b.put("p", p);
      b.put("remote", !peer.isEmpty());
    } catch (JSONException ex) {
      busy = false;
      return;
    }
    send(
        b,
        (val, error) -> {
          busy = false;
          if (error != null) {
            clear();
            reply(error);
            return;
          }
          success.accept((JSONObject) val);
        });
  }

  GradientDrawable bg(int color) {
    GradientDrawable d = new GradientDrawable();
    d.setColor(color);
    d.setCornerRadius(dp(15));
    return d;
  }

  void add(LinearLayout parent, View v, int h) {
    LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, h < 0 ? h : dp(h));
    params.bottomMargin = dp(10);
    parent.addView(v, params);
  }

  TextView text(String s, int size, int color) {
    TextView t = new TextView(a);
    t.setTextColor(color);
    t.setTextSize(size);
    t.setText(s);
    if (size >= 18) t.setTypeface(Typeface.DEFAULT_BOLD);
    t.setLineSpacing(dp(2), 1);
    add(panel, t, -2);
    return t;
  }

  Button button(LinearLayout where, String s, boolean primary, Runnable click) {
    Button b = new Button(a);
    b.setAllCaps(false);
    b.setText(s);
    b.setTextSize(16);
    b.setTextColor(INK);
    b.setBackground(bg(primary ? PRIMARY : TILE));
    b.setMinHeight(dp(50));
    b.setPadding(dp(12), dp(9), dp(12), dp(9));
    b.setOnClickListener(
        v -> {
          if (!busy) click.run();
        });
    add(where, b, -2);
    return b;
  }

  Button btn(String s, Runnable click) {
    return button(panel, s, false, click);
  }

  EditText field(String s) {
    EditText f = new EditText(a);
    f.setTextSize(16);
    f.setTextColor(INK);
    f.setHintTextColor(DIM);
    f.setHint(s);
    f.setContentDescription(s);
    f.setSingleLine(true);
    f.setBackground(bg(0xff201e2e));
    f.setPadding(dp(15), dp(11), dp(15), dp(11));
    add(panel, f, 52);
    return f;
  }

  void page(String title) {
    detener();
    screen = title;
    home = title.equals("INICIO");
    a.frame.removeAllViews();
    notice = null;
    heard = null;
    mic = null; navMic = null;
    waiting = null;
    catalogMatches = null;
    catalogProposal = null;
    choices = null;
    input = null;
    zone = null;
    ScrollView scroll = new ScrollView(a);
    scroll.setFillViewport(true);
    panel = new LinearLayout(a);
    panel.setOrientation(LinearLayout.VERTICAL);
    panel.setPadding(dp(18), dp(18), dp(18), dp(36));
    scroll.addView(panel, -1, -2);
    a.frame.addView(scroll, -1, -1);
    text("NÚCLEO    /    " + title, 14, LILA).setLetterSpacing(.09f);
  }

  void inicio() {
    rememberCount();
    counting = false;
    p = BASE;
    page("INICIO");
    text("Tus proyectos", 27, INK);
    notice = text("Abriendo…", 15, DIM);
    btn("Ajustes de voz", a::voiceConfig);
    run(
        obj("op", "linkInfo"),
        pair -> {
          peer = pair.optString("peer", "");
          workspace = pair.optBoolean("workspace");
          if (!peer.isEmpty() && !workspace) {
            String remoteId = pair.optString("p", BASE);
            notice.setText("Conteo compartido · La conexión sigue activa.");
            button(panel, "Regresar al conteo activo", true, () -> contar(remoteId, false));
            btn("Desconectar", this::desconectar);
            return;
          }
          if (!activeCount.isEmpty() && activePeer.equals(peer)) {
            String id = activeCount;
            boolean fromProject = activeFromProject;
            button(panel, "Regresar al conteo activo · " + activeTitle, true,
                () -> contar(id, fromProject));
          }
          if (workspace) btn("Desconectar servidor", this::desconectar);
          run(
              obj("op", "state"),
              r -> {
                state = r;
                notice.setText(
                    workspace
                        ? "Vista nativa   ·   Servidor conectado"
                        : "Vista nativa   ·   En este teléfono");
                button(panel, "＋   Nuevo proyecto", true, this::crear);
                text("Inventario · cierre de año", 20, INK);
                JSONObject pr = r.optJSONObject("project");
                text(
                    pr.optString("starts")
                        + "   –   "
                        + pr.optString("ends")
                        + "\n"
                        + r.optInt("products")
                        + " códigos  ·  "
                        + pr.optString("catalog"),
                    15,
                    DIM);
                button(
                    panel,
                    r.optInt("lines") > 0 ? "Seguir contando" : "Abrir inventario",
                    true,
                    () -> contar(BASE));
                btn("Practicar", () -> contar("ensayo"));
                if (!workspace) btn("Conectar la computadora", this::parear);
                btn(
                    "Abrir interfaz completa",
                    () -> {
                      a.getPreferences(0).edit().putBoolean("rapido", false).apply();
                      a.completo();
                    });
                JSONArray projects = r.optJSONArray("projects");
                for (int i = 0; i < projects.length(); i++) {
                  JSONObject prj = projects.optJSONObject(i);
                  String id = prj.optString("id");
                  if (id.equals("ensayo")) continue;
                  btn(
                      (id.equals(BASE) ? "Preparar el inventario" : prj.optString("title"))
                          + "   ›",
                      () -> project(id));
                }
              });
        });
  }

  void crear() {
    page("NUEVO PROYECTO");
    text("¿Qué necesitas conseguir?", 23, INK);
    final EditText idea = field("Escribe tu idea");
    btn(
        "Dictar idea",
        () ->
            send(
                obj("op", "listen"),
                (r, e) -> {
                  if (e != null) {
                    reply(e);
                    return;
                  }
                  JSONArray t = ((JSONObject) r).optJSONArray("texts");
                  if (t != null && t.length() > 0) idea.setText(t.optString(0));
                }));
    notice = text("Puedes editar el plan antes de guardarlo.", 15, DIM);
    button(
        panel,
        "Organizar idea",
        true,
        () -> {
          String value = idea.getText().toString().trim();
          if (value.isEmpty()) {
            reply("Falta tu idea.");
            return;
          }
          String lower = value.toLowerCase(Principal.MX);
          boolean inv = lower.matches(".*(inventari|conteo|stock|existencias).*");
          boolean compare = lower.matches(".*(análisis|compar|investig|revisar).*");
          page("NUEVO PROYECTO");
          text("Revisa tu plan", 23, INK);
          EditText name = field("Nombre");
          name.setText(value.substring(0, Math.min(value.length(), 65)));
          CheckBox box = new CheckBox(a);
          box.setText("Inventario por voz");
          box.setChecked(inv);
          add(panel, box, -2);
          EditText steps = field("Un paso por línea");
          steps.setSingleLine(false);
          steps.setMinLines(5);
          steps.getLayoutParams().height = -2;
          steps.setText(
              inv
                  ? "Cargar catálogo vigente\nRecorrer ubicaciones\nGuardar Excel"
                  : compare
                      ? "Definir periodo\nReunir fuentes\nComparar resultados\nRevisar conclusiones"
                      : "Definir resultado\n"
                          + "Preparar materiales\n"
                          + "Realizar y probar la primera entrega\n"
                          + "Resolver pendientes");
          EditText start = field("Inicio opcional · AAAA-MM-DD"),
              end = field("Fin opcional · AAAA-MM-DD");
          notice = text("Una acción por línea", 14, DIM);
          final String id = UUID.randomUUID().toString();
          button(
              panel,
              "Crear proyecto",
              true,
              () -> {
                JSONArray plan = new JSONArray();
                for (String s : steps.getText().toString().split("\n"))
                  if (!s.trim().isEmpty()) plan.put(s.trim());
                run(
                    obj(
                        "op",
                        "create",
                        "p",
                        id,
                        "title",
                        name.getText().toString(),
                        "idea",
                        value,
                        "steps",
                        plan,
                        "kind",
                        box.isChecked() ? "inventario" : compare ? "analisis" : "general",
                        "starts",
                        start.getText().toString().trim(),
                        "ends",
                        end.getText().toString().trim()),
                    r -> project(id));
              });
          btn("Volver al inicio", this::inicio);
        });
    btn("Volver al inicio", this::inicio);
  }

  void project(String id) {
    p = id;
    run(
        obj("op", "state"),
        r -> {
          state = r;
          JSONObject t = r.optJSONObject("project");
          page("PROYECTO");
          text(t.optString("title"), 23, INK);
          text(t.optString("idea"), 16, DIM);
          notice = text("Plan de trabajo", 16, LILA);
          if ("inventario".equals(t.optString("kind"))) {
            if (r.optInt("products") > 0) button(panel, "Contar", true, () -> contar(id));
            if (r.isNull("last") && !workspace) btn("Actualizar catálogo", this::abrir);
            if (workspace && r.optInt("products") == 0)
              text("Carga el catálogo en el equipo que lleva el Excel.", 15, DIM);
          }
          JSONArray steps = t.optJSONArray("steps");
          for (int i = 0; i < steps.length(); i++) {
            final int at = i;
            JSONObject s = steps.optJSONObject(i);
            CheckBox cb = new CheckBox(a);
            cb.setChecked(s.optBoolean("done"));
            cb.setText(s.optString("text"));
            cb.setTextSize(16);
            cb.setOnClickListener(
                v -> {
                  if (busy) {
                    cb.toggle();
                    return;
                  }
                  run(
                      obj("op", "step", "at", at, "done", cb.isChecked()),
                      updated -> state = updated);
                });
            add(panel, cb, -2);
          }
          if (workspace) button(panel, "Plan con IA local", true, this::asistente);
          btn(
              "Organizar con ChatGPT",
              () ->
                  send(
                      obj(
                          "op",
                          "chat",
                          "text",
                          "Ayúdame a organizar mi idea en pasos claros, uno por línea. "
                              + t.optString("idea")),
                      (v, e) -> {
                        if (e != null) reply(e);
                      }));
          btn("Volver al inicio", this::inicio);
        });
  }

  void asistente() {
    EditText ajuste = new EditText(a);
    ajuste.setHint("¿Qué te falta resolver?");
    ajuste.setMaxLines(5);
    new AlertDialog.Builder(a)
        .setTitle("Plan con IA local")
        .setMessage(
            "El modelo de la computadora recibirá la idea, las fechas y los pasos del proyecto.")
        .setView(ajuste)
        .setNegativeButton("Cancelar", null)
        .setPositiveButton("Proponer pasos", (dlg, w) -> propuesta(ajuste.getText().toString(), ""))
        .show();
  }

  void propuesta(String cambio, String modelo) {
    reply("Consultando la computadora…");
    run(
        obj("op", "suggest", "change", cambio, "model", modelo),
        r -> {
          reply("Plan de trabajo");
          if (r.has("models")) {
            JSONArray list = r.optJSONArray("models");
            String[] values = new String[list.length()];
            for (int i = 0; i < values.length; i++) values[i] = list.optString(i);
            new AlertDialog.Builder(a)
                .setTitle("Elige el modelo local")
                .setItems(values, (d, n) -> propuesta(cambio, values[n]))
                .show();
            return;
          }
          JSONArray list = r.optJSONArray("steps");
          StringBuilder response = new StringBuilder();
          for (int i = 0; i < list.length(); i++) response.append(list.optString(i)).append("\n");
          EditText acciones = new EditText(a);
          acciones.setText(response.toString().trim());
          acciones.setMaxLines(12);
          new AlertDialog.Builder(a)
              .setTitle("Propuesta · " + r.optString("model"))
              .setView(acciones)
              .setNegativeButton("Cancelar", null)
              .setPositiveButton(
                  "Incorporar pasos",
                  (d, n) -> {
                    JSONArray plan = new JSONArray();
                    for (String s : acciones.getText().toString().split("\n"))
                      if (!s.trim().isEmpty()) plan.put(s.trim());
                    run(obj("op", "plan", "steps", plan), saved -> project(p));
                  })
              .show();
        });
  }

  void parear() {
    page("CONECTAR");
    text("Compartir con PC", 24, INK);
    text(
        "En el módulo de la PC elige Conectar y comparte el inventario. Usa Tailscale en ambos"
            + " equipos.",
        15,
        DIM);
    LinearLayout known=new LinearLayout(a);
    known.setOrientation(LinearLayout.VERTICAL);add(panel,known,-2);
    send(obj("op","rememberedList"),(v,e)->{
      if(!screen.equals("CONECTAR") || e!=null || !(v instanceof JSONArray)) return;
      JSONArray list=(JSONArray)v;
      for(int i=0;i<list.length();i++){
        JSONObject item=list.optJSONObject(i);if(item==null)continue;
        String addr=item.optString("peer");
        button(known,"Conectar · "+addr,true,()->run(obj("op","choosePc","peer",addr),r->{
          peer=r.optString("peer");workspace=false;contar(r.optString("p"));
        }));
        button(known,"Olvidar · "+addr,false,()->new AlertDialog.Builder(a).setMessage("¿Revocar y olvidar este equipo?")
          .setNegativeButton("Cancelar",null).setPositiveButton("Olvidar",(dlg,n)->run(obj("op","forgetPc","peer",addr),r->parear())).show());
      }
    });
    EditText ip = field("Dirección privada de la PC"), pin = field("Código de 8 dígitos");
    ip.setText(a.getPreferences(0).getString("ip", ""));
    pin.setInputType(InputType.TYPE_CLASS_NUMBER);
    notice = text("", 15, LILA);
    button(
        panel,
        "Vincular",
        true,
        () ->
            run(
                obj("op", "pair", "ip", ip.getText().toString(), "code", pin.getText().toString()),
                r -> {
                  peer = r.optString("peer");
                  a.getPreferences(0).edit().putString("ip", peer).apply();
                  workspace = r.optBoolean("workspace");
                  if (workspace) inicio();
                  else contar(r.optString("p"));
                }));
    btn("Volver al inicio", this::inicio);
  }

  void desconectar() {
    detener();
    send(
        obj("op", "bye"),
        (v, e) -> {
          String previousPeer = peer;
          peer = "";
          workspace = false;
          if (!previousPeer.isEmpty() && previousPeer.equals(activePeer)) {
            activeCount = "";
            activeTitle = "";
            localDrafts.keySet().removeIf(key -> key.startsWith(previousPeer + "\n"));
          }
          counting = false;
          inicio();
        });
  }

  private String draftKey() {
    return peer + "\n" + p;
  }

  private void rememberCount() {
    if (!counting || input == null || zone == null) return;
    localDrafts.put(draftKey(), new String[] {zone.getText().toString(), input.getText().toString()});
  }

  private void backFromCount() {
    boolean toProject = activeFromProject && (peer.isEmpty() || workspace);
    String id = p;
    rememberCount();
    detener();
    counting = false;
    if (toProject) project(id);
    else inicio();
  }

  void contar(String id) {
    contar(id, counting ? activeFromProject : screen.equals("PROYECTO"));
  }

  void contar(String id, boolean fromProject) {
    rememberCount();
    detener();
    p = id;
    activeCount = id;
    activeTitle = id.equals("ensayo") ? "Práctica" : id;
    activePeer = peer;
    activeFromProject = fromProject;
    counting = true;
    page(id.equals("ensayo") ? "PRÁCTICA" : peer.isEmpty() ? "EN EL TELÉFONO" : "PC CONECTADA");
    notice = text("Abriendo conteo…", 16, DIM);
    if (!peer.isEmpty()) btn("Desconectar", this::desconectar);
    run(
        obj("op", "state"),
        r -> {
          state = r;
          JSONObject t = r.optJSONObject("project");
          page(
              id.equals("ensayo")
                  ? "PRÁCTICA"
                  : peer.isEmpty() ? "EN EL TELÉFONO" : "PC CONECTADA");
          text(id.equals("ensayo") ? "Practicar conteo" : t.optString("title"), 22, INK);
          activeTitle = id.equals("ensayo") ? "Práctica" : t.optString("title", id);
          btn("Inicio", this::inicio);
          btn("Atrás", this::backFromCount);
          btn("Ajustes de voz", a::voiceConfig);
          if(!peer.isEmpty()&&!workspace) btn("Recordar esta PC",()->send(obj("op","rememberPc"),(v,e)->reply(e==null?"PC guardada. La próxima vez elígela en Conectar.":e)));
          stats = text("", 16, LILA);
          zone = field("Ubicación · General");
          mic = button(panel, "Dictar conteo", true, () -> startDictation(false));
          navMic = button(panel, "Buscar con IA", false, this::openAiSearch);
          heard = text("Aquí verás lo que entendió el dictado.", 13, LILA);
          heard.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
          notice =
              text(
                  id.equals("ensayo")
                      ? "Prueba «LAB-001 cantidad doce»."
                      : "Di el código y la cantidad con Dictar conteo.",
                  16,
                  INK);
          choices = new LinearLayout(a);
          choices.setOrientation(LinearLayout.VERTICAL);
          add(panel, choices, -2);
          input = field("Código y cantidad");
          String[] draft = localDrafts.get(draftKey());
          if (draft != null) {
            zone.setText(draft[0]);
            input.setText(draft[1]);
          }
          input.setImeOptions(EditorInfo.IME_ACTION_SEND);
          input.setOnEditorActionListener(
              (v, action, event) -> {
                if (event == null || event.getAction() == KeyEvent.ACTION_DOWN) manual();
                return true;
              });
          btn("Registrar", this::manual);
          btn(
              "Leer etiqueta",
              () -> {
                detener();
                clear();
                send(
                    obj("op", "photo"),
                    (v, error) -> {
                      if (error != null) {
                        reply(error);
                        return;
                      }
                      read(null, (JSONArray) v, false);
                    });
              });
          btn(
              "Deshacer último",
              () -> {
                detener();
                action("deshacer");
              });
          btn(
              "Guardar copia de Excel",
              () -> {
                detener();
                run(
                    obj("op", "book"),
                    book ->
                        send(
                            obj(
                                "op",
                                "saveFile",
                                "name",
                                book.optString("name"),
                                "data",
                                book.optString("data")),
                            (v, error) -> reply(error == null ? "Copia guardada." : error)));
              });
          text(r.optInt("products") + " códigos  ·  " + t.optString("catalog"), 14, DIM);
          if (r.isNull("last") && !id.equals("ensayo") && peer.isEmpty())
            btn("Actualizar catálogo", this::abrir);
          if (!peer.isEmpty()) btn("Desconectar", this::desconectar);

          rows = text("", 16, DIM);
          update();
        });
  }

  void update() {
    stats.setText(
        state.optInt("count")
            + (state.optInt("count") == 1 ? " código   ·   " : " códigos   ·   ")
            + state.optLong("qty")
            + (state.optLong("qty") == 1 ? " pieza   ·   " : " piezas   ·   ")
            + state.optInt("lines")
            + (state.optInt("lines") == 1 ? " partida" : " partidas"));
    StringBuilder list = new StringBuilder();
    JSONArray items = state.optJSONArray("rows");
    for (int j = 0; j < items.length(); j++) {
      JSONObject x = items.optJSONObject(j);
      list.append(x.optString("code"))
          .append("   ·   ")
          .append(x.optInt("total"))
          .append("   ")
          .append(x.optString("zone"))
          .append("\n");
    }
    rows.setText(list.toString());
  }

  void clear() {
    waiting = null;
    catalogMatches = null;
    catalogProposal = null;
    if (choices != null) choices.removeAllViews();
  }

  void manual() {
    if (busy) return;
    String value = input.getText().toString().trim();
    if (value.isEmpty()) return;
    detener();
    input.setText("");
    read(new JSONArray().put(value), null, false);
  }

  private static String normalizedWord(String value) {
    return java.text.Normalizer.normalize(value, java.text.Normalizer.Form.NFD)
        .replaceAll("\\p{M}+", "").toLowerCase(Principal.MX);
  }

  private boolean dispatchNavigation(String spoken) {
    String value = normalizedWord(spoken.trim()).replaceAll("^[.!?¡¿]+|[.!?¡¿]+$", "").trim();
    if (value.matches("(?:inicio|(?:ir|ve|volver|regresar) al inicio)")) {inicio();return true;}
    if (value.matches("(?:atras|volver atras|regresar atras)")) {backFromCount();return true;}
    return false;
  }

  void read(JSONArray words, JSONArray photo, boolean confirm) {
    if (catalogMatches != null || catalogProposal != null) {
      reply("Confirma o cancela la búsqueda antes de dictar el conteo.");
      return;
    }
    String awaiting =
        waiting != null && waiting.isNull("quantity") ? waiting.optString("code", "") : "";
    String z = zone.getText().toString().trim();
    if (waiting != null && !z.equalsIgnoreCase(waiting.optString("zone", ""))) awaiting = "";
    run(
        obj("op", "read", "texts", words, "photo", photo, "zone", z, "awaiting", awaiting),
        r -> {
          if (r.has("command")) {
            action(r.optString("command"));
            return;
          }
          clear();
          waiting = r;
          String code = r.optString("code");
          if (r.isNull("quantity")) {
            option("Cambiar código", "no");
            reply(code + ". ¿Cantidad?");
            return;
          }
          if (!r.isNull("prior")) {
            option("Sumar", "sumar");
            option("Corregir", "corregir");
            option("Cancelar", "no");
            reply(
                code
                    + ". Hay "
                    + r.optInt("prior")
                    + ". ¿Sumar "
                    + r.optInt("quantity")
                    + " o corregir?");
          } else if (confirm) {
            option("Confirmar", "si");
            option("Cancelar", "no");
            reply(code + ", " + r.optInt("quantity") + ". ¿Confirmas?");
          } else save("Conteo");
        });
  }

  private boolean catalogVoice(String words) {
    String sentence = words.trim();
    String raw = java.text.Normalizer.normalize(sentence, java.text.Normalizer.Form.NFD)
        .replaceAll("\\p{M}+", "").toLowerCase(Principal.MX)
        .replaceAll("^[.!?¡¿]+|[.!?¡¿]+$", "").trim();
    java.util.regex.Matcher search = java.util.regex.Pattern
        .compile("(?iu)^[¡¿\\s]*(?:busca|buscar|consulta|consultar)(?:\\s+(?:en el cat[aá]logo|en cat[aá]logo|el c[oó]digo|c[oó]digo|descripci[oó]n))?\\s+(.+?)\\s*$")
        .matcher(sentence);
    if (search.matches()) {
      searchCatalog(search.group(1).replaceAll("[.!?]+$", "").trim());
      return true;
    }
    if (raw.matches("(?:no|cancelar|cancela|cancelar busqueda)")) {
      clear();
      reply("Consulta cancelada. No se guardó ningún conteo.");
      return true;
    }
    if (raw.matches("(?:si|confirmar|confirma|confirmo|usar codigo)") && catalogProposal != null) {
      acceptCatalog();
      return true;
    }
    java.util.regex.Matcher choice = java.util.regex.Pattern
        .compile("^(?:elige|elegir|selecciona|seleccionar|opcion|numero)(?:\\s+(?:la )?opcion)?\\s+(1|2|3|4|5|uno|una|dos|tres|cuatro|cinco)$")
        .matcher(raw);
    if (choice.matches() && catalogMatches != null) {
      String number = choice.group(1);
      int at = "uno".equals(number) || "una".equals(number) ? 1
          : "dos".equals(number) ? 2 : "tres".equals(number) ? 3 : "cuatro".equals(number) ? 4
          : "cinco".equals(number) ? 5 : Integer.parseInt(number);
      chooseCatalog(at - 1);
      return true;
    }
    return false;
  }

  private void openAiSearch() {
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

  private void contextualCatalog(String key) {
    if (waiting!=null && (!waiting.isNull("quantity")||waiting.has("undo"))) {reply("Confirma o cancela tu conteo pendiente antes de buscar.");return;}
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
      button(choices,answer.optString("engine").equals("ollama")?"Qwen local · nueva consulta":"Catálogo · nueva consulta",false,this::openAiSearch);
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

  private void searchCatalog(String key) {
    if (key.isEmpty() || key.length() > 50) {
      reply("Di buscar y un código o una descripción breve.");
      return;
    }
    clear();
    proposedQuantity=null; proposalRevision="";
    run(obj("op", "find", "key", key), answer -> {
      JSONArray found = answer.optJSONArray("matches");
      if (found == null || found.length() == 0) {
        reply("No encontré coincidencias en el catálogo.");
        return;
      }
      catalogMatches = found;
      int limit = Math.min(5, found.length());
      StringBuilder spoken = new StringBuilder();
      for (int i = 0; i < limit; i++) {
        JSONObject item = found.optJSONObject(i);
        if (item == null) continue;
        int selected = i;
        if (i < 3) {
          String description = item.optString("description");
          if (description.length() > 85) description = description.substring(0, 85);
          spoken.append(" Opción ").append(i + 1).append(": ")
              .append(item.optString("code")).append(", ").append(description).append(".");
        }
        button(choices, (i + 1) + ". " + item.optString("code") + " · "
            + item.optString("description"), false, () -> chooseCatalog(selected));
      }
      button(choices, "Cancelar consulta", false, () -> {
        clear();
        reply("Consulta cancelada.");
      });
      reply("Hay " + limit + (found.length() > limit ? " resultados visibles de la búsqueda."
          : limit == 1 ? " coincidencia." : " coincidencias.") + spoken
          + " Elige por número o toca una opción.");
    });
  }

  private void chooseCatalog(int index) {
    if (catalogMatches == null || index < 0 || index >= Math.min(5, catalogMatches.length())) {
      reply("Esa opción no está en la lista.");
      return;
    }
    catalogProposal = catalogMatches.optJSONObject(index);
    if (catalogProposal == null) {
      reply("La opción no está disponible.");
      return;
    }
    choices.removeAllViews();
    button(choices, "Confirmar código", true, this::acceptCatalog);
    button(choices, "Seguir hablando con IA", false, this::openAiSearch);
    button(choices, "Cancelar consulta", false, () -> {
      clear();
      reply("Consulta cancelada.");
    });
    reply((proposedQuantity==null?"":proposedQuantity+" piezas de ")+catalogProposal.optString("code") + " · " + catalogProposal.optString("description")
        + ". ¿Confirmas el código?");
  }

  private void acceptCatalog() {
    if (catalogProposal == null) return;
    String code = catalogProposal.optString("code");
    if (code.isEmpty()) {
      clear();
      reply("Código no disponible.");
      return;
    }
    final Integer expected=proposedQuantity;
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

  void option(String name, String key) {
    button(
        choices,
        name,
        false,
        () -> {
          detener();
          action(key);
        });
  }

  void action(String key) {
    if (key.equals("pausa")) {
      detener();
      return;
    }
    if (key.equals("no")) {
      clear();
      reply("Cancelado.");
      return;
    }
    if (key.equals("total")) {
      reply(state.optLong("qty") + " piezas.");
      return;
    }
    if (key.equals("repetir")) {
      reply(notice.getText().toString());
      return;
    }
    if (key.equals("deshacer")) {
      JSONObject last = state.optJSONObject("last");
      if (last == null || "Deshacer".equals(last.optString("op"))) {
        reply("Sin captura.");
        return;
      }
      clear();
      waiting = obj("undo", last.optInt("seq"));
      option("Sí, deshacer", "si");
      option("Cancelar", "no");
      reply("¿Deshacer " + last.optString("code") + "?");
      return;
    }
    if (waiting != null && waiting.has("undo") && key.equals("si")) {
      run(
          obj("op", "undo", "seq", waiting.optInt("undo"), "id", UUID.randomUUID().toString()),
          r -> {
            state = r;
            clear();
            update();
            reply("Deshecho.");
          });
      return;
    }
    if (waiting != null && !waiting.isNull("quantity")) {
      if (key.equals("si") && waiting.isNull("prior")) {
        save("Conteo");
        return;
      }
      if (!waiting.isNull("prior") && (key.equals("sumar") || key.equals("corregir"))) {
        save(key.equals("sumar") ? "Sumar" : "Corregir");
        return;
      }
    }
    reply("Repite el código y cantidad.");
  }

  void save(String how) {
    JSONObject r = waiting;
    if (!zone.getText().toString().trim().equalsIgnoreCase(r.optString("zone", ""))) {
      clear();
      reply("Cambió la ubicación. Repite.");
      return;
    }
    run(
        obj(
            "op",
            "save",
            "code",
            r.optString("code"),
            "quantity",
            r.optInt("quantity"),
            "zone",
            r.optString("zone"),
            "revision",
            r.optString("revision"),
            "seq",
            r.opt("seq"),
            "id",
            UUID.randomUUID().toString(),
            "action",
            how),
        out -> {
          state = out;
          clear();
          update();
          JSONObject last = out.optJSONObject("last");
          reply(
              last.optString("code")
                  + ", "
                  + last.optInt("total")
                  + (out.optBoolean("dirty") ? ". Excel pendiente." : "."));
        });
  }

  void startDictation(boolean navigation) {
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
      if (navMic != null) navMic.setText("Buscar con IA");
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
      reply("Puedes decir o escribir un código o descripción.");
      return;
    }
    if (cmd.equals("quitar filtro") || cmd.equals("todas las familias")) {
      familyKey=""; clear(); reply("Sin filtro de familia."); return;
    }
    if (cmd.matches("confirmar|confirma|elige .*|elegir .*|cancelar|cancela") && catalogVoice(raw)) return;
    contextualCatalog(raw);
  }

  void listen() {
    if (!live || !a.foreground || !counting || a.simple != this) return;
    if (voiceNavigation) navMic.setText("Detener navegación");
    else mic.setText("Detener conteo");
    int gen = epoch;
    send(
        obj("op", "listen"),
        (v, err) -> {
          if (!live || epoch != gen) return;
          if (err != null) {
            detener();
            if (heard != null && !heard.getText().toString().startsWith("Entendí:"))
              heard.setText("No se recibió ninguna transcripción.");
            reply(err);
            return;
          }
          JSONObject answer = (JSONObject) v;
          JSONArray texts = answer.optJSONArray("texts");
          if (texts == null || texts.length() == 0) {
            if (++misses >= (voiceNavigation ? 1 : 3)) {
              detener();
              reply("En pausa por silencio.");
            } else
              a.handler.postDelayed(
                  () -> {
                    if (gen == epoch) listen();
                  },
                  500);
            return;
          }
          misses = 0;
          String raw = texts.optString(0).trim();
          if (heard != null && !raw.isEmpty())
            heard.setText("Entendí: «" + raw.substring(0, Math.min(raw.length(), 180)) + "»");
          if (voiceNavigation) routeNav(raw);
          else read(texts, null, answer.optDouble("confidence", -1) < .72);
        });
  }

  void detener() {
    epoch++;
    live = false;
    voiceNavigation = false;
    if (mic != null) mic.setText("Dictar conteo");
    if (navMic != null) navMic.setText("Buscar con IA");
    send(obj("op", "stop"), (v, e) -> {});
  }

  boolean atras() {
    if (busy) return true;
    if (counting) {
      backFromCount();
      return true;
    }
    if (live) {
      detener();
      return true;
    }
    if (!home) {
      inicio();
      return true;
    }
    return false;
  }
  void abrir() {
    detener();
    try {
      a.startActivityForResult(
          new Intent(Intent.ACTION_OPEN_DOCUMENT)
              .setType("*/*")
              .addCategory(Intent.CATEGORY_OPENABLE),
          14);
    } catch (Exception e) {
      reply("No pude abrir Archivos.");
    }
  }

  void archivo(int result, Intent data) {
    if (result != Activity.RESULT_OK || data == null) return;
    Uri uri = data.getData();
    if (uri == null || !"content".equals(uri.getScheme())) return;
    busy = true;
    String id = p;
    Principal.work.execute(
        () -> {
          try (InputStream in = a.getContentResolver().openInputStream(uri);
              ByteArrayOutputStream buffer = new ByteArrayOutputStream()) {
            byte[] part = new byte[65536];
            int n;
            while ((n = in.read(part)) != -1) {
              if (buffer.size() + n > 5000000) throw new IOException();
              buffer.write(part, 0, n);
            }
            String bytes = Base64.encodeToString(buffer.toByteArray(), Base64.NO_WRAP);
            a.runOnUiThread(
                () -> {
                  busy = false;
                  if (a.simple != this || !id.equals(p) || a.dead) return;
                  run(
                      obj("op", "catalog", "name", "Archivo importado", "data", bytes),
                      r ->
                          new AlertDialog.Builder(a)
                              .setTitle("Actualizar catálogo")
                              .setMessage(
                                  r.optInt("preview")
                                      + " códigos únicos. Se usará este catálogo hasta terminar el"
                                      + " conteo.")
                              .setNegativeButton("Cancelar", null)
                              .setPositiveButton(
                                  "Usar catálogo",
                                  (d, w) ->
                                      run(
                                          obj(
                                              "op",
                                              "catalog",
                                              "name",
                                              "Archivo importado",
                                              "data",
                                              bytes,
                                              "apply",
                                              r.optString("revision")),
                                          s -> contar(p)))
                              .show());
                });
          } catch (Exception ex) {
            a.runOnUiThread(
                () -> {
                  busy = false;
                  reply("Elige CSV o XLSX de hasta 5 MB.");
                });
          }
        });
  }
}
