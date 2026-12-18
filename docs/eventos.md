# 🎉 Eventos
`/config` → **🎉 Crecimiento y Entretenimiento** → Eventos: rol del equipo de eventos, canal de anuncios, rol a avisar
(opcional), canal de registro (opcional), minutos de aviso previo y color.

## `/evento crear` (equipo de eventos o administración)
1. Formulario: **título**, **descripción**, **cuándo** (`05/12 18:00`, o `2d`, `3h`…), **premios** (opcional) y **banner** (opcional).
   Premios, un puesto por línea: `1: 5000 monedas, @Campeón, Nitro Basic`. Las monedas y los roles se entregan solos;
   lo demás (Nitro…) queda apuntado para entregarlo a mano. Los `@Rol` se reconocen por su nombre.
2. Borrador con opciones: **✋ Inscripción** (sí/no), **🔢 Plazas** (vacío = sin límite), **📅 Evento de Discord**
   (el de arriba del servidor, con canal de voz o escenario opcional), **📄 Diseño JSON** propio, **👁️ Vista previa**,
   **📤 Publicar** o **🗑️ Descartar**.
3. Diseño JSON: variables `{titulo}` `{descripcion}` `{fecha}` `{premios}` `{inscritos}` `{organiza}`; los botones van
   en `{botones}` o al final.

## Después
- **✋ Me apunto** (pulsar otra vez = desapuntarse) y **👥 Inscritos**. Con plazas, nadie se cuela en la última.
- Aviso **X minutos antes** (a los inscritos, o al rol a avisar si no hay inscripción) y otro al empezar.
- `/evento finalizar evento ganadores:@1º @2º @3º`: reparte los premios por orden, publica los resultados, cierra la
  inscripción, termina el evento de Discord y te lista lo que hay que entregar a mano.
- `/evento cancelar` y `/evento historial` (últimos eventos, ganadores y eventos por organizador en 30 días).

## Desde la web: pestaña **Entretenimiento**
Solo la ve el rol de **Crecimiento** (`GROWTH_ROLE` en `core/web/fun.py`). Dentro, cada acción pide lo mismo que en
Discord: gestionar eventos necesita el rol del equipo de eventos o ser admin, igual que `/evento`. Quien tiene el rol
de Crecimiento pero no ese permiso ve la pestaña, pero no puede gestionar eventos.

- **Nuevo evento**: los mismos campos que el formulario de Discord (la fecha con calendario, en hora del servidor), las
  opciones del borrador y el banner. El borrador se guarda solo mientras escribes y solo lo ves tú.
- **Así se verá en Discord**: al lado, el anuncio dibujado en vivo con el diseño de LOJI o con tu JSON (Components V2).
  Hay una **plantilla** con todas las variables y se puede subir un `.json`. «Enviarme la vista previa por MD» te
  manda el anuncio real.
- **Publicar**, **Finalizar y premiar** (tocas a los inscritos en orden: 1º, 2º…, o pegas IDs) y **Cancelar** usan el
  mismo código que `/evento` (`cogs/Modules/Growth/events.py`): mismos premios, resultados, avisos y registro.
- También: los eventos abiertos con sus inscritos, tus borradores, el historial y quién organizó más en 30 días.
- Sorteos (con su mensaje en JSON), drops y anime llegarán a esta misma pestaña.

API (`core/web/fun.py`): `GET /api/fun`, `POST /api/fun/events` (guardar borrador),
`GET /api/fun/events/{id}/render|banner` y `POST /api/fun/events/{id}/preview|publish|discard|finish|cancel`.

## Sorteos desde la web

Pestaña **Entretenimiento → Sorteos**. Hace falta el rol de Crecimiento para ver la pestaña y, como en `/sorteo`, ser admin o tener **Gestionar servidor** o **Gestionar eventos**.

- **Nuevo sorteo** tiene los mismos campos que `/sorteo crear`: premio, cuándo termina (hora del servidor), ganadores, entrada en monedas, canal, aviso, roles que lo necesitan o que no pueden, más suerte, días mínimos, horas para reclamar, monedas y rol al ganar, banner y color.
- **Requisitos de texto**: hasta 3 líneas (por ejemplo «Seguir a LOJI en Instagram»). Salen en «Cómo participar». LOJI no las comprueba.
- **Diseño del mensaje**:
  - **Plantilla del equipo** (la de Crecimiento, `core/fun_templates.py`);
  - **Diseño de LOJI**;
  - **Mi JSON**, con variables como `{premio}`, `{unix}`, `{anfitrion}`, `{ganadores}`, `{como_participar}`, `{banner}` y `{botones}`. `{botones}` es donde van Participar e Info.
- La vista previa se dibuja sola. **Enviarme la vista previa por MD** te lo manda tal cual. **Publicar sorteo** lo envía el bot de LOJI, y el aviso de rol o @everyone va en un mensaje aparte.
- En la lista puedes **terminar ya**, **cancelar** (se devuelven las entradas) o **repetir** el sorteo con N ganadores nuevos.

## Drops

Un drop es un premio sorpresa en el chat. Hay tres formas de ganarlo:

| Modo | Cómo se gana |
| --- | --- |
| Palabra clave | LOJI publica la señal y gana el primero que escriba la palabra. Hay un intento por persona y no importan mayúsculas ni tildes. |
| El primero en pulsar | Sale el botón **¡Mío!** y gana quien lo pulse primero. |
| Sorteo rápido | Sale **Participar** durante unos minutos y luego LOJI elige al azar. |

- Se lanza **ahora mismo** o **a una hora** (hasta 30 días después).
- Puede llevar antes un **anuncio** con la plantilla del equipo y un aviso.
- Se entregan **monedas** y/o un **rol** automáticamente a cada ganador. Si el premio es otro, el ganador lo reclama por ticket.
- Si nadie gana en los minutos indicados, el drop se cierra solo.
- Desde la lista puedes **cerrar** un drop (en el sorteo rápido, sortea ya) o **cancelarlo**.
- Necesita el cog `cogs/Modules/Growth/drops.py`, así que hay que **reiniciar el bot** al desplegar.
