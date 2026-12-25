# La web de LOJI

La web permite entrar con Discord y ver tu perfil, tus monedas y el ranking del servidor. Más adelante tendrá casino, gacha y el panel del staff.

## Cómo funciona (sin tecnicismos)

```
Tu navegador ──► Cloudflare (la página web + un "portero")
                     │  túnel privado y cifrado
                     ▼
               El bot en HeavenCloud (las monedas, el casino, las sanciones…)
```

- **La página vive en Cloudflare** (gratis). Es un *Worker* llamado `loji`, con una dirección del tipo `https://loji.TUNOMBRE.workers.dev`.
- **El bot sigue en HeavenCloud.** Al arrancar abre una pequeña "ventanilla" privada (puerto 8080) a la que solo llega Cloudflare.
- **Un túnel de Cloudflare** une las dos partes. No hay que abrir puertos ni comprar un dominio.
- **Toda la lógica la decide el bot**: cuánto ganas, el pity del gacha, quién es staff… La web solo muestra lo que el bot dice. Así nadie puede hacer trampa tocando la página.
- **Los permisos son los mismos que en Discord.** Si alguien pierde el rol de staff, pierde el panel al momento.

## Lo que necesitas (todo gratis)

1. Acceso al **Discord Developer Portal** del bot (donde sacaste el `TOKEN`).
2. Una **cuenta de Cloudflare**: <https://dash.cloudflare.com/sign-up>.
3. Acceso al **panel de HeavenCloud** (para editar el `.env`).
4. Acceso a **GitHub** (al repo de LOJI).

Vas a apuntar 5 datos en un bloc de notas. Este es el orden:

| Dato | De dónde sale | Dónde se usa |
|---|---|---|
| `DISCORD_CLIENT_ID` | Discord (paso 1) | `.env` del bot |
| `DISCORD_CLIENT_SECRET` | Discord (paso 1) | `.env` del bot |
| `WEB_SECRET` | Lo inventas tú (paso 2) | `.env` del bot **y** en Cloudflare |
| `CF_TUNNEL_TOKEN` | Cloudflare (paso 3) | `.env` del bot |
| ID del *VPC Service* | Cloudflare (paso 4) | `web/wrangler.jsonc` |

---

## Paso 1 — Discord: permitir "Iniciar sesión con Discord"

1. Entra en <https://discord.com/developers/applications> y abre la aplicación de LOJI.
2. Menú izquierdo: **OAuth2**.
3. Copia el **Client ID**. Ese es tu `DISCORD_CLIENT_ID`.
4. En **Client Secret** pulsa **Reset Secret** y copia el valor. Ese es tu `DISCORD_CLIENT_SECRET`.
   ⚠️ No lo compartas con nadie: es como una contraseña.
5. En **Redirects** pulsa **Add Redirect** y pega esto, cambiando `TUNOMBRE` por tu subdominio de Cloudflare (lo verás en el paso 5; puedes volver aquí luego):
   `https://loji.TUNOMBRE.workers.dev/entrar`
6. Pulsa **Save Changes**.

## Paso 2 — Inventa el `WEB_SECRET`

Es una contraseña larga que comparten el bot y Cloudflare. Sirve para que el bot solo obedezca a tu web.

- Genera una en <https://1password.com/password-generator> con **40 caracteres**, solo letras y números.
- Apúntala. La usarás dos veces, exactamente igual.

## Paso 3 — Cloudflare: crear el túnel

1. En <https://dash.cloudflare.com> abre **Zero Trust**. La primera vez te pedirá un nombre de equipo y el plan **Free**, que es gratis aunque pida tarjeta.
2. Ve a **Networks → Tunnels** (en algunas cuentas aparece como *Networks → Connectors*) y pulsa **Create a tunnel**.
3. Tipo **Cloudflared**. Nombre: `loji-bot`.
4. Cloudflare muestra un comando del tipo `cloudflared service install eyJhIjoi...`. **Copia solo el texto largo que empieza por `eyJ`**. Ese es tu `CF_TUNNEL_TOKEN`.
5. **No instales nada en tu PC.** El bot descarga y arranca `cloudflared` por sí solo.
6. Si te pide un *Public Hostname*, sáltalo, porque no hace falta. Pulsa **Next / Save**.

