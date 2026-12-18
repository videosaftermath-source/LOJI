# 📺 Anime
`/config` → **🎉 Crecimiento y Entretenimiento** → Anime: rol del equipo de anime, auditorio (escenario o voz), canal de
avisos al público, rol a avisar (opcional) y, en **⏰ Avisos**, cuántos minutos antes se avisa al público y al encargado y
el canal del staff (vacío = por MD). **📤 Publicar horario** deja el horario (imagen) en el canal de avisos y se actualiza solo.

## Comandos
- `/anime añadir titulo dia hora encargado [episodio] [total] [portada]` (equipo de anime o administración).
- `/anime editar anime …` (cambiar título, día, hora, encargado, episodio, total, `portada` o `sin_portada`) y `/anime quitar anime`.
- `/horario anime` (cualquiera): el horario de la semana en imagen, de lunes a viernes (y el fin de semana si tiene algo).

## Cada transmisión
1. **X min antes (60 por defecto):** se avisa al encargado de que le toca (canal del staff o MD).
2. **X min antes (15 por defecto):** aviso al público con el rol, el episodio y el auditorio.
3. **Al empezar:** "🔴 ¡Empieza!" y al encargado le llegan botones para marcar **cuántos episodios** se emitieron
   (1, 2, 3 o "No se emitió"). La cuenta avanza sola y el horario se actualiza. Cuando se acaba el anime, LOJI lo dice.

Las horas son las del servidor (el desfase horario de `/config` → Economía).

## Portadas y horas por país
- **Portada:** cada anime puede tener una (desde la web o con `portada` en `/anime añadir|editar`). Se recorta a un póster
  vertical 5:7 y sale en la web, en el horario en imagen y en el aviso al público de Discord.
- **La hora de cada quien:** el horario en imagen va en hora del servidor, y debajo, en el mismo mensaje, cada anime
  lleva su próxima emisión con la marca de tiempo de Discord: cada persona la ve en su zona horaria (España, México,
  Argentina…), con el cambio de hora incluido. Igual en `/horario anime` y en el aviso al público. El mensaje publicado se
  actualiza tras cada emisión para mostrar siempre la siguiente.
- **En la web,** cada tarjeta y el formulario muestran la hora en España, Colombia, México y Argentina, calculada por el
  navegador.

## En la web
En **Entretenimiento → Anime** (`/entretenimiento?t=anime`; hace falta el rol de Crecimiento y además ser del equipo de
anime o de la administración) está lo mismo que en Discord:
- **La semana:** cada anime con su hora, encargado, episodio, barra de progreso y cuándo es el próximo; **Editar** y **Quitar**.
- **＋ Añadir anime:** portada (opcional), título, día, hora del servidor, próximo episodio, total (opcional) y quién lo transmite
  (el equipo aparece a un clic; a cualquier otra persona se la busca por nombre). Debajo de la hora se ve cómo queda
  en España, Colombia, México y Argentina mientras la eliges.
- **Por marcar:** las transmisiones de las dos últimas semanas que nadie marcó, con los mismos botones ✅ 1/2/3 y
  ❌ No se emitió. Si ya se marcó desde Discord, la web lo dice y no cuenta dos veces.
- **Horario en imagen:** la misma imagen de `/horario anime`, y **📤 Publicar horario** (borra el anterior y deja uno nuevo).
- **Ajustes:** los ve todo el equipo; solo la administración los cambia (igual que en `/config`).
