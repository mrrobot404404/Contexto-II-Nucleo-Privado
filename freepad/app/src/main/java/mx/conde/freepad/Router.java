package mx.conde.freepad;

import android.Manifest;
import android.app.KeyguardManager;
import android.content.*;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.PowerManager;
import android.os.SystemClock;
import java.util.*;
import java.util.function.Consumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class Router {
    private static final String WA="com.whatsapp", BUSINESS="com.whatsapp.w4b";
    private final Context app;
    private final SharedPreferences contacts;
    private String state="",name="",phone="",body="",client="";
    private long expires;
    private Runnable expire=this::cancel;
    private final android.os.Handler handler=new android.os.Handler(android.os.Looper.getMainLooper());

    Router(Context c){
        app=c.getApplicationContext();
        contacts=app.getSharedPreferences("agenda",0);
    }
    void cancel(){
        handler.removeCallbacks(expire);
        state=name=phone=body=client="";
        expires=0;
    }
    private void pending(String action){
        state=action;expires=SystemClock.elapsedRealtime()+60000;
        handler.removeCallbacks(expire);handler.postDelayed(expire,60000);
    }
    private Context actor(){
        if(MainActivity.current!=null)return MainActivity.current;
        return Screen.active;
    }
    private void launch(Intent intent){
        Context ctx=actor();
        if(ctx==null)throw new IllegalStateException();
        ctx.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    }
    private String open(String requested){
        String key=Commands.appName(requested);
        PackageManager pm=app.getPackageManager();
        Intent query=new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        Map<String,String> matches=new LinkedHashMap<>(), alternatives=new LinkedHashMap<>();
        for(ResolveInfo info:pm.queryIntentActivities(query,0)){
            String p=info.activityInfo.packageName;
            String label=info.loadLabel(pm).toString();
            String printed=Commands.appName(label);
            if(printed.equals(key)|| (key.equals("whatsapp")&&p.equals(WA)) ||
              (key.equals("calculadora")&&p.endsWith(".calculator2")) ||
              (key.equals("nucleo")&&p.equals("mx.conde.nucleo.navlab.centro")))
                matches.put(p,label);
            else if(key.length()>=3 && printed.contains(key)) alternatives.put(p,label);
        }
        if(key.equals("nucleo")&&matches.containsKey("mx.conde.nucleo.navlab.centro"))matches.keySet().retainAll(Collections.singleton("mx.conde.nucleo.navlab.centro"));
        if(matches.isEmpty() && !alternatives.isEmpty())return "Di el nombre completo. "+Screen.limited(String.join(", ",alternatives.values()),140);
        if(matches.isEmpty())return key.equals("calculadora")?"No hay calculadora instalada. Puedes decir calcula y la operación.":"No encuentro esa aplicación.";
        if(matches.size()>1)return "Hay varias aplicaciones. "+String.join(", ",matches.values());
        String pkg=matches.keySet().iterator().next();
        Intent target=pm.getLaunchIntentForPackage(pkg);
        if(target==null)return "No puedo abrirla.";
        launch(target);
        if(pkg.startsWith("mx.conde.nucleo"))Voice.finishSoon();
        return "Abriendo "+matches.get(pkg)+".";
    }
    private boolean resolve(String raw){
        String alias=Commands.plain(raw);
        String saved=contacts.getString(alias,"");
        if(!saved.isEmpty()){name=alias;phone=saved;return true;}
        try{phone=Commands.phone(raw);name=phone;return true;}
        catch(IllegalArgumentException ex){return false;}
    }
    private String draft(){
        if(body.trim().isEmpty()||body.length()>500||Commands.sensitive(body)) {cancel();return "Escribe ese texto manualmente.";}
        pending("draft");
        return "Para "+name+", número terminado en "+phone.substring(phone.length()-4)+". "+body+". Di confirmar borrador o cancelar.";
    }
    private String confirm(String cmd){
        if(state.equals("draft") && cmd.equals("confirmar borrador")){
            client=app.getPackageManager().getLaunchIntentForPackage(WA)!=null?WA:BUSINESS;
            if(app.getPackageManager().getLaunchIntentForPackage(client)==null){cancel();return "WhatsApp no está instalado.";}
            Uri url=new Uri.Builder().scheme("https").authority("wa.me").appendPath(phone.substring(1)).appendQueryParameter("text",body).build();
            launch(new Intent(Intent.ACTION_VIEW,url).setPackage(client));
            pending("send");
            return "Revisa el chat y el texto. Para enviar di confirmar envío a "+name+".";
        }
        if(state.equals("send") && cmd.equals("confirmar envio a "+Commands.plain(name))){
            try{
                if(Screen.active==null)return "Revisa el mensaje y toca Enviar en WhatsApp.";
                return Screen.active.sendDraft(client,name,phone,body);
            }finally{cancel();}
        }
        if(state.equals("call") && cmd.equals("confirmar llamada a "+Commands.plain(name))){
            try{
                boolean granted=app.checkSelfPermission(Manifest.permission.CALL_PHONE)==PackageManager.PERMISSION_GRANTED;
                Uri uri=Uri.fromParts("tel",phone,null);
                launch(new Intent(granted?Intent.ACTION_CALL:Intent.ACTION_DIAL,uri));
                Voice.finishSoon();
                return granted?"Llamada solicitada.":"Toca llamar en el marcador.";
            }finally{cancel();}
        }
        return "No hay una confirmación coincidente. Repite el nombre exacto o di cancelar.";
    }
    void run(String original,Consumer<String> reply){
        try {
            if(app.getSystemService(KeyguardManager.class).isKeyguardLocked()||!app.getSystemService(PowerManager.class).isInteractive()){
                cancel();reply.accept("Desbloquea el teléfono.");return;
            }
            String src=Commands.wake(original);
            String cmd=Commands.plain(src);
            if(cmd.isEmpty()||cmd.length()>650){reply.accept("Repite una orden corta.");return;}
            if(SystemClock.elapsedRealtime()>expires)cancel();
            if(cmd.matches("cancelar|cancela|olvida|no")){
                cancel();reply.accept("Cancelado.");return;
            }
            if(cmd.matches("pausa|detente|parar|deja de escuchar|detener")){
                cancel();Voice.finishSoon();reply.accept("En pausa.");return;
            }
            if(cmd.startsWith("confirmar ")){reply.accept(confirm(cmd));return;}
            if(state.equals("body")&&!cmd.matches("(?:abre|llama|marca|mensaje|manda|lee|ver|calcula) .*")){
                body=src.replaceFirst("(?iu)^(?:que diga|texto|mensaje)\\s+","");reply.accept(draft());return;
            }
            cancel();
            String[] msg=Commands.message(src);
            Matcher to=Pattern.compile("^(?:manda(?:le)?|envia(?:le)?|escribe(?:le)?|dile)?\\s*(?:un |el )?(?:mensaje|whats ?app|wasap)(?: por whats ?app)? a (.+)$").matcher(cmd);
            Matcher call=Pattern.compile("^(?:llama(?:le|r)?|marca(?:le|r)?|haz una llamada)(?: a| al)? (.+)$").matcher(cmd);
            if(msg!=null||to.matches()){
                if(!resolve(msg==null?to.group(1):msg[0])){reply.accept("No encontré ese nombre. Agrégalo en Contactos de Freepad.");return;}
                if(msg==null){pending("body");reply.accept("¿Qué le digo a "+name+"?");return;}
                body=msg[1];reply.accept(draft());return;
            }
            if(call.matches()){
                if(!resolve(call.group(1))){reply.accept("Guarda ese nombre o indica el número completo.");return;}
                pending("call");reply.accept("Número terminado en "+phone.substring(phone.length()-4)+". Di confirmar llamada a "+name+".");return;
            }
            if(cmd.matches("(?:abre|abrir|inicia|lanzar|ve a|ir a) .+") || cmd.matches("selecciona (?:whats ?app|wasap|la calculadora|calculadora|nucleo)")){
                String target=cmd.replaceFirst("^(?:abre|abrir|inicia|lanzar|ve a|ir a|selecciona) ","");
                if(target.matches("(?:la )?calculadora (?:y )?(?:calcula|haz|resuelve) .+")){
                    String val=Commands.math(src.replaceFirst("(?iu)^.*?calculadora (?:y )?(?:calcula|haz|resuelve) ",""));
                    reply.accept("Resultado "+val+". "+open("calculadora"));return;
                }
                reply.accept(open(target));return;
            }
            if(cmd.matches("(?:calcula(?:r)?|cuanto (?:es|son|da)|resuelve|haz la cuenta) .*")||cmd.matches("[0-9+*/()., ×÷-]+")){
                reply.accept("Resultado "+Commands.math(src)+".");return;
            }
            if(cmd.matches("ayuda|comandos|que sabes hacer")){
                reply.accept("Abre una app. Di opciones, toca el nombre, lee pantalla, ver pantalla, atrás o calcula.");return;
            }
            Screen screen=Screen.active;
            if(screen==null){reply.accept("Para usar los controles, habilita Pantalla por voz en Freepad.");return;}
            if(cmd.matches("ver pantalla|ve la pantalla|mira (?:la )?pantalla|reconoce texto|lee la imagen|ocr")){
                screen.ocr(reply);return;
            }
            reply.accept(screen.act(cmd,src));
        }catch(IllegalArgumentException|ArithmeticException ex){cancel();reply.accept("Revisa la operación o el número.");}
        catch(Exception e){cancel();reply.accept("No pude realizar la acción. Revisa la aplicación y sus permisos.");}
    }
}