## Paso 4 — Cloudflare: el "VPC Service" (la puerta del túnel hacia el bot)

1. En el panel de Cloudflare, menú **Workers** (o *Compute*) → **Workers VPC** → **Create VPC Service**.
2. Rellena:
   - **Name**: `loji-api`
   - **Tunnel**: `loji-bot`
   - **Type**: HTTP
   - **Host / IPv4**: `127.0.0.1`
   - **HTTP port**: `8080`
3. Guárdalo y copia su **ID**, un texto como `a1b2c3d4-....`.
4. En GitHub abre `web/wrangler.jsonc`, pulsa el lápiz ✏️ y cambia `PON_AQUI_EL_ID_DEL_VPC_SERVICE` por ese ID. Guarda con **Commit changes**.

> Si prefieres la terminal: `npx wrangler vpc service create loji-api --type http --tunnel-id <ID_DEL_TUNEL> --ipv4 127.0.0.1 --http-port 8080`

## Paso 5 — Cloudflare: publicar la web desde GitHub

1. En el panel de Cloudflare: **Workers & Pages → Create → Import a repository**.
2. Conecta tu GitHub y elige el repo **LOJI**.
3. Configuración:
   - **Project name**: `loji`
   - **Production branch**: `main`
   - **Root directory** (ruta del proyecto): `web`
   - **Build command**: `npm run build`
   - **Deploy command**: `npx wrangler deploy`
4. Pulsa **Deploy**. Al acabar verás la dirección `https://loji.TUNOMBRE.workers.dev`. Si no lo hiciste aún, vuelve al paso 1.5 y pon el Redirect con esa dirección.
5. Dentro del Worker `loji`: **Settings → Variables and Secrets → Add** → tipo **Secret**, nombre `WEB_SECRET`, valor: el del paso 2. Guarda (**Deploy**).

Cada vez que se cambie algo en `main`, Cloudflare vuelve a publicar la web solo.

> **Publicar sin GitHub:** `npm run deploy` (desde `web/`) sube la web con `wrangler`. Si la subida de archivos falla (por ejemplo, detrás de un proxy que cambia la cabecera `Authorization`), `npm run deploy:embedded` mete la web dentro del propio Worker y no necesita esa subida.
>
> Con `deploy:embedded`, el código, las fuentes y `index.html` van dentro del Worker. Las imágenes (mapa, Plaza, banners, NPCs) van a Workers KV, con el binding `FILES` y claves `file:/ruta@huella`. La huella cambia cuando cambia la imagen, así que nunca se sirve una copia vieja de la caché; tras desplegar se borran las claves que ya no se usan (`upload-files.mjs --prune`). Así el Worker no se acerca al límite de 3 MB del plan gratis (ahora ocupa unos 0,5 MB). `deploy:embedded` las sube él solo y solo sube las que cambiaron, porque el plan gratis permite 1.000 escrituras al día. Para subirlas a mano, usa `npm run files:upload`. Qué va a KV y qué no lo decide `web/worker/files.mjs`. **A partir de ahora, el arte nuevo (escenarios, NPCs, mascotas) va también a KV**: basta con ponerlo en `web/public/`.

## Paso 6 — HeavenCloud: el `.env` del bot

En el panel de HeavenCloud → **Files** → abre `.env` y añade al final:

```
WEB_SECRET=el_mismo_del_paso_2
DISCORD_CLIENT_ID=del_paso_1
DISCORD_CLIENT_SECRET=del_paso_1
WEB_PUBLIC_URL=https://loji.TUNOMBRE.workers.dev
WEB_PORT=8080
CF_TUNNEL_TOKEN=eyJ...del_paso_3
```

`WEB_GUILD` no hace falta si ya tienes `CUSTOM_GUILD`. Guarda y **reinicia el bot**.

En la consola deberías ver:

```
[Web] API listening on 127.0.0.1:8080
[Web] cloudflared started
```

En Zero Trust, el túnel `loji-bot` debe pasar a **HEALTHY** (verde).

## Paso 7 — Probar

Abre `https://loji.TUNOMBRE.workers.dev`, pulsa **Entrar con Discord**, autoriza y verás tu perfil. 🎉

