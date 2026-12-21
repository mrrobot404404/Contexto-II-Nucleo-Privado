package mx.conde.freepad;

import android.content.Context;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Build;

final class AudioRoute {
    private static boolean chosen;
    static void start(Context context) {
        if(Build.VERSION.SDK_INT<31 || chosen)return;
        try {
            AudioManager am=context.getSystemService(AudioManager.class);
            for(AudioDeviceInfo d:am.getAvailableCommunicationDevices()){
                int t=d.getType();
                if(t==AudioDeviceInfo.TYPE_BLUETOOTH_SCO || t==AudioDeviceInfo.TYPE_BLE_HEADSET ||
                   t==AudioDeviceInfo.TYPE_WIRED_HEADSET || t==AudioDeviceInfo.TYPE_USB_HEADSET){
                    if(am.setCommunicationDevice(d)){chosen=true;break;}
                }
            }
        }catch(RuntimeException ignored){ /* Conserva la ruta de Android. */ }
    }
    static void stop(Context context) {
        if(Build.VERSION.SDK_INT<31 || !chosen)return;
        try{context.getSystemService(AudioManager.class).clearCommunicationDevice();}
        catch(RuntimeException ignored){}
        chosen=false;
    }
}
