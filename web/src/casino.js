import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";

export const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function useLobby() {
  const [lobby, setLobby] = useState(null);
  const [error, setError] = useState(null);
  const reload = useCallback(() => {
    api("/casino").then(setLobby).catch((e) => setError(e.message));
  }, []);
  useEffect(reload, [reload]);
  return { lobby, error, reload };
}

export function play(game, body) {
  return api(`/casino/${game}`, { method: "POST", body });
}

export const GAME_ROUTES = {
  slots: "tragamonedas", coinflip: "moneda", roulette: "ruleta",
  crash: "crash", blackjack: "blackjack", mines: "minas", hilo: "mayor-o-menor", race: "carrera",
};
export const GAME_NAMES = {
  slots: "Tragamonedas", coinflip: "Moneda", roulette: "Ruleta",
  crash: "Crash", blackjack: "Blackjack", mines: "Minas", hilo: "Mayor o menor", race: "Carrera",
};

// A game that takes several moves (crash, blackjack, mines, higher/lower). The bot keeps the game;
// this picks it up again after a reload and sends each move.
export function useLive(game) {
  const [state, setState] = useState(null); // the game as the bot sees it (null = none yet)
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api(`/casino/${game}/state`).then((s) => s.active && setState(s)).catch(() => {});
  }, [game]);
  const send = useCallback(async (body) => {
    setBusy(true);
    try {
      const s = await play(game, body);
      setState(s);
      return s;
    } finally {
      setBusy(false);
    }
  }, [game]);
  return { state, setState, busy, start: (body) => send({ action: "start", ...body }), act: (action, body = {}) => send({ action, ...body }) };
}
