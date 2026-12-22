# Ciudad del Sótano (la ciudad)

Una ciudad compartida donde cada miembro compra su parcela con las monedas del servidor. Se ve y se compra en la web
(`/ciudad`), y LOJI publica una imagen de la ciudad en un canal de Discord que se actualiza cada 5 minutos.

## El mapa

Inspirado en Beijing: el palacio en el centro, los hutongs dentro del 2º anillo y los barrios entre el 2º y el 3er
anillo. El 4º anillo queda libre para crecer más adelante sin mover a nadie.

| Barrio | Parcelas | Quién puede comprar | Precio |
|---|---|---|---|
| Hutongs (siheyuan) | 83 | Rol **Asentado** o un nivel superior | 8.000 |
| Torre del Tambor | 50 | Boosters (Estrella y Leyenda cuentan como boosters) | 2.000 |
| Sanlitun | 10 | VIP de pago (Ícono, Estrella o Leyenda) | 5.000 |
| Xicheng · Dongcheng · Fengtai · Guomao | 173 | Todos | 3.000 |

**316 parcelas** en total. Aparte, sin vender: la Ciudad Prohibida (residencia del Emperador y el Museo del servidor),
las 5 residencias del Consejo Supremo junto a los lagos, la Plaza del Sótano (la futura zona social), el Parque
Jingshan y las 7 Torres Jingshan, que tienen apartamentos (abajo).

**Torres Jingshan**: cada torre tiene 10 apartamentos (1.000) y un penthouse en lo más alto (8.000), 77 en total. Se
compran haciendo clic en una torre del mapa. Pagan la misma renta (gratis con 200 mensajes; si no, el 50%).

## Reglas

- **Una casa por persona** (en cualquier barrio salvo la Torre del Tambor); los boosters pueden tener **dos**, y además
  **una** parcela en la Torre del Tambor.
- **Un apartamento por persona** en las Torres Jingshan (un apartamento normal o un penthouse), además de la casa.
- **Renta semanal, gratis con 200 mensajes**: si en la semana de renta escribes 200 mensajes (los que la economía
  paga, así que el spam no cuenta), no pagas nada. Si no llegas, LOJI cobra el 50 % del precio.
  Si no tienes con qué pagar **dos semanas seguidas**, la parcela vuelve a estar en venta.
- **Perder el rol**: si dejas de boostear, pierdes el VIP o el rol que pide tu barrio, tienes **24 horas** para
  recuperarlo. Pasados, la parcela vuelve a estar en venta. Si te vas del servidor, igual.
- **Vender a LOJI**: todo se puede vender al sistema por el **90 %** de lo que costó, menos un **3 %** de impuesto
  sobre ese 90 % (te llega el 87,3 %):
  - la parcela (con lo que pagaste por sus mejoras de nivel), con «Vender parcela» en la ciudad; tus muebles pasan a
    «Guardado»;
  - un mueble, colocado o guardado, desde tu casa en modo decorar (los regalos no se venden);
  - una prenda que no lleves puesta, desde «Tu armario» del avatar (la ropa básica gratuita no se vende).
- LOJI avisa por mensaje privado a quien pierde una parcela.

Precios, renta, horas de gracia, semanas sin pagar y devolución se pueden cambiar en la sección `city` de la
configuración de comunidad (colección `community_config`).

## Por dentro

Cada casa tiene su interior, que **empieza vacío**: los muebles se compran.

| Casa | Interior | Tamaño |
|---|---|---|
| Barrios normales y Hutongs, nivel 1 | Estudio | 6×6 casillas |
| Nivel 2 (cuesta 1× el precio de la parcela) | Casa | 9×8 |
| Nivel 3 (cuesta 2× el precio de la parcela) | Mansión | 12×10 |
| Torre del Tambor y Sanlitun (sin niveles) | Loft neón | 15×13 |
| Apartamento de las Torres (sin niveles) | Apartamento | 8×7 |
| Penthouse de las Torres (sin niveles) | Penthouse, con paredes de cristal | 13×11 |
| Palacio Imperial (`/ciudad emperador`) | Palacio | 16×13 |
| Consejo Supremo, 5 casas (`/ciudad consejo`) | Residencia del Consejo | 10×9 |

