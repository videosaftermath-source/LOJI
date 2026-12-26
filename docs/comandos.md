# Mapa de comandos de LOJI

Todo se **configura en `/config`** y todo se **explica en `/ayuda`**.

## Para todos
| Comando | Para qué |
|---|---|
| `/ayuda` | Guía de todo el bot, por secciones |
| `/saldo` · `/trabajar` · `/diario` · `/pagar` | Economía básica |
| `/top dinero · puntos · semanal · karma` | Todos los rankings: los más ricos, puntos, el top semanal (y cuándo cierra) y karma |
| `/tienda` · `/inventario` · `/usar` · `/misiones` · `/canjear` | Tienda, misiones y códigos |
| `/banco ver · depositar · retirar` | Banco (si está activo) |
| `/gacha` | Tiradas y banners |
| `/mascota ver · lista · alimentar · jugar · renombrar · activar · cobrar` | Mascotas |
| `/casino …` | Moneda, slots, tragamonedas, crash, blackjack, ruleta, mines, mayor o menor, carrera, marcha, info |
| `/juegos` | Guía de los juegos del casino |
| `/tutorial marcha` | Práctica gratis de La Larga Marcha |
| `/privacidad` | Tus datos y si participas en las recompensas por vanity o tag |
| `/perfil [miembro]` | Tu perfil en imagen: fondo, avatar, rango, insignias (Era Tatsu, tier VIP, booster, tag, staff), tu frase, puntos, puesto, karma (pronto) y monedas |
| `/medallas [miembro]` · `/tarjeta medallas` | Todas las medallas con su progreso, y elegir hasta 5 destacadas para `/perfil`, la web y la Vitrina. Ver [medallas.md](medallas.md) |
| `/karma dar · quitar · ver` | Karma: dar 3 al día (boosters 5, VIP 7); quitar 3 al día (VIP 5); 1 al día a la misma persona, desde el rango Visitante; nunca baja de 0. Sale en `/perfil` |
| `/leveledroles` | Los roles de rango con los puntos que pide cada uno, tu progreso y los extras activos |
| `/rank` · `/niveles era-tatsu` · `/tarjeta fondo · bio · color · cancion · subir` | Tu tarjeta de puntos, el ranking, el salón de la fama de Tatsu, elegir fondo, tu frase, el color de tu `/perfil`, tu canción (1000 monedas) y subir tu banner (tag, boosters y VIP) |
| `/afk [razón]` | Pone [AFK] en tu apodo, avisa a quien te mencione y al volver te dice cuánto tiempo estuviste fuera y dónde te mencionaron |
| `/vip beneficios · voz · mencion · mascota` | Tiers VIP: tus beneficios, tu canal, tu respuesta al mencionarte, tus mascotas |
| `/vip rol crear · editar · dar · quitar · ver` · `/vip historico dar · quitar · ver` | Tu rol personalizado y el Histórico (Leyenda) |
| `/vip regalar · asociar · transferir` | Solo con la credencial del Tenno |

