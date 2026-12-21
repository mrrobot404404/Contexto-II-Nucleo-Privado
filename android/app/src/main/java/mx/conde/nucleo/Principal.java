package mx.conde.nucleo;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.speech.*;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.util.Base64;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import androidx.core.content.FileProvider;
import androidx.webkit.*;
import com.chaquo.python.*;
import com.chaquo.python.android.AndroidPlatform;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.barcode.*;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.*;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.*;

public final class Principal extends Activity {
  static final String ORIGIN = "https://appassets.androidplatform.net",
      HOME = ORIGIN + "/movil/centro.html";
  static final ExecutorService work = Executors.newSingleThreadExecutor();
  static final ExecutorService linkWork = Executors.newSingleThreadExecutor();
  static final ExecutorService ocrWork = Executors.newSingleThreadExecutor();
  static final Locale MX = Locale.forLanguageTag("es-MX");
  final Handler handler = new Handler(Looper.getMainLooper());
  WebView web;
  boolean responde;
  FrameLayout frame;
  TextView launch;
  ConteoNativo simple;

  void rapido() {
    if (dead || simple != null) return;
    if (web != null) {
      frame.removeView(web);
      web.destroy();
      web = null;
    }
    stopListening();
    stopSpeech();
    frame.removeAllViews();
    simple = new ConteoNativo(this);
    simple.inicio();
  }

  void completo() {
    if (dead) return;
    if (simple != null) {
      simple.detener();
      simple = null;
    }
    frame.removeAllViews();
    frame.addView(launch, -1, -1);
    launch.setVisibility(View.VISIBLE);
    try {
      if (!WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
        rapido();
        return;
      }
      crearWeb();
      responde = false;
      web.loadUrl(HOME);
      WebView active = web;
      handler.postDelayed(
          () -> {
            if (!dead && !responde && web == active) rapido();
          },
          25000);
    } catch (RuntimeException | LinkageError ex) {
      rapido();
    }
  }

  PyObject python;
  SpeechRecognizer recognizer;
  String recognizerLanguage = "es-MX", detectedSpanishAlternate;
  boolean languageFallbackUsed, voiceOnDevice, supportChecked, onlineTried;
  int recognitionGeneration;
  TextToSpeech tts;
  boolean voiceReady = false, foreground = false, dead = false;
  Reply ears, speech, write, photo;
  byte[] document;
  File camera;
  ValueCallback<Uri[]> chooser;

  interface Callback {
    void onResult(Object val, String error);
  }

  final class Reply {
    Callback callback;
    final JavaScriptReplyProxy proxy;
    final String id;
    boolean sent;

    Reply(Callback callback) {
      this.proxy = null;
      this.id = UUID.randomUUID().toString();
      this.callback = callback;
    }

    Reply(JavaScriptReplyProxy proxy, String id) {
      this.proxy = proxy;
      this.id = id;
    }

    void send(Object val, String error) {
      runOnUiThread(
          () -> {
            if (dead || sent) return;
            sent = true;
            if (callback != null) {
              callback.onResult(val, error);
              return;
            }
            try {
              JSONObject result = new JSONObject().put("id", id);
              if (error != null) result.put("error", error);
              else result.put("value", val);
              proxy.postMessage(result.toString());
            } catch (Exception ignored) {
            }
          });
    }

    void ok(Object value) {
      send(value, null);
    }

    void fail(String error) {
      send(null, error);
    }
  }

