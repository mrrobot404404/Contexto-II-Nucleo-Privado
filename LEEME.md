# Núcleo 1.2.6 · Código y servidor

El paquete contiene el tablero, el módulo de inventario móvil, el proyecto Android y las pruebas. **Es un candidato de auditoría**. No incluye inventarios vivos, credenciales, llaves de firma ni pesos de Ollama. Los datos de práctica deben ser ficticios.

## Arranque

- [INICIO.md](INICIO.md) es la guía de actualización segura, vinculación, Buscar con IA y Dictar conteo.
- **Mesa general en Windows:** extrae el ZIP completo y ejecuta `ABRIR-NUCLEO.cmd`. En Linux usa `sh abrir-nucleo.sh`. Estos comandos abren el tablero local. Los lanzadores de Windows usan el runtime incluido si está presente o un Python instalado.
- **Módulo de inventario:** `ABRIR-INVENTARIO.cmd` inicia en la PC la interfaz [local de inventario](http://127.0.0.1:18922/movil/inicio.html). Mantén la consola abierta. No uses la dirección 127.0.0.1 en el Samsung: allí se refiere al propio teléfono. Para la conexión privada sigue el código mostrado en la PC.
- **Servidor sin escritorio:** `sh iniciar-servidor.sh ensayo`, `sh iniciar-servidor.sh inventario` o `sh iniciar-servidor.sh proyectos`. Usa Python 3.12 y la red privada ya configurada según el despliegue. Estos comandos no instalan un servicio permanente. No publiques el puerto del módulo en Internet.
- **Android:** el proyecto está en `android/`; [VERSION.txt](VERSION.txt) informa la configuración de este candidato, no un APK firmado verificado. La app usa el reconocimiento disponible en Android para el modo hablado; la entrada escrita no requiere micrófono.

## Fronteras

- **Buscar con IA** lee solamente el catálogo seleccionado. El código exacto y la lista de candidatos los determina el catálogo; el modelo local opcional `qwen2.5:1.5b` puede reordenar coincidencias de descripción, sin autorizar altas de inventario. **Dictar conteo** continúa por su propia ruta de validación y acuse.
- El enlace de inventario permite solo el alcance seleccionado al vincular y puede revocarse. No concede acceso al escritorio ni a carpetas ajenas. Las demostraciones visuales Freefall son de laboratorio y no equivalen a control remoto general.
- Usa Excel compatible con el módulo. El catálogo se importa por CSV/XLSX; conserva los códigos como texto para preservar ceros iniciales. Importa un catálogo con datos ficticios para repetir pruebas o uno vigente autorizado solo para la operación futura. Este repo no demuestra sincronización con existencias de VEMSI.
- El tablero guarda el buzón JSON en `~/.nucleo/nucleo-mesa.json` por omisión; consulta `python nucleo.py --help` para ver las rutas configurables y parámetros vigentes. La carpeta de inventario cambia con el lanzador o argumentos; identifica la ruta efectiva antes de cualquier actualización. Respalda la carpeta completa con el proceso detenido, conserva el catálogo y los libros, y verifica la copia en aislamiento. Usa los procedimientos de tu instalación para cualquier base PostgreSQL separada.
- `historico/parches-1.2.5/` conserva scripts de transformación ya sustituidos; **no los ejecutes** sobre esta copia ni en una instalación. No intervienen en el arranque, la compilación ni las pruebas activas.

Las evidencias de la edición anterior no certifican la 1.2.6. Consulta [PRUEBAS-ANDROID.md](PRUEBAS-ANDROID.md) antes de compartir o instalar un binario.
