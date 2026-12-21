# Núcleo en Android y PC

Edición privada del 21 de diciembre de 2026 · Android 1.1.0

## Actualizar sin borrar tus datos

Si ya tienes Núcleo 1.0 de esta entrega, abre la APK 1.1 y elige **Actualizar**. Conserva el identificador y la firma. No hace falta desinstalar la versión anterior. Si tienes otras aplicaciones de prueba, abre la que se llama **Núcleo** y muestra **Nuevo proyecto**. **Núcleo · Laboratorio** pide una dirección HTTPS y pertenece a otro paquete.

El ZIP incluye una copia de la misma APK en la carpeta Android-instalador. Si tu teléfono intenta previsualizarla, descarga el archivo y ábrelo desde **Mis archivos → Descargas**. Esta entrega es privada y no se publicó en la tienda.

## Tu primer minuto

1. Instala **Nucleo-1.1-Android.apk** en Android de 64 bits, versión 9 o posterior. La aplicación aparece como **Núcleo**. Se instala por separado de la aplicación de laboratorio v2. Si Android pide permiso para abrir el instalador, revisa que sea el archivo recibido de esta entrega.
2. En **Inicio**, toca **Practicar**. Pulsa **Iniciar dictado** y permite el micrófono. Di «ele a be guion cero cero uno, cantidad doce». También puedes escribir `LAB-001 12` en el campo de código y enviar.
3. Espera «LAB-001, doce». Debe aparecer un código, doce piezas y una partida en una práctica nueva. Prueba «total» o «pausa». El ensayo y el inventario real guardan archivos diferentes.
4. Toca **Guardar copia de Excel** y elige una carpeta. Abre la hoja **Conteo** y revisa la primera partida. Repite el guardado cuando necesites otra copia al día.

## Crear un proyecto

En **Inicio → Nuevo proyecto** escribe la idea o pulsa **Dictar idea**. **Organizar idea** sugiere una estructura para inventario, análisis, entrega o un proyecto general. Puedes cambiar tipo, nombre, fechas y pasos. Pulsa **Crear proyecto** y vuelve después por **Proyectos**.

La sugerencia inicial usa reglas locales. En la interfaz completa, **Con ChatGPT** prepara un mensaje con la idea, el título y las fechas. Puedes editarlo. **Abrir ChatGPT** usa el menú de compartir de Android. Envía el mensaje si lo deseas, regresa al proyecto, pega las acciones y toca **Incorporar pasos**. El teléfono no envía automáticamente tu catálogo ni tus conteos a ChatGPT. Si escribes datos privados en la idea, también viajarán en el mensaje que elijas compartir. La aplicación no incluye una clave de API.

**Núcleo y Freefall** abre la cola, los motores y el mapa de contexto. Un proyecto de trabajo puede pasar sus pasos pendientes a la cola. El inventario abre su módulo de conteo. Las tareas que piden un modelo de texto en la cola requieren un motor disponible. El conteo no depende de un modelo de pago.

## Trabajar con la computadora como servidor

Para llevar los proyectos en la computadora desde el principio, abre **ABRIR-INVENTARIO.cmd** en Windows y elige **Conectar → Compartir proyectos**. Vincula el teléfono como se indica más abajo. La cabecera del teléfono indicará **Servidor**. Crea o abre los proyectos desde esa sesión. Una misma conexión sirve para cambiar de proyecto mientras esté activa. En este modo la computadora guarda los proyectos, valida los códigos y escribe los libros. La interfaz y el acceso al micrófono y a la cámara permanecen en el teléfono.

**Compartir proyectos** da a ese teléfono acceso de lectura y edición a todos los proyectos del módulo de esa carpeta. Incluye el conteo y la consulta de sus libros. El modo restringido **Compartir este inventario** solo permite el conteo seleccionado. Ninguno da acceso general al sistema, a las carpetas de usuario o a la administración de los motores. Un inventario nuevo sin catálogo debe recibir su archivo en la computadora.

**Plan con IA local** aparece en el detalle de un proyecto en la computadora y también en la sesión de proyectos del teléfono. Introduce lo que falta resolver y elige **Proponer pasos**. Cuando haya varios modelos locales la app te permitirá elegir. El servidor envía la idea, el título, las fechas, el tipo, los pasos y tu ajuste al servicio Ollama del propio equipo. No incluye el catálogo ni los registros de piezas. Edita la propuesta y toca **Incorporar pasos** para añadirla. Si no hay un modelo disponible, el plan inicial, la consulta y el conteo siguen funcionando. ChatGPT se usa desde el botón de compartir y no hace falta registrar una clave de API en Núcleo.

En un servidor Ubuntu sin pantalla, copia la carpeta extraída y usa Python 3.12 y Tailscale en la red privada. Desde una terminal del servidor dentro de esa carpeta puedes ejecutar una de las tres opciones.