- Subir de nivel **no sube la renta**.
- **Muebles** (de 500 a 2.500): básicos, estilo chino y neón; cualquiera vale en cualquier casa. Se compran en
  «Decorar», se ponen en una casilla del suelo o en una pared, se giran (R) y se guardan. Son de quien los compra: si
  pierdes o dejas tu parcela, vuelven a tu almacén.
- **El Cuadro** (2.500): subes una imagen (PNG, JPG, GIF o WEBP, hasta 8 MB) y se ve en la pared; al hacer clic se
  amplía. LOJI la guarda en un canal privado (`/ciudad cuadros #canal`). Para quitar una imagen, el staff borra su
  mensaje en ese canal.
- **El Palacio viene amueblado**: la primera vez que el Emperador entra, ya tiene trono, alfombra, columnas,
  jarrones, faroles, biombos y pergaminos colocados, y en su almacén una pieza de cada mueble más, gratis. Puede
  moverlo y redecorarlo todo. Las demás casas empiezan vacías.
- Cada mueble se puede poner de dos formas, las dos mirando hacia ti (nunca de espaldas).
- **Todos pueden visitar** cualquier casa desde el mapa («Visitar la casa»), pero solo quien vive ahí decora.

## Tu avatar

- Cada miembro tiene un avatar (página «Mi avatar», `/ciudad/avatar`). Al entrar por primera vez le toca uno
  básico al azar, gratis, con su ropa básica.
- **Gratis**: el cuerpo (dos siluetas; toda la ropa sirve para las dos), el tono de piel, el color de ojos, el
  peinado y el color de pelo.
- **La ropa se compra una vez y es tuya**: calzado 500, camisetas, camisas, sudaderas, chaquetas y pantalones de
  1.000 a 5.000. Se prueba gratis antes de comprar.
- **Línea de lujo**: conjuntos completos de 10.000 (vestidos y esmóquines de gala).
- **Línea Vibe**: solo para boosters. Si el boost se acaba, LOJI le pone la ropa básica y la Vibe se queda en el
  armario hasta que vuelva.
- **Solo tuyo**: algunas personas tienen opciones hechas para ellas (`EXCLUSIVE` en `core/city/avatar.py`): un cuerpo
  (el C: cara y barriga del B sobre el cuerpo A, con un poco de delineado), un peinado, un color de pelo y ropa. Nadie
  más las ve en el editor ni se las puede poner; la ropa se les regala y no se vende ni se revende.
  Hay dos conjuntos: la camisa de leopardo con el chándal, y otro urbano con gorra negra ladeada (visera lila por
  debajo), gafas redondas lila, top verde corto con mangas de ribete naranja bajo un chaleco negro de lunares con una
  cajita metálica, manguito negro, pulsera roja, cargo negro con cinturón de cuadros y zapatillas altas lila. Cada
  prenda se combina por separado. Para el pelo, el color «Negro con mechas» (negro con mechones blancos
  suaves).
- Tu avatar se ve dentro de tu casa y en las casas que visitas. Hay 17 peinados para todos.

## Compañeros (mascotas)

- Pestaña «Compañeros» dentro de la página **Mascotas** (`/mascotas?ver=companeros`; el enlace viejo `/ciudad/mascotas` lleva ahí). Cada una tiene una frase de lore. Hay 23 y **todas cuestan 4.000 monedas**; se compran una vez y son tuyas.
  Son solo de adorno.
- **Para todos** (10), **Boosters** (5) y **VIP** (8). Si dejas de ser booster o VIP, la mascota sigue siendo tuya
  pero se queda en casa hasta que vuelvas a serlo.
- La primera que compras sale contigo. Luego eliges cuál te acompaña («Que me acompañe») o ninguna
  («Dejarla en casa»).
- Te sigue por la Plaza (pisa tus pasos, así que no atraviesa paredes) y está a tu lado en las casas.
- Tu avatar y tu mascota salen en tu perfil: en la web (sobre el banner) y en la tarjeta de `/perfil` de Discord.
  Se puede ocultar desde tu perfil en la web («Ocultarlo»); deja de salir en los dos sitios.

## Visitas y tocadiscos

