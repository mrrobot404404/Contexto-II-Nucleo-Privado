# Núcleo 1.1 · Android y servidor
21 de diciembre de 2026. La base es el corte privado `a65c586`.

## Cambios de esta actualización

Se contrastaron el paquete de preparación de la tienda, el cliente de compatibilidad `mx.conde.nucleo.compat` y la implementación completa `mx.conde.nucleo`. El cliente de compatibilidad solo abre una página remota. La 1.1 parte del proyecto completo y conserva la firma de su versión 1.0. Incluye soporte para la navegación Atrás del sistema, compilación con SDK 36, mínimo 28, versión 2 y dos arquitecturas de 64 bits. No se habilitaron privilegios de administración ni servicios de accesibilidad.

- **58 pruebas automáticas correctas**. El [listado](evidencia/v11/unittest.txt) comprende los 52 casos anteriores y seis nuevos de servidor. Se probaron la edición de dos proyectos con la misma sesión, la revocación del enlace, el alcance limitado de un inventario, el rechazo de operaciones ajenas al módulo, respuestas del modelo inválidas y la continuidad del conteo sin modelo.
- **Actualización de los datos**. El [ensayo de migración](evidencia/v11/actualizar.txt) guarda doce piezas con el motor 1.0 del commit a65c586. Otro proceso abre la misma carpeta con la versión 1.1, reenvía el primer folio, añade cuatro piezas de otro código y comprueba dieciséis piezas y dos movimientos en el Excel. Es una prueba con datos ficticios en Linux. Para repetirla usa `python prueba_actualizar.py RUTA_DE_LA_1_0` en la carpeta de la versión 1.1.
- **Dos interfaces**. [El recorrido con teléfono simulado y PC](evidencia/v11/lan11.log) usa el cliente y servidor HTTP locales. Se creó el proyecto desde la vista del teléfono, se eligió un modelo de prueba, se incorporó su [propuesta editable](evidencia/v11/propuesta.png) y se contaron 12 piezas. [La PC](evidencia/v11/pc-resultado.png) actualizó el libro y [el teléfono](evidencia/v11/telefono-resultado.png) mostró la confirmación. La sesión se cerró. El almacenamiento local del teléfono quedó separado.
- **Servidor sin escritorio**. [La prueba de consola](evidencia/v11/terminal-out.txt) creó un código de vinculación, lo renovó, rechazó la sesión anterior, generó el Excel y revocó el acceso. El transporte se simuló en bucle local sin tocar la red del usuario.
- **Regresión**. Se repitieron las [tres modalidades de interfaz](evidencia/v11/gui11.log) y el [recorrido de la cola de laboratorio](evidencia/v11/recorrido.json). La inferencia fue simulada y no se generaron cobros.
- **Volumen**. Se procesaron [2,591 códigos con 46,622 piezas ficticias](evidencia/v11/volumen.txt) por el motor de servidor. Se regeneró el Excel en cada alta y se cerró y reabrió la base. Se compararon las 2,591 partidas con el diccionario de referencia y se comprobaron los 2,591 movimientos. El proceso tardó 82.9 segundos en el entorno de desarrollo. El tiempo excluye la voz y la red. Los datos se eliminaron al cerrar el directorio temporal. Para repetir el ensayo usa `python prueba_catalogo.py`.
- **Componentes**. Se cotejaron 60 archivos internos de la APK con el proyecto y se comprobó la alineación de los segmentos de carga de las 10 bibliotecas ARM64 incluidas en la carpeta nativa. El [informe técnico](evidencia/v11/paquete.json) incluye el SHA-256.
- **Archivos**. [Firma y metadatos del APK](evidencia/v11/firmado11.txt). El ZIP trae el código de compilación, el programa de PC y el instalador Android. El archivo VERSION.txt identifica el nuevo commit.

## Comprobación en dispositivo virtual

En Android 17 AOSP, API 37 y arquitectura x86_64, se instaló el paquete 1.0 y se aplicó la actualización firmada 1.1 sin desinstalar. Android informó la versión 1.1.0 y el código de versión 2. El [SHA-256 obtenido del archivo instalado](evidencia/v11/dispositivo17.json) coincide con el de la APK que se entrega. En la [pantalla de inicio](evidencia/v11/android17-inicio.png) se comprobó el acceso a Nuevo proyecto, las fechas del inventario y los 2,591 códigos históricos. Al pulsar Practicar se abrió el [ensayo independiente](evidencia/v11/android17-practica.png) con cero piezas.

Se ingresó `LAB-001 12` desde el teclado Android. La [vista de práctica](evidencia/v11/android17-conteo.png) mostró una partida, un código y doce piezas. Se pulsó Guardar copia de Excel y se eligió Descargas en el selector de Android. Se extrajo el [libro creado](evidencia/v11/Inventario-ensayo-17.xlsx) desde el emulador y se abrió con openpyxl. La hoja Conteo tiene una partida LAB-001 con doce piezas y la hoja Movimientos un único registro con la misma clave, doce piezas y total final de doce.