---

## Si algo falla

| Lo que ves | Qué pasa | Qué hacer |
|---|---|---|
| "El bot no responde ahora mismo" | El túnel no conecta | Mira que el bot esté encendido y el túnel en verde. Revisa `CF_TUNNEL_TOKEN` y el ID del VPC Service. |
| "Falta WEB_SECRET en el Worker" | Falta el secreto en Cloudflare | Repite el paso 5.5. |
| `{"error":"forbidden"}` | El `WEB_SECRET` del bot y el de Cloudflare no son iguales | Cópialo otra vez en los dos sitios, sin espacios. |
| Discord dice "Invalid OAuth2 redirect_uri" | El Redirect del paso 1.5 no coincide | Debe ser exactamente `WEB_PUBLIC_URL` + `/entrar`. |
| "Tienes que estar en el servidor" | Esa cuenta no está en el servidor | Entra con la cuenta correcta. |
| En consola: `Faltan variables para la web` | Falta algo en el `.env` | La consola dice qué variable falta. |
| En consola: `cloudflared failed` | HeavenCloud no dejó descargar o ejecutar `cloudflared` | Avísame y lo resolvemos (hay alternativas). |

Para **apagar la web**, borra `WEB_SECRET` del `.env` y reinicia. El bot sigue funcionando igual.

## Seguridad (lo que ya está cuidado)

- Solo se pide el permiso `identify` de Discord: tu nombre y avatar. Ni correo ni mensajes.
- La sesión dura 7 días. En la base de datos solo se guarda una huella (hash) de la sesión, nunca la sesión en sí.
- El bot rechaza cualquier petición que no venga de tu Worker (`WEB_SECRET`).
- Las acciones que cambian cosas (apostar, sancionar…) solo se aceptan desde la propia web, no desde otras páginas.
- Si alguien sale del servidor, pierde el acceso a la web al instante.

## Para quien programe

- API: `core/web/` (FastAPI). Se arranca desde `cogs/Modules/web.py` dentro del proceso del bot, así comparte los *locks* de la economía. Tests: `tests/web/`.
- Frontend: `web/` (React + Vite). Worker: `web/worker/index.js`, que reenvía `/api/*` al bot mediante el binding `LOJI_API` (Workers VPC) o `LOJI_API_URL`.
- La Plaza en vivo usa un Durable Object (`Plaza`, binding `PLAZA`, en `web/wrangler.jsonc` con su migración `plaza-1`); Cloudflare lo crea solo al publicar. `/api/plaza/live` es un WebSocket que no pasa por el bot. Para gastar poco del plan gratis:
  - el «ping» que mantiene viva la conexión (cada 30 s) lo contesta Cloudflare sin despertar la sala;
  - una pestaña de la Plaza escondida se desconecta al minuto y se vuelve a conectar al volver a ella;
  - al pescar algo, la caña se baja con el mismo mensaje de la captura;
  - **todo pasa en una sola dirección, `/plaza`, como en Club Penguin**: Vías y Ramen se abren dentro de la Plaza, sin cambiar de página, y la conexión sigue abierta detrás. Entrar o salir por una puerta es un mensaje (`{t: "room"}`) por esa misma conexión, no una conexión nueva, y no vuelve a pedir tu ficha al bot. Cada sitio es una *sala* del mismo objeto: los movimientos y reacciones solo llegan a los de tu sala, y el chat a todos. La Casa de té ya es una sala así (`te`, ver `docs/city.md`); el Dojo será otra, sin gasto fijo. Los enlaces viejos `/plaza/vias` y `/plaza/ramen` llevan a `/plaza` y abren ese sitio.
- Prueba local: arranca la API en el puerto 8080; crea `web/.dev.vars` con `WEB_SECRET=...`; ejecuta `npx wrangler dev` con una config que use `"vars": {"LOJI_API_URL": "http://127.0.0.1:8080"}` en lugar de `vpc_services`.

## Qué hay ya