- Al abrir la casa de alguien entras con tu avatar, y los demás te ven dentro mientras tengas la página abierta (cada
  30 s la web avisa de que sigues ahí; al minuto y medio sin aviso, te has ido). Estás en una casa a la vez.
- Debajo de la casa aparece quién está dentro. Quien vive ahí elige si su casa está **Abierta**, **Solo amigos** o
  **Cerrada**. Al cerrarla, los que ya no pueden estar salen.
- Quien vive ahí puede **hacer amigo** a un visitante, o **echarlo**: no podrá volver en una hora.
- **Tocadiscos** (mueble, 2.500): con uno colocado, quien vive ahí guarda una lista de hasta 10 enlaces de YouTube.
  Cualquiera que esté dentro la ve y puede darle a escuchar; cada uno la oye en su pantalla y nunca suena sola.
- **Vitrina de medallas** (mueble, 2.000): al pulsarla se ven las medallas destacadas de quien vive ahí. Ver [medallas.md](medallas.md).


## La Plaza

En `/plaza` (o tocando la Plaza en el mapa de la ciudad) paseas con tu avatar en pequeño por una calle de noche con
tiendas, unas terrazas de madera y el puerto. Ves a todos los que están dentro en ese momento.

- Toca el suelo para caminar. Si tocas una tienda, vas hasta su puerta: la Sastrería abre tu avatar, la Casa de la
  Suerte el casino y el Templo de la Fortuna el gacha. La Casa de té llegará pronto.
- Saludar 👋 y reacciones (❤️ 😂 😮 👍 🎉 😢 🔥 ✨). Junto a cada nombre sale la foto de perfil de Discord.
- **Pantalla completa** (botón ⛶ arriba a la derecha; en el móvil se abre así sola): la Plaza ocupa toda la pantalla,
  sin el menú ni la barra de la web. Arriba quedan salir ✕ y día/noche, y quién hay y tu saldo; abajo, el chat 💬
  (se abre desde abajo, y los mensajes nuevos asoman arriba un momento) y las reacciones. Sigue en las vías y el ramen,
  y se apaga al ir a otra sección. Al salir con ✕ no vuelve sola hasta la próxima visita.
  - En Android y en PC también oculta la barra del navegador (al primer toque). El iPhone no lo deja hacer a una web:
    ahí la Plaza enseña cómo **añadir LOJI a la pantalla de inicio** (Compartir → «Añadir a pantalla de inicio»), y
    abierta desde ese icono va sin barras. En Android sale el botón **Instalar** para lo mismo.
  - **Vibración** (Android; el iPhone no lo permite a las webs): un toque al llegar a una puerta o al final del muelle,
    al picar un pez y al pescarlo, y al volcar en las vías. Se apaga con el sonido.
- **Chat unido a Discord** (si el staff lo enciende): lo que escribes en la Plaza sale en un canal de Discord con tu
  nombre y tu foto (con la etiqueta APP, como todos los webhooks), y lo que se escribe en ese canal sale en la Plaza.
  En la Plaza se ve como bocadillo encima de quien habla y en el panel 💬, con los últimos 50 mensajes.
  - Sin enlaces, sin contenido NSFW (filtro básico; los insultos los modera el staff a mano), 200 caracteres y un
    mensaje cada 3 segundos. Quien está en *timeout* en Discord no puede escribir. Nadie puede mencionar ni hacer ping.
  - Borrar un mensaje en el canal lo quita también del panel de la Plaza.
  - `/plaza chat #canal` (administración) lo une; `/plaza chat` sin canal lo apaga. LOJI necesita el permiso
    **Gestionar webhooks** en ese canal.
- Tu mini avatar sale de tu avatar de la ciudad: si te cambias de ropa, en la Plaza también.
- Si abres la Plaza en otra ventana, la primera se cierra. Caben 60 personas a la vez.
- Si la conexión falla, sigues paseando solo y la página vuelve a intentarlo.
- **Pantallas de carga.** Al abrir la Plaza sale «Sótano Social Plaza.» sobre la calle de noche (con faroles que suben)
  y una barra que sigue lo que de verdad carga: tú, el mapa y la sala en vivo. Al cruzar una puerta (la Casa de té, el
  ramen, las vías, Atrapabolsas) o volver, sale un cocinero amasando, en pixel art propio, sobre luz azul con una barra
  y un consejo. Las dos duran un momento como mínimo y se desvanecen. El cocinero (8 fotogramas de 64×72) y el fondo
  de la Plaza los dibuja `python -m core.city.loading_art` (escribe `web/public/plaza/carga/`); la página es
  `web/src/pages/plaza/Loading.jsx`.

