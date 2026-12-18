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