- **Perfil**: el mismo de `/perfil`, con el banner que eligió cada uno (o el suyo propio), insignias, frase, karma, monedas, puntos y rango, en su color. Desde el ranking se puede abrir el perfil de cualquiera. Además (`core/profile_extras.py`):
  - **Estado**: «🟢 Jugando a Atrapabolsas» (con un enlace para ir allí) mientras tiene la web abierta en ese sitio, o «Visto por última vez hace 3 h». Cada página dice dónde estás al cambiar y cada minuto (`POST /api/me/where`; la Plaza dice la sala, el juego o si pescas; el casino y la ciudad también); a los 3 minutos sin noticias deja de contar como «ahora». La última vez se guarda al usar la web o escribir en el servidor, como mucho una vez por minuto (colección `member_seen`). Cada uno puede ocultarlo.
  - **Récords**: su mejor partida en Atrapabolsas, las vías y el ramen, y los peces pescados, con su puesto en el servidor (👑 el primero). Solo los juegos que ha jugado.
  - **Su canción**: el reproductor de YouTube, Spotify o SoundCloud.
- **Editar tu perfil desde la web** (botón *Editar perfil* en tu perfil): es lo mismo que `/tarjeta` en Discord, sobre los mismos datos, así que lo que cambies en un sitio se ve en el otro.
  - **Tu frase** (hasta 120 caracteres; se quitan enlaces y menciones, como en `/tarjeta bio`).
  - **Tu fondo**: los 12 banners del servidor (al pasar el ratón se prueban arriba) o tu banner propio ya aprobado.
  - **Tu propio banner** (tag del servidor, boosters y VIP): eliges una imagen, la ves arriba antes de enviarla, y se recorta a 1500×600 y llega al canal de revisión del staff igual que con `/tarjeta subir`. Te avisan por MD. Máximo 8 MB y un envío cada 2 minutos; uno nuevo sustituye al que esperaba.
  - **Así se ve en Discord**: al lado, tu `/perfil` tal cual sale en Discord (la imagen la dibuja el bot con lo que estás probando, sin guardar: `GET /api/me/card/preview`), con la barra de tu color, las líneas de debajo y los botones. Se actualiza al escribir la frase, elegir color o pasar por un fondo.
  - **Color de tu perfil**: cualquier color, diez sugeridos o «Color de mi rango». Es la barra del embed, el brillo de la tarjeta y el color de tu perfil en la web (igual que `/tarjeta color`).
  - **Tu canción**: un enlace de YouTube, Spotify o SoundCloud; ponerla o cambiarla cuesta 1000 monedas y quitarla es gratis (`POST /api/me/song`). Sale en tu perfil con el reproductor de la plataforma.
  - **Tu estado**: si los demás ven dónde estás en la web y cuándo te vieron por última vez (`POST /api/me/status`).
  - Las miniaturas de los fondos están en `web/public/cards/` (sacadas de `assets/banners/`). Las rutas son `GET/POST /api/me/card` y `POST /api/me/card/upload` (`core/web/card.py`).
- **Casino**: tragamonedas, moneda, ruleta, carrera, crash, blackjack, minas y mayor o menor, con las mismas reglas que en Discord. Crash, blackjack, minas y mayor o menor se juegan en varios pasos: la partida la guarda el bot, así que si recargas la página sigue donde estaba. No se puede jugar el mismo juego a la vez en Discord y en la web. Si dejas una partida a medias, se termina sola como en Discord (en blackjack te plantas; en minas y mayor o menor cobras lo que llevabas; en crash cuenta tu retiro automático o el cohete explota). Si el bot se reinicia a mitad de una partida, se cierra pagándote lo que llevabas. Cada juego usa los mismos límites, esperas y ventaja de la casa que `/casino`; la tragamonedas usa los de la *tragamonedas de lujo*. Las partidas cuentan para las misiones, igual que en Discord.
- **Aviso fijo** al pie de las páginas del casino: las monedas no tienen valor real y no se pueden comprar ni canjear por dinero.
- **Componentes de React Bits** (Click Spark y Shiny Text) en `web/src/components/bits/`, con su licencia.
- **Sonidos y efectos**: sonidos del casino creados en el propio navegador (sin archivos), apagados al entrar y con un botón de altavoz arriba. Lluvia de monedas y confeti al ganar, pétalos de sakura de fondo y el premio contando hacia arriba. Quien tenga activado "reducir movimiento" en su sistema no ve las animaciones.