### La pesca

Al final de los dos muelles del puerto puedes pescar («Pescar» cuando llegas al final).

1. **Lanzar:** mantén pulsado (o la barra espaciadora) y suelta. Cuanto más lejos, más hondo: más fácil que salga
   un pez raro.
2. **Esperar:** cuando pique sale «❗ ¡Pica!». Toca a tiempo (tocar antes no hace nada: no hay prisa).
3. **Pelear:** mantén pulsado para subir la zona verde y suelta para bajarla. Si el pez está dentro, se llena la
   barra de la derecha; si se escapa, baja. Cada pez se mueve a su manera.
4. El pez va a tu **cesta** (máximo 30). En 🧺 los vendes por monedas.

- 20 peces, de común (3–6 monedas) a legendario (50–65). A buen ritmo, el límite del día se llena en unos
  40 minutos con la primera caña y en algo más de una hora con la tercera.
- Los épicos y legendarios pelean algo más fuerte que el resto.
- Algunos peces solo salen de día o de noche (según el ☀/☾ que tengas puesto).
- Los épicos y legendarios se anuncian en el chat de la Plaza (y en Discord, si está unido).
- **Caña:** una para todos. Nivel 2 por 1.500 monedas, nivel 3 por 2.000. Cada nivel agranda la zona verde, hace que
  piquen antes y sube lo que puedes vender al día: 1.500, 2.000 y 2.500 monedas. Lo que no cabe se queda en la cesta
  para el día siguiente (el día es el de la economía, `activity.utc_offset`). Las cañas se pagan con monedas.
- Los demás te ven pescando: la caña, el flotador, la pelea y lo que sacas.

### Las vías del Sótano

En la calle de la Plaza hay una boca de mina (el letrero 隧道). «Entrar» abre Las vías dentro de la misma Plaza (sin cambiar de dirección ni cortar la conexión en vivo): bajas en vagoneta por
los túneles, visto desde detrás, con tu avatar dentro.

- **Curvas:** antes de cada una parpadea un farol rojo con flecha. Inclínate hacia ese lado (← →, o los botones ◀ ▶)
  hasta que acabe. Sin inclinarte, o hacia el otro lado, vuelcas.
- **Trucos en las rectas:** saltar (espacio), giro en el aire (← o → mientras saltas), de pie (↑: todo vale x1,5),
  agacharse (mantén ↓) para pasar bajo las vigas bajas, saludar (Q, nunca en una curva) y, si te inclinas en una
  recta, vas sobre una rueda. Las linternas que cuelgan sobre la vía se cogen saltando o de pie.
- **Combo:** cada truco antes de 4 s sube el multiplicador, hasta x3.
- **Estaciones:** cada tramo (300 traviesas) acaba en una estación: +50 puntos y eliges bajarte (te llevas todo) o
  seguir, más rápido. Si vuelcas, pierdes la mitad de lo que ganaste desde la última estación.
- **Monedas:** 1 por cada 10 puntos, hasta 1.500 al día (aparte de la pesca). El servidor comprueba que la
  puntuación cuadre con lo que duró la partida.
- **Ranking semanal** (top 10, semana ISO del día de la economía) y tu récord personal. Quien pasa a ser primero de
  la semana se anuncia en el chat de la Plaza.
- Código: `core/city/cart.py` (servidor, colecciones `plaza_cart` y `plaza_cart_week`), `web/src/pages/plaza/Cart.jsx`
  y `track.js` (el túnel sale de una semilla que da el servidor). La boca de mina («隧道») es parte del dibujo de la
  Plaza (ver más abajo).

### El puesto de ramen

El puesto de fideos de la Plaza (面汤) abre la cocina, dentro de la misma Plaza. Los cuencos llegan por una cinta y en la
pizarra está el pedido (caldo, fideos y toppings; más adelante, toppings dobles).

- **Cocinar:** toca (o arrastra al cuenco) el caldo de las ollas y los ingredientes de las bandejas. Con teclado,
  `1`…`0`. En el móvil, botones grandes debajo de la cocina.
