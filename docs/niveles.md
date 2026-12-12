# Puntos · la nueva era

Se configura en `/config` → 🎉 Crecimiento y Entretenimiento → 📈 **Niveles**.

## Cómo se ganan puntos
- **10–190 puntos al azar por mensaje**, como mucho **cada 2 minutos** por persona (como Tatsu). Solo en los **canales elegidos** y sus hilos.
- **Multiplicadores:**
  - el **mayor** entre los roles con multiplicador que tenga la persona (no se suman);
  - **por** el extra de **tag o vanity** (x1.2 por defecto, el +20 % que promete la tarjeta de supporters).
- **Fines de semana:** sábado y domingo, **x1.5** (en la hora del servidor, UTC-5 por defecto).
- **Eventos de puntos:** un multiplicador temporal (por ejemplo **x2 durante 48 h** para el lanzamiento), en **📅 Fines de semana y eventos**. Si coincide con el fin de semana, **cuenta el mayor**, no se suman. Los multiplicadores de rol y del tag sí se aplican encima.
- **Solo puntos, sin números de nivel** (como la tarjeta de Tatsu).
- **Al ganar un rol:** un mensaje en el mismo canal, sin ping: *"@X ahora es **@Rol**. Siguiente parada: @Rol2 (15.000 puntos)."*

## Roles por puntos
Con **🏅 Rol por puntos**: un rol y los puntos necesarios (0 = quitarlo).
- **Por defecto, solo se queda el más alto.** Con **🔁** se cambia a **acumular**.
- Si el staff quita puntos, los roles se corrigen solos.

## Comandos
- `/rank [miembro]`: la **tarjeta** en imagen, con fondo, avatar, puesto, progreso al siguiente rol, puntos y su puesto en la Era Tatsu.
- `/perfil [miembro]`: el **perfil** en imagen (dentro de un embed): fondo, avatar, rango actual, insignias (Era Tatsu, tier VIP, booster, tag, staff), su frase, puntos, puesto, karma (cuando exista) y monedas. El fondo es el mismo que el de la tarjeta.
  Debajo de la imagen sale **dónde está ahora** («🟢 En la Plaza ahora mismo», si tiene la web abierta) o **cuándo se le vio por última vez** (en la web o escribiendo en el servidor), **su canción** y sus **récords** de los juegos de la Plaza (👑 si es el primero). Lleva botones: **Ver en la web**, **Visitar su casa** (si tiene) e **Ir a donde está** (si está en la web ahora). La barra del embed y el brillo de la tarjeta usan **su color** (o el de su rango si no eligió ninguno).
- `/tarjeta color [hex]`: el color de tu `/perfil` (como `#c41e28`); vacío = el de tu rango. También desde la web.
- `/tarjeta cancion [enlace]`: tu canción en el perfil, de **YouTube, Spotify o SoundCloud**. Ponerla o cambiarla cuesta **1000 monedas**; vacío = quitarla (gratis). En la web suena con el reproductor de la plataforma (hay que darle a reproducir: los navegadores no dejan que una página empiece música sola).
- `/tarjeta quitar-cancion <miembro>`: staff (gestionar mensajes, gestionar servidor o admin) quita la canción de alguien, sin devolver las monedas.
- `/tarjeta bio [texto]`: la frase del perfil (hasta 120 caracteres, sin enlaces ni menciones; vacío = quitarla).
- `/tarjeta fondo`: elegir entre los **12 fondos** del servidor (galería numerada + menú).
- `/tarjeta subir <imagen>`: para quien lleva el **tag**, **boostea** o tiene un tier **VIP** (Ícono, Estrella o Leyenda). Se recorta a 1500×600, ves cómo queda y lo envías al staff, que lo aprueba o rechaza (con motivo) en el canal elegido en el panel. Le llega un MD con la respuesta. Si deja de cumplir las tres cosas, la tarjeta vuelve a su último fondo del servidor; cuando vuelve a cumplir alguna, vuelve su banner.
- `/leveledroles`: todos los roles de rango con sus puntos, marcando los que ya tienes (✓) y el siguiente (▸), lo que te falta y los extras activos (fin de semana, evento, tag, roles con multiplicador).
- `/top puntos [página]`: el ranking de la nueva era (los demás rankings: `/top dinero · semanal · karma`).
- `/niveles era-tatsu [página]`: el salón de la fama de Tatsu.
- `/niveles puntos <miembro> <cantidad>`: dar o quitar puntos (administración; negativo para quitar).

## 🌅 Lanzar la nueva era (`🌅 Nueva era` en el panel)
0. **En el panel de Tatsu, apaga sus niveles y sus roles por nivel.** Si no, Tatsu vuelve a poner los roles.
1. **📥 Importar Tatsu:** guarda la foto del ranking de siempre de Tatsu (unas 33.000 personas, ~6 min). Sirve para el salón de la fama y el rol Era Tatsu; **no da puntos**. Necesita la clave de Tatsu en **🏛️ Era Tatsu y clave**.
2. **🧹 Quitar roles de nivel:** se los quita a todo el mundo (con la credencial del Tenno). Lo que alguien ya haya ganado con LOJI se queda.
3. **🏛️ Dar Era Tatsu:** el rol de recuerdo para quien tenga los puntos mínimos (5.000 por defecto) y siga en el servidor. Quien vuelva más tarde lo recibe al entrar.
4. **▶️ Activar puntos.**

Los pasos 2 y 3 van despacio a propósito, para no saturar a Discord: pueden tardar un rato. **🔄 Actualizar** muestra cómo van. Todos se pueden repetir sin problema.