- `sh iniciar-servidor.sh ensayo` para los códigos de práctica.
- `sh iniciar-servidor.sh inventario` para el conteo de cierre.
- `sh iniciar-servidor.sh proyectos` para los proyectos y el asistente local.

En la terminal aparecerán la IP y el código temporal. Puedes escribir `renovar` para invalidar la sesión y generar otra clave, o `cerrar` para cortar el acceso del teléfono. Mantén la terminal abierta y usa Ctrl+C al finalizar. Si el servidor carece de Tailscale, el lanzador te lo indicará. No se instala un servicio permanente. Para actualizar un catálogo en un servidor sin escritorio, abre la interfaz local desde la computadora usando un reenvío SSH privado del puerto 18922 si ya tienes acceso a ese servidor.

## Preparar el cierre

El proyecto **Inventario · cierre de año** ya existe. En **Inicio → Preparar el inventario** están el plan y las fechas editables del 26 de diciembre de 2026 al 2 de enero de 2027. Las fechas organizan el proyecto. No impiden practicar o contar fuera de ese intervalo.

**Primero elige dónde se guardará el conteo.** Si solo usarás el teléfono, sigue en **Este teléfono**. Para llevar el Excel en la computadora, usa el enlace de la sección siguiente antes de la primera captura. Cada dispositivo tiene su propia base. Al vincularlos trabajas en el proyecto elegido en la PC. Las partidas locales anteriores siguen en el teléfono y no se mezclan automáticamente.

**Usa un catálogo vigente en el equipo que llevará el libro.** La referencia incluida contiene 2,591 códigos históricos con presencia en VEMSI en el corte del 2 de noviembre de 2026. Incluye 2,587 presentes en ambos sistemas y 4 exclusivos de VEMSI. Excluye los 190 exclusivos de SAE. Solo se precargaron códigos. La coincidencia acredita presencia en el catálogo seleccionado. No consulta existencias en vivo ni modifica VEMSI.

1. Abre **Preparar el inventario → Catálogo**, o **Abrir inventario → Actualizar catálogo**. En la vista nativa abre **Preparar el inventario → Actualizar catálogo**.
2. Elige un CSV o XLSX de hasta 5 MB con una columna **Código** o **SKU** como texto y, si está disponible, **Descripción**. Usa la primera hoja. Los códigos de Excel guardados como número se rechazan para evitar pérdidas de ceros. Las filas del archivo de conciliación deben tener presencia comprobable en VEMSI.
3. Revisa la cifra de códigos únicos y aplica el catálogo. Queda fijo desde el primer movimiento, aunque lo deshagas. Si necesitas sustituirlo después, conserva tu libro y crea otro inventario.

## Contar desde Android con la PC

