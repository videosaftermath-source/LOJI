# Niveles · la nueva era

Se configura en `/config` → 🎉 Crecimiento y Entretenimiento → 📈 **Niveles**.

## Cómo se gana XP
- **10–190 XP al azar por mensaje**, como mucho **cada 2 minutos** por persona (como Tatsu). Solo en los **canales elegidos** y sus hilos.
- **Multiplicadores:**
  - el **mayor** entre los roles con multiplicador que tenga la persona (no se suman);
  - **por** el extra de **tag o vanity** (x1.2 por defecto, el +20 % que promete la tarjeta de supporters).
- **Fines de semana:** sábado y domingo, **x1.5** (en la hora del servidor, UTC-5 por defecto).
- **Eventos de XP:** un multiplicador temporal (por ejemplo **x2 durante 48 h** para el lanzamiento), en **📅 Fines de semana, eventos y curva**. Si coincide con el fin de semana, **cuenta el mayor**, no se suman. Los multiplicadores de rol y del tag sí se aplican encima.
- **Curva:** el nivel *n* empieza en **separación·n²** XP. Con **68** es la misma que Tatsu (242.091 XP = nivel 59); con un número mayor, los niveles están más separados. Cambiarla no toca la XP ni los roles, solo el número de nivel que se ve.
- **Al subir de nivel:** una reacción en el mensaje (⬆️, configurable).
- **Al ganar un rol:** un mensaje en el mismo canal, sin ping: *"@X ahora es **@Rol** · nivel 9. Siguiente parada: @Rol2 (15.000 XP)."*

## Roles por XP
Con **🏅 Rol por XP**: un rol y la XP necesaria (0 = quitarlo).
- **Por defecto, solo se queda el más alto.** Con **🔁** se cambia a **acumular**.
- Si el staff quita XP, los roles se corrigen solos.

## Comandos
- `/niveles ver [miembro]`: nivel, barra, XP, puesto, siguiente rol, multiplicador y su puesto en la Era Tatsu.
- `/niveles top [página]`: el ranking de la nueva era.
- `/niveles era-tatsu [página]`: el salón de la fama de Tatsu.
- `/niveles xp <miembro> <cantidad>`: dar o quitar XP (administración; negativo para quitar).

## 🌅 Lanzar la nueva era (`🌅 Nueva era` en el panel)
0. **En el panel de Tatsu, apaga sus niveles y sus roles por nivel.** Si no, Tatsu vuelve a poner los roles.
1. **📥 Importar Tatsu:** guarda la foto del ranking de siempre de Tatsu (unas 33.000 personas, ~6 min). Sirve para el salón de la fama y el rol Era Tatsu; **no da XP**. Necesita la clave de Tatsu en **🏛️ Era Tatsu y clave**.
2. **🧹 Quitar roles de nivel:** se los quita a todo el mundo (con la credencial del Tenno). Lo que alguien ya haya ganado con LOJI se queda.
3. **🏛️ Dar Era Tatsu:** el rol de recuerdo para quien tenga los puntos mínimos (5.000 por defecto) y siga en el servidor. Quien vuelva más tarde lo recibe al entrar.
4. **▶️ Activar XP.**

Los pasos 2 y 3 van despacio a propósito, para no saturar a Discord: pueden tardar un rato. **🔄 Actualizar** muestra cómo van. Todos se pueden repetir sin problema.