- **Fallos:** un ingrediente que no va (o de más), o un cuenco que llega al final de la cinta. El mismo pedido vuelve.
- **Turno:** 40 cuencos o 5 fallos (o «Terminar turno»).
- **Monedas:** 5 por cuenco, más propina por racha: +2 desde el 6.º seguido, +4 desde el 11.º… hasta +10. Con racha
  la cinta va más rápido. Hasta 1.500 al día (aparte de la pesca y las vías).
- El servidor recibe el turno como una cadena de `O` (servido) y `X` (fallo), comprueba que sea posible y que cuadre
  con lo que duró (mínimo 1,5 s por cuenco), y calcula él mismo las monedas.
- Código: `core/city/ramen.py` (colección `plaza_ramen`), `web/src/pages/plaza/Ramen.jsx` y `ramen.js` (recetas, que
  salen de una semilla del servidor). El fondo y los sprites los dibuja `python -m core.city.ramen_art`.

## En Discord

- `/casa [miembro] [cual]`: una foto de tu casa (o la de alguien) tal y como está ahora, con quien esté dentro.
  Respeta si la casa está cerrada o es solo para amigos. Si añades LOJI a tu cuenta (en el portal de desarrolladores
  de Discord, Installation → User Install), funciona en cualquier chat, incluso en MD.
- `/ciudad ver`: la imagen de la ciudad y cuántas parcelas quedan.
- `/ciudad casa [miembro]`: dónde vive alguien.
- `/ciudad cuadros #canal`, `/ciudad emperador @miembro`, `/ciudad consejo asiento @miembro` (administración): el
  canal privado de las imágenes de los Cuadros y quién vive en el Palacio y en las casas del Consejo.
- `/ciudad canal #canal` (administración): el canal donde LOJI mantiene la imagen. Solo la vuelve a dibujar si algo
  cambió, o cuando pasa del día a la noche.
- De 19:00 a 7:00 (hora del servidor, `activity.utc_offset` de la economía) la imagen sale de noche, con las luces
  encendidas. En la web cada uno ve la hora de su reloj y puede cambiarla con el botón ☀/☾.

## Para quien programe

- `core/city/plan.py`: el plano (parcelas, barrios, monumentos). Es determinista: `xicheng-12` siempre es la misma
  parcela.
- `core/city/rules.py`: reglas puras (quién puede comprar, renta, gracia).
- `core/city/service.py`: compra, venta y el barrido de cada hora (renta y gracia). El dinero pasa siempre por
  `core/economy`.
- `core/city/voxel.py` y `core/city/kit.py`: los edificios, hechos con vóxeles (diseños propios). `core/city/sprites.py`
  los dibuja de día y de noche y los junta en `web/public/city/day.png`, `night.png` y `atlas.json`. Si cambias el kit,
  vuelve a generarlos con `python -m core.city.sprites` (unos segundos) y súbelos con el resto del código.
- Qué edificio sale en cada parcela depende solo de su id (`sprites.SpriteFor`), así que la web y Discord coinciden.
- `core/city/render.py`: la imagen para Discord con esos sprites. `web/src/pages/city/iso.js` dibuja lo mismo en la web.
- `core/city/furniture.py`: los interiores vacíos y el catálogo de muebles. Si cambias algo, vuelve a generar los
  dibujos con `python -m core.city.furniture` (web/public/city/home). `core/city/home.py`: niveles, comprar, colocar
  y guardar (colección `city_items`); `core/city/snapshot.py`: la foto de una casa para `/casa`, igual que la web; `core/city/pictures.py`: las imágenes de los Cuadros en Discord.
- `cogs/Modules/city.py`, `core/web/city.py` y las rutas `/api/city`, `/api/city/buy`, `/api/city/leave`,
  `/api/city/home/{casa}` (+ `/upgrade`, `/buy`, `/place`, `/store`) y `/api/city/picture/{mueble}`.
