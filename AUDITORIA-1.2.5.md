# Núcleo 1.2.5 — copia privada de auditoría

Código de Núcleo, web, Android, Freefall, scripts, pruebas y ejecutables de apoyo, como archivos individuales. El APK y las bibliotecas originales de terceros se conservan intactos en sus formatos nativos. No es una exportación del inventario ni un respaldo de la cuenta.

## Alcance de esta versión
- Buscar con IA: entrada por voz o texto, coincidencias del catálogo, confirmación de código y registro separado de piezas.
- Qwen 2.5 1.5B utiliza Ollama en la PC. El catálogo hace la validación exacta; el modelo apoya la descripción cuando corresponde, y nunca registra piezas.
- Vinculación privada y equipos guardados bajo selección manual con revocación. No se modifica el repositorio público ni se reemplaza producción.
- No se incluyen bases de trabajo, catálogos reales, credenciales, permisos guardados, códigos temporales, llaves de firma ni pesos de Ollama. La plantilla de Excel es la del proyecto y la referencia incluida está vacía.

Los documentos y scripts anteriores se conservan para auditoría y pueden describir versiones previas. Para repetir la prueba de este botón: node test-buscar-ia.cjs. La prueba física del micrófono del Samsung en esta versión sigue pendiente.