
from pathlib import Path
def read(n):return Path(n).read_text(encoding='utf8')
def write(n,s):Path(n).write_text(s,encoding='utf8')
def rep(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b)
java='android/app/src/main/java/mx/conde/nucleo/'
write(java+'Equipos.java',r'''package mx.conde.nucleo;
import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

final class Equipos {
  static final String A="nucleo.equipos.v1";
  private final Context app;
  Equipos(Context app){this.app=app.getApplicationContext();}
  private SecretKey key() throws Exception {
    KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
    if(ks.containsAlias(A))return (SecretKey)ks.getKey(A,null);
    KeyGenerator gen=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
    gen.init(new KeyGenParameterSpec.Builder(A,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
      .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
      .setKeySize(256).build());
    return gen.generateKey();
  }
  JSONObject read() throws Exception {
    String text=app.getSharedPreferences(A,0).getString("box","");
    if(text.isEmpty())return new JSONObject();
    byte[] blob=Base64.decode(text,Base64.NO_WRAP);
    if(blob.length<30)throw new IllegalArgumentException();
    ByteBuffer parts=ByteBuffer.wrap(blob);
    byte[] iv=new byte[12],data=new byte[blob.length-12];parts.get(iv);parts.get(data);
    Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
    c.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,iv));
    return new JSONObject(new String(c.doFinal(data),StandardCharsets.UTF_8));
  }
  void save(JSONObject value) throws Exception {
    Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.ENCRYPT_MODE,key());
    byte[] data=c.doFinal(value.toString().getBytes(StandardCharsets.UTF_8)),iv=c.getIV();
    if(iv.length!=12)throw new IllegalStateException();
    String box=Base64.encodeToString(ByteBuffer.allocate(iv.length+data.length).put(iv).put(data).array(),Base64.NO_WRAP);
    if(!app.getSharedPreferences(A,0).edit().putString("box",box).commit())throw new IllegalStateException();
  }
}
''')
n=java+'Principal.java';s=read(n)
s=rep(s,'      switch (action) {\n        case "native":','''      switch (action) {
        case "rememberedList": case "rememberPc": case "choosePc": case "forgetPc":
          if(!foreground){r.fail("Abre Núcleo para elegir un equipo.");return;}
          work.execute(()->remembered(action,b,r));return;
        case "remember": case "resumeSaved": case "forgetSaved":
          r.fail("Elige un equipo desde Conectar.");return;
        case "native":''')
a=s.index('  private void listen(Reply r)')
s=s[:a]+'''  private JSONObject connection(JSONObject body) throws Exception {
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
        saved.put(trust.getString("peer"),new JSONObject().put("device",trust.getString("device")).put("project",trust.getString("p")));
        vault.save(saved);r.ok(true);return;
      }
      String addr=b.getString("peer");
      JSONObject rec=saved.optJSONObject(addr);
      if(rec==null){r.fail("Este equipo no está guardado.");return;}
      boolean forget=op.equals("forgetPc");
      JSONObject info=connection(new JSONObject().put("op",forget?"forgetSaved":"resumeSaved").put("ip",addr).put("device",rec.getString("device")));
      if(forget){saved.remove(addr);vault.save(saved);}
      r.ok(info);
    }catch(IllegalArgumentException e){r.fail(e.getMessage());}
    catch(Exception e){r.fail("No se pudo acceder a los equipos guardados.");}
  }

'''+s[a:]
write(n,s)
n=java+'ConteoNativo.java';s=read(n)
s=rep(s,'    EditText ip = field("IP de Tailscale de la PC"), pin = field("Código de 8 dígitos");','''    LinearLayout known=new LinearLayout(a);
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
    EditText ip = field("Dirección privada de la PC"), pin = field("Código de 8 dígitos");''')
s=rep(s,'          btn("Ajustes de voz", a::voiceConfig);','          btn("Ajustes de voz", a::voiceConfig);\n          if(!peer.isEmpty()&&!workspace) btn("Recordar esta PC",()->send(obj("op","rememberPc"),(v,e)->reply(e==null?"PC guardada. La próxima vez elígela en Conectar.":e)));')
write(n,s)
n='movil/movil.js';s=read(n);dollar=chr(36);bt=chr(96)
def templ(x):return x.replace('QQ',dollar).replace('BB',bt)
s=rep(s,templ('QQ{btn("bye", "Desconectar", "close")}</section>BB;'),templ('QQ{!workspace && remote ? btn("rememberPc","Recordar esta PC","link") : ""}QQ{btn("bye", "Desconectar", "close")}</section>BB;'))
s=rep(s,'  if (app) {\n    main.innerHTML =\n      top +\n      ','  if (app) {\n    let known=[]; try { known=await send({op:"rememberedList"}); } catch {}\n    main.innerHTML =\n      top +\n      ')
s=rep(s,templ('BB<section class="card stack"><h2>Inventario en la computadora</h2>'),templ('BB<section class="card stack"><h2>Inventario en la computadora</h2>QQ{known.length ? BB<p class="sub">Equipos guardados</p>QQ{known.map(x=>BB<div class="action">QQ{btn("choosePc","Conectar a "+x.peer,"link","primary",x.peer)}QQ{btn("forgetPc","Olvidar","close","ghost",x.peer)}</div>BB).join("")}BB : ""}'))
s=rep(s,'    } else if (a === "pairStart" || a === "pairWorkspace") {','''    } else if (a === "rememberPc") {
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
    } else if (a === "pairStart" || a === "pairWorkspace") {''')
s=rep(s,templ('<p>IP privada · QQ{e(info.ip)}</p>'),templ('<p>IP privada · QQ{e(info.ip)}</p>QQ{info.remembered ? btn("revokeRemembered","Revocar equipos guardados","close","ghost") : ""}'))
write(n,s)
n='android/app/build.gradle';s=read(n);write(n,s.replace('versionCode 6','versionCode 7').replace('1.2.3-lab','1.2.4-lab'))
