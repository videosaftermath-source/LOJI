# Sorteos (`/sorteo`)

Para el staff con el permiso **Gestionar eventos** (o Gestionar servidor / administrador).

## Crear: `/sorteo crear`
Abre un constructor privado:
- **Premio y tiempo:** premio, descripción, duración (`1d 2h`, `90m`, `3 días`…, de 1 minuto a 60 días), ganadores (1–20) y entrada en monedas (0 = gratis).
- **Roles que necesitan:** por defecto hay que tener **todos**. Si eliges «Basta con uno» (en la web, debajo de los roles; en `/sorteo crear`, dentro de «Requisitos extra»), con tener cualquiera de ellos se puede participar.
- **Roles que NO pueden participar.**
- **Más suerte para un rol:** por ejemplo Boosters **x1.2**. Si alguien tiene varios, cuenta **el más alto**; no se suman.
- **Guardar bonus por defecto:** los próximos sorteos empiezan con esos bonus, ese color y ese banner.
- **Requisitos extra:**
  - días mínimos de la **cuenta de Discord** y días mínimos **en el servidor** (contra cuentas creadas para el sorteo);
  - **horas para reclamar**: el ganador tiene que pulsar **Reclamar premio** a tiempo; si no, LOJI elige a otra persona sola y lo anuncia.
- **Premio automático** (opcional, se entrega solo al ganar, o al reclamar si hay plazo): **monedas**, un **rol** (para siempre o por X días; se quita solo) y/o un **tier VIP** de regalo por X días (como `/vip regalar`).
- **Premio propio** (opcional, también en la web en «Al ganar»):
  - **Premio que entregas tú** (por ejemplo «Nitro Basic»): sale en el mensaje del sorteo («Entrega @anfitrión …») y en el MD del ganador, que sabe a quién pedírselo.
  - **Códigos o enlaces por MD**, uno por línea: a cada ganador le llega el suyo en privado (en orden; si pones uno solo, a todos el mismo). Nadie más los ve, ni en el canal ni en la web. Si faltan códigos o el ganador tiene los MD cerrados, LOJI te avisa por MD para que se lo des tú.
- **Más suerte para un rol:** pon el multiplicador (1.2, x2…); con **1** se le quita el bonus a ese rol.
- **Apariencia y aviso:** banner y color (en el diseño de LOJI) y un rol al que avisar al publicar.
- **Diseño JSON:** tu propio Components V2, pegado o subido como `.json`. LOJI pone los botones donde haya un texto que sea solo `{botones}`, o al final. Vacío = vuelve al diseño de LOJI.
- **Vista previa** y **Publicar** en el canal elegido.

### Variables del diseño
`{premio}` `{descripcion}` `{ganadores}` `{ganadores_lista}` `{fin}` (relativo) `{fin_fecha}` `{anfitrion}` `{participantes}` `{costo}` `{requisitos}` `{bloqueados}` `{bonus}` `{antiguedad}` `{reclamo}` `{premios_auto}` `{estado}` `{frase}` `{id}`

El mismo diseño se usa mientras está en curso y cuando termina: `{estado}` y `{ganadores_lista}` cambian solos.

## Participar
- **Participar:** comprueba los requisitos, cobra la entrada si la hay y le dice a cada uno su suerte extra. Si ya está dentro, le ofrece **salir**, y si pagó se le devuelve la entrada.
- **Info:** premio, requisitos, bonus, participantes y la **probabilidad aproximada** de quien lo pulsa.
- El número de participantes del botón se actualiza cada ~15 s.

## Al terminar
- **El sorteo se hace con pesos justos:** quien tiene x2 tiene el doble de probabilidad, y nadie gana dos veces.
- **Los requisitos se comprueban otra vez:** quien se fue del servidor, perdió un rol necesario o tiene un rol bloqueado queda fuera.
- LOJI anuncia a los ganadores respondiendo al sorteo, con una frase irreverente, y les manda un MD con el enlace.
- **Si no participó nadie** (o nadie cumplía los requisitos), lo dice y "se queda el premio".

## Comandos del staff
- `/sorteo terminar <sorteo>`: lo termina ya.
- `/sorteo repetir <sorteo> [cantidad]`: elige ganadores nuevos entre quienes no ganaron.
- `/sorteo cancelar <sorteo>`: lo cancela y **devuelve todas las entradas pagadas**, una sola vez.
- `/sorteo lista`: los últimos sorteos con su estado.
- `/sorteo participantes <sorteo>`: quién participa y con qué suerte.

El `<sorteo>` se elige del autocompletado: premio, estado e ID.
