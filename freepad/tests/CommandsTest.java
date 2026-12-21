package mx.conde.freepad;

import java.util.Objects;

public final class CommandsTest {
    static int total;
    static void eq(Object a,Object b){
        if(!Objects.equals(a,b))throw new AssertionError(a+" != "+b);
        total++;
    }
    static void reject(Runnable action){
        try{action.run();throw new AssertionError("Se esperaba rechazo");}
        catch(IllegalArgumentException|ArithmeticException good){total++;}
    }
    public static void main(String[] args){
        eq(Commands.plain("¡MÁRCALE a Ana!"),"marcale a ana");
        eq(Commands.wake("Oye Freepad, abre WhatsApp"),"abre WhatsApp");
        eq(Commands.wake("fri pad pausa"),"pausa");
        eq(Commands.wake("abre WhatsApp"),"abre WhatsApp");
        eq(Commands.wake("Mi Freepad abre"),"Mi Freepad abre");
        eq(Commands.appName("la calculadora"),"calculadora");
        eq(Commands.appName("Núcleo · Proyectos"),"nucleo");
        eq(Commands.appName("Whats App"),"whatsapp");
        eq(Commands.option("dos"),2);
        eq(Commands.option("12"),12);
        eq(Commands.option("100"),-1);
        eq(Commands.phone("55 0000 0000"),"+525500000000");
        eq(Commands.phone("+1 202 555 0167"),"+12025550167");
        reject(()->Commands.phone("911"));
        reject(()->Commands.phone("*123#"));
        reject(()->Commands.phone("+15551234567;122"));
        reject(()->Commands.phone("Ana"));
        String[] text=Commands.message("Mándale un mensaje a Ana María que diga Ya llegué.");
        eq(text[0],"Ana María");eq(text[1],"Ya llegué.");
        eq(Commands.message("mensaje a Ana: Freno, 50 piezas")[1],"Freno, 50 piezas");
        eq(Commands.message("envía un mensaje por WhatsApp a Luis que diga Hola")[1],"Hola");
        eq(Commands.message("mensaje a Ana"),null);
        eq(Commands.restricted("ENVIAR"),true);
        eq(Commands.restricted("Confirmar transferencia"),true);
        eq(Commands.restricted("Permitir"),true);
        eq(Commands.restricted("Buscar"),false);
        eq(Commands.sensitive("Contraseña"),true);
        eq(Commands.sensitive("Código de verificación"),true);
        eq(Commands.math("calcula 12 por 50"),"600");
        eq(Commands.math("diez más 3 por dos"),"16");
        eq(Commands.math("cuánto es cincuenta y dos entre cuatro"),"13");
        eq(Commands.math("12.5 * (10 + 2)"),"150");
        eq(Commands.math("3,5 menos uno"),"2.5");
        eq(Commands.math("16 por ciento de 500"),"80");
        reject(()->Commands.math("2 entre 0"));
        reject(()->Commands.math("1.2.3"));
        reject(()->Commands.math("150 3"));
        reject(()->Commands.math("1+Runtime.getRuntime()"));
        System.out.println("OK · "+total+" comprobaciones del intérprete sin enviar mensajes ni llamar.");
    }
}
