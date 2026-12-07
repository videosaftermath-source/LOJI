"""Website settings, all from .env. The website stays off until WEB_SECRET is set."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class WebSettings:
    secret: str  # shared with the Cloudflare Worker; every request must carry it
    client_id: str  # Discord application (OAuth2) of the bot
    client_secret: str
    public_url: str  # where people open the website, e.g. https://loji.tuusuario.workers.dev
    guild_id: int
    host: str = "127.0.0.1"
    port: int = 8080
    tunnel_token: str = ""  # Cloudflare Tunnel token; when set the bot runs cloudflared itself
    session_days: int = 7

    @property
    def redirect_uri(self) -> str:
        # A page of the website, not an /api address: browsers distrust a new domain's address that takes a login code
        # and bounces you elsewhere. The page hands the code to /api/auth/finish.
        return f"{self.public_url}/entrar"


def Load() -> WebSettings | None:
    Secret = os.getenv("WEB_SECRET", "").strip()
    if not Secret:
        return None
    Missing = [
        N
        for N in ("DISCORD_CLIENT_ID", "DISCORD_CLIENT_SECRET", "WEB_PUBLIC_URL")
        if not os.getenv(N, "").strip()
    ]
    Guild = os.getenv("WEB_GUILD", "").strip() or os.getenv("CUSTOM_GUILD", "").strip()
    if not Guild:
        Missing.append("WEB_GUILD (o CUSTOM_GUILD)")
    if Missing:
        raise ValueError("Faltan variables para la web: " + ", ".join(Missing))
    if len(Secret) < 32:
        raise ValueError("WEB_SECRET debe tener al menos 32 caracteres")
    return WebSettings(
        secret=Secret,
        client_id=os.getenv("DISCORD_CLIENT_ID").strip(),
        client_secret=os.getenv("DISCORD_CLIENT_SECRET").strip(),
        public_url=os.getenv("WEB_PUBLIC_URL").strip().rstrip("/"),
        guild_id=int(Guild),
        host=os.getenv("WEB_HOST", "127.0.0.1").strip(),
        port=int(os.getenv("WEB_PORT", "8080")),
        tunnel_token=os.getenv("CF_TUNNEL_TOKEN", "").strip(),
    )