- Las parcelas con dueño están en la colección `city_plots`.
- `core/city/avatar.py`: los avatares (cuerpos de la Charbase de TheRealFusion, cedidos para LOJI, en
  `core/city/assets/avatar/fusion_*.png`; con ropa interior propia), peinados, ropa y precios. La línea «urbana» son
  10 conjuntos (cabeza o cara, arriba, abajo, calzado) dibujados aquí, sobre la sombra del cuerpo. Los gorros y
  sombreros (`hats` en el atlas) cortan el pelo por arriba; las gafas van sobre el pelo. Cabeza y cara se pueden
  quitar y van encima de un conjunto. Si cambias algo, vuelve a generar los dibujos con `python -m core.city.avatar`
  (`web/public/city/avatar`). `core/city/wardrobe.py`: el look y el armario de cada uno (colección `city_avatars`);
  rutas `/api/city/avatar` y `/api/city/avatar/{look,buy}`.
- `core/city/visits.py`: quién está en cada casa (`city_presence`), abierta / amigos / cerrada y la lista del
  tocadiscos (`city_houses`), amigos (`city_friends`) y quién fue echado (`city_bans`). Ruta
  `/api/city/visit/{casa}/{here,leave,kick,privacy,friend,playlist}`. Los nombres de las canciones salen de oEmbed de
  YouTube (sin clave).

- La Plaza (1024×576, a la escala de los mini avatares): sale de los cuatro dibujos que eligió el dueño
  (`core/city/assets/plaza/`: normal y Navidad, de día y de noche), pasados a pixel art, con los letreros
  reescritos en chino de verdad (拉面, 赌坊, 茶馆, 小月茶, 隧道, 福运…) y sin las personas pintadas. `core/city/plaza_art.py`
  los corta: el fondo, los adornos por los que puedes pasar por detrás (árboles, farolas, bancos, la fuente o el
  árbol de Navidad…; qué píxel es de cada uno está en `<nombre>_adornos.png`), una franja de mar limpia para cuando
  pescas, y `plaza.json` (por dónde se camina, las seis puertas, dónde aparece la gente, los dos muelles de pesca y
  el zoom: 1,75 veces más cerca que el mapa entero, con la cámara siguiéndote).
  La normal va a `web/public/plaza` y la de Navidad a `web/public/plaza/navidad`; la web usa la de Navidad hasta el
  5 de enero de 2027 (`web/src/season.js`). Si cambias algo, `python -m core.city.plaza_art`; un test comprueba que
  lo subido coincide y que cada adorno es, píxel a píxel, el dibujo de debajo. Los puntos de salida y el tamaño están
  también en `web/worker/plaza.js` (un test comprueba que coinciden). `core/city/plaza.py` es la primera Plaza
  (dibujada en código): ya no se usa, pero de ahí salen las piezas con las que se dibuja la Casa de té. `core/city/mini.py`
  dibuja los mini avatares (16×28, 4 direcciones × quieto, paso, paso, saludo) a partir del look: rutas
  `/api/plaza/me` y `/api/plaza/mini/{id}.png`. Lo «en vivo» es un Durable Object de Cloudflare (`web/worker/plaza.js`,
  ruta `/api/plaza/live`, WebSocket): el Worker pregunta al bot quién eres y el objeto reenvía a los demás hacia dónde
  caminas y tus reacciones, solo a los de tu misma sala (la Plaza, Vías, Ramen…; ver `ROOMS`). Cada navegador calcula el camino (A*, `web/src/pages/plaza/engine.js`).
- Los compañeros: `core/city/companions.py` (catálogo, precio, grupos, colección `city_companions`); rutas
  `GET /api/city/pets` y `POST /api/city/pets/{buy,use}`; la mascota sale en `/api/plaza/me` (`pet`) y en la casa
  (`pets`). Los dibujos (`web/public/pets/sheet.png` + `atlas.json`, versión grande y mini) salen de
  `python -m tools.companions <carpeta>` con los diseños originales, que **no** están en el repo (su licencia
  prohíbe repartirlos sueltos). La web: `web/src/pages/city/pets.js` (dibujar y seguir) y `Pets.jsx` (la tienda).
- En el perfil: `core/city/figure.py` dibuja el avatar con su mascota para `/perfil` (`core/rank_card.py`); la web
  lo recibe en `figure` de `/api/me` y `/api/members/{id}`. Ocultarlo: `POST /api/city/avatar/profile {show}`
  (campo `profile` en `city_avatars`).
