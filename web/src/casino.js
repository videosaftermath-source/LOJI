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

export const GAME_ROUTES = { slots: "tragamonedas", coinflip: "moneda", roulette: "ruleta" };
export const GAME_NAMES = { slots: "Tragamonedas", coinflip: "Moneda", roulette: "Ruleta" };