- **Mascotas** (`/mascotas`): tres pestañas. *Mis mascotas*: tu mascota en una salita; le das de comer (la comida vuela hasta ella y se la come) o la acaricias (una manita), sube de nivel, cambia de nombre, se hace activa, evoluciona, cobra ganancias o se vende a LOJI. *Cartas*: las repetidas del gacha, para dárselas a tu mascota o venderlas. *Compañeros*: la tienda de mascotas de compañía (antes en la Ciudad). API: `GET /api/pets` y `POST /api/pets/{acción}` (`core/web/pets.py`).
- **Gacha**: los mismos banners, probabilidades, pity, 50/50 y premios que `/gacha`. Tiradas x1 y x10 con una invocación (un farolillo que brilla con el color del mejor premio y cartas que se dan la vuelta), tu pity por banner, la lista de premios con probabilidades y tu historial. Las tiradas cuentan para las misiones. Los premios se ven con emojis 3D de Microsoft (Fluent Emoji, licencia MIT); si una mascota tiene su propia imagen, se usa esa.

- **Panel de staff** (solo lectura, fase 1): el equipo por rangos con el perfil de cada uno (cargo, desde cuándo, especialización, departamento, medallas, valoración), la cuota de la semana con las ausencias descontadas, sanciones, ausencias, ascensos y suspensiones. Cada parte pide **el mismo permiso que su comando de Discord**, comprobado en cada visita: roles de staff y admin, *Advanced Permissions* y módulos activados. Quien no es admin solo ve sus propias sanciones, sin las notas internas y sin el nombre de quien la puso si fue anónima. Lo único que se puede hacer desde la web es **pedir tu propia ausencia** (fase 2): eliges desde cuándo y cuántos días, la revisas antes de enviarla (con los mismos avisos de límites que en Discord) y llega al canal de ausencias igual que con `/loa request`, marcada como "pedida desde la web". También puedes cancelar tu petición mientras está pendiente. Usa las mismas reglas que Discord (`core/staff/loa.py`), los mismos permisos (`/loa request` y `/loa manage`) y hay que esperar 30 segundos entre una petición y otra.
- **Sanciones desde la web** (fase 3, admin): poner una sanción y anularla, con el mismo permiso que `/infraction issue` y `/infraction view`. Se usa el mismo código que en Discord (`core/staff/infractions.py`): los mismos tipos, el escalado automático (y "sin escalar" si tenéis activada la confirmación), la aprobación del alto mando si está configurada y el mismo mensaje en el canal de sanciones, marcado "desde la web". Siempre hay una vista previa antes de guardar nada. Los tipos que bajan de rango se ponen desde Discord, porque allí eliges el rango. Anular no borra nunca para siempre; eso sigue en Discord. Además:
  - hay que haber iniciado sesión en las **últimas 72 horas**; si no, la web pide volver a entrar;
  - 5 segundos entre acciones y un máximo de 10 cada 10 minutos;
  - no puedes anular tus propias sanciones;
  - cada acción queda apuntada en la colección `web_audit` (quién, qué, a quién y cuándo).
- **Ascensos desde la web** (admin): igual que `/promote`, con su mismo permiso. Sigue la escalera del servidor (una sola o por departamento): por defecto el siguiente rango, o saltar a uno concreto. No deja ascender a nadie a un rango igual o superior al tuyo, ni a quien ascendió hace poco (el *Cooldown* de los ascensos). Vista previa obligatoria, login de las últimas 72 horas, el mismo límite de acciones y registro en `web_audit`. El bot da el rango y lo anuncia en el canal de ascensos, marcado "desde la web". Se arregló de paso un fallo de `/promote`: con dos rangos de la escalera, contaba desde el más bajo.
- **Expedientes** (pestaña del panel de staff): el archivo de las tareas hechas expediente (`/tareas expediente`), filtrable por formato, estado y nivel. Cada tarjeta dice el nivel del documento; las que tu tarjeta no alcanza llevan candado y, al abrirlas, el bot manda el documento censurado (lo decide él, no la web). Quien tiene nivel 3 o más ve **Nuevo expediente**: formato, título, descripción (con botones para `||censurar||` y `==subrayar==`), nivel, prioridad, departamento (o Cosas por debatir), fecha límite, procedimiento, nota y a quién se asigna, con la vista previa a la derecha que el bot redibuja unos 600 ms después del último cambio, y un interruptor para verla como la vería alguien sin nivel. Al crearlo se publica en Discord igual que con el comando. Lo dibuja `core/dossier.py`; la pestaña está en `web/src/pages/staff/Dossiers.jsx`.
- **VIP** (`/vip` en la web, para todos): las tres formas de apoyar al servidor.
  - **VIP de pago** (Ícono, Estrella y Leyenda): los textos, precios, banners y colores de `/config` → VIP, con el botón a Ko-fi. Si los cambias en el bot, la web cambia sola.
  - **Booster**: las ventajas de la economía (`/config` → Economía → Boosters), los iconos y los colores degradados.
  - **Tag y vanity**: las ventajas de la tarjeta "TAG & VANITY" y las de la economía (`/config` → Vanity y tag).
  - Te marca cuál tienes. El aviso del casino dice ahora que los VIP de pago reciben monedas, y que las monedas nunca se pueden cambiar por dinero.