1. En Windows de 64 bits extrae **todo** el ZIP a una carpeta. Abre **ABRIR-INVENTARIO.cmd**. Incluye Python para Windows. Mantén la consola abierta. Si el navegador no se abre, entra en [los proyectos de esta PC](http://127.0.0.1:18922/movil/inicio.html) en esa misma computadora.
2. Conecta la PC y el teléfono a tu red privada de Tailscale. Abre el lanzador después de conectar Tailscale. Para usar el teléfono solo, omite este enlace.
3. En la PC entra en **Conectar**, selecciona **Práctica sin afectar el inventario** para ensayar o el proyecto real al iniciar el conteo, y pulsa **Compartir este inventario**. En el teléfono elige **Conectar la computadora**, escribe la IP privada que muestra la PC y el código de ocho dígitos. Toca **Vincular inventario** o **Vincular** en la vista nativa. En la PC pulsa **Ver conteo**.
4. Comprueba **PC conectada** antes de contar. Si dices solo el código, la PC puede mostrar una consulta pendiente durante un minuto. Al dar la cantidad se guarda la partida. La pantalla de la computadora se actualiza cada pocos segundos. El Excel se escribe en la carpeta **Nucleo-Inventario** de tu usuario de Windows. Puedes localizarla en **Conectar → Abrir carpeta en Windows**.
5. Termina con **Desconectar** en el teléfono o **Cerrar sesión** en la computadora. Si falló la red y aparece **Recuperar folio**, vuelve a vincular el mismo equipo y proyecto si hace falta. Recupera ese envío antes de repetirlo. El mismo folio solo se aplica una vez.

El código caduca en cinco minutos y se invalida tras cinco intentos fallidos. La sesión dura hasta ocho horas y queda ligada a un solo teléfono y al alcance elegido en la computadora. Al reiniciar el servicio o terminar el proceso de la app se necesita una nueva vinculación. Los archivos se conservan. El servicio privado se enlaza a la IP de Tailscale en el puerto 18917. El transporte HTTP se apoya en el túnel de la red privada. No publiques ese puerto en internet. El servidor local de la interfaz usa el puerto 18922. No es necesario abrir al público la pantalla ni el escritorio.

## Mientras cuentas

- Escribe la **Ubicación** al comenzar cada zona. Déjala vacía para General. El mismo código en otra ubicación crea otra partida.
- Di «código be cero tres cero cero cuatro ocho cero cero cero dos pe, cantidad doce» o escribe `B0300480002P 12`. También puedes decir primero el código y después «doce». Admite cantidades enteras desde cero.
- **Etiqueta** o **Leer etiqueta** abre la cámara. La aplicación busca texto y códigos de barras en la foto y contrasta con el catálogo. Si identifica un código único, pregunta la cantidad. Una imagen borrosa o con varios códigos requiere acercarse o cambiar de método.
- Una coincidencia clara con cantidad se registra automáticamente. Una transcripción con confianza baja o desconocida pide confirmación. Si el código no existe o la lectura es ambigua, se pide repetir. En la vista completa puedes activar **Opciones → Pedir «sí» antes de cada alta** o silenciar la respuesta hablada.
- Si el número registrado es 12 y dictas 3 en la misma ubicación, **sumar** deja 15 y **corregir** deja 3. **Cancelar** descarta esa propuesta. **Deshacer** pide confirmar el último movimiento. **Total**, **repetir** y **pausa** están disponibles durante el dictado.
- Mantén Núcleo visible durante el dictado. Se detiene al cambiar de aplicación o tras varios silencios. Android aporta el reconocimiento y la voz en español de México. El servicio configurado en tu dispositivo puede requerir internet. Si falta el servicio, usa el teclado. La cámara procesa etiquetas con ML Kit en el dispositivo.
- Si Android no puede cargar la vista web, la vista nativa conserva los mismos inventarios. También puedes elegirla en **Conectar → Conteo nativo**. Para volver, toca **Abrir interfaz completa**.

## Excel y respaldo

La base local conserva el conteo. Cada cambio regenera el libro con las hojas **Conteo** y **Movimientos**. Conteo muestra el total vigente por código y ubicación. Movimientos permite aclarar sumas, correcciones y reversiones. Si Excel bloquea la escritura en Windows, cierra el libro. La aplicación volverá a intentarlo al consultar el estado o guardar una copia. Usa copias para añadir notas o fórmulas.

En Android el original queda en el espacio privado de la aplicación y **Guardar copia de Excel** crea una copia externa del momento. Exporta antes de desinstalar, borrar datos o cambiar de dispositivo. En la PC puedes respaldar la carpeta completa con el servidor cerrado. El Excel no sustituye la base de proyectos.

## Alcance y mantenimiento

El enlace comprende la consulta y captura de inventario y, cuando lo eliges, los proyectos y las propuestas de IA. En la interfaz completa hay accesos para abrir TeamViewer o Núcleo v2 si ya están instalados y para abrir la dirección privada de Bala si el servicio está activo. El paquete no instala agentes de control remoto, no toma control general de la PC y no modifica producción. La prueba de Freefall opera en el entorno ficticio Faro.

El código, la APK y el ZIP son privados. Incluyen los códigos históricos y una dirección de red del laboratorio. No se incluye la clave de firma ni contraseñas de los sistemas.

- **Windows** usa el lanzador de inventario como entrada principal. **ABRIR-NUCLEO.cmd** conserva la entrada del laboratorio anterior con almacenamiento separado. Para pasar al tablero sin cambiar de datos entra por **Núcleo y Freefall** dentro del lanzador de inventario.
- **Linux o Ubuntu** con Python 3.12 puede iniciar el flujo integrado con `python3 nucleo.py --port 18922 --inventario`. Para el módulo independiente usa `python3 inventario_pc.py`. Elige un solo proceso para cada carpeta. El servidor de interfaz escucha en el propio equipo. El teléfono se vincula con la IP privada y el código.
- **Compilación** en la carpeta `android` se usa JDK 21, Android SDK 36 y `./gradlew :app:assembleDebug` o `gradlew.bat :app:assembleDebug`. La primera compilación descarga las dependencias. Una firma distinta no puede actualizar la APK de esta entrega.
- **Verificación** usa `python -m unittest -v` con las dependencias de pruebas. Los recorridos `prueba_movil.py` y `prueba_recorrido.py` requieren Chromium y Playwright. La variable `NUCLEO_CHROMIUM` admite la ruta al ejecutable.
- **Resultados** en [PRUEBAS-ANDROID.md](PRUEBAS-ANDROID.md). Las notas previas de Freefall y de Bala se conservan como histórico.
