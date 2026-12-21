# Núcleo 1.2.6 · corte mecánico de laboratorio

Base: `8028ccf9db94cd41258310ca05073ffdb561d332`. Se continúa la app 1.2.5 (`mx.conde.nucleo.navlab`; versión 9). No se sustituye la app histórica 1.1, cuyo identificador es distinto. No la retires antes de respaldar y comprobar sus datos. No se tocó ningún inventario real, teléfono ni servicio productivo.

## Abrir una sola instancia

- Windows: abre `ABRIR-NUCLEO.cmd` para el tablero o `ABRIR-INVENTARIO.cmd` para conteo. Ambos reutilizan solo una instancia 1.2.6 verificada del mismo directorio; no inician dos servicios. Puerto local 18922. Datos de conteo en `Nucleo-Inventario` bajo la cuenta del operador.
- Linux: `sh iniciar-servidor.sh` abre los dos accesos en un proceso. `sh iniciar-servidor.sh ensayo` muestra un código temporal en una consola interactiva, sin publicar la interfaz. El enlace requiere Tailscale y puede elegirse con `--puerto-enlace 18917`, `18919` o `18921`.
- Si corre otra versión en el puerto, ciérrala solo después de comprobar su catálogo, partidas, sesiones y respaldo. Las dos carpetas legadas no se fusionan: el flujo alterno bajo `.nucleo` puede contener datos distintos y se conserva intacto.
- El módulo nativo queda para contingencia. No lo retires hasta verificar que WebView, voz, cámara, archivo y recuperación realmente sirven en el Samsung.

## Elegir modelo, catálogo y voz

- `--modelo-catalogo` elige cualquier modelo **ya instalado** y anunciado como local por Ollama. Por omisión los accesos usan el Qwen ligero; la app indica si respondió el modelo o el catálogo. No descarga modelos ni inicia servicios automáticamente.
- `--ollama-url-catalogo http://127.0.0.1:11434` (solo bucle local). `--catalogo-retencion 10m` mantiene el modelo en memoria durante diez minutos; el valor por defecto es cero para liberar RAM, como antes. Reinicia el proceso para cambiar estos parámetros. También están disponibles las variables `NUCLEO_MODELO_CATALOGO`, `NUCLEO_OLLAMA_CATALOGO` y `NUCLEO_CATALOGO_RETENCION`.
- Se pueden editar familias en el archivo opcional `familias_catalogo.json` del directorio de inventario. Basarse en el ejemplo de `movil/familias_catalogo.json`. El archivo es local; un error de sintaxis se reporta y no modifica datos.
- Modo Proyectos vinculado: Conectar puede consultar qué modelos anunció el servidor autorizado. No habilita ejecución ni cambio de motores en Android. Inventario vinculado no hereda ese acceso. Una sesión aparcada no se confunde con desconexión.
- Una instalación sin catálogo dice que falta importar y conserva los datos. En Excel se puede indicar una hoja visible exacta. Ignorar metadatos de presencia y usar existencia teórica son decisiones explícitas del operador; vista previa y confirmación llevan las mismas opciones. Una referencia sin conteo queda en blanco, no se imputa cero.

## Qué no se hizo

No se cambió paleta, tipografía, orbe ni tema. No se fusionaron las dos bases de proyectos: se distinguen los proyectos de tareas del trabajo de inventario. PostgreSQL conserva transacciones y reconexión defendida; no se migra automáticamente la cola histórica JSON. La actualización de Bala es optativa y probada con servicios simulados; no se ejecutó en Bala. Un puente Ollama PC–Bala con conmutación automática requiere una frontera de autenticación y despliegue separados; no se habilita exponiendo Ollama ni abriendo otro servicio. No se conectó a VEMSI, no se importó un Excel real y no hay escritura en ERP. No se cambió el caso fijo de Faro por datos operativos.