- **Ciudad** (`/ciudad` en la web): *Ciudad del Sótano*, el mapa isométrico donde se compran parcelas con monedas. Pasas el cursor por un barrio, haces clic y entras (como en Club Penguin); rueda o botones para el zoom y arrastrar para moverse. Cada parcela dice de quién es o cuánto cuesta. Tu casa sale en tu perfil. Todo se explica en [`docs/city.md`](city.md).
- **Entretenimiento** (`/entretenimiento`, solo el rol de Crecimiento): crear, publicar, finalizar y cancelar eventos como con `/evento`, con la vista previa del anuncio en vivo. Detalles en [`docs/eventos.md`](eventos.md). El horario de anime (añadir, editar, quitar, marcar episodios, publicar y ajustes) también está ahí: [`docs/anime.md`](anime.md).
- **Regla de rango** (también en Discord): nadie puede sancionarse, suspenderse o bajarse de rango a sí mismo, ni hacerlo con alguien de rango igual o superior. El dueño del servidor queda fuera de la regla.

## Lo que viene

1. **Suspensiones desde la web**: aparcado por ahora (se siguen haciendo en Discord).

## Música de fondo

Cada sección tiene su canción, en bucle y a volumen bajo:

| Sección | Canción |
|---|---|
| Entrada (sin sesión) | Paz eterna |
| Perfil | La canción de cuna del campesino |
| Ciudad | Al azar: Zen, Festival de la luna o Linternas en el cielo |
| Plaza | Al azar: Linternas en el cielo o Festival de la luna (hasta el 5 de enero de 2027: Santa's Mix) |
| Casa de té | Tienda de té (hasta el 5 de enero de 2027: Holiday Medley) |
| Puesto de ramen | Pizzatron 3000 |
| Las vías del Sótano | Cart Surfer (Maximum Wave) |
| Casas | Juramento del jardín de los melocotones |
| Avatar | Flores de loto |
| Casino | Al azar: Tres reyes o Dinastía |
| Gacha | Buda sonriente |
| Ranking | Mandato del Cielo |
| VIP | Ceremonia del té |
| Staff | Las formas de razonar |

- La música empieza con el primer toque o clic, porque los navegadores no dejan sonar una página sola.
- El botón de sonido de arriba la apaga, junto con los efectos de sonido (casino, vías, ramen; todos sintetizados en `web/src/sound.js`).
- Mientras suena el tocadiscos de una casa, la música de fondo se calla.
- Las canciones están en `web/music/*.m4a` y se guardan en Workers KV (binding `MUSIC`), porque no caben dentro del Worker.
- Las canciones se pasan a AAC 80 kbps y a un volumen parecido (unos −17 a −20 LUFS; las de los minijuegos, −20 para que se oigan los efectos), p. ej. con `ffmpeg -af loudnorm=I=-20:TP=-2`.
- Si cambias una canción, súbela con `npm run music:upload` (dentro de `web/`).
- Qué canción va en cada sección se decide en `web/src/music.js`. Las de Navidad dejan de sonar solas el 5 de enero de 2027 (`web/src/season.js`, la misma fecha que la Plaza nevada).
