package mx.conde.nucleo;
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
