# Núcleo · Android y computadora

**Empieza en [EMPEZAR.html](EMPEZAR.html)** y consulta [INICIO.md](INICIO.md) para ver las opciones de conexión. Para contar desde el teléfono con el Excel en Windows abre **ABRIR-INVENTARIO.cmd** después de extraer el ZIP completo. La aplicación 1.1 se entrega por separado y también dentro de Android-instalador. Los resultados están en [PRUEBAS-ANDROID.md](PRUEBAS-ANDROID.md).

Las siguientes notas corresponden a la mesa de laboratorio anterior. Algunos archivos de presentación y respaldo pertenecen a aquella entrega.

# Núcleo con Freefall

Edición de laboratorio del 20 de diciembre de 2026. Usa encargos ficticios. Todo el recorrido básico funciona con Python 3.12 y los archivos de esta carpeta.

## Primera ejecución

1. Descomprime el paquete completo. En Windows abre `ABRIR-NUCLEO.cmd`. En Ubuntu con escritorio ejecuta `sh abrir-nucleo.sh`.
2. El tablero se abre en [127.0.0.1, puerto 18912](http://127.0.0.1:18912/). Deja la consola abierta mientras trabajas.
3. Pulsa **Probar lote Faro**. Con la configuración inicial se completan tres tareas locales. Freefall escribe dos notas en una pantalla ficticia. La tercera tarea clasifica un acta de ejemplo. El resultado esperado es **3 terminadas y 0 fallidas** en un buzón vacío.
4. Abre **Informe de prueba listo** y pulsa **Reproducir**. Examina la nota, el folio, los estados y el resultado. **Descargar ficha** guarda los datos de la tarea en JSON.

Si falta el lanzador de Python en Windows, el archivo de arranque intenta usar `python` del sistema. También puedes arrancar con `python -X utf8 nucleo.py --abrir`. Para detener el servicio de consola, usa Ctrl+C. En Linux sin escritorio basta `python3 nucleo.py`.

El archivo HTML de presentación entregado por separado permite explorar el ensayo guardado y reproducir sus clics sin instalar nada. El tablero operativo requiere el servicio Python.

## Trabajo diario

- En **Nueva tarea**, introduce de una a cien tareas por lote. Escoge un proyecto y una prioridad o combina ambos por línea. Un ejemplo para pegar con rutas automáticas es el siguiente.

```text
Faro | alta | Visual: Informe de prueba listo
Faro | normal | Planear la reunión de seguimiento
Ensayo | baja | Visual: Preparar el siguiente ejemplo
```

- **Visual** escribe una línea de hasta 300 caracteres en el formulario ficticio. La línea de planeación requiere un modelo local. Si falta, queda en espera con el motivo visible y las otras dos pueden terminar.
- **Inicio** muestra el trabajo en curso, la actividad reciente y el siguiente encargo elegible. **Tareas** permite buscar, filtrar por estado y retirar una tarea aún pendiente. Pausar detiene el siguiente despacho. Una tarea ya iniciada puede terminar.
- **Motores** permite asignar modelos y capacidades. La selección se fija al iniciar cada tarea. Tras tres fallos consecutivos de un motor, el programa lo pausa un minuto y busca trabajo elegible. El despacho se pausa cuando queda menos del 15 % de disco libre en la unidad de estado.
- **Proyectos** permite editar presupuesto de referencia en MXN y cuota de contexto en bytes. Cambiar el presupuesto conserva el gasto autorizado en cero. La cuota limita la selección de fuentes.
- En **Contexto**, elige un proyecto y agrega decisiones, requisitos, procedimientos y evidencias. La selección incorpora las decisiones vigentes, dependencias y hasta cinco coincidencias por texto. Una contradicción o una fuente obligatoria que exceda la cuota bloquea esa tarea. El historial conserva versiones. JSONL permite intercambiar nodos de un solo proyecto.
- **Métricas** resume terminación, latencias y tokens de entrada registrados. **Comparar ambos** requiere dos modelos locales distintos, activos y con la capacidad elegida. Crea dos folios por línea de texto. Los ensayos visuales simples usan un único destino.

La ejecución local se cierra con el resultado persistido. No hay revisión, aprobación ni cierre manual en esta cola. Los acuses y el estado técnico permiten recuperar tareas después de una interrupción. Si el navegador pierde la respuesta, recupera el mismo lote en **Nueva tarea**. Crear otro folio es una solicitud nueva.

## Conectar un modelo local

El programa consulta los modelos instalados en `127.0.0.1:11434` y descarta etiquetas de nube y entradas marcadas como remotas. No descarga modelos. En **Motores**, selecciona uno con capacidad de redacción. En **Nueva tarea**, elige **Faro · Ollama + Freefall**. El modelo recibe el acta de prueba y devuelve los identificadores de decisiones abiertas. Núcleo contrasta la respuesta con el caso fijo. Solo si el conjunto es correcto, Freefall guarda **Abiertas · D-02 y D-03** en el formulario ficticio.

Por defecto Freefall sigue un guion local. Si seleccionas un modelo de visión instalado, el programa envía la imagen fija de Faro a ese modelo para localizar el campo y el botón. La escritura se verifica comparando el valor guardado con la nota esperada. El otro caso, **Faro · Ollama N04**, requiere `httpx` y un modelo con etiqueta. Usa el adaptador del piloto y conserva un recibo separado para recuperación.

Para probar el proceso automáticamente en el equipo que aloja Ollama, ejecuta `python3 bala.py probar`. Puedes elegir un modelo con `--modelo nombre:etiqueta`. El ensayo usa un buzón nuevo en `~/.nucleo/ensayos/`, prueba también la reapertura y devuelve un código distinto de cero si falta el modelo o el resultado correcto. El resto de las pruebas locales se ejecutan aun cuando no haya modelo. Ninguna respuesta de prueba se inserta en tu cola habitual.

## Servidor y acceso

- En Ubuntu con Python 3.12 o superior en `/usr/bin/python3` y una sesión systemd de usuario disponible, `python3 bala.py instalar` prepara una versión local, respalda el estado JSON detectado y activa `nucleo-freefall.service` para ese usuario. Usa un puerto libre y comprueba la respuesta del tablero. Conserva servicios activos ajenos. El arranque automático depende de la sesión de usuario. Para desactivar esta unidad se usa `systemctl --user disable --now nucleo-freefall.service`. La instalación es opcional y se ensayó con el gestor de servicios simulado.
- El servicio escucha en el propio equipo. Una conexión desde fuera requiere un acceso privado ya disponible. Para un proxy HTTPS privado que conserve el encabezado Host, el arranque directo admite `--origen-privado https://equipo.ejemplo`. Configura una clave exclusiva de al menos 24 caracteres mediante la variable de entorno `NUCLEO_CLAVE`. El usuario HTTP es `alan`. Este modo restringe las solicitudes a ese origen. La instalación de usuario usa el modo local predeterminado.
- Para PostgreSQL, inicia directamente con `python3 nucleo.py --postgres nucleo_mesa_ejemplo --pg-port 5432`. Requiere `psycopg[binary]`, una base local exclusiva ya creada y acceso vía libpq, por ejemplo mediante `PGUSER` y un archivo de contraseñas de PostgreSQL. El programa crea el esquema `nucleo_mesa` y sus tablas. Mantén las credenciales fuera de la carpeta y del tablero. JSON y PostgreSQL son alternativas de almacenamiento independientes.
- Para usar un servidor Freefall MCP ya disponible en el mismo equipo se requiere `mcp`, un token local en `FREEFALL_MCP_TOKEN` de 32 caracteres o más y el argumento `--freefall-mcp-port 8766` con el puerto correcto. Activa el motor y elige un proveedor local. El conector solicita exclusivamente ensayos en modo `dry-run`. El servidor externo de Freefall puede leer la pantalla aun en este modo. Úsalo solo en un escritorio dedicado con datos ficticios. Esta opción permanece apagada de forma predeterminada. El paquete funciona sin ella.

## Estado y recuperación

- El buzón por defecto se guarda en `~/.nucleo/nucleo-mesa.json`. Puedes especificar otra ruta con `--data`. El modo `--solo-recepcion` permite consultar y recibir sin ejecutar. La versión anterior de `nucleo-acuse.json` queda separada. Para importar un archivo antiguo, inicia con `--solo-recepcion --data` sobre una copia. La primera migración guarda un respaldo local con extensión `.bak`.
- Usa siempre la misma ruta al reiniciar. Una interrupción deja el encargo en estado fallido sin repetirlo. El adaptador N04 puede recuperar un recibo confirmado del mismo intento. Las tareas elegibles que seguían pendientes continúan. Para respaldar el sistema detén el proceso y conserva juntos el archivo de estado, el directorio `.faro` correspondiente si existe y la versión del programa. Si usas PostgreSQL, conserva también una copia de la base dedicada.
- Los archivos de estado contienen encargos y respuestas en texto legible. Usa datos de laboratorio y evita contenido privado. Los filtros de posibles credenciales solo detectan ciertos formatos.

El plan y los límites del corte están en `PLAN-Y-PENDIENTES.md`. El directorio `evidencia/` contiene los recorridos reproducibles y sus datos de ensayo.
