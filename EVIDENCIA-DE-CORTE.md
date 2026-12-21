# Evidencia del corte 1.2.6

- 87 pruebas Python aprobadas en Windows con runtime 3.12 y dependencias de pruebas aisladas; universos ficticios. PostgreSQL simulado, servicios Bala simulados.
- 4 pruebas Node aprobadas; Playwright en PC, móvil con puente simulado e integrado, a 7 anchos por modo, aprobó catálogo, conteo, reapertura, navegación y descarga ficticia conciliada. No representa prueba en Samsung físico.
- Ollama local respondió al caso ficticio de catálogo con 3 candidatos en 1.94 s y 0 piezas registradas. El modelo de prueba se descargó de RAM al final. Retención más larga es optativa.
- Android compiló con SDK 36; mínimo 28. APK 1.2.6, código 9, mismo identificador y certificado que 1.2.5. Certificado de laboratorio, no publicación de Play Store. SHA-256: f4153b902d7a2d64dd3ad663483c5ef02c7fa574bb204b45c14ee90b1d45f3da.
- No se instaló en el Samsung, no se movieron los datos de 1.1 y no se desplegó en Bala. Pendientes verificación del teléfono físico, catálogo real autorizado, rendimiento en bodega y política de producción.
- El inventario real, ERP, cámaras y demás proyectos todavía no están incorporados. Este respaldo es únicamente del código de Núcleo.

Para conservar ceros a la izquierda al abrir CSV en Excel, importar SKU como texto, o usar XLSX/JSON. No cargar automáticamente en VEMSI o ERP.
