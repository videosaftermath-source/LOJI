# El Arbolito (Navidad en la web)

Pestaña **Arbolito**, justo debajo de Perfil. Aparece el 1 de diciembre y se va el 7 de enero (hora del servidor,
`activity.utc_offset` de la economía).

## Qué se puede hacer

- **Decorar tu árbol**: falda (10 colores), estrella (dorada, plateada, roja, rosa), luces (cálidas, de colores, sin
  luces; parpadean) y bolas (lisas, rayas, nórdicas, zigzag, cruces, gotas, estrellas, mezcla o sin bolas).
- **Regalar**: la lista de miembros sale agrupada por rol, como en el servidor, con buscador. Pulsas a alguien, ves su
  árbol y le dejas un regalo:
  - la caja: forma (cubo, alta, plana, sombrerera), papel (lisa, brillante, rayas, nórdico, cruces, lunares, escocés,
    copos) y color;
  - dentro: un mensaje (hasta 280 caracteres, sin enlaces), una canción (YouTube, Spotify o SoundCloud) y hasta
    **500 monedas sin comisión**. Puede ser anónimo.
  - Uno por árbol. Se puede retirar mientras siga cerrado (las monedas vuelven).
- **Abrir**: desde el 25 de diciembre cada uno abre los regalos de su árbol y cobra las monedas.

En Discord, **`/arbol ver [miembro]`** enseña una foto del árbol (el tuyo o el de alguien) con los regalos que
tiene debajo, igual que en la web. Lo de dentro de cada regalo no se ve. Funciona también fuera del servidor si tienes
la app añadida a tu cuenta.

Avisos por MD: cuando te dejan un regalo (como mucho uno cada 8 horas) y la mañana del 25 (desde las 9:00).

## Calendario

| Fecha (hora del servidor) | Qué pasa |
| --- | --- |
| 1–24 dic | Se decoran árboles y se dejan regalos |
| 25 dic | Se abren los regalos (y aún se pueden dejar) |
| 26 dic – 6 ene | Solo abrir |
| 7 ene | La pestaña se esconde hasta el año siguiente |

## Arte

El árbol, las faldas, las luces, las bolas y las estrellas son un kit que un artista amigo de LOJI hizo para nosotros
(`web/src/pages/xmas/kit`). Las cajas de regalo se dibujan en código (`draw.js`) con su mismo estilo.

## Técnico

- Reglas y opciones: `core/xmas.py`. Foto para `/arbol ver`: `core/xmas_picture.py` (cog `cogs/Modules/xmas.py`). API: `core/web/xmas.py` (rutas `/api/arbolito/*`).
- Colecciones: `xmas_trees`, `xmas_gifts`, `xmas_notes` (control de los MD).
- Tras desplegar hay que **reiniciar el bot** (código Python nuevo).