  @Override
  protected void onCreate(Bundle saved) {
    super.onCreate(saved);
    if (Build.VERSION.SDK_INT >= 33)
      getOnBackInvokedDispatcher()
          .registerOnBackInvokedCallback(
              android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::onBackPressed);
    getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    frame = new FrameLayout(this);
    frame.setBackgroundColor(Color.rgb(16, 15, 23));
    if (Build.VERSION.SDK_INT >= 30) {
      getWindow().setDecorFitsSystemWindows(false);
      frame.setOnApplyWindowInsetsListener(
          (v, i) -> {
            android.graphics.Insets n =
                i.getInsets(
                    WindowInsets.Type.systemBars()
                        | WindowInsets.Type.displayCutout()
                        | WindowInsets.Type.ime());
            v.setPadding(n.left, n.top, n.right, n.bottom);
            return WindowInsets.CONSUMED;
          });
    }
    setContentView(frame);
    launch = new TextView(this);
    launch.setText("Núcleo\nAbriendo tus proyectos…");
    launch.setTextColor(Color.WHITE);
    launch.setTextSize(21);
    launch.setGravity(Gravity.CENTER);
    frame.addView(launch, -1, -1);
    work.execute(
        () -> {
          try {
            File dir = getFilesDir();
            for (String rel :
                new String[] {
                  "movil/referencia.txt",
                  "movil/familias_catalogo.json",
                  "movil/plantilla.xlsx"
                }) {
              File f = new File(dir, rel);
              f.getParentFile().mkdirs();
              try (InputStream in = getAssets().open("mesa/" + rel);
                  OutputStream out = new FileOutputStream(f)) {
                byte[] buffer = new byte[16384];
                int k;
                while ((k = in.read(buffer)) != -1) out.write(buffer, 0, k);
              }
            }
            if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
            python = Python.getInstance().getModule("movil.puerta");
            python.callAttr("start", dir.toString(), dir.toString());
            runOnUiThread(
                () -> {
                  if (dead) return;
                  if (Build.SUPPORTED_ABIS[0].equals("x86_64")
                      || getPreferences(0).getBoolean("rapido", false)) rapido();
                  else completo();
                });
          } catch (Throwable ex) {
            android.util.Log.e("Nucleo", "Inicio local", ex);
            runOnUiThread(
                () ->
                    launch.setText(
                        "Núcleo no pudo abrir el almacenamiento local.\n"
                            + ex.getClass().getSimpleName()));
          }
        });
    tts =
        new TextToSpeech(
            this,
            status -> {
              if (status == TextToSpeech.SUCCESS && tts != null) {
                int lang = tts.setLanguage(MX);
                voiceReady = lang >= 0;
                tts.setOnUtteranceProgressListener(
                    new UtteranceProgressListener() {
                      public void onStart(String id) {}

                      public void onDone(String id) {
                        endSpeech(id, true);
                      }

                      public void onError(String id) {
                        endSpeech(id, false);
                      }
                    });
              }
            });
  }