- La pesca: `core/city/fishing.py` (peces, cañas, lanzar / picar / pelear / vender, colección `plaza_fishing`) y
  `core/city/fish_art.py` (los dibujos, `python -m core.city.fish_art` → `web/public/plaza/fish.png`). El servidor
  elige el pez y cuándo pica; la página solo sabe cómo pelea, y el servidor comprueba que la pelea durase lo que
  ese pez pide. Rutas `GET /api/plaza/fish` y `POST /api/plaza/fish/{cast,hook,land,sell,upgrade}`. La página:
  `web/src/pages/plaza/Fishing.jsx`.
- El chat de la Plaza: `core/city/chat.py` (filtro, webhook, colección `plaza_chat`) y `cogs/Modules/plaza.py`
  (`/plaza chat`, mensajes y borrados del canal). La web escribe con `POST /api/plaza/say`: el bot lo revisa y lo
  manda al webhook, y el Worker se lo pasa a la sala en vivo. Lo que pasa en el canal llega a la sala con
  `POST {WEB_PUBLIC_URL}/api/plaza/discord`, firmado con `WEB_SECRET`. La sala guarda los últimos 50 mensajes.

### La Casa de té

La puerta de la Casa de té (茶馆) en la calle de la Plaza abre su interior: una sala para pasear con los demás, como la
Plaza, dentro de la misma dirección y la misma conexión (es la sala `te`). Inspirada en la distribución de una
cafetería clásica de juegos de mundo abierto, pero con arte propio: la ventana redonda con las colinas de té, el sofá y
la mesita sobre la tarima, la barra de los tés al fondo a la derecha, la alfombra grande y la puerta 出口 para volver.
Suena su propia canción en bucle, «Tienda de té» (`tienda-de-te`).

- **Xiao Yue sirve té** en su puesto (小月茶铺), a la izquierda. Al acercarte saluda con la mano; «Hablar» abre su carta:
  jazmín, oolong, matcha, té con perlas, crisantemo y pu-erh. Cada té cuesta **60 monedas** y te deja **la taza en la
  mano durante una hora**, en la Plaza y en sus salas, para que todos la vean (es solo de adorno).
- **La esquina de la derecha** (el sofá, la mesita, los sacos y el cartel) abre **Atrapabolsas**, el minijuego de la
  Casa de té (abajo).
- Código: `core/city/tea.py` (la carta y la compra, colección `plaza_tea`; rutas `GET /api/plaza/tea` y
  `POST /api/plaza/tea/buy`), `web/src/pages/plaza/Tea.jsx` (el panel y la taza). El Worker avisa a la sala en vivo
  de cada té comprado (`PlazaTea` en `web/worker/plaza.js`); `/api/plaza/me` dice el té que llevas al entrar.
- La sala la dibuja `python -m core.city.tearoom` (escribe `web/public/plaza/te/`: fondo y objetos de día y de noche,
  `room.json` con por dónde se camina, sus puertas y el NPC, y `xiaoyue.png`, su mini). La página carga ese mapa la
  primera vez que entras y lo dibuja igual que la Plaza.

#### Atrapabolsas

En el patio trasero de la Casa de té, una carreta lanza sacos de té. Los atrapas con tu propio mini avatar (dibujado al
doble de tamaño) y los llevas en la cabeza, **hasta 5**: con uno más te caes y pierdes una vida. En la estantería de la
izquierda los dejas uno a uno; con la estantería llena (**15, 20, 25, 30 y 35 sacos**, carreta a carreta), llega la siguiente. Hay **5 carretas** y
**3 vidas**. Desde la primera carreta salen también cosas que esquivar, y caen por todo el patio (la estantería
incluida): una tetera de hierro, un jarrón (desde la segunda) y un bonsái (desde la tercera); cada golpe quita una vida
y tira los sacos que llevas. Solo en la tercera carreta sale un melocotón que devuelve una vida (uno por partida).

Como en los juegos de este tipo, se vuelve frenético: la carreta lanza antes de que caiga lo anterior, así que desde la
segunda hay varias cosas en el aire a la vez (hasta 4 en la última), a veces lanza dos casi juntas, y cada carreta
acelera un 25 % según se llena su estantería. Con 5 sacos en la cabeza hay que esquivar también los sacos.

