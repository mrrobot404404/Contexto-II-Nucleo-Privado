package mx.conde.freepad;

import java.math.BigDecimal;
import java.math.MathContext;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Gramática local. Ninguna expresión se ejecuta como código. */
final class Commands {
    static String plain(CharSequence s) {
        if (s==null) return "";
        return Normalizer.normalize(s.toString(),Normalizer.Form.NFD)
            .replaceAll("\\p{M}+","").toLowerCase(Locale.ROOT)
            .replaceAll("[¡!¿?,;:]"," ").trim().replaceAll("\\s+"," ").replaceFirst("\\.$","");
    }
    static String wake(String text){
        return text.trim().replaceFirst("(?iu)^(?:oye[ ,]+)?(?:free\\s*pad|fri\\s*pad|fri\\s*pat|free\\s*pat|fripad)[\\s,:.]+","").trim();
    }
    static String appName(String name){
        String k=plain(name).replaceFirst("^(?:la |el |aplicacion |app )+","");
        if (k.matches("guasa[pb]|watsap|whats ?app|wasap|whatsapp messenger")) return "whatsapp";
        if (k.matches("calculadora|calculator"))return "calculadora";
        if (k.matches("nucleo|nucleo · proyectos"))return "nucleo";
        return k;
    }
    static String phone(String s){
        String n=s.trim().replaceAll("[\\s().-]","");
        if(n.matches("\\d{10}")) n="+52"+n;
        if(n.matches("52\\d{10}")) n="+"+n;
        if(!n.matches("\\+[1-9]\\d{7,14}"))throw new IllegalArgumentException("Usa 10 dígitos de México o un número con + y código de país.");
        return n;
    }
    static int option(String n){
        String[] vals={"cero","uno","dos","tres","cuatro","cinco","seis","siete","ocho","nueve","diez","once","doce"};
        for(int i=1;i<vals.length;i++)if(n.equals(vals[i])||n.equals(""+i))return i;
        return n.equals("una")?1:-1;
    }
    static boolean sensitive(String s){
        return plain(s).matches(".*\\b(?:contrasena|password|passcode|nip|pin|otp|cvv|cvc|clave de acceso|codigo de (?:seguridad|verificacion|autenticacion)|datos de tarjeta|frase de recuperacion|huella digital|autorizar pago)\\b.*");
    }
    static boolean restricted(CharSequence label){
        return sensitive(plain(label)) || plain(label).matches(".*\\b(?:enviar|send|remitir|publicar|post|compartir|reenviar|llamar|call|videollamada|marcar|aceptar|permitir|allow|eliminar|borrar|delete|instalar|desinstalar|comprar|pagar|transferir|pay|suscribirme|confirmar|autorizar|grant|activar|desactivar|iniciar sesion|acceder|restablecer|desbloquear|apagar|reiniciar|permisos|bloquear|depositar|conceder|dar acceso|donar|cobrar)\\b.*");
    }
    static String[] message(String text){
        String src=text.trim();
        Matcher m=Pattern.compile("(?iu)^(?:(?:env[ií]a|m[aá]nda|escr[ií]be)(?:le)?\\s+(?:un |el )?(?:mensaje|whats?\\s*app|wasap)(?: por whats?\\s*app)?|mensaje|dile|escr[ií]bele)\\s+a\\s+(.{1,60}?)(?:\\s+que (?:diga|dice)\\s*[:,]?\\s*|\\s+diciendo\\s+|\\s*[:,]\\s*|\\s+mensaje\\s+)(.{1,500})$").matcher(src);
        if(!m.matches() || m.group(2).trim().isEmpty())return null;
        return new String[]{m.group(1).trim(),m.group(2).trim()};
    }
    static String math(String raw){
        String s=plain(raw.replace(',','.')).replaceFirst("^(?:calcula(?:r)?|cuanto (?:es|son|da)|resuelve|haz la cuenta(?: de)?) ","")
             .replace("multiplicado por","*").replace("multiplica por","*").replace("por ciento","%").replace("dividido entre","/").replace("dividido por","/")
             .replace("mas","+").replace("menos","-").replace("por","*").replace("entre","/").replace("x","*").replace('×','*').replace('÷','/');
        String[] names={"cero","uno","dos","tres","cuatro","cinco","seis","siete","ocho","nueve","diez","once","doce","trece","catorce","quince","dieciseis","diecisiete","dieciocho","diecinueve","veinte","veintiuno","veintidos","veintitres","veinticuatro","veinticinco","veintiseis","veintisiete","veintiocho","veintinueve"};
        String[] tens={"","","","treinta","cuarenta","cincuenta","sesenta","setenta","ochenta","noventa"};
        for(int i=3;i<=9;i++){
            for(int k=1;k<=9;k++)s=s.replaceAll("\\b"+tens[i]+" y "+names[k]+"\\b",String.valueOf(i*10+k));
            s=s.replaceAll("\\b"+tens[i]+"\\b",String.valueOf(i*10));
        }
        for(int k=names.length-1;k>=0;k--)s=s.replaceAll("\\b"+names[k]+"\\b",String.valueOf(k));
        s=s.replaceAll("\\bcien\\b","100").replaceAll("\\bmil\\b","1000").replace(" de "," * ");
        if(s.length()>128||s.matches(".*[0-9.]\\s+[0-9.].*"))throw new IllegalArgumentException();
        Calculator c=new Calculator(s.replace(" ",""));
        BigDecimal result=c.expression();
        if(c.i!=c.s.length() || result.precision()>32 || Math.abs(result.scale())>64) throw new IllegalArgumentException();
        return result.stripTrailingZeros().toPlainString();
    }
    private static final class Calculator{
        final String s;
        int i;
        Calculator(String val){s=val;}
        boolean take(char ch){if(i<s.length()&&s.charAt(i)==ch){i++;return true;}return false;}
        BigDecimal expression(){
            BigDecimal a=product();
            while(i<s.length()){
                if(take('+'))a=a.add(product());
                else if(take('-'))a=a.subtract(product());
                else break;
            }
            return a;
        }
        BigDecimal product(){
            BigDecimal a=factor();
            while(i<s.length()){
                if(take('*'))a=a.multiply(factor());
                else if(take('/'))a=a.divide(factor(),MathContext.DECIMAL64);
                else break;
            }
            return a;
        }
        BigDecimal factor(){
            boolean neg=take('-');
            BigDecimal v;
            if(take('(')){v=expression();if(!take(')'))throw new IllegalArgumentException();}
            else{
                int j=i;
                while(i<s.length() && "0123456789.".indexOf(s.charAt(i))>=0)i++;
                v=new BigDecimal(s.substring(j,i));
            }
            if(take('%'))v=v.movePointLeft(2);
            return neg?v.negate():v;
        }
    }
}
