# Top semanal y karma

Los dos se configuran en `/config` → 🎉 Crecimiento y Entretenimiento.

## 🏆 Top semanal
- **Qué cuenta:** solo los puntos ganados **chateando** esa semana (incluidos los multiplicadores). Los que da el staff con `/niveles puntos` no cuentan.
- **Cierre:** el día y la hora que elijas (por defecto, **domingo 23:59** en la hora del servidor). Al cerrar, LOJI:
  1. quita los roles de premio a los ganadores de la semana anterior;
  2. da los premios del **top N** (3 por defecto): el **rol de ganadores** para todos, **hasta 3 roles por puesto** (opcionales), **monedas** y un **multiplicador de monedas** (economía) para la semana siguiente: se aplica a lo que da la economía (trabajo, diario, chat, voz, mascotas) junto a los de booster/VIP y tag; los puntos no cambian;
  3. publica el **podio en imagen** (los 3 primeros con avatar, apodo y puntos, sobre uno de los 12 fondos) con la lista de premios, mencionando a los ganadores;
  4. empieza una semana nueva.
- Quien se fue del servidor no cuenta para el podio.
- **Panel:**
  - canal del podio y rol de ganadores;
  - **🎁 Editar el premio de un puesto** (menú): eliges el puesto y se abre con sus valores actuales (hasta 3 roles, monedas y multiplicador). Editar un puesto por encima de los que tienen premio lo añade;
  - **🗓️ Cierre, puestos y fondo**: día, hora, cuántos puestos tienen premio, cuál de los 12 fondos usa el podio y el **nombre del servidor en las imágenes** (por defecto "Sótano Social": el nombre real tiene símbolos que las fuentes no dibujan; también se usa en `/rank` y `/perfil`);
  - **🖼️ Imagen propia**: sube tu propio fondo para el podio (se recorta a 1500×780); envía el formulario sin imagen para volver a los 12 fondos;
  - ⏯️ activar, 👁️ vista previa (el podio de esta semana) y 🏁 **cerrar la semana ya** (con la credencial del Tenno; la siguiente semana cierra en su día normal).
- Si cambias el día o la hora con la semana en marcha, los puntos ya contados pasan a la semana con el cierre nuevo.
- **`/top semanal`:** el top de la semana en directo, cuándo cierra y tu puesto.

## 🏅 Todos los rankings: `/top`
`/top dinero` (los más ricos; con prefijo sigue siendo `!!top`) · `/top puntos` · `/top semanal` · `/top karma`.

## ⭐ Karma
- Para presumir: sale en `/perfil` (y luego, insignias). Se puede dar y quitar; **nunca baja de 0**.
- **`/karma dar <persona> [motivo]`**:
  - hace falta el rango **Visitante** (el primer rango; se cuenta por puntos, así que también vale si ya eres Asentado o más), o el rol que elijas en el panel;
  - **3 al día**, **5** para boosters y **7** para los tiers VIP (cuenta el mayor). El día empieza a la medianoche del servidor;
  - **1 al día a la misma persona**, nunca a uno mismo ni a bots;
  - el motivo se ve en el mensaje (sin enlaces ni menciones), y quien lo recibe recibe una mención.
- **`/karma quitar <persona> [motivo]`**: un límite aparte del de dar:
  - **3 al día** para todos y **5** para los tiers VIP (los boosters no tienen más);
  - el mismo rango necesario, **1 al día a la misma persona**, nunca a uno mismo ni a bots;
  - si la persona tiene 0, no se gasta el intento. El mensaje no menciona a nadie.
- **`/karma ver [persona]`** (si eres tú, también cuántos te quedan hoy para dar y para quitar) · **`/top karma`**.
- **Panel:** rol necesario, límites para dar y **límites para quitar**.