- Paga **media moneda por saco** (redondeado hacia abajo en la partida) y un **premio por carreta que crece**: 10, 20,
  30, 40 y 50 (125 sacos: 62 + 150 = **212** por una partida completa). Las últimas carretas son las que más pagan, así que reiniciar tras la primera no compensa. Hasta
  **1000 al día** (su propio límite, aparte del ramen y las vías).
- **Sonidos grabados** (`web/public/plaza/sacos_sfx/`): el saco que cae en la cabeza, el que se deja en la estantería,
  el «splop» del saco en el suelo, el golpe (`toonhit`, al recibir un golpe o caerte por exceso), la tetera de hierro,
  el jarrón y el bonsái al dar en el suelo, y «boing» al ganar una vida (el melocotón). Se cargan en el lobby; mientras no están, suenan los sonidos sintetizados.
- Se juega con las flechas (o A y D), el ratón o el dedo, y en el móvil con dos botones grandes abajo de la pantalla, bajo los pulgares. Hacia el ratón vas
  rápido y frenas suave, sin retraso. Los sacos se atrapan si su parte de abajo llega a lo alto de tu pila en cualquier
  punto sobre tu cabeza; lo que hay que esquivar te da desde lo alto de la pila hasta los pies.
- Todo tiene animación: polvo al caer, pelusa de arpillera al atrapar, la pila que se inclina al andar, el aplastón
  con estrellas, destellos al descargar una carreta y el melocotón.
- Su música es «Melodía para el té» (`web/music/melodia-del-te.m4a`). Cada sitio de la Plaza pone su canción al entrar
  (`musicFor` en `Plaza.jsx`), aunque la dirección siga siendo `/plaza`.
- Al terminar vuelves a la Casa de té, delante de la esquina del juego (la sala en vivo sabe que estabas en `sacos`).
- El servidor comprueba la partida como en el ramen: la página manda un registro (`B` saco en la estantería, `C`
  carreta descargada, `X` vida perdida, `+` melocotón) y el servidor mira que sea una partida posible y que no se
  hiciera más rápido de lo que se puede.
- Código: `core/city/sacks.py` (colección `plaza_sacks`; rutas `GET /api/plaza/sacks` y
  `POST /api/plaza/sacks/start|finish`), `web/src/pages/plaza/Sacks.jsx` y `sacks.js` (las reglas de cada carreta).
- El arte: `python -m core.city.sacks_art`. El patio sale de la imagen que eligió el dueño
  (`core/city/assets/sacos/patio.webp`, sin el texto de arriba ni el saco que volaba); los sacos, los obstáculos y el
  melocotón se dibujan en código con su mismo estilo (`web/public/plaza/sacos_bg.png` y `sacos_sprites.png`).

## Xiao Yue (小月), la guía

Una chica de la ciudad que te enseña la web la primera vez que entras (perfil, casino, gacha, ranking, ciudad) y la
ciudad la primera vez que abres `/ciudad` (barrios, compra, renta, casa, avatar, la Plaza). Aparece abajo a la
izquierda con un bocadillo y marca con un aro dorado aquello de lo que habla. Se puede **Saltar**; acabada o saltada,
no vuelve sola (el bot lo guarda en `web_tutorials`, así que vale en cualquier dispositivo). El botón **?** de arriba
la llama otra vez: en `/ciudad` explica la ciudad; en el resto, la web.

- Textos y pasos: `web/src/components/guides.js`; el componente: `web/src/components/Guide.jsx`.
- Sus retratos (`web/public/npc/xiaoyue/*.webp`, uno por cara) salen de
  [Female Character Sprite de Sutemo](https://sutemo.itch.io/female-character) con `tools/xiaoyue.py`: coletas,
  el pijama teñido de rojo y dorado y una flor. El PSD no se sube al repositorio; se descarga y se pasa su ruta.

## Lo que viene

1. Sincronización completa del perfil web con el resto (Discord, ciudad, minijuegos).
2. Dos escenarios nuevos: el Jardín y el Dojo.
3. NPCs con sprite que pasean por la Plaza (y mascotas).
4. Avatares: posturas (sentado en sofás y sillas, de lado).
5. Funciones del Consejo Supremo, el Emperador y el Museo.
