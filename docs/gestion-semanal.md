# Gestión del staff: comentarios semanales (`/gestion`)

Cada supervisor tiene unos helpers a cargo y cada semana escribe un comentario sobre cada uno. Al cerrar la semana, LOJI publica todos los comentarios en un canal.

## Para el Consejo Supremo y el Shogun (o administración)
- `/gestion asignar <supervisor> <helper> [helper2…helper5]`: pone helpers a cargo de alguien. Cada helper tiene **un** supervisor: asignarlo otra vez lo cambia de supervisor.
- `/gestion desasignar <helper>`: lo quita de su supervisor.
- `/gestion canal <canal>`: dónde se publican los comentarios (hay que ponerlo para que empiece a funcionar).

## Para los supervisores
- `/gestion semana`: la lista de tus helpers (✅ ya comentado · ⏳ pendiente). Eliges uno y escribes cómo fue su semana. Se puede cambiar hasta el cierre; vacío = borrar.
- **24 h antes del cierre**, quien tenga comentarios pendientes recibe un recordatorio por MD (una vez por semana).

## Para todos
- `/gestion asignados`: quién supervisa a quién y qué falta esta semana.

## El cierre
- La semana cierra el **domingo a las 23:59** (hora del servidor, la misma de niveles).
- LOJI publica en el canal: un resumen y, por cada supervisor, sus helpers con su comentario, o **⚠️ Sin comentario esta semana** si faltó.
- Empieza una semana nueva.

# `/avatar`
`/avatar <usuario> [usuario2] [usuario3]`: el avatar en grande (y el del servidor si tiene uno propio). Para quienes **boostean**, los **VIP** (Ícono, Estrella, Leyenda), quienes llevan el **tag o la vanity** y el **staff** (y la administración).
