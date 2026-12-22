# Postulaciones al staff (por ticket)

Un panel de tickets se convierte en el de postulaciones. Se configura con **`/postulaciones configurar`** (Consejo Supremo, Shogun o administración).

## Configurar
- **Panel de tickets:** cuál es el de postulaciones.
- **Canal privado de revisión:** donde llegan las fichas (que solo lo vean CS y Shogun).
- **Rango cuyos cupos se cuentan** y **cupos** (por defecto helpers, **8**). Se cuenta como la staff list: solo a quien tiene ese rango como **el más alto** de la lista (al ascender no se quitan los rangos, así que un moderador que sigue con helper no ocupa cupo).
- **Roles al aprobar** (por defecto los dos de helper) y **quién decide** (por defecto Consejo Supremo y Shogun).
- **Preguntas (JSON):** el mensaje que sale al abrir el ticket. Saca el JSON de tu embed con `/embed exportar` y pégalo o súbelo (embeds o Components V2). LOJI le añade el botón **📨 Enviar postulación**. Variables: `{usuario}` `{servidor}`. Vacío = unas preguntas de ejemplo.
- **Bienvenida:** el MD que recibe al ser aprobado. Variables `{usuario}` `{servidor}`; las menciones de rol se cambian por el nombre (en MD no funcionan).
- **Activar / pausar.**

## Cómo va
1. La persona abre el ticket del panel: LOJI manda las preguntas.
2. Responde **en el canal** y pulsa **📨 Enviar postulación**: LOJI junta todo lo que escribió y le confirma que **su solicitud fue recibida**.
3. **Si los cupos están llenos**, le pregunta: **🔔 Avísame cuando haya cupo** (queda en la lista de espera, se cierra el ticket y le llega un MD cuando se libere uno) o **🔒 Cerrar ticket**. LOJI revisa la lista cada 30 minutos y avisa a los primeros según los cupos libres.
4. **Si hay cupo**, llega la ficha al canal de revisión:
   - usuario, cuánto lleva en el servidor y edad de la cuenta;
   - **puntos** de esta semana, la pasada y el total;
   - **si ya fue staff**: su último rango, sus **sanciones** (las anuladas, tachadas) y las **notas del staff**;
   - sus respuestas;
   - **✅ Aprobar** / **✖️ Rechazar** (solo quien decide).
5. **Rechazar:** motivo opcional, le llega por MD y el ticket se cierra (con transcript).
6. **Aprobar:** le da los roles, le manda la bienvenida por MD y cierra el ticket.

## Notas del staff
Solo Consejo Supremo y Shogun las escriben y las ven (todo es privado).
- `/note staff <usuario> <nota>`: por ejemplo, al retirarse alguien. Sale en su ficha si vuelve a postularse.
- `/note ver <usuario>` · `/note borrar <usuario> <número>`.

`/postulaciones espera`: quién está en la lista de espera.
