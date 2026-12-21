package mx.conde.freepad;

import android.accessibilityservice.AccessibilityService;
import android.app.KeyguardManager;
import android.graphics.Bitmap;
import android.graphics.Rect;
import android.hardware.HardwareBuffer;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.os.SystemClock;
import android.view.Display;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityWindowInfo;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.util.*;
import java.util.function.Consumer;

public final class Screen extends AccessibilityService {
    static Screen active;
    private String lastPackage="";
    private int lastWindow=-1;
    private long numberedAt;
    private int[] numbers;
    private boolean reading;

    @Override protected void onServiceConnected(){active=this;}
    @Override public void onInterrupt(){forget();}
    @Override public void onDestroy(){if(active==this)active=null;forget();super.onDestroy();}
    @Override public void onAccessibilityEvent(AccessibilityEvent event){
        // Nunca recorrer, almacenar ni retransmitir la pantalla por un evento.
        if(lastWindow!=-1 && lastWindow!=event.getWindowId())forget();
    }
    void forget(){numbers=null;lastWindow=-1;lastPackage="";}
    boolean unlocked(){
        return !getSystemService(KeyguardManager.class).isKeyguardLocked() && getSystemService(PowerManager.class).isInteractive();
    }
    static String string(CharSequence t){return t==null?"":t.toString().trim();}
    static String label(AccessibilityNodeInfo n){
        String t=string(n.getContentDescription());
        if(t.isEmpty())t=string(n.getText());
        return t;
    }
    private static String id(AccessibilityNodeInfo n){return string(n.getViewIdResourceName()).replaceFirst(".*/","").replace('_',' ');}
    private static int fingerprint(AccessibilityNodeInfo n){
        Rect r=new Rect();n.getBoundsInScreen(r);
        return Objects.hash(label(n),id(n),r,n.getWindowId());
    }
    private static boolean safeApp(String pkg){
        return !pkg.isEmpty() && !pkg.matches(".*(?:permissioncontroller|\\.settings(?:\\..*)?$|systemui|packageinstaller|bank|banco|bbva|banorte|banamex|santander|wallet|paypal|mercadopago|authenticator|password|passkey|bitwarden|android\\.vending|google\\.android\\.gms|nfc|keyguard|dialer|incallui|\\.telecom|\\.pay\\.).*");
    }
    static class View {
        final List<AccessibilityNodeInfo> all=new ArrayList<>(),taps=new ArrayList<>();
        final String pkg; final int window;
        View(AccessibilityNodeInfo root){
            pkg=string(root.getPackageName());window=root.getWindowId();
        }
    }
    private View inspect(){
        if(!unlocked())return null;
        AccessibilityNodeInfo root=getRootInActiveWindow();
        if(root==null)return null;
        View view=new View(root);
        if(!safeApp(view.pkg))return null;
        AccessibilityWindowInfo win=root.getWindow();
        if(win!=null && win.getType()!=AccessibilityWindowInfo.TYPE_APPLICATION)return null;
        ArrayDeque<AccessibilityNodeInfo> queue=new ArrayDeque<>();
        queue.add(root);
        int visited=0;
        while(!queue.isEmpty()){
            AccessibilityNodeInfo n=queue.remove();
            if(++visited>700)return null;
            if(n.isPassword() || Commands.sensitive(label(n)) || Commands.sensitive(id(n)) ||
                (Build.VERSION.SDK_INT>=34 && n.isAccessibilityDataSensitive()))return null;
            if(n.isVisibleToUser() && view.pkg.equals(string(n.getPackageName()))){
                view.all.add(n);
                if(n.isClickable()&&n.isEnabled()&&!label(n).isEmpty()&&!Commands.restricted(label(n))&&!Commands.restricted(id(n)))view.taps.add(n);
            }
            if(n.getChildCount()+queue.size()>700)return null;
            for(int i=0;i<n.getChildCount();i++){
                AccessibilityNodeInfo c=n.getChild(i);
                if(c!=null)queue.add(c);
            }
        }
        return view;
    }
    static final String BLOCKED="Esta pantalla no está disponible. Usa el control manual.";
    static String limited(String v,int limit){return v.length()<=limit?v:v.substring(0,limit)+"…";}
    static boolean same(View a,View b){return a!=null && b!=null && a.pkg.equals(b.pkg) && a.window==b.window;}
    private boolean perform(View v,AccessibilityNodeInfo node,int action,Bundle args){
        if(!unlocked()||node==null||!node.refresh()||!node.isVisibleToUser()||!node.isEnabled()||node.isPassword())return false;
        AccessibilityNodeInfo root=getRootInActiveWindow();
        if(root==null || !v.pkg.equals(string(root.getPackageName())) || root.getWindowId()!=v.window || node.getWindowId()!=v.window)return false;
        forget();
        return node.performAction(action,args);
    }
    String press(View v, AccessibilityNodeInfo target){
        int stamp=fingerprint(target);
        if(!target.refresh()||stamp!=fingerprint(target)||Commands.restricted(label(target))||Commands.restricted(id(target)))return "Comprueba ese control en pantalla.";
        return perform(v,target,AccessibilityNodeInfo.ACTION_CLICK,null)?"Hecho.":"La pantalla cambió.";
    }
    String act(String command,String original){
        if(!unlocked())return BLOCKED;
        int system=0;
        if(command.matches("atras|vuelve|volver|regresa")) system=GLOBAL_ACTION_BACK;
        if(command.matches("inicio|ir al inicio|pantalla de inicio"))system=GLOBAL_ACTION_HOME;
        if(command.matches("recientes|aplicaciones recientes|multitarea"))system=GLOBAL_ACTION_RECENTS;
        if(system!=0){forget();return performGlobalAction(system)?"Listo.":"No disponible.";}
        View v=inspect();if(v==null)return BLOCKED;
        if(command.matches("lee( la)? pantalla|que ves|leer pantalla|lee en voz alta")){
            LinkedHashSet<String> texts=new LinkedHashSet<>();
            for(AccessibilityNodeInfo n:v.all)if(!n.isEditable()&&!label(n).isEmpty()){
                texts.add(limited(label(n),110));if(texts.size()==18)break;
            }
            return texts.isEmpty()?"Sin etiquetas. Prueba ver pantalla.":limited(String.join(". ",texts),560);
        }
        if(command.matches("opciones|enumera|enumera botones|botones|que puedo tocar|muestra opciones|numerar")){
            lastWindow=v.window;lastPackage=v.pkg;numberedAt=SystemClock.elapsedRealtime();
            numbers=new int[Math.min(v.taps.size(),12)];
            StringBuilder sb=new StringBuilder();
            for(int i=0;i<numbers.length;i++){
                AccessibilityNodeInfo n=v.taps.get(i);numbers[i]=fingerprint(n);
                sb.append(i+1).append(", ").append(limited(label(n),36)).append(". ");
            }
            return numbers.length==0?"No hay botones con etiqueta.":sb.toString();
        }
        if(command.matches("(?:desliza |desplaza |scroll )?(?:hacia )?(?:baja|sube|abajo|arriba|adelante|siguiente|anterior)")){
            boolean back=command.matches(".*(arriba|sube|anterior)");
            for(AccessibilityNodeInfo n:v.all)if(n.isScrollable()&&perform(v,n,back?AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD:AccessibilityNodeInfo.ACTION_SCROLL_FORWARD,null))return "Listo.";
            return "Llegaste al límite o no hay desplazamiento.";
        }
        if(command.startsWith("escribe ")||command.startsWith("dicta ")){
            String text=original.trim().replaceFirst("^\\S+\\s+","");
            if(text.isEmpty()||text.length()>500||Commands.sensitive(text))return "Escribe ese contenido manualmente.";
            for(AccessibilityNodeInfo n:v.all) if(n.isEditable()&&n.isFocused()&&!n.isPassword()){
                if(!string(n.getText()).isEmpty()&&!n.isShowingHintText())return "El campo ya tiene contenido. Vacíalo para dictar.";
                Bundle data=new Bundle();data.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,text);
                return perform(v,n,AccessibilityNodeInfo.ACTION_SET_TEXT,data)?"Texto escrito.":"No se pudo escribir.";
            }
            return "Selecciona un campo de texto vacío.";
        }
        String name=command.replaceFirst("^(?:toca|pulsa|presiona|selecciona|elige|opcion) (?:el boton |la opcion |opcion |numero )?","");
        if(name.equals(command))return "Di opciones, lee pantalla o toca y el nombre del control.";
        int index=Commands.option(name)-1;
        if(index>=0){
            if(numbers==null||!lastPackage.equals(v.pkg)||v.window!=lastWindow||SystemClock.elapsedRealtime()-numberedAt>30000 ||
                    index>=numbers.length||index>=v.taps.size()||numbers[index]!=fingerprint(v.taps.get(index)))return "Vuelve a pedir opciones.";
            return press(v,v.taps.get(index));
        }
        if(Commands.restricted(name))return "Usa el control manual para esa acción.";
        ArrayList<AccessibilityNodeInfo> hits=new ArrayList<>();
        for(AccessibilityNodeInfo n:v.taps) if(Commands.plain(label(n)).equals(name))hits.add(n);
        if(hits.isEmpty())return "No veo ese botón. Di opciones.";
        if(hits.size()!=1)return "Hay varias coincidencias. Di opciones.";
        return press(v,hits.get(0));
    }

    /** Solo tras una solicitud explícita. Nunca toca por coordenadas inferidas del OCR. */
    void ocr(Consumer<String> cb){
        if(reading){cb.accept("Estoy leyendo.");return;}
        if(Build.VERSION.SDK_INT<30){cb.accept("Usa lee pantalla.");return;}
        View v=inspect();
        if(v==null){cb.accept(BLOCKED);return;}
        final int window=v.window;final String pkg=v.pkg;
        reading=true;
        try{
            takeScreenshot(Display.DEFAULT_DISPLAY,getMainExecutor(),new TakeScreenshotCallback(){
                @Override public void onFailure(int code){reading=false;cb.accept("Android no permite la captura aquí.");}
                @Override public void onSuccess(ScreenshotResult result){
                    Bitmap pixels;
                    try(HardwareBuffer buffer=result.getHardwareBuffer()){
                        Bitmap hardware=Bitmap.wrapHardwareBuffer(buffer,result.getColorSpace());
                        if(hardware==null)throw new IllegalStateException();
                        pixels=hardware.copy(Bitmap.Config.ARGB_8888,false);
                        hardware.recycle();
                    }catch(Exception e){reading=false;cb.accept(BLOCKED);return;}
                    try{
                        TextRecognizer client=TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
                        client.process(InputImage.fromBitmap(pixels,0)).addOnCompleteListener(task->{
                            reading=false;client.close();pixels.recycle();
                            View now=inspect();
                            String t=task.isSuccessful()?task.getResult().getText().replace('\n',' '):"";
                            if(now==null || now.window!=window || !pkg.equals(now.pkg)|| Commands.sensitive(t)){
                                cb.accept(BLOCKED);
                            }else cb.accept(t.trim().isEmpty()?"Sin texto visible.":limited(t,560));
                        });
                    }catch(Exception ex){pixels.recycle();reading=false;cb.accept("Lectura no disponible.");}
                }
            });
        }catch(Exception e){reading=false;cb.accept(BLOCKED);}
    }

    /** No usa posiciones, último chat, coincidencias parciales ni botones genéricos. */
    String sendDraft(String expectedPackage,String contact,String number,String text){
        View v=inspect();
        String denied="Verifica el destinatario y toca Enviar en WhatsApp.";
        if(v==null||!v.pkg.equals(expectedPackage)||!expectedPackage.matches("com\\.whatsapp(?:\\.w4b)?"))return denied;
        boolean header=false,body=false;AccessibilityNodeInfo send=null;
        for(AccessibilityNodeInfo n:v.all){
            String key=id(n), val=string(n.getText());
            if(key.matches("conversation contact name|conversation title|contact name")){
                if(Commands.plain(val).equals(Commands.plain(contact))||val.replaceAll("[^0-9]","").equals(number.substring(1)))header=true;
                else return denied;
            }
            if(key.equals("entry")&&n.isEditable()&&val.equals(text))body=true;
            if(key.equals("send")&&n.isClickable()&&n.isEnabled()&&Commands.plain(label(n)).matches("enviar|send")){
                if(send!=null)return denied;send=n;
            }
        }
        if(!header||!body||send==null)return denied;
        return perform(v,send,AccessibilityNodeInfo.ACTION_CLICK,null)?"Pulsé Enviar. Revisa el estado en WhatsApp.":denied;
    }
}