## Staff
| Comando | Para qué |
|---|---|
| `/mail` | Escribir al Tenno (sugerencias, peticiones, dudas) |
| `/tareas ver` · `/tareas crear` | `ver`: la lista de tareas. `crear` (Tenno y Consejo Supremo, o con credencial): título, descripción y, opcionales, **varios encargados**, departamento, prioridad, **fecha límite** (`3d`, `12h`, `05/12 18:00`…) y **banner**. Las tareas de varias personas tienen **➕ Unirme**; cada uno puede soltarla y al quedar vacía vuelve a estar abierta. Aviso 24 h antes de la fecha límite y al vencer |
| `/staff perfil ver · editar · panel` | Perfiles de staff y panel por departamento |
| Tickets de Birb | Al reclamar o responder, sale la tarjeta "Te atiende"  · Canales numerados por panel (`reporte-001`): `/config` → Tickets → panel → 🔢 Nombres (número) · `/admin unclaim` quita la reclamación a la fuerza (admins y altos cargos) · `/add usuario` añade a alguien al ticket (quien lo reclamó o admins) |
| `/evento crear · finalizar · cancelar · historial` | Eventos (equipo de eventos): formulario, inscripción con plazas, evento de Discord, diseño JSON, avisos y reparto de premios. Ver `docs/eventos.md` |
| `/anime añadir · editar · quitar` · `/horario anime` | Horario semanal de anime: avisos al encargado y al público, inicio y cuenta de episodios; `/horario anime` en imagen. Ver `docs/anime.md` |
| `/staff list add · remove · send` | Staff lists con el estilo de siempre. Opción **`lista`**: vacío = la principal; escribe un nombre (p. ej. `eventos`) para crear **otra rama** con sus propios rangos. `send` la publica en el canal donde lo uses (con `titulo` opcional) y cada lista se actualiza sola cada 30 min |
| `/roleban add · varios · pardon · ver · lista` | Cuarentena: quita todos los roles menos el de cuarentena (se guardan y `pardon` los devuelve), eligiendo a qué canal de cuarentena va. `varios`: hasta 25 menciones o IDs a la vez, para raids. Si alguien sale del servidor en cuarentena, queda baneado. Admins: `/roleban configurar` (hasta 3 canales, cada uno con su rol, y el registro; LOJI ajusta solo los permisos del rol para que vea únicamente su canal, los revisa cada 3 h y en cada canal nuevo, y avisa en el registro) y `/roleban quitar-canal` |
| `/promote` · sanciones | **Ascensos:** el rango nuevo se suma y **el anterior se queda**. **Sanción Termination:** quita todos los roles del staff (Permisos, jerarquía de ascensos, Mando Central: staff, rangos de perfil, altos cargos y departamentos, y los de los paneles de tickets) **menos las medallas**. Si se anula la sanción, los devuelve |
| `/sorteo crear · terminar · repetir · cancelar · lista · participantes` | Sorteos con requisitos, bonus por rol, entrada en monedas y diseño propio (Gestionar eventos) |

## Administración
| Comando | Para qué |
|---|---|
| `/config` | **Toda la configuración**: 📮 Mando Central, 🌸 Comunidad, 🏷️ Vanity y tag, 🪙 Economía y los módulos de Birb |
| `/eco-admin …` | dar, quitar, tienda, códigos, misiones, stats, hacienda, desbloquear, reiniciar, cancelar-marcha |
| `/eco-gm …` | gacha, mascotas, regalar-mascota (administración o el rol **Game Master de economía** de `/config` → Permisos) |
| `/staff perfil sincronizar · fecha` | Crear perfiles del staff y corregir fechas |
| `/anuncio` · `/embed` | Mensajes con diseño. `/embed crear` y `/embed editar` aceptan un `.json` de embeds **o de Components V2** (se detecta solo: vista previa privada → Enviar / Guardar plantilla / Cancelar). `/embed exportar` saca también los mensajes V2. Las plantillas pueden ser V2 |

## Quitados en la organización
- `/buzon config` y `/eco-admin config` → ahora en `/config`.
- `/buzon departamentos` → `/staff perfil panel`.
- `/eco-ayuda` → `/ayuda` (el prefijo `eco-ayuda` sigue funcionando).
- Modmail → reemplazado por `/mail`.
- `/staff add · remove · edit · view · introduction · panel` (Birb) → `/staff perfil`. Y el antiguo `/perfil` del staff ahora es `/staff perfil`: `/perfil` es la tarjeta de perfil de todos. `/staff list` (lista automática por roles) sigue activo.

### Expedientes (tareas como documento clasificado)
- `/tareas expediente` (nivel de acceso 3 o más): crea una tarea que se publica como documento. Formatos: 🔐 Documento clasificado, ⚠️ Informe de incidente, 🏛️ Proyecto, 📄 Memorándum y 📝 Nota a mano. Clase = prioridad (Crítica, Moderada, Leve). `||texto||` censura y `==texto==` subraya. Se publica **censurado** si su nivel es mayor que 1; el botón 🪪 *Ver con mi tarjeta* lo enseña entero (en privado) a quien llega al nivel. Al reclamarla sale el sello EN CURSO y al terminarla COMPLETADO. `/tareas registro <n> <texto>` añade una entrada con hora (sale en el Informe de incidente).
- En la web: `GET /api/staff/expedientes`, `GET /api/staff/expedientes/{n}/imagen`, `POST /api/staff/expedientes/preview` y `POST /api/staff/expedientes`.

