# PostgreSQL local: recuperación y límites

El adaptador admite únicamente una base independiente `nucleo_mesa_…` en la dirección de bucle local y exige el mismo bloqueo asesor exclusivo de PostgreSQL al iniciar **y cada vez que reemplaza una conexión**. Si otra instancia sostiene el bloqueo, no realiza lecturas ni escrituras en esa conexión. El adaptador no crea roles ni elige un servidor remoto.

- Si se pierde la conexión, una lectura completa puede reintentarse una sola vez, después de abrir otra sesión y adquirir el bloqueo.
- Una escritura fallida o un `COMMIT` sin respuesta **nunca se reproduce automáticamente dentro de una transacción de PostgreSQL**. Al reconectar, y después de una escritura sin confirmar, la siguiente escritura contrasta el estado persistido completo con su base anterior. Si difieren, no ejecuta INSERT ni UPDATE con datos viejos.
- Si el último cambio sí quedó confirmado pero el proceso no recibió la respuesta, conserva el mismo folio, revisa el estado persistido o usa la reconciliación disponible y reinicia controladamente si la memoria del proceso no coincide. **No borres la base ni repitas manualmente la operación sin verificarla**.
- La recuperación depende también de que el PostgreSQL local vuelva a estar disponible y conceda el bloqueo. Esto no es una solución de alta disponibilidad ni cambia el modo JSON.

Pruebas reproducibles sin base real: `python -m unittest -v test_almacen_reconexion`.

## Actualización controlada de Bala: solo plan, no autorización ni acción

Este candidato **no se despliega** en Bala ni en producción. Por omisión, el instalador rechaza reemplazar una unidad activa. La opción explícita de laboratorio `python bala.py instalar --actualizar-controlado` exige la unidad canónica local de JSON, sana, en pausa y sin trabajo en curso, y una copia verificada. No autoriza ni ejecuta un despliegue por sí sola. Si hay un inventario local, PostgreSQL, una personalización de la unidad o cualquier dato fuera del alcance soportado, se debe emplear un procedimiento específico previa autorización.

1. Para una actualización futura, pedir autorización explícita para ese servicio, versión, ventana y rollback. Antes de avanzar, identificar sin secretos la unidad en uso, versión, backend y estado efectivo. El estado real de Bala no se leyó en esta revisión.
2. Ensayar aislado una copia del candidato con datos ficticios. Si se usa PostgreSQL, respaldar la base dedicada y verificar restauración en un destino aparte; para JSON, preservar el estado y sus archivos asociados. Mantener la versión activa y la configuración de servicio anterior.
3. Solo en ventana aprobada, detener la unidad autorizada, confirmar que no queda otro escritor y crear el respaldo consistente final. Aplicar por separado la unidad/software aprobados; no compartir una base simultáneamente entre la versión anterior y el candidato.
4. Verificar arranque, versión, origen, lectura y flujo de un folio de prueba con reintento sin duplicar. Si falla la comprobación, detener el candidato y restaurar configuración y versión anteriores. Restaurar datos únicamente si hay una copia validada y está aprobada la recuperación al punto de corte; conciliar cambios posteriores antes de abrir escrituras.
