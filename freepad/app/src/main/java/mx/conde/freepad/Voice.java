package mx.conde.freepad;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.os.*;
import android.speech.*;
import android.speech.tts.*;
import java.util.*;

public final class Voice extends Service {
    static Voice active;
    private static final String CHANNEL="voz";
    private final Handler main=new Handler(Looper.getMainLooper());
    private SpeechRecognizer speech;
    private TextToSpeech speaker;
    private boolean ready,defaultService,languageFallback,closed;
    private int misses,round;
    private Router router;
    private final BroadcastReceiver screenOff=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){finish("Sesión en pausa.");}
    };
    @Override public void onCreate(){
        super.onCreate();
        router=new Router(this);
        IntentFilter filter=new IntentFilter(Intent.ACTION_SCREEN_OFF);
        if(Build.VERSION.SDK_INT>=33) registerReceiver(screenOff,filter,Context.RECEIVER_NOT_EXPORTED);
        else registerReceiver(screenOff,filter);
    }
    @Override public IBinder onBind(Intent intent){return null;}
    static void finishSoon(){if(active!=null){Voice v=active;v.main.post(()->v.finish("Sesión detenida."));}}
    private Notification notification(){
        NotificationManager manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(CHANNEL,"Control por voz",NotificationManager.IMPORTANCE_LOW));
        PendingIntent open=PendingIntent.getActivity(this,1,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE);
        PendingIntent stop=PendingIntent.getService(this,2,new Intent(this,Voice.class).setAction("stop"),PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this,CHANNEL).setSmallIcon(R.drawable.freepad).setContentTitle("Freepad · Sesión de voz")
            .setContentText("Di «Freepad, pausa» para detener.").setContentIntent(open).setOngoing(true)
            .addAction(new Notification.Action.Builder(null,"Detener",stop).build()).build();
    }
    @Override public int onStartCommand(Intent intent,int flags,int id){
        if(intent==null||"stop".equals(intent.getAction())){finish("Micrófono detenido.");return START_NOT_STICKY;}
        if(active==this)return START_NOT_STICKY;
        try{
            if(Build.VERSION.SDK_INT>=30)startForeground(50,notification(),ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
            else startForeground(50,notification());
            active=this;
            MainActivity.status("Di «Freepad, abre WhatsApp» o «Freepad, ayuda».");
            if(checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED)throw new SecurityException();
            boolean local=Build.VERSION.SDK_INT>=31&&SpeechRecognizer.isOnDeviceRecognitionAvailable(this);
            defaultService=!local;
            if(!local&&(!allowed()||!SpeechRecognizer.isRecognitionAvailable(this))){
                finish("No hay reconocimiento local. Revisa el servicio de voz en español o usa el teclado.");return START_NOT_STICKY;
            }
            speaker=new TextToSpeech(this,status->main.post(()->{
                if(closed||speaker==null||status!=TextToSpeech.SUCCESS)return;
                ready=speaker.setLanguage(Locale.forLanguageTag("es-MX"))>=0 || speaker.setLanguage(new Locale("es"))>=0;
                speaker.setSpeechRate(1.05f);
                speaker.setOnUtteranceProgressListener(new UtteranceProgressListener(){
                    @Override public void onStart(String id){}
                    @Override public void onDone(String id){after(id);}
                    @Override public void onError(String id){after(id);}
                });
            }));
            AudioRoute.start(this);
            main.postDelayed(this::listen,700);
            main.postDelayed(()->finish("Terminó la sesión de 15 minutos."),900000);
        }catch(Exception ex){finish("No se pudo iniciar el micrófono. Abre Freepad y revisa los permisos.");}
        return START_NOT_STICKY;
    }
    boolean allowed(){return getSharedPreferences("settings",0).getBoolean("provider",false);}
    void after(String id){main.postDelayed(()->{if(!closed&&Integer.toString(round).equals(id))listen();},420);}
    void release(){if(speech!=null){SpeechRecognizer prev=speech;speech=null;prev.destroy();}}
    private void finish(String reason){
        if(closed)return;
        closed=true;round++;
        if(active==this)active=null;
        MainActivity.status(reason);
        router.cancel();main.removeCallbacksAndMessages(null);
        release();if(speaker!=null){speaker.stop();speaker.shutdown();speaker=null;}
        AudioRoute.stop(this);
        stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();
    }
    @Override public void onDestroy(){finish("Sesión detenida.");unregisterReceiver(screenOff);super.onDestroy();}
    private void respond(int gen,String message){
        if(closed||gen!=round)return;
        MainActivity.status(message);
        if(!ready && MainActivity.current==null){
            finish("Activa la voz en español para oír las respuestas fuera de Freepad.");return;
        }
        if(!ready||speaker.speak(message,TextToSpeech.QUEUE_FLUSH,null,""+gen)==TextToSpeech.ERROR){
            after(""+gen);
        }else main.postDelayed(()->{if(!closed&&round==gen)finish("Se detuvo la respuesta de voz.");},58000);
    }
    void listen(){
        if(closed || active!=this)return;
        if(getSystemService(KeyguardManager.class).isKeyguardLocked()||!getSystemService(PowerManager.class).isInteractive()){
            finish("Desbloquea y reinicia la sesión.");return;
        }
        int now=++round;
        try{
            release();
            speech=!defaultService&&Build.VERSION.SDK_INT>=31?SpeechRecognizer.createOnDeviceSpeechRecognizer(this):SpeechRecognizer.createSpeechRecognizer(this);
            speech.setRecognitionListener(new RecognitionListener(){
                @Override public void onReadyForSpeech(Bundle p){}
                @Override public void onBeginningOfSpeech(){}
                @Override public void onRmsChanged(float v){}
                @Override public void onBufferReceived(byte[] p){}
                @Override public void onEndOfSpeech(){}
                @Override public void onPartialResults(Bundle p){}
                @Override public void onEvent(int a,Bundle p){}
                @Override public void onError(int code){
                    if(closed||now!=round)return;round++;release();
                    if((code==12||code==13) && !languageFallback){
                        languageFallback=true;main.postDelayed(Voice.this::listen,450);return;
                    }
                    if((code==12||code==13||code==5) && !defaultService && allowed() && SpeechRecognizer.isRecognitionAvailable(Voice.this)){
                        defaultService=true;languageFallback=false;main.postDelayed(Voice.this::listen,550);return;
                    }
                    if((code==6||code==7||code==8) && ++misses<4){main.postDelayed(Voice.this::listen,750);return;}
                    finish((code==12||code==13)?"Falta voz en español. Revisa el idioma o el servicio autorizado.":
                        code==6||code==7?"En pausa por silencio.":"Dictado detenido ("+code+"). Revisa voz y micrófono.");
                }
                @Override public void onResults(Bundle data){
                    if(closed||now!=round)return;
                    int gen=++round;release();
                    ArrayList<String> list=data.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    String text=list==null||list.isEmpty()?"":list.get(0).trim();
                    String raw=Commands.wake(text);
                    if(raw.equals(text)||raw.isEmpty()){
                        if(++misses>=4)finish("En pausa. Antecede la orden con Freepad.");
                        else main.postDelayed(Voice.this::listen,360);
                        return;
                    }
                    misses=0;
                    float[] scores=data.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES);
                    if(scores!=null&&scores.length>0&&scores[0]>=0&&scores[0]<0.7f){
                        respond(gen,"Repite la orden.");return;
                    }
                    router.run(raw,msg->respond(gen,msg));
                }
            });
            Intent recognizer=new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE,languageFallback?"es-ES":"es-MX")
                .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS,false)
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS,1)
                .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE,!defaultService);
            speech.startListening(recognizer);
            main.postDelayed(()->{if(!closed&&round==now)finish("El servicio de voz tardó demasiado.");},30000);
        }catch(Exception e){finish("El reconocimiento de voz no está disponible.");}
    }
}
