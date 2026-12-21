> Histórico de Freefall del 20 de diciembre. Los cambios de Android y del inventario están en [INICIO.md](INICIO.md) y [PRUEBAS-ANDROID.md](PRUEBAS-ANDROID.md).

# Integración de Freefall en Núcleo

**Corte de laboratorio del 20 de diciembre de 2026.** El objetivo es recibir encargos en un solo tablero, resolver todo lo elegible de forma automática y conservar un resultado recuperable. El ensayo usa el proyecto ficticio Faro. La intervención humana, las etapas de auditoría, la revisión de propuestas y la aprobación de cada tarea se retiraron del flujo local. Se conservan las comprobaciones automáticas de alcance y consistencia de los resultados.

## Decisiones de implementación

Se partió de la última entrega local identificada en el [plan maestro de Núcleo](https://docs.google.com/document/d/1VmPIBdqlfz1mh7wJFRUrh1zjKBGEMUZ50d-PKpDN6J8/edit), con la nueva instrucción de operación autónoma. Se reutilizaron la recepción local, el bloqueo de datos, la unicidad del folio, la forma de despacho del piloto y su adaptador de Ollama para Faro.

El código integrado de [Freefall 0.3.0](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71) ejecuta el plan de clic, escritura y guardado sobre una pantalla de prueba en memoria. La imagen representa el formulario de `assets/mesa.html`. El programa compara el contenido guardado contra la nota solicitada. La prueba de navegador repite los eventos en ese formulario real de Chromium y lee el valor guardado. Para el caso combinado, Ollama propone los identificadores y el programa comprueba la respuesta antes del primer clic.

El proveedor de guion fija las coordenadas por defecto. Con visión local se comprueba que cada coordenada quepa en la imagen de 640 × 388 píxeles. El cliente MCP opcional exige un acuse del mismo encargo. Un estado de parada, un identificador ajeno o una petición de intervención producen un fallo y la cola continúa. La entrega excluye el control de un escritorio personal, dispositivos de entrada reales y servicios de pago.

## Pendientes del plan original

1. **N01, base y recepción. Completado en laboratorio.** La importación local proviene de `El-Nucleo-Acuse-Local.zip`, SHA-256 `01f8f68d46134395025f10c17d9172aa30770b72c49a75d5ac204465a0f9bc7e`. El punto de partida local es `ac1cd105e4b75041b7f29056d880b815c28cdd6d`. Se conservan el ZIP anterior y el parche reproducible. El piloto de referencia identifica la base `542bd39258b68758a968044bbaacc396d0a9ba7d`.
2. **N02, tablero y buzón. Completado en navegador.** Captura individual y por lotes, borrador, acuse, filtros, cola, ficha, reproducción visual, descarga de resultados, mapa de nodos, proyectos, motores y métricas. Se probaron siete tamaños. Queda la comprobación física en el celular.
3. **N03, expediente. Completado con el cambio de alcance.** Una solicitud tiene un folio, recepción UTC, intento, motor, modelo, contexto, latencia y resultado o error. El cierre ocurre al persistir el resultado. El envío repetido con el mismo folio y contenido conserva el expediente. Un contenido distinto con el mismo folio genera conflicto.
4. **N04, adaptadores. Programados y probados con datos ficticios.** Se integraron las rutas de Ollama por HTTP, el caso N04 del piloto, las notas visuales, Faro con Ollama y Freefall, y el cliente de ensayo MCP. La inferencia y el puente hacia la aplicación nativa se simularon. El motor local de Freefall sí se ejecutó.
5. **N05, recorrido. Completado en simulación.** El programa toma el primer trabajo elegible por prioridad y orden de llegada. Si falta un recurso sigue con el siguiente. Si una operación falla después del inicio conserva el error y evita repetirla automáticamente. El rechazo de una respuesta incorrecta de Faro impide escribir una nota falsa.
6. **N06, arranque y recuperación. Completado en el entorno disponible.** Se verificaron persistencia JSON, PostgreSQL 16.2 en una base temporal, interrupción forzada, reinicio, recuperación de recibo N04 y continuidad. Se probó el control HTTP de origen y clave privada. El instalador para Ubuntu se ensayó con systemd simulado y se verificó la sintaxis de la unidad. Pendientes el arranque en Bala y la conexión privada desde otro dispositivo.
7. **N07, entrega. Completado para este corte.** Se incluyen fuentes, pruebas, evidencias, recuperación de la base y una vista interactiva independiente del ensayo. Las pruebas del dispositivo y de inferencia física siguen abiertas.

## Seguimiento de la redirección

- **Motor y ficha.** Se dispone de control local de modelos intercambiables y resultado trazable por tarea. El conector consulta al servidor de Ollama de la propia máquina. En este entorno no respondió un modelo instalado. La orden `python3 bala.py probar` ejecuta el caso combinado cuando encuentra un modelo local y guarda los expedientes en un buzón aislado.
- **Faro y PostgreSQL.** La mesa usa un esquema exclusivo con bloqueo de escritor único y transacciones. El servicio no altera la base anterior, sus roles ni el historial de autorizaciones. Se conservaron los acuses del piloto únicamente donde el adaptador correspondiente los produce.
- **Contexto, presupuesto y lotes.** Se implementaron versiones de nodos por proyecto, vigencia, dependencias, contradicciones, reemplazo e intercambio con manifiesto. La búsqueda determinista se ejecuta sobre los nodos cargados desde el almacén seleccionado. La cuota mide bytes de fuentes serializadas. El presupuesto es informativo. El programa no efectúa pagos.
- **Comparación.** Se verificó que dos motores locales configurados reciben el mismo mensaje para el mismo caso y conservan folios distintos. Se probaron los indicadores con respuestas controladas. Falta medir calidad, coste y latencia con modelos reales y el ahorro de contexto frente al historial completo. No hay clasificación de proveedores ni porcentaje de ahorro acreditado. Los ensayos comerciales y el envío a otros asistentes permanecen fuera de esta ejecución.

## Qué sigue abierto

- No hubo conexión operativa a Bala, su almacén de datos ni su servidor de modelos. El paquete permanece en una rama local. No se cambió la rama principal remota. Se entrega un parche contra el ZIP indicado, que tiene estructura propia.
- Faltan la inferencia real con un modelo instalado, el acceso privado de extremo a extremo y las pruebas en Windows y Android físicos. La aplicación nativa Freefall y su captura de pantalla no se iniciaron. Se probó el cliente contra un servidor de contrato con el puente simulado.
- Se revisaron las incidencias históricas [1](https://github.com/mrrobot404404/Contexto-II-Nucleo/issues/1), [3](https://github.com/mrrobot404404/Contexto-II-Nucleo/issues/3), [13](https://github.com/mrrobot404404/Contexto-II-Nucleo/issues/13) y [14](https://github.com/mrrobot404404/Contexto-II-Nucleo/issues/14). La coordinación anterior, el acceso remoto y la presencia autenticada del canal de Telegram pertenecen al sistema anterior. En la nueva cola no intervienen. No se fusionaron las ramas antiguas, cerraron incidencias remotas, cambiaron credenciales ni alteraron permisos.
- El servicio de usuario está preparado para el modo local con JSON. Para PostgreSQL, origen privado o servidor MCP se usa el arranque con los argumentos documentados. No se expuso ningún puerto en internet.

## Reproducción de las pruebas

En Python 3.12, usa un entorno aislado con las dependencias opcionales de `requirements-pruebas.txt`. Para el recorrido visual se requiere Chromium accesible para Playwright. La variable `NUCLEO_CHROMIUM` permite elegir el ejecutable instalado.

```sh
python -m unittest -v
python prueba_recorrido.py
```

El recorrido lanza un proceso nuevo con almacenamiento temporal, un servidor HTTP de respuestas ficticias y un navegador. Escribe `casos.json` y `recorrido.json` bajo el directorio indicado por `EVIDENCIA`, que por defecto es `evidencia`. Las muestras de entrega están en subdirectorios independientes. Para repetirlo con PostgreSQL usa una base nueva y desechable con nombre que empiece por `nucleo_mesa_prueba_`. Indica su nombre en `PG_MESA`, el puerto en `PGPORT` y las credenciales mediante la configuración local de libpq. La prueba conserva la base al salir.

Los archivos `evidencia/postgres/recorrido.json` y `evidencia/json/recorrido.json` resumen las dos ejecuciones. En cada una se recibieron doce folios. Diez terminaron y se provocaron dos fallos. Una respuesta informó un modelo distinto y otro encargo fue interrumpido al matar el proceso. Después del reinicio se recuperaron los doce folios, la nota siguiente quedó guardada y el reenvío añadió cero solicitudes. La evidencia usa horas UTC. Las etiquetas `fixture:1` y `fixture:2` identifican modelos ficticios.

El archivo `evidencia/pruebas.json` recoge los nombres de las 37 pruebas de esta entrega. Como referencia independiente, la batería del piloto histórico pasó 65 pruebas en su propia copia con tres advertencias de dependencias. Esa cifra se mantiene separada de las pruebas del producto integrado.

## Fuentes y recuperación

- `origen/freefall-blobs.txt` contiene los identificadores Git de 32 módulos de Freefall y su licencia MIT. `origen/mcp_prueba.py` contiene un extracto del servidor del mismo proyecto para probar el contrato. Los avisos de Geist y Lucide se conservan en `assets/`.
- `respaldo/El-Nucleo-Acuse-Local.zip` conserva el código anterior. `respaldo/actualizacion.patch` se puede aplicar con `git apply` en una extracción limpia de ese archivo. Los cambios ya están aplicados en el paquete principal. Para regresar a la edición anterior utiliza una carpeta separada y su propio estado anterior. La versión previa solo recibe encargos.
- `VERSION.txt` identifica el commit local de la entrega y `SHA256SUMS` permite comprobar sus archivos. No hay contraseñas de operación ni copias de los datos personales del servidor.