  private void crearWeb() {
    web = new WebView(this);
    web.setBackgroundColor(Color.rgb(16, 15, 23));
    frame.addView(web, -1, -1);
    web.setVisibility(View.INVISIBLE);
    WebSettings settings = web.getSettings();
    settings.setAllowFileAccess(false);
    settings.setAllowContentAccess(false);
    settings.setJavaScriptEnabled(true);
    settings.setDomStorageEnabled(true);
    settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
    settings.setMediaPlaybackRequiresUserGesture(true);
    settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
    WebViewAssetLoader assets =
        new WebViewAssetLoader.Builder().addPathHandler("/", this::resource).build();
    web.setWebViewClient(
        new WebViewClient() {
          @Override
          public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {
            WebResourceResponse r = assets.shouldInterceptRequest(req.getUrl());
            return r == null ? denied() : r;
          }

          @Override
          public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {
            String url = req.getUrl().toString().split("#")[0];
            return !(url.equals(HOME) || url.equals(ORIGIN + "/movil/inicio.html"));
          }

          @Override
          public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
            if (v == web) rapido();
            return true;
          }

          @Override
          public void onPageFinished(WebView v, String u) {
            if (v != web) return;
            v.setVisibility(View.VISIBLE);
            launch.setVisibility(View.GONE);
          }
        });
    web.setWebChromeClient(
        new WebChromeClient() {
          @Override
          public boolean onShowFileChooser(
              WebView w, ValueCallback<Uri[]> callback, FileChooserParams p) {
            if (chooser != null) chooser.onReceiveValue(null);
            chooser = callback;
            try {
              startActivityForResult(
                  new Intent(Intent.ACTION_OPEN_DOCUMENT)
                      .setType("*/*")
                      .addCategory(Intent.CATEGORY_OPENABLE),
                  11);
            } catch (Exception ex) {
              chooser = null;
              callback.onReceiveValue(null);
            }
            return true;
          }

          @Override
          public boolean onConsoleMessage(ConsoleMessage m) {
            if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR)
              android.util.Log.w("Nucleo", "Error de interfaz en línea " + m.lineNumber());
            return true;
          }
        });
    WebViewCompat.addWebMessageListener(
        web,
        "Nucleo",
        Collections.singleton(ORIGIN),
        (v, msg, source, main, proxy) -> {
          if (!main
              || !"https".equals(source.getScheme())
              || !"appassets.androidplatform.net".equals(source.getHost())
              || (source.getPort() != -1 && source.getPort() != 443)) return;
          responde = true;
          try {
            JSONObject envelope = new JSONObject(msg.getData());
            Reply response = new Reply(proxy, envelope.getString("id"));
            route(envelope.getJSONObject("body"), response);
          } catch (Exception e) {
            android.util.Log.w("Nucleo", "Mensaje no admitido");
          }
        });
  }

  private WebResourceResponse denied() {
    return new WebResourceResponse(
        "text/plain",
        "UTF-8",
        403,
        "Forbidden",
        Collections.emptyMap(),
        new ByteArrayInputStream(new byte[0]));
  }

  private WebResourceResponse resource(String path) {
    if (!path.matches(
        "(index\\.html|movil/(centro\\.html|centro\\.css|centro\\.js|inicio\\.html|movil\\.css|puente\\.js|movil\\.js)|assets/(orb\\.js|app\\.js|style\\.css|geist\\.woff2|mesa\\.jpg))"))
      return denied();
    String mime =
        path.endsWith("js")
            ? "text/javascript"
            : path.endsWith("css")
                ? "text/css"
                : path.endsWith("jpg")
                    ? "image/jpeg"
                    : path.endsWith("woff2") ? "font/woff2" : "text/html";
    Map<String, String> headers = new HashMap<>();
    headers.put(
        "Content-Security-Policy",
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self';"
            + " img-src 'self' data:; connect-src 'none'; frame-ancestors 'none'; form-action"
            + " 'none'; base-uri 'none'");
    headers.put("Cache-Control", "no-store");
    try {
      return new WebResourceResponse(
          mime, "UTF-8", 200, "OK", headers, getAssets().open("mesa/" + path));
    } catch (IOException e) {
      return denied();
    }
  }

  void route(JSONObject b, Reply r) {
    String action = b.optString("op");
    try {
      switch (action) {
        case "rememberedList": case "rememberPc": case "choosePc": case "forgetPc":
          if(!foreground){r.fail("Abre Núcleo para elegir un equipo.");return;}
          linkWork.execute(()->remembered(action,b,r));return;
        case "remember": case "resumeSaved": case "forgetSaved":
          r.fail("Elige un equipo desde Conectar.");return;
        case "native":
          r.ok(true);
          getPreferences(0).edit().putBoolean("rapido", true).apply();
          handler.post(this::rapido);
          return;
        case "listen":
          listen(r);
          return;
        case "voiceStatus":
          r.ok(new JSONObject()
              .put("onlineAllowed", onlineAllowed())
              .put("onDeviceAvailable", onDeviceAvailable())
              .put("languageDiscovery", Build.VERSION.SDK_INT >= 33 && onDeviceAvailable()));
          return;
        case "voiceActivation":
          if (b.has("phrase")) {
            if (!foreground || !(b.opt("phrase") instanceof String)) {
              r.fail("La frase debe ser texto y configurarse con Núcleo abierto.");
              return;
            }
            try { saveActivation(b.getString("phrase")); }
            catch (IllegalArgumentException ex) { r.fail(ex.getMessage()); return; }
          }
          r.ok(new JSONObject().put("phrase", activationPhrase()));
          return;
        case "voiceConfig":
          if (!foreground) {
            r.fail("Abre Núcleo para ajustar el dictado.");
            return;
          }
          voiceConfig();
          r.ok(true);
          return;
        case "speak":
          stopSpeech();
          if (!voiceReady || !foreground) {
            r.ok(false);
            return;
          }
          speech = r;
          String s = b.getString("text");
          if (tts.speak(s, TextToSpeech.QUEUE_FLUSH, null, r.id) == TextToSpeech.ERROR)
            endSpeech(r.id, false);
          handler.postDelayed(() -> endSpeech(r.id, false), 10000);
          return;
        case "stop":
          getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
          stopListening();
          stopSpeech();
          r.ok(true);
          return;
        case "photo":
          takePhoto(r);
          return;
        case "saveFile":
          if (write != null) {
            r.fail("Hay un archivo en curso.");
            return;
          }
          document = Base64.decode(b.getString("data"), Base64.DEFAULT);
          write = r;
          String name = b.getString("name").replaceAll("[^A-Za-z0-9._-]", "_");
          String type =
              name.endsWith(".xlsx")
                  ? "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  : name.endsWith(".csv") ? "text/csv" : "application/json";
          try {
            startActivityForResult(
                new Intent(Intent.ACTION_CREATE_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(type)
                    .putExtra(Intent.EXTRA_TITLE, name),
                12);
          } catch (Exception e) {
            write = null;
            document = null;
            r.fail("No se pudo abrir Archivos.");
          }
          return;
        case "chat":
          String input = b.getString("text");
          if (input.length() > 6500) {
            r.fail("Reduce el texto de la idea.");
            return;
          }
          Intent intent =
              new Intent(Intent.ACTION_SEND)
                  .setType("text/plain")
                  .putExtra(Intent.EXTRA_TEXT, input)
                  .setPackage("com.openai.chatgpt");
          if (intent.resolveActivity(getPackageManager()) == null) {
            intent.setPackage(null);
            intent = Intent.createChooser(intent, "Compartir la idea con ChatGPT");
          }
          startActivity(intent);
          r.ok(true);
          return;
        case "other":
          String pkg =
              b.optString("which").equals("freepad") ? "mx.conde.freepad" :
              b.optString("which").equals("v2")
                  ? "org.nucleo.phone"
                  : "com.teamviewer.teamviewer.market.mobile";
          Intent app = getPackageManager().getLaunchIntentForPackage(pkg);
          if (app == null) {
            r.fail("La aplicación complementaria no está instalada.");
            return;
          }
          startActivity(app);
          r.ok(true);
          return;
        case "bala":
          r.fail("Configura el servidor desde Conectar.");
          return;
        default:
          final boolean link = b.optBoolean("remote")
              || action.equals("linkInfo") || action.equals("workspaceStatus")
              || action.equals("pair") || action.equals("bye");
          (link ? linkWork : work).execute(
              () -> {
                try {
                  JSONObject res =
                      new JSONObject(python.callAttr("dispatch", b.toString()).toString());
                  if (res.has("error")) r.fail(res.getString("error"));
                  else r.ok(res.get("value"));
                } catch (Exception e) {
                  r.fail("Sin respuesta del motor local.");
                }
              });
      }
    } catch (Exception ex) {
      r.fail("La operación no está disponible en este dispositivo.");
    }
  }

  private JSONObject connection(JSONObject body) throws Exception {
    JSONObject res=new JSONObject(python.callAttr("dispatch",body.toString()).toString());
    if(res.has("error"))throw new IllegalArgumentException(res.getString("error"));
    return res.getJSONObject("value");
  }
  private void remembered(String op,JSONObject b,Reply r) {
    try{
      Equipos vault=new Equipos(this);
      JSONObject saved=vault.read();
      if(op.equals("rememberedList")){
        JSONArray list=new JSONArray();
        for(Iterator<String> i=saved.keys();i.hasNext();){
          String peer=i.next();
          list.put(new JSONObject().put("peer",peer).put("project",saved.getJSONObject(peer).optString("project")));
        }
        r.ok(list);return;
      }
      if(op.equals("rememberPc")){
        JSONObject link=connection(new JSONObject().put("op","linkInfo"));
        if(link.optString("peer").isEmpty()||link.optBoolean("workspace")){
          r.fail("Conecta un solo inventario antes de recordarlo.");return;
        }
        JSONObject trust=connection(new JSONObject().put("op","remember"));
        String instance=trust.optString("instanceId",link.optString("instanceId",""));
        String linked=link.optString("instanceId","");
        if(!linked.isEmpty()&&!linked.equals(instance)){
          r.fail("Cambió la identidad de la PC. El enlace no se recordó.");return;
        }
        saved.put(trust.getString("peer"),new JSONObject()
            .put("device",trust.getString("device")).put("project",trust.getString("p"))
            .put("instanceId",instance));
        vault.save(saved);r.ok(true);return;
      }
      String addr=b.getString("peer");
      JSONObject rec=saved.optJSONObject(addr);
      if(rec==null){r.fail("Este equipo no está guardado.");return;}
      boolean forget=op.equals("forgetPc");
      JSONObject request=new JSONObject().put("op",forget?"forgetSaved":"resumeSaved")
          .put("ip",addr).put("device",rec.getString("device"));
      String expected=rec.optString("instanceId","");
      if(!expected.isEmpty())request.put("instanceId",expected);
      JSONObject info=connection(request);
      if(forget){saved.remove(addr);vault.save(saved);}
      else {
        String resumed=info.optString("instanceId","");
        if(!expected.isEmpty()&&!expected.equals(resumed)){
          connection(new JSONObject().put("op","bye"));
          r.fail("La PC tiene una identidad distinta. Vincúlala de nuevo.");return;
        }
        if(expected.isEmpty()&&!resumed.isEmpty()){
          rec.put("instanceId",resumed);vault.save(saved);
        }
      }
      r.ok(info);
    }catch(IllegalArgumentException e){r.fail(e.getMessage());}
    catch(Exception e){r.fail("No se pudo acceder a los equipos guardados.");}
  }

  private void listen(Reply r) {
    if (!foreground) {
      r.fail("Abre Núcleo para dictar.");
      return;
    }
    if (ears != null) {
      r.fail("Ya está escuchando.");
      return;
    }
    if (!onDeviceAvailable() && !onlineAllowed()) {
      r.fail("Android no ofrece dictado sin conexión en este dispositivo. Usa el teclado o activa tú el dictado en línea desde Ajustes de voz.");
      return;
    }
    ears = r;
    if (checkSelfPermission(Manifest.permission.RECORD_AUDIO)
        != PackageManager.PERMISSION_GRANTED) {
      requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, 42);
      return;
    }
    recognize(r);
  }

  @Override
  public void onRequestPermissionsResult(int c, String[] permissions, int[] results) {
    super.onRequestPermissionsResult(c, permissions, results);
    if (c == 42 && ears != null) {
      if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
        Reply r = ears;
        handler.postDelayed(
            () -> {
              if (ears == r) recognize(r);
            },
            400);
      } else {
        ears.fail("Sin permiso de micrófono. Usa el teclado.");
        ears = null;
      }
    }
  }

  boolean onlineAllowed() {
    return getPreferences(0).getBoolean("voz_en_linea_autorizada", false);
  }

  String activationPhrase() {
    return getPreferences(0).getString("voz_frase_activacion", "");
  }

  void saveActivation(String value) {
    String phrase = value.trim().replaceAll("\\s+", " ");
    if (phrase.length() > 40 || (!phrase.isEmpty() && !phrase.matches("[\\p{L}\\p{M}\\p{N} ]+")))
      throw new IllegalArgumentException("Usa una frase de hasta 40 letras o números, sin signos.");
    getPreferences(0).edit().putString("voz_frase_activacion", phrase).apply();
  }

  void activationConfig() {
    if (simple != null) simple.detener();
    stopListening();
    EditText input = new EditText(this);
    input.setSingleLine(true);
    input.setFilters(new android.text.InputFilter[] {new android.text.InputFilter.LengthFilter(40)});
    input.setHint("Sin frase");
    input.setText(activationPhrase());
    AlertDialog dialog = new AlertDialog.Builder(this)
        .setTitle("Frase de activación")
        .setMessage("Úsala antes de las órdenes durante un dictado que tú iniciaste. No activa el micrófono por sí sola. Deja el campo vacío para desactivarla.")
        .setView(input)
        .setNegativeButton("Cancelar", null)
        .setPositiveButton("Guardar", null).create();
    dialog.setOnShowListener(d -> dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
      try {
        saveActivation(input.getText().toString());
        dialog.dismiss();
      } catch (IllegalArgumentException ex) {
        input.setError(ex.getMessage());
      }
    }));
    dialog.show();
  }

  void voiceConfig() {
    if (simple != null) simple.detener();
    stopListening();
    new AlertDialog.Builder(this)
        .setTitle("Ajustes de voz")
        .setMessage("Núcleo intenta primero el dictado sin conexión. Si habilitas la opción en línea, el servicio de voz de Android puede enviar el audio a su proveedor. Solo se escucha cuando inicias el dictado con Núcleo abierto. El teclado siempre queda disponible.")
        .setNegativeButton("Cancelar", null)
        .setNeutralButton("Solo sin conexión",
            (dialog, which) -> getPreferences(0).edit().putBoolean("voz_en_linea_autorizada", false).apply())
        .setPositiveButton("Permitir en línea",
            (dialog, which) -> getPreferences(0).edit().putBoolean("voz_en_linea_autorizada", true).apply())
        .show();
  }

  private boolean onDeviceAvailable() {
    if (Build.VERSION.SDK_INT < 31) return false;
    try {
      return SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
    } catch (RuntimeException ignored) {
      return false;
    }
  }

  private static String compatibleSpanish(Locale system) {
    String language = system.toLanguageTag();
    return system.getLanguage().equals("es") && !language.equalsIgnoreCase("es-MX")
        ? language : "es-ES";
  }

  static String bestInstalledSpanish(List<String> tags, Locale system) {
    if (tags == null) return null;
    String alternate = compatibleSpanish(system), first = null, preferred = null;
    for (String raw : tags) {
      if (raw == null) continue;
      Locale parsed = Locale.forLanguageTag(raw.replace('_', '-'));
      if (!parsed.getLanguage().equals("es")) continue;
      String tag = parsed.toLanguageTag();
      if (tag.equalsIgnoreCase("es-MX")) return tag;
      if (tag.equalsIgnoreCase(alternate)) preferred = tag;
      if (first == null) first = tag;
    }
    return preferred == null ? first : preferred;
  }

  private Intent recognitionIntent() {
    return new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        .putExtra(RecognizerIntent.EXTRA_LANGUAGE, recognizerLanguage)
        .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, voiceOnDevice)
        .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3)
        .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false);
  }

  private boolean listening(Reply request, int generation) {
    return !dead && foreground && ears == request && generation == recognitionGeneration;
  }

  private void recognize(Reply request) {
    AudioRoute.start(this);
    if (!foreground || dead || ears != request) {
      if (ears == request) stopListening();
      return;
    }
    final int generation = ++recognitionGeneration;
    try {
      if (recognizer == null) {
        if (!onlineTried && onDeviceAvailable()) {
          voiceOnDevice = true;
          recognizer = SpeechRecognizer.createOnDeviceSpeechRecognizer(this);
        } else if (onlineAllowed() && SpeechRecognizer.isRecognitionAvailable(this)) {
          onlineTried = true;
          voiceOnDevice = false;
          recognizer = SpeechRecognizer.createSpeechRecognizer(this);
        } else {
          voiceFailed(request, "No hay un servicio de dictado permitido. Usa el teclado o revisa Ajustes de voz.");
          return;
        }
      }
      if (voiceOnDevice && !supportChecked && Build.VERSION.SDK_INT >= 33) {
        detectLocalLanguage(request, generation);
      } else {
        startRecognition(request, generation);
      }
    } catch (RuntimeException ex) {
      if (!tryOnline(request, generation))
        voiceFailed(request, "No se pudo iniciar el servicio de dictado. Usa el teclado o revisa Ajustes de voz.");
    }
  }

  private void detectLocalLanguage(Reply request, int generation) {
    supportChecked = true;
    final boolean[] answered = {false};
    Runnable unreported = () -> {
      if (answered[0] || !listening(request, generation)) return;
      answered[0] = true;
      // Some providers cannot enumerate support; stay on-device and try the preferred Spanish.
      startRecognition(request, generation);
    };
    try {
      recognizer.checkRecognitionSupport(
          recognitionIntent(),
          getMainExecutor(),
          new RecognitionSupportCallback() {
            @Override
            public void onSupportResult(RecognitionSupport support) {
              if (answered[0] || !listening(request, generation)) return;
              answered[0] = true;
              String installed = bestInstalledSpanish(support.getInstalledOnDeviceLanguages(), Locale.getDefault());
              if (installed == null) {
                if (!tryOnline(request, generation))
                  voiceFailed(request, "No hay un modelo de español instalado para dictado sin conexión. Instálalo en los ajustes de voz de Android o usa el teclado.");
                return;
              }
              recognizerLanguage = installed;
              ArrayList<String> other = new ArrayList<>(support.getInstalledOnDeviceLanguages());
              other.removeIf(t -> t != null && Locale.forLanguageTag(t.replace('_', '-')).toLanguageTag().equalsIgnoreCase(installed));
              detectedSpanishAlternate = bestInstalledSpanish(other, Locale.getDefault());
              startRecognition(request, generation);
            }

            @Override
            public void onError(int code) {
              unreported.run();
            }
          });
      handler.postDelayed(unreported, 4000);
    } catch (RuntimeException ex) {
      unreported.run();
    }
  }

  private void startRecognition(Reply request, int generation) {
    if (!listening(request, generation)) return;
    try {
      recognizer.setRecognitionListener(
          new RecognitionListener() {
            public void onReadyForSpeech(Bundle p) {}
            public void onBeginningOfSpeech() {}
            public void onRmsChanged(float r) {}
            public void onBufferReceived(byte[] b) {}
            public void onEndOfSpeech() {}
            public void onPartialResults(Bundle b) {}
            public void onEvent(int t, Bundle b) {}

            public void onError(int e) {
              if (!listening(request, generation)) return;
              if ((e == 12 || e == 13) && !languageFallbackUsed) {
                languageFallbackUsed = true;
                String next = voiceOnDevice && detectedSpanishAlternate != null
                    ? detectedSpanishAlternate : compatibleSpanish(Locale.getDefault());
                if (next.equalsIgnoreCase(recognizerLanguage)) next = "es-MX";
                recognizerLanguage = next;
                int retry = ++recognitionGeneration;
                releaseRecognizer();
                handler.postDelayed(
                    () -> {
                      if (listening(request, retry)) recognize(request);
                    }, 350);
                return;
              }
              if ((e == 1 || e == 2 || e == 4 || e == 5 || e == 11 || e == 12 || e == 13)
                  && tryOnline(request, generation)) return;
              if (e == SpeechRecognizer.ERROR_NO_MATCH || e == SpeechRecognizer.ERROR_SPEECH_TIMEOUT) {
                ears = null;
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                request.ok(new JSONObject());
              } else {
                voiceFailed(request, explainVoiceError(e));
              }
            }

            public void onResults(Bundle b) {
              if (!listening(request, generation)) return;
              ears = null;
              getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
              ArrayList<String> choices =
                  b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
              float[] scores = b.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES);
              try {
                request.ok(
                    new JSONObject()
                        .put("texts", choices == null ? new JSONArray() : new JSONArray(choices))
                        .put("confidence", scores == null || scores.length == 0 ? -1 : scores[0]));
              } catch (Exception e) {
                request.fail("Repite el dictado.");
              }
            }
          });
      getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
      recognizer.startListening(recognitionIntent());
      handler.postDelayed(
          () -> {
            if (listening(request, generation)) {
              voiceFailed(request, "El servicio no respondió a tiempo. Prueba otra vez o usa el teclado.");
            }
          },
          21000);
    } catch (RuntimeException ex) {
      if (!tryOnline(request, generation))
        voiceFailed(request, "No se pudo activar el reconocimiento de voz.");
    }
  }

  private boolean tryOnline(Reply request, int generation) {
    if (!listening(request, generation) || onlineTried || !onlineAllowed()
        || !SpeechRecognizer.isRecognitionAvailable(this)) return false;
    onlineTried = true;
    voiceOnDevice = false;
    recognizerLanguage = "es-MX";
    int retry = ++recognitionGeneration;
    releaseRecognizer();
    handler.postDelayed(
        () -> {
          if (listening(request, retry)) recognize(request);
        }, 350);
    return true;
  }

  private void voiceFailed(Reply request, String message) {
    if (ears != request) return;
    ears = null;
    recognitionGeneration++;
    releaseRecognizer();
    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    request.fail(message);
  }

  private String explainVoiceError(int e) {
    switch (e) {
      case 1: return "El servicio de voz agotó el tiempo de conexión.";
      case 2: return "El servicio de voz informó un problema de red.";
      case 3: return "Android no pudo usar el micrófono. Revisa si otra app lo está usando.";
      case 4: return "El proveedor de voz no respondió correctamente.";
      case 5: return "El servicio de voz canceló o rechazó la solicitud.";
      case 8: return "El servicio de voz está ocupado. Prueba otra vez.";
      case 9: return "No hay permiso de micrófono. Puedes usar el teclado.";
      case 10: return "Android limitó temporalmente las solicitudes de dictado.";
      case 11: return "Se interrumpió el servicio de voz de Android.";
      case 12: return "El servicio de voz no admite el idioma solicitado.";
      case 13: return "El español solicitado no está disponible ahora. Revisa los modelos de voz instalados.";
      default: return "Dictado detenido (" + e + "). Puedes usar el teclado.";
    }
  }

  private void releaseRecognizer() {
    SpeechRecognizer previous = recognizer;
    recognizer = null;
    if (previous != null) {
      try {
        previous.cancel();
      } catch (RuntimeException ignored) {
      }
      try {
        previous.destroy();
      } catch (RuntimeException ignored) {
      }
    }
  }

  private void stopListening() {
    AudioRoute.stop(this);
    Reply r = ears;
    ears = null;
    recognitionGeneration++;
    recognizerLanguage = "es-MX";
    languageFallbackUsed = false;
    voiceOnDevice = false;
    supportChecked = false;
    detectedSpanishAlternate = null;
    onlineTried = false;
    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    releaseRecognizer();
    if (r != null) r.fail("Escucha detenida.");
  }

  private void endSpeech(String id, boolean valid) {
    runOnUiThread(
        () -> {
          if (speech != null && speech.id.equals(id)) {
            speech.ok(valid);
            speech = null;
          }
        });
  }

  private void stopSpeech() {
    if (tts != null) tts.stop();
    if (speech != null) {
      speech.ok(false);
      speech = null;
    }
  }

  private void takePhoto(Reply r) {
    if (photo != null) {
      r.fail("Finaliza la foto anterior.");
      return;
    }
    try {
      File dir = new File(getCacheDir(), "foto");
      dir.mkdirs();
      camera = File.createTempFile("etiqueta-", ".jpg", dir);
      Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".fotos", camera);
      Intent i =
          new Intent(MediaStore.ACTION_IMAGE_CAPTURE)
              .putExtra(MediaStore.EXTRA_OUTPUT, uri)
              .addFlags(
                  Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
      photo = r;
      startActivityForResult(i, 13);
    } catch (Exception e) {
      photo = null;
      if(camera != null){camera.delete();camera=null;}
      r.fail("Cámara no disponible. Usa dictado o teclado.");
    }
  }

  private void readPhoto(File f, Reply r) {
    ocrWork.execute(
        () -> {
          try (TextRecognizer reader =
                  TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
              BarcodeScanner scan = BarcodeScanning.getClient()) {
            InputImage img = InputImage.fromFilePath(this, Uri.fromFile(f));
            LinkedHashSet<String> pieces = new LinkedHashSet<>();
            try {
              for (com.google.mlkit.vision.barcode.common.Barcode code :
                  Tasks.await(scan.process(img), 24, TimeUnit.SECONDS)) {
                if (code.getRawValue() != null) pieces.add(code.getRawValue());
              }
            } catch (Exception ignored) {
            }
            try {
              Text text = Tasks.await(reader.process(img), 24, TimeUnit.SECONDS);
              for (Text.TextBlock block : text.getTextBlocks())
                for (Text.Line line : block.getLines()) {
                  pieces.add(line.getText());
                  for (Text.Element element : line.getElements()) pieces.add(element.getText());
                }
            } catch (Exception ignored) {
            }
            if (pieces.isEmpty()) r.fail("No pude leer la etiqueta. Acércate o escribe el código.");
            else r.ok(new JSONArray(pieces));
          } catch (Exception ex) {
            r.fail("No se pudo leer la foto.");
          } finally {
            f.delete();
          }
        });
  }

  @Override
  public void onActivityResult(int req, int code, Intent result) {
    super.onActivityResult(req, code, result);
    if (req == 14 && simple != null) {
      simple.archivo(code, result);
      return;
    }
    Uri uri = (code == RESULT_OK && result != null) ? result.getData() : null;
    if (req == 11 && chooser != null) {
      chooser.onReceiveValue(
          uri != null && "content".equals(uri.getScheme()) ? new Uri[] {uri} : null);
      chooser = null;
    } else if (req == 12 && write != null) {
      byte[] bytes = document;
      Reply r = write;
      document = null;
      write = null;
      if (uri == null || !"content".equals(uri.getScheme())) {
        r.fail("Guardado cancelado.");
        return;
      }
      work.execute(
          () -> {
            try (OutputStream o = getContentResolver().openOutputStream(uri, "wt")) {
              if (o == null) throw new IOException();
              o.write(bytes);
              o.flush();
            } catch (IOException | RuntimeException ex) {
              r.fail("No se pudo escribir el archivo.");
              return;
            }
            r.ok(true);
          });
    } else if (req == 13 && photo != null) {
      Reply r = photo;
      photo = null;
      File completed = camera;
      camera = null;
      if (code == RESULT_OK && completed != null && completed.isFile()) readPhoto(completed, r);
      else {
        if(completed != null)completed.delete();
        r.fail("Foto cancelada.");
      }
    }
  }

  @Override
  protected void onResume() {
    super.onResume();
    foreground = true;
    if (web != null) web.onResume();
  }

  @Override
  protected void onStop() {
    foreground = false;
    getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    if (simple != null) simple.detener();
    stopListening();
    stopSpeech();
    if (web != null) {
      web.evaluateJavascript("window.pararVoz?.()", null);
      web.onPause();
    }
    super.onStop();
  }

  @Override
  public void onBackPressed() {
    if (simple != null && simple.atras()) return;
    if (web == null || web.getUrl() == null) {
      moveTaskToBack(true);
      return;
    }
    web.evaluateJavascript(
        "window.atrasNucleo?window.atrasNucleo():false",
        v -> {
          if (!"true".equals(v)) {
            if (web.getUrl().startsWith(ORIGIN + "/movil/inicio.html")) web.loadUrl(HOME);
            else moveTaskToBack(true);
          }
        });
  }

  @Override
  public void onDestroy() {
    dead = true;
    if (recognizer != null) recognizer.destroy();
    if (tts != null) tts.shutdown();
    if (web != null) web.destroy();
    super.onDestroy();
  }
}