### Tarjetas de acceso del staff
- `/credencial ver [usuario]`: la tarjeta de acceso (solo staff), con botón "📋 Permisos del nivel". `/credencial niveles`: qué permite cada nivel. `/credencial configurar` (Consejo Supremo, Shōgun o admin): roles de cada nivel (1 Helper · 2 Moderador · 3 Mod. Senior/Supervisor · 4 Fuku/Kanbu-Bugyō · 5 Shōgun/Consejo), quién tiene la tarjeta Omni y el texto de permisos. Cuenta el nivel más alto; el título es el rol más alto de la persona.

### Gestión del staff y /avatar
- `/gestion asignar · desasignar · canal` (Consejo Supremo y Shogun), `/gestion semana` (supervisores) y `/gestion asignados`: helpers a cargo de cada supervisor, comentarios semanales y su publicación al cerrar la semana. `/avatar` (boosters, VIP, tag o vanity y staff). Ver `docs/gestion-semanal.md`.

### Postulaciones al staff
- `/postulaciones configurar · espera` y `/note staff · ver · borrar` (Consejo Supremo y Shogun). Un panel de tickets pasa a ser de postulaciones: preguntas, cupos con lista de espera, ficha con historial y sanciones, aprobar o rechazar. Ver `docs/postulaciones.md`.

### Tickets: pregunta previa y anti-AFK
- **Pregunta previa:** `/config` → Tickets → elige el panel → **📝 Pregunta previa**. Por ejemplo, «Describe tu caso brevemente». El usuario la responde antes de que se abra el ticket, y la respuesta sale arriba en el ticket. Si la dejas vacía, el panel no pregunta nada.
- **Anti-AFK:** se activa y desactiva en `/config` → Mando Central → **⏰ Anti-AFK tickets**. Viene activado.
  - Si el staff contestó y el usuario no responde, el bot le avisa cada 6 horas.
  - Si el usuario escribe y nadie del staff le responde, el moderador que reclamó el ticket recibe un aviso a los 30 minutos y otro a los 60. Con el segundo, el ticket se libera para el resto del equipo y se avisa en el canal de feedback del staff.
  - **`/ticket recordatorios`** (staff): lo pausa **solo en ese ticket** (recordatorios al usuario, avisos al que lo reclamó y el cierre automático). Usarlo otra vez lo reactiva, y los tiempos vuelven a contar desde ese momento.
  - **`/ticket activos`** (todo el staff de tickets, solo lo ve quien lo usa): los tickets abiertos ordenados por urgencia — 🔴 sin reclamar, 🟠 esperando al staff (el usuario escribió y nadie contestó), 🟡 esperando al usuario, ⏸️ pausados — con el panel, quién lo abrió, quién lo tiene, desde cuándo y la descripción del caso. Arriba, un resumen: abiertos por panel, el que más espera sin reclamar, el tiempo medio hasta que se reclama (7 días) y cuántos lleva cada staff. Filtros: sin reclamar, esperando al staff, los míos, y por panel. Solo cuenta **Soporte General y Reportes** (sin postulaciones, verificación de selfies ni los paneles de Crecimiento).
  - **`/ticket tablero canal:#…`** (administración): coloca el resumen en un canal como **una sola imagen de terminal** (estado, canal, motivo del ticket, usuario, asignado y tiempo); LOJI **edita ese mensaje cada 15 minutos** (si lo borran, lo vuelve a enviar). Sin menciones ni avisos. Sin canal, lo quita.

### Quitado
- **Connection Roles**, **Forums**, **Daily Questions (QOTD)** e **Integraciones (Roblox)**: borrados por completo.
- `/support`, `/invite`, `/premium`, `/membership` y `/birb`: eran del servidor, el bot y el Patreon de Birb.
- Todas las funciones que Birb cobraba como "premium" (webhooks, jerarquía de sanciones, motivos predefinidos, perfil del bot...) quedan **desbloqueadas**.
