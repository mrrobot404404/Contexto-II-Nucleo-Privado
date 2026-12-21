# Núcleo 1.2.6 · Qué se verificó y qué falta

## Comprobación de código en el candidato

- Gradle declara `mx.conde.nucleo.navlab`, `versionCode 9`, `versionName 1.2.6`, SDK 36, SDK mínimo 28 y ABI `arm64-v8a`/`x86_64`. Es configuración del proyecto, no un resultado de instalación.
- La interfaz nativa distingue **Buscar con IA** de **Dictar conteo**. El primero consulta y propone; el segundo procesa los movimientos con confirmación/acuse según el caso. El modelo de descripción no recibe autoridad para registrar piezas.
- El historial de las versiones 1.0, 1.1 y 1.2.5 es contexto de auditoría, no resultado reutilizable. No se declaran totales, comparaciones de firma o resultados de esas versiones como si pertenecieran a este corte.

## Pruebas del candidato

Repetir en una copia aislada, con catálogos, proyectos, folios y cantidades ficticios. Nunca apuntar a un inventario o un servidor productivo.

1. Ejecutar las pruebas de backend con `python -m unittest -v`. Para los controles de navegador y dictado simulado, ejecutar explícitamente `node test-buscar-ia.cjs`, `node test-navegacion.cjs`, `node test-navegacion-browser.cjs`, `node test-sin-palabra.cjs` y `node test-transcripcion.cjs`. La batería de navegador puede requerir Chromium y el recorrido de Python, las dependencias de `requirements-pruebas.txt`; documentar versión y resultado de cada corrida.
2. Buscar por código exacto (también con cero inicial), descripción con varias coincidencias y un código inexistente. Probar catálogo vacío, modelo Ollama ausente y respuesta inválida de modelo. No debe aparecer un SKU fuera del catálogo ni un movimiento al concluir una búsqueda. Si la sesión cambia de equipo, proyecto o revisión, no reutilizar una propuesta anterior.
3. Dictar o escribir una partida ficticia, confirmar cuando corresponda, recibir el acuse, exportar el Excel y cotejar las hojas de conteo y movimientos. Reintentar el mismo folio: el total y el número de movimientos no deben aumentar. Revisar recuperación tras desconectar/reconectar el mismo destino.
4. Si se genera una APK, conservar el archivo exacto, su SHA-256 y una lectura de aplicación/versión/ABIs. Comparar su certificado con el de la APK de origen antes de ensayar `adb install -r` en un entorno aislado con datos ficticios. Ensayar conservación de datos y no suponer restauración de un proyecto desde solo un Excel. No ejecutar `adb uninstall` como parte de esta prueba.

## Pendiente hasta disponer de evidencia específica

- Ensayo del instalador exacto, comprobación de firma compatible con la aplicación existente y recuperación de un respaldo de prueba.
- Permiso de micrófono y reconocimiento real en Samsung, altavoz, cámara y escaneo, revocación al salir de la pantalla, y acceso teléfono–PC por la red privada real. Un emulador o un puente simulado no certifican estos puntos.
- No se declara producción, catálogo vigente ni consulta en vivo de VEMSI. Registrar los resultados reproducidos durante la integración en una evidencia separada de este checklist.