El emulador se ejecutó sin aceleración de hardware y mostró avisos de demora del sistema y de Android System UI durante el arranque. Se eligió esperar. El recorrido posterior se hizo en la vista nativa. La prueba no mide la velocidad del dispositivo físico ni certifica su micrófono, el servicio de reconocimiento de voz, su cámara ni la instalación desde una tienda.

### Reproducir el ensayo

En Linux, instala las dependencias de pruebas en un entorno aislado, usa Python 3.12 y configura la ruta de Chromium mediante NUCLEO_CHROMIUM. Ejecuta `python -m unittest -v`, `python prueba_movil.py`, `python prueba_servidor.py`, `python prueba_terminal.py` y `python prueba_recorrido.py`. La prueba de terminal usa una pseudoterminal Unix. Usa solo datos de demostración y carpetas temporales.

## Histórico de la versión 1.0

21 de diciembre de 2026. Base local de Núcleo con Freefall `08c6c16`. Para abrir los proyectos consulta [INICIO.md](INICIO.md).

## Qué cambió

Se revisaron el código de Núcleo con Freefall, la aplicación de laboratorio v2, la entrega de ventana aislada para Windows y el prototipo de inventario por voz. Esta versión añade proyectos, dictado, captura de etiquetas, validación por catálogo, conteo por ubicación, Excel y una sesión limitada al inventario que comparta la computadora. Se mantuvieron la cola y la reproducción de Faro como laboratorio. Los accesos a otras herramientas requieren que estén instaladas y configuradas.

La referencia inicial procede del archivo privado `inventarios_corte_2026-11-02_1500 (1).xlsx`. El lector del programa reconoció los 2,591 códigos con presencia en VEMSI en ese archivo. La aplicación lleva los códigos sin saldos, precios ni cantidades. El catálogo real al día del inventario depende de la exportación vigente que se elija.

## Qué se comprobó

- Android 15 en emulador x86_64. Instalación, arranque, práctica, captura por teclado, actualización de la aplicación conservando la primera partida y exportación por el selector de documentos del sistema. Se comparó el SHA-256 del APK instalado con el de la entrega. Se comprobó la firma con apksigner y la alineación con zipalign.
- El [libro extraído del emulador](evidencia/android/Inventario-ensayo.xlsx) se abrió con un lector independiente. Hay dos registros en Conteo y dos en Movimientos. LAB-001 conserva 12 piezas tras la actualización y 0007 conserva los ceros iniciales y sus 4 piezas. Suman 16. La práctica está aislada del proyecto real.
- [52 pruebas](evidencia/android/unittest.txt) con éxito. Incluyen arranque del servicio integrado con almacenamiento temporal, coincidencia exacta, alternativas de voz incompatibles, lectura de etiquetas simuladas, cantidades, reenvíos concurrentes, restricciones de la sesión, libro ocupado, corrección, reversión y separación entre ubicaciones. El cliente y el servidor intercambiaron solicitudes HTTP mediante bucle local para probar la vinculación.
- [Recorridos de interfaz](evidencia/android/mrun.log) en Chromium para escritorio independiente, móvil con puente simulado y Núcleo integrado. Anchos de 320, 360, 375, 412, 480, 768 y 1366 píxeles. Se probaron la idea de análisis, su plan, el regreso desde la cola, la actualización del catálogo, la consulta previa al conteo compartido, el guardado y la reapertura. La voz y la cámara de este recorrido usan entradas controladas.
- [Recorrido de la cola](evidencia/android/recorrido-lab.json) con diez tareas terminadas y dos errores previstos. Se probó una interrupción y una respuesta inválida. El modelo respondió desde un servidor ficticio y la pantalla de trabajo era de laboratorio.

## Evidencia visual

[Inicio en emulador](evidencia/android/apk-inicio.png) · [Estado conservado](evidencia/android/apk-count.png) · [Segundo código](evidencia/android/apk-plus.png) · [Vista móvil completa simulada](evidencia/android/movilhome.png) · [Consulta recibida por la PC](evidencia/android/integradoconsulta.png)

## Límites

En el emulador sin aceleración se cerró el proceso de Android System WebView 124 al arrancar la versión de prueba. Se añadió una pantalla nativa independiente para x86_64 y como respaldo si la vista web no responde en un teléfono. El recorrido directamente en Android utilizó esa pantalla. La vista web completa se probó en Chromium con el puente de Android simulado.

No se realizó una prueba física del procesador ARM64, del micrófono, del altavoz, de la cámara ni de la red Tailscale del usuario. El dispositivo necesita un servicio Android de reconocimiento y una voz en español para el modo hablado. La ejecución de Windows mediante Wine no pudo iniciarse en este entorno. Se probaron el proceso de escritorio y el Excel en Linux y se verificó el paquete Python de Windows contra el resumen publicado por su proveedor. La distribución para Windows de 64 bits incluye el intérprete y su licencia en `runtime-win64`. Se añadió la raíz del proyecto a `python312._pth` para resolver sus módulos.

El código del laboratorio queda en una rama local. Esta entrega no instala servicios en Bala, no publica puertos de producción, no cambia VEMSI ni toca la rama principal. El enlace de conteo no incluye un clon de escritorio remoto universal.
