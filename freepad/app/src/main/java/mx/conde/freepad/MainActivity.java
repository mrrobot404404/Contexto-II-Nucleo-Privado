package mx.conde.freepad;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.provider.ContactsContract.CommonDataKinds.Phone;
import android.provider.Settings;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.*;

public final class MainActivity extends Activity {
    static MainActivity current;
    private static final int FG=0xfff8f6ff,MUTED=0xffc4bed7,ACCENT=0xffc2a8ff,
        PANEL=0xff201e30,FIELD=0xff302b47,PURPLE=0xff6836d8,GREEN=0xff67e0ba;
    private TextView answer,screenState,state;
    private Button start;
    private Router router;
    private EditText input;
    private LinearLayout stack;
    private SharedPreferences contacts,settings;
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private GradientDrawable bg(int color,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;
    }
    private LinearLayout box(LinearLayout parent,boolean row,int color,int pad,int margin){
        LinearLayout out=new LinearLayout(this);
        out.setOrientation(row?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(row)out.setGravity(Gravity.CENTER_VERTICAL);
        out.setPadding(dp(pad),dp(pad),dp(pad),dp(pad));
        if(color!=0)out.setBackground(bg(color,22));
        if(parent!=null)add(parent,out,margin);
        return out;
    }
    private void add(LinearLayout parent,View child,int top){
        boolean horizontal=parent.getOrientation()==LinearLayout.HORIZONTAL;
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(horizontal?0:-1,-2,horizontal?1:0);
        p.setMargins(horizontal&&parent.getChildCount()>0?dp(8):0,dp(top),0,0);
        parent.addView(child,p);
    }
    private TextView label(LinearLayout parent,String txt,int size,int color,boolean bold,int gap){
        TextView v=new TextView(this);v.setText(txt);v.setTextColor(color);v.setTextSize(size);
        v.setLineSpacing(0,1.07f);if(bold)v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        add(parent,v,gap);return v;
    }
    private Button button(LinearLayout parent,String text,boolean primary,Runnable action){
        Button v=new Button(this);v.setAllCaps(false);v.setText(text);v.setTextColor(FG);
        v.setTextSize(primary?17:15);v.setMinHeight(dp(primary?56:49));v.setMinimumWidth(0);v.setMinWidth(0);
        v.setPadding(dp(10),dp(9),dp(10),dp(9));v.setBackground(bg(primary?PURPLE:FIELD,15));
        v.setOnClickListener(w->action.run());add(parent,v,10);return v;
    }
    private EditText field(LinearLayout parent,String hint){
        EditText t=new EditText(this);t.setHint(hint);t.setHintTextColor(MUTED);t.setTextColor(FG);t.setSingleLine(true);
        t.setTextSize(16);t.setBackground(bg(0xff151321,12));t.setPadding(dp(13),dp(13),dp(13),dp(13));
        t.setImeOptions(EditorInfo.IME_ACTION_GO|EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        t.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        add(parent,t,10);return t;
    }
    @Override public void onCreate(Bundle saved){
        super.onCreate(saved);
        contacts=getSharedPreferences("agenda",0);settings=getSharedPreferences("settings",0);
        router=new Router(this);
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);
        stack=box(null,false,0,20,0);
        scroll.addView(stack,new ScrollView.LayoutParams(-1,-2));
        scroll.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i;
        });
        LinearLayout top=box(stack,true,0,0,0);
        ImageView logo=new ImageView(this);logo.setImageResource(R.drawable.freepad);
        top.addView(logo,new LinearLayout.LayoutParams(dp(39),dp(39)));
        label(top,"Freepad",25,FG,true,0);
        state=label(top,"En pausa",13,ACCENT,true,0);state.setGravity(Gravity.END);
        label(stack,"Tu teléfono por voz",25,FG,true,24);
        label(stack,"Empieza cada orden con «Freepad». Di «Freepad, pausa» para terminar.",15,MUTED,false,5);
        start=button(stack,"Iniciar voz",true,this::toggle);
        LinearLayout panel=box(stack,false,PANEL,16,16);
        label(panel,"RESPUESTA",12,ACCENT,true,0).setLetterSpacing(.09f);
        answer=label(panel,"Prueba «calcula 12 por 50».",18,FG,true,8);
        answer.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        input=field(panel,"Escribe una orden");
        input.setOnEditorActionListener((v,action,event)->{
            if(action==EditorInfo.IME_ACTION_GO || event!=null && event.getAction()==KeyEvent.ACTION_DOWN){execute();return true;}return false;
        });
        LinearLayout row=box(panel,true,0,0,0);
        button(row,"Ejecutar",false,this::execute);
        button(row,"Cancelar",false,()->{router.cancel();input.setText("");if(Voice.active!=null)Voice.finishSoon();status("Cancelado.");});
        LinearLayout tools=box(stack,false,PANEL,16,14);
        screenState=label(tools,"Pantalla por voz",17,FG,true,0);
        label(tools,"Lee texto, enumera botones y toca controles visibles cuando lo pidas.",14,MUTED,false,6);
        button(tools,"Configurar pantalla",false,this::screenInfo);
        LinearLayout actions=box(stack,true,0,0,4);
        button(actions,"Contactos",false,this::addressBook);
        button(actions,"Guía de voz",false,this::help);
        button(stack,"Voz y llamadas",false,this::options);
        label(stack,"La voz se detiene al bloquear el teléfono, tras cuatro silencios o al cumplirse 15 minutos.",13,MUTED,false,16);
        setContentView(scroll);
    }
    static void status(String message){
        MainActivity a=current;
        if(a!=null){a.answer.setText(message);a.refresh();}
    }
    private void refresh(){
        boolean on=Voice.active!=null;
        start.setText(on?"Detener voz":"Iniciar voz");
        state.setText(on?"●  Escuchando":"●  En pausa");state.setTextColor(on?GREEN:ACCENT);
        screenState.setText(Screen.active==null?"Pantalla por voz · sin activar":"Pantalla por voz · activa");
        input.setEnabled(!on);
    }
    @Override protected void onResume(){super.onResume(); current=this;refresh();}
    @Override protected void onPause(){if(current==this)current=null;super.onPause();}
    @Override protected void onDestroy(){router.cancel();super.onDestroy();}
    private void execute(){
        if(Voice.active!=null){status("Pausa la voz para escribir.");return;}
        String t=input.getText().toString().trim();
        if(t.isEmpty()){input.requestFocus();return;}
        input.setText("");
        router.run(t,MainActivity::status);
    }
    private void toggle(){
        if(Voice.active!=null){Voice.finishSoon();return;}
        new AlertDialog.Builder(this).setTitle("Sesión de voz")
            .setMessage("El micrófono seguirá activo al cambiar de aplicación. Verás una notificación con Detener. Se intenta primero el reconocimiento del dispositivo. Para controlar otras pantallas activa Pantalla por voz.")
            .setPositiveButton("Iniciar",(d,w)->begin()).setNegativeButton("Cancelar",null).show();
    }
    private void begin(){
        if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO},11);return;
        }
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED){
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},12);return;
        }
        router.cancel();status("Iniciando voz…");
        try{startForegroundService(new Intent(this,Voice.class));}
        catch(Exception e){status("No se pudo iniciar el micrófono desde esta pantalla.");}
    }
    @Override public void onRequestPermissionsResult(int request,String[] p,int[] r){
        super.onRequestPermissionsResult(request,p,r);
        if(request==13){status(r.length>0&&r[0]==PackageManager.PERMISSION_GRANTED?"Llamadas tras confirmar por voz.":"Usaré el marcador para que tú llames.");return;}
        if(r.length>0&&r[0]==PackageManager.PERMISSION_GRANTED)begin();
        else status("Para una sesión visible se necesitan micrófono y notificaciones. Puedes escribir órdenes.");
    }
    private void options(){
        LinearLayout panel=box(null,false,0,20,0);
        Switch online=new Switch(this);online.setText("Permitir el servicio de voz del sistema");online.setTextColor(FG);
        online.setChecked(settings.getBoolean("provider",false));add(panel,online,0);
        label(panel,"Si falta voz local en español, este servicio puede enviar el audio a su proveedor. Reinicia la sesión para aplicar el cambio.",14,MUTED,false,8);
        boolean calls=checkSelfPermission(Manifest.permission.CALL_PHONE)==PackageManager.PERMISSION_GRANTED;
        button(panel,calls?"Revisar permiso de llamadas":"Permitir llamar tras confirmar",false,()->{
            if(calls)startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,android.net.Uri.parse("package:"+getPackageName())));
            else requestPermissions(new String[]{Manifest.permission.CALL_PHONE},13);
        });
        label(panel,"Sin ese permiso se abre el marcador. Para llamadas urgentes usa directamente el teléfono.",14,MUTED,false,8);
        new AlertDialog.Builder(this).setTitle("Voz y llamadas").setView(panel).setNegativeButton("Cancelar",null)
            .setPositiveButton("Guardar",(d,w)->settings.edit().putBoolean("provider",online.isChecked()).apply()).show();
    }
    private void screenInfo(){
        new AlertDialog.Builder(this).setTitle("Pantalla por voz")
            .setMessage("Si activas Freepad en Accesibilidad, podrá leer la ventana activa y actuar por ti. Usa tus órdenes para leer etiquetas, tocar botones, escribir y desplazarse. «Ver pantalla» toma una captura puntual y reconoce el texto localmente. No guarda capturas. Evita datos privados y detén la voz en pantallas sensibles. Puedes retirar el acceso aquí mismo.")
            .setPositiveButton("Abrir Accesibilidad",(d,w)->startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)))
            .setNegativeButton("Cerrar",null).show();
    }
    private void help(){
        new AlertDialog.Builder(this).setTitle("Prueba estas órdenes").setMessage(
            "Por voz antepón «Freepad» en cada turno. Al escribir puedes omitirlo.\n\n"+
            "Abre WhatsApp\nAbre la calculadora\nCalcula 50 por 12\nAbre Núcleo (deja libre el micrófono)\n\n"+
            "Lee pantalla · Ver pantalla\nOpciones · Toca dos\nToca Buscar · Escribe freno FT150\nBaja · Sube · Atrás · Inicio · Recientes\n\n"+
            "Mándale un mensaje a Ana que diga ya llegué\nConfirmar borrador\nConfirmar envío a Ana\n\n"+
            "Llama a Ana\nConfirmar llamada a Ana\nCancelar · Pausa").setPositiveButton("Listo",null).show();
    }
    private void addressBook(){
        String[] keys=new TreeSet<>(contacts.getAll().keySet()).toArray(new String[0]);
        String[] items=new String[keys.length+2];items[0]="Elegir un número de Contactos";items[1]="Añadir manualmente";
        for(int i=0;i<keys.length;i++)items[i+2]=keys[i]+"   ·   "+contacts.getString(keys[i],"");
        new AlertDialog.Builder(this).setTitle("Contactos de Freepad").setItems(items,(d,w)->{
            if(w==0){try{startActivityForResult(new Intent(Intent.ACTION_PICK,Phone.CONTENT_URI),18);}
                catch(Exception ex){edit("","");}}
            else if(w==1)edit("","");
            else edit(keys[w-2],contacts.getString(keys[w-2],""));
        }).setNegativeButton("Cerrar",null).show();
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=18||result!=RESULT_OK||data==null||data.getData()==null)return;
        try(Cursor cur=getContentResolver().query(data.getData(),new String[]{Phone.DISPLAY_NAME,Phone.NUMBER},null,null,null)){
            if(cur!=null&&cur.moveToFirst()){edit(cur.getString(0),cur.getString(1));return;}
        }catch(Exception ignored){}
        edit("","");
    }
    private void edit(String initial,String tel){
        LinearLayout panel=box(null,false,0,20,0);
        EditText name=field(panel,"Nombre para decir en voz alta");name.setText(initial);
        EditText phone=field(panel,"10 dígitos o + y país");phone.setInputType(InputType.TYPE_CLASS_PHONE);phone.setText(tel);
        label(panel,"Se guarda únicamente este número en Freepad. Usa nombres distintos.",14,MUTED,false,10);
        boolean existing=contacts.contains(initial)&&contacts.getString(initial,"").equals(tel);
        AlertDialog.Builder builder=new AlertDialog.Builder(this).setTitle("Contacto").setView(panel)
            .setPositiveButton("Guardar",null).setNegativeButton("Cancelar",null);
        if(existing)builder.setNeutralButton("Quitar",(d,w)->{contacts.edit().remove(initial).apply();router.cancel();Voice.finishSoon();});
        AlertDialog dialog=builder.show();
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v->{
            String key=Commands.plain(name.getText());
            if(!key.matches("[a-z0-9 ]{1,45}") || !key.matches(".*[a-z].*") || (contacts.contains(key)&&(!existing||!key.equals(initial)))){
                name.setError("Usa un nombre distinto, con letras y sin símbolos.");return;
            }
            try{
                String number=Commands.phone(phone.getText().toString());
                SharedPreferences.Editor editor=contacts.edit();
                if(existing)editor.remove(initial);
                editor.putString(key,number).apply();router.cancel();Voice.finishSoon();dialog.dismiss();status("Contacto guardado.");
            }catch(IllegalArgumentException ex){phone.setError(ex.getMessage());}
        });
    }
}
