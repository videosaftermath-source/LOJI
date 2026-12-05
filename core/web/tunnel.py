"""
Cloudflare Tunnel: connects the bot's private web port to Cloudflare without opening ports on HeavenCloud.
If CF_TUNNEL_TOKEN is set, the bot downloads `cloudflared` (once, into ./bin) and keeps it running.
"""

import asyncio
import logging
import os
import platform
import stat

import aiohttp

logger = logging.getLogger(__name__)

BIN = os.path.join("bin", "cloudflared")
RELEASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-{arch}"


def Arch() -> str:
    M = platform.machine().lower()
    return "arm64" if M in ("aarch64", "arm64") else "amd64"


async def Download() -> str:
    if os.path.isfile(BIN) and os.access(BIN, os.X_OK):
        return BIN
    os.makedirs("bin", exist_ok=True)
    Url = RELEASE.format(arch=Arch())
    logger.info(f"[Web] Downloading cloudflared from {Url}")
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=300)) as S:
        async with S.get(Url) as R:
            R.raise_for_status()
            Data = await R.read()
    Tmp = BIN + ".part"
    with open(Tmp, "wb") as F:
        F.write(Data)
    os.chmod(Tmp, os.stat(Tmp).st_mode | stat.S_IEXEC)
    os.replace(Tmp, BIN)
    return BIN


class Tunnel:
    def __init__(self, token: str):
        self.token = token
        self.process: asyncio.subprocess.Process | None = None
        self.stopping = False

    async def Run(self):
        """Keeps cloudflared alive; waits longer after each crash (up to 5 min)."""
        Delay = 5
        while not self.stopping:
            try:
                Path = await Download()
                # The token goes in the environment, not the command line, so `ps` can't show it.
                Env = {**os.environ, "TUNNEL_TOKEN": self.token}
                self.process = await asyncio.create_subprocess_exec(
                    Path, "tunnel", "--no-autoupdate", "run",
                    env=Env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                )
                logger.info("[Web] cloudflared started")
                async for Line in self.process.stdout:
                    Text = Line.decode(errors="replace").rstrip()
                    if " ERR " in Text or "error" in Text.lower():
                        logger.warning(f"[cloudflared] {Text}")
                Code = await self.process.wait()
                if self.stopping:
                    return
                logger.warning(f"[Web] cloudflared exited ({Code}); restarting in {Delay}s")
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"[Web] cloudflared failed: {e}; retrying in {Delay}s")
            await asyncio.sleep(Delay)
            Delay = min(Delay * 2, 300)

    async def Stop(self):
        self.stopping = True
        if self.process and self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), 10)
            except asyncio.TimeoutError:
                self.process.kill()
