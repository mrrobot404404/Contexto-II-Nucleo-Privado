# Núcleo 1.4 · Proyectos

Consultar primero Plan-Nucleo-25-dic.md para el ensayo del 25.
Corte de laboratorio del 21 de diciembre de 2026. Este archivo y EMPEZAR.html describen el nuevo inicio. Los informes 1.2.6 y previos son históricos.

## Abrir la interfaz

En Windows de 64 bits, extrae el ZIP completo y abre ABRIR-NUCLEO.cmd. El paquete incluye el intérprete. En Ubuntu con Python 3.12 usa `sh iniciar-servidor.sh proyectos`. En el navegador de esa PC, abre http://127.0.0.1:18922/movil/centro.html. Cierra una versión anterior del servidor solo después de guardar su trabajo. La carpeta predeterminada es Nucleo-Inventario del usuario. Para ensayar en una carpeta independiente utiliza `ABRIR-NUCLEO.cmd --carpeta-inventario datos-ensayo`. No ejecutes simultáneamente servidores sobre los mismos datos.

En el teléfono, instala la APK privada y abre **Núcleo · Proyectos**. Esta compilación tiene un identificador independiente, mx.conde.nucleo.navlab.centro, por la diferencia de firmas con la 1.2.6. Conserva las instalaciones anteriores. No se importan datos de otra aplicación. La pantalla completa utiliza WebView. El modo nativo de contingencia sigue orientado al inventario y en él puedes elegir Abrir interfaz completa.

Para trabajar con los mismos proyectos, conecta teléfono y PC a la red privada de Tailscale antes de iniciar el servidor. En la computadora selecciona **Conectar → Compartir proyectos**. En el teléfono pulsa **Conectar**, introduce la dirección privada y el código de la PC. Toca el logotipo Núcleo para regresar al centro. Comprueba el indicador Servidor. Esta sesión permite ver y editar los proyectos del servidor. Compartir solo un inventario mantiene el acceso limitado al conteo. Los datos locales y los del servidor se mantienen separados. No hay sincronización automática ni servicio instalado en Bala.

## Un solo inicio

- **Nuevo proyecto** permite escribir una idea o dictarla en Android. Organizar idea recomienda un destino mediante reglas locales. Se puede corregir y editar el plan. Si cambias el tipo, escribe los pasos que deseas conservar.
- **ERP Conde** guarda objetivos, entregas y tareas de integración. Evidencia ERP consulta 20 referencias de commits en el servidor de PC, bajo demanda. Son referencias privadas con sus enlaces. La ficha no incorpora la base operativa del ERP, ni certifica que esos cambios estén en producción. No se altera el repositorio.
- **Inventario** abre el flujo interno. Pulsa Practicar para usar datos de prueba. Antes del conteo real carga un catálogo vigente con códigos en formato texto y descripciones. La referencia del respaldo 1.2.6 llegó vacía. Al salir de inventario, toca el logotipo de Núcleo.
- **Cámaras y almacenamiento** registra el trabajo pendiente y las capacidades indicadas de 300 GB en la PC de Nayeli y 100 GB en Bala. No verifica equipos, no vigila cámaras y no transfiere grabaciones.
- **Bala** conserva el plan del servidor. Las capacidades y los servicios deben comprobarse en el equipo antes de migrar.

## Contexto y continuidad

Marca los pasos terminados, añade pendientes y guarda decisiones en Continuidad. Se muestran las últimas cinco notas. Preparar contexto permite indicar qué problema atender. El resumen incluye el objetivo acotado, el tipo, fechas, hasta tres pasos pendientes priorizados por coincidencia de palabras, la última nota y la pregunta. El botón de copia da un resumen legible. Proponer pasos envía los campos acotados al modelo local elegido en la PC. Sin modelo disponible puedes usar las funciones locales. Cada propuesta se añade al tocarla. No se envían automáticamente anexos, otros proyectos ni inventarios. No pegues credenciales en las notas.

La lista inicial muestra 12 fichas por página y admite búsqueda. Los módulos se abren bajo demanda. La APK mantiene capacidades internas de inventario, cámara y Excel, pero excluye Freefall y el tablero del laboratorio. En PC la simulación histórica permanece separada y solo importa Freefall al ejecutarse. La agenda antigua del tablero no se fusionó automáticamente con el registro de proyectos.

## Comprobaciones y continuación

Consulta evidencia-13. Se ensayaron 1,000 proyectos ficticios, aislamiento de sesiones, reanudación, control de edición concurrente, consulta acotada a un modelo simulado y recorridos en Chromium. Se verificaron la firma, contenido y código Python extraído del APK. Compilación Android sin conexión con SDK 36 y la propiedad centroAislado. Las tareas de lintVital quedaron fuera al faltar el componente local. No se certifican el teléfono físico, Tailscale real, un modelo en producción ni la ejecución nativa de Windows.

El siguiente trabajo consiste en probar la sesión completa desde el Samsung, comprobar el almacenamiento en ambos equipos y conectar un adaptador de lectura del ERP con permisos limitados. Para ampliar el catálogo de herramientas faltan un registro extensible de módulos y selección automática de modelos por capacidad y presupuesto. El índice de 1,000 proyectos no equivale a 1,000 integraciones reales.
