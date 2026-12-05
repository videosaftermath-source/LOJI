"""Discord OAuth2 ("Iniciar sesión con Discord"). Only the `identify` scope: we learn who you are, nothing else."""

from urllib.parse import urlencode

import aiohttp

API = "https://discord.com/api/v10"


class OAuthError(Exception):
    pass


class DiscordOAuth:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

    def AuthorizeUrl(self, state: str) -> str:
        return "https://discord.com/oauth2/authorize?" + urlencode(
            {
                "client_id": self.client_id,
                "response_type": "code",
                "redirect_uri": self.redirect_uri,
                "scope": "identify",
                "state": state,
                "prompt": "none",
            }
        )

    async def Identify(self, code: str) -> dict:
        """Trades the code Discord gave the browser for the user's id and name."""
        Timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=Timeout) as S:
            async with S.post(
                f"{API}/oauth2/token",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                },
                auth=aiohttp.BasicAuth(self.client_id, self.client_secret),
            ) as R:
                if R.status != 200:
                    raise OAuthError(f"Discord rechazó el código ({R.status})")
                Token = (await R.json())["access_token"]
            async with S.get(f"{API}/users/@me", headers={"Authorization": f"Bearer {Token}"}) as R:
                if R.status != 200:
                    raise OAuthError(f"No pude leer tu usuario de Discord ({R.status})")
                return await R.json()
