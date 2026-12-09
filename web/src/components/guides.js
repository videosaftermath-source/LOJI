// Xiao Yue's guides. Each step: what she says, her face (a file in /npc/xiaoyue/) and, if any, what she points at.
// The bot remembers which ones you've seen (POST /api/me/tutorial), so they only open by themselves once.

export const MOODS = ["alegre", "sonrisa", "normal", "sorpresa", "risa", "dulce"];

const nav = (to) => `nav.side a[href="${to}"]`;

export const GUIDES = {
  web: (me) => [
    { mood: "alegre", text: `¡Hola, ${me.name}! Soy Xiao Yue, 小月, «lunita». Te enseño la web del Sótano en un momento, ¿vale?` },
    { mood: "sonrisa", target: nav("/"), text: "En «Perfil» está tu tarjeta, la misma que en el servidor: banner, monedas, nivel y medallas. Lo que cambies allí se ve aquí." },
    { mood: "normal", target: nav("/casino"), text: "El «Casino» juega con tus monedas del servidor. Cada resultado lo decide el bot, con las mismas probabilidades que en Discord." },
    { mood: "risa", target: nav("/gacha"), text: "En «Gacha» tiras por premios. ¡A ver qué te toca!" },
    { mood: "sonrisa", target: nav("/ranking"), text: "El «Ranking» enseña quién tiene más monedas y más puntos del servidor." },
    { mood: "alegre", target: nav("/ciudad"), text: "Y mi sitio favorito: la «Ciudad». Compras un terreno, decoras tu casa, vistes a tu avatar y en la Plaza hay pesca, vías y un puesto de ramen." },
    { mood: "dulce", target: ".guide-help", text: "Las monedas no se compran con dinero real ni valen dinero: son para jugar. Si me necesitas, toca «?» y te lo cuento otra vez. ¡Diviértete!" },
  ],
  ciudad: () => [
    { mood: "alegre", target: ".ct-stage", text: "¡Esta es la Ciudad del Sótano! El mapa se inspira en Pekín: calles, hutongs, torres… y tú puedes tener tu sitio aquí." },
    { mood: "normal", target: ".ct-barrios", text: "Xicheng, Dongcheng, Fengtai y Guomao son para todos (3.000 monedas). Los Hutongs piden el rol Asentado, la Torre del Tambor es para boosters y Sanlitun, para VIP." },
    { mood: "sonrisa", target: ".ct-stage", text: "Toca un terreno libre del mapa y pulsa «Comprar». En las torres también hay apartamentos." },
    { mood: "sorpresa", text: "Ojo con el alquiler: es semanal. Si escribes 200 mensajes en la semana es gratis; si no, pagas la mitad del precio. Dos semanas sin poder pagar y pierdes el terreno." },
    { mood: "sonrisa", text: "Tu casa empieza vacía. Entra y pulsa «Decorar» para comprar muebles y colocarlos; con niveles, la casa crece." },
    { mood: "risa", target: ".av-link", text: "En «Mi avatar» eliges tono de piel y peinado gratis; la ropa se compra." },
    { mood: "alegre", target: ".mk-link", text: "Y en el «Mercado» los vecinos se venden casas, muebles y ropa, a precio fijo o en subasta. Los muebles que no quieras te los compra el banco." },
    { mood: "alegre", target: ".ct-stage", text: "En el centro del mapa está la Plaza: pesca en el puerto, el carrito de las vías y el puesto de ramen. ¡Ahí se ganan monedas!" },
    { mood: "dulce", target: ".guide-help", text: "Eso es todo. Si te pierdes, toca «?» y vuelvo. ¡Nos vemos por la ciudad!" },
  ],
};
