# Tienda VIP: Ícono, Estrella y Leyenda

**Ko-fi** da y quita los roles de tier. LOJI se encarga de que los beneficios se cumplan solos.

Se configura en `/config` → 🌸 Comunidad → 💸 **Tienda VIP**.

## Configurar
1. **Roles de tier:** elige el rol que pone Ko-fi para cada tier.
2. **⚙️ Más ajustes:**
   - **rol ancla:** los roles personalizados se crean justo debajo;
   - **rol Histórico;**
   - **categoría** de los canales de voz VIP;
   - **canal** de la tienda;
   - minutos que un canal temporal puede estar vacío antes de borrarse (5 por defecto).
3. **✏️ Textos y banners:**
   - cabecera (título, texto, pie, enlace de Ko-fi, banner);
   - cada tier (precio, texto de beneficios, banner, color de la línea).

   Los `:ESS_nombre:` se convierten solos en los emojis del servidor.
4. **👁️ Vista previa** y **📤 Publicar / actualizar**.

Banners recomendados: **1600×600** la cabecera y **1600×400** cada tier (PNG o JPG, enlace directo). Todos son opcionales.

## Beneficios que LOJI hace cumplir
| | Ícono | Estrella | Leyenda |
|---|---|---|---|
| Rol personalizado (nombre, color, degradado, ícono) | 10 personas | 13 personas | 16 personas |
| Rol Histórico para otros | — | — | 8 personas |
| Canal de voz en la categoría VIP | temporal | permanente | permanente |
| Reacción y respuesta al mencionarle | — | — | ✅ |
| Ingresos en la economía | x1.5 | x2 | x3 |
| Monedas cada 30 días | 1.500 | 5.000 | 7.500 |
| Mascotas a elegir (una vez, para siempre) | 1 | 2 | 3 |
| Ventajas de booster (iconos, colores, suerte en el gacha) | — | ✅ | ✅ |

- **El multiplicador no se suma al de booster:** se usa el mayor. El de vanity o tag sí se suma aparte.
- **Mascotas:** cualquier especie activa, menos las exclusivas. Quien sube de tier puede elegir las que le faltan.
- **Canal temporal (Ícono):** se borra si queda vacío unos minutos y se vuelve a crear con `/vip voz`.
- **Respuesta al mencionar (Leyenda):** como mucho una vez por minuto en cada canal. Nunca hace ping.

**Lo gestiona el staff a mano, no LOJI:** inmunidad antiban, panel de voz, silenciar en llamadas, cámara y transmisión, y contacto con los dueños. Son permisos de los roles de tier en Discord.

## Al perder o bajar de tier
- **3 días de margen** desde que Ko-fi quita el rol. LOJI le avisa por MD y, si la suscripción vuelve, no se pierde nada.
- Pasado el margen:
  - **sin tier:** se borra el rol personalizado y el canal de voz, y se quita el Histórico a quien lo dio;
  - **tier más bajo:** se quita el rol a **los últimos que añadió** hasta que quepan en el nuevo límite.
- **Las mascotas elegidas se quedan siempre.**
- Las monedas del mes no se pagan durante el margen.

## Comandos
**Miembros:**
- `/vip beneficios`: su tier y todo lo que tiene. También el botón **✨ Mis beneficios** de la tienda.
- `/vip rol crear | editar | dar | quitar | ver`
- `/vip historico dar | quitar | ver` (Leyenda)
- `/vip voz [nombre]`
- `/vip mencion [emoji] [texto]` (Leyenda). Sin nada, se quita.
- `/vip mascota <especie>`

**Con la credencial del Tenno** (la pide en un formulario):
- `/vip regalar <miembro> <tier> <días>`: le da el rol y se lo quita solo al terminar. Con `0` días se quita el regalo.
- `/vip asociar <rol> <dueño>`: vincula un rol que ya existe como rol personalizado de alguien, para que se borre solo si pierde el tier.
- `/vip transferir <rol> <nuevo dueño>`: el dueño anterior lo conserva como uno más.

Las novedades (nuevo tier, margen, regalos, monedas…) se registran en el **canal de registros de los iconos boosters**, si está configurado.
