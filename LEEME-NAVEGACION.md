# Núcleo 1.1: laboratorio de navegación y voz

Windows: extrae toda la carpeta y abre ABRIR-NAVEGACION-LAB.cmd. El navegador usa localhost:18928 y datos separados, sin enlace remoto. En Practicar, fija una ubicación, regresa a Inicio y pulsa Volver al conteo activo. En Opciones puedes configurar una frase de activación, inicialmente vacía. Para ensayar sin micrófono, escribe la frase y «buscar descripción prueba» en Código y cantidad; selecciona y confirma el producto y solo después indica la cantidad.

Android: el código fuente incluye navegación nativa, continuidad de sesión y reconocimiento local prioritario. En API 33+ consulta los idiomas instalados cuando el proveedor permite comprobarlos; prefiere es-MX, luego otra variante española. El reconocimiento en línea queda apagado salvo autorización expresa dentro de Configurar reconocimiento y no escucha en segundo plano. En Android anterior se respeta el comportamiento seguro si no hay reconocimiento local. Las causas se distinguen, por ejemplo idioma no admitido, idioma sin descargar, micrófono, red o ausencia de resultados.

Verificado: 20 pruebas de inventario/servidor, 15 comprobaciones de navegación/órdenes, y recorrido Chromium a 390 px con ubicación y borrador conservados. Excel verificado: LAB-001, 12 unidades, PASILLO 7; las búsquedas no escribieron movimientos. Java 11 validado contra SDK 35 con interfaces simuladas para dependencias externas; 11 aserciones de idioma y activación. No hay APK nuevo ni prueba física de voz. La suite global de Windows conserva los tres fallos reproducidos en la base (candado de acuse, dependencia uvicorn ausente, reconciliación N04).

Este paquete no cambia Bala ni el APK instalado. No incluye datos históricos, credenciales, firmas ni inventarios operativos.
