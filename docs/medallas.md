# Medallas

Logros que se consiguen solos jugando y hablando en el servidor. Cada medalla tiene hasta tres niveles
(**bronce, plata y oro**) y paga monedas una sola vez por nivel: **200 · 600 · 1.500**.

## Dónde se ven

- **`/medallas [miembro]`**: todas las medallas en una imagen, con lo que te falta para la siguiente. Las de staff salen al final.
- **`/tarjeta medallas`**: elige hasta **5 destacadas** (de las que tienes, staff incluidas).
- **`/perfil`**: las destacadas salen en la tarjeta, abajo a la izquierda.
- **Web → Perfil**: todas, con su progreso. En tu perfil, el botón **Elegir destacadas** hace lo mismo que `/tarjeta medallas`.
- **Vitrina de medallas** (mueble de la casa, 2.000): quien entra y la pulsa ve las destacadas de quien vive ahí.

## Las medallas

| Medalla | Grupo | Bronce | Plata | Oro |
|---|---|---|---|---|
| Charlatán | Servidor | 1.000 mensajes | 10.000 | 50.000 |
| Veterano | Servidor | 30 días en el servidor | 180 | 365 |
| Escalador | Servidor | rol de nivel 2.º | rol de nivel 3.º | top 10 del ranking |
| Querido | Servidor | 10 de karma | 50 | 200 |
| Madrugador | Servidor | racha de 7 días | 30 | 100 |
| Fiestero | Servidor | 3 eventos | 15 | ganar 3 |
| A la moda | Ciudad | 5 prendas | 15 | una línea completa |
| Vecino | Ciudad | 7 días con casa | 90 | 365 |
| Pescador | Plaza | 25 peces | 250 | 1.000 |
| Maquinista | Plaza | 1.500 puntos en las vías | 5.000 | 12.000 |
| Chef | Plaza | 50 cuencos de ramen | 500 | 2.000 |
| Paseante | Plaza | 5 días en la Plaza | 30 | 100 |
| Coleccionista | Economía | 50 tiradas de gacha | 500 | 2.000 |
| Tahúr | Economía | 100 partidas de casino | 1.000 | 5.000 |
| Booster | Especial | mejorar el servidor (1.500 una vez; se luce mientras lo mejores) | | |

- Los mensajes cuentan los canales que dan puntos. El Escalador usa los puntos de los roles de nivel configurados.
- El Tahúr cuenta las partidas de casino de Discord y de la web. El Coleccionista cuenta las tiradas desde que llegaron
  las medallas, o las de los últimos 90 días si son más (el historial del gacha guarda 90 días).
- Las medallas de **staff** son los roles de medalla de siempre (ver [perfiles.md](perfiles.md#medallas)); se destacan igual, con su icono.

## Cómo funciona

- El bot revisa las medallas cada hora (a quien estuvo activo, a los boosters y a una parte de los demás), y también al abrir `/perfil`, `/medallas` o la web.
- **La primera revisión no paga**: lo que ya tenías antes de las medallas se marca sin monedas, para no inundar la economía. Desde ahí, cada nivel nuevo paga.
- Los umbrales están en `core/medals.py` (`MEDALS`) y los premios en `REWARDS`.
- Dibujos: pixel art propio en `core/medal_art.py`. Para regenerarlos: `python -m core.medal_art` (escribe `web/public/medals/`).
- Datos: `medals` (niveles conseguidos y destacadas) y `medal_stats` (días en la Plaza).
