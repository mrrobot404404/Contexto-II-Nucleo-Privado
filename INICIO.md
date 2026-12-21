# Núcleo 1.2.6 · Inicio rápido

Esta es una **copia candidata para auditoría**, no un despliegue en producción ni un inventario respaldado. Empieza con un proyecto de práctica.

## Antes de actualizar Android

1. **No desinstales la aplicación anterior.** Si ya tienes partidas en el teléfono, usa **Guardar copia de Excel**, guarda el libro fuera de la aplicación y vuelve a abrirlo para comprobar al menos una partida, sus piezas y los movimientos. Conserva también el catálogo vigente. El libro permite revisar el conteo, pero no acredita una restauración completa de proyectos, ajustes o vinculaciones.
2. Si el inventario vive en la PC, cierra su servicio y copia la carpeta de datos efectiva a otra ubicación; comprueba la copia antes de tocar el original. El archivo ZIP del programa no contiene tus datos.
3. Instala una actualización únicamente cuando el APK exacto, el identificador de paquete y su firma estén verificados. Este candidato declara `mx.conde.nucleo.navlab`. Si tu instalación es `mx.conde.nucleo` u otro identificador, **no es una actualización en sitio**: puede coexistir y no hereda datos. Si Android no ofrece **Actualizar**, conserva la instalación previa y no borres datos para forzar la instalación.

## Elegir dónde guardar y contar

- **Solo en Android:** crea o abre el proyecto local y, para comprobar el flujo, abre **Practicar**. El catálogo local requiere datos de prueba explícitos o un archivo que tú importes; esta copia de auditoría no contiene un catálogo real. El teléfono no necesita un modelo de pago para contar.
- **Desde Android, con el libro en la PC:** extrae todo el paquete en Windows y abre **ABRIR-INVENTARIO.cmd**. En **Conectar**, elige el proyecto de práctica y **Compartir este inventario**. En Android abre **Conectar la computadora**, escribe la IP privada y el código temporal de la PC y comprueba que el teléfono muestra conexión antes de contar. Los dispositivos deben estar en la misma red privada de Tailscale. Comparte todos los proyectos solo si necesitas ese alcance.
- Elige el destino **antes** de capturar piezas: los proyectos locales y los de la PC no se mezclan automáticamente. No copies el mismo trabajo a ambos. Si se corta la red, usa **Recuperar folio** sobre el mismo proyecto antes de repetir un envío. No vuelvas a dictar la partida solo porque el acuse se retrasó.

## Buscar con IA no cuenta piezas

1. Dentro del inventario en Android, toca **Buscar con IA**. Escribe y toca **Consultar**, o elige **Hablar**. Usa un código exacto o una descripción como «baterías de motoneta» en un catálogo que contenga ese texto.
2. El catálogo del proyecto produce las coincidencias. Si hay varias, selecciona la opción revisando código y descripción. Elige o confirma el código cuando la aplicación lo pida. Si una frase trae una cantidad, esta es, como máximo, una propuesta y no un movimiento registrado por Buscar con IA.
3. En una PC vinculada y con Ollama local disponible, el modelo autorizado `qwen2.5:1.5b` puede reordenar coincidencias de descripción. No genera SKUs nuevos y no sustituye la coincidencia exacta. Sin Ollama válido, la consulta usa el catálogo. Una coincidencia histórica no indica existencias en VEMSI; no se consulta ni modifica VEMSI desde este flujo.

## Dictar conteo registra el movimiento

1. Elige la ubicación y toca **Dictar conteo**. Di un código y una cantidad, o usa el teclado. Para verificar el ejemplo, usa un inventario que tenga `LAB-001` y prueba «LAB-001, cantidad doce».
2. Revisa lo entendido y confirma si la aplicación lo solicita; las transcripciones dudosas no se deben dar por buenas. Comprueba el acuse y que la partida subió a doce una sola vez. Al cerrar, usa **Detener conteo**, guarda una copia del Excel y vuelve a abrirla.
3. Para separar una corrección de un nuevo conteo, usa las acciones del módulo, no otro registro repetido. Mantén una copia aparte al final de la jornada.

[LEEME.md](LEEME.md) explica los requisitos y límites del servidor. [PRUEBAS-ANDROID.md](PRUEBAS-ANDROID.md) contiene la matriz de verificación.
