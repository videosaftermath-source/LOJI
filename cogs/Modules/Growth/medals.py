"""
Medals (core/medals.py) in Discord: /medallas shows someone's medals (a picture with every medal and the staff ones),
/tarjeta medallas (in cards.py) picks the FEATURED ones that go on /perfil. Every hour the bot checks who was active
(and a slice of everyone else, so the whole server is checked once a day) and pays the new tiers.
"""

import asyncio
import io
import logging
from datetime import timedelta

import discord
from discord import app_commands
from discord.ext import commands, tasks
from PIL import Image, ImageDraw

from core import medal_art as ART
from core import medals as MD

logger = logging.getLogger(__name__)
LOJI_RED = discord.Color.from_rgb(150, 12, 18)
_service = None


def Service() -> MD.Medals:
    global _service
    if _service is None:
        from core.economy.registry import Eco

        E = Eco().economy
        _service = MD.Medals(E.db, E)
    return _service


def IsBooster(member) -> bool:
    from cogs.Modules.Community.icons import IsBooster as B

    return B(member)


async def Check(member: discord.Member) -> dict:
    """Pays what the member earned and returns core.medals.Medals.Check's answer."""
    from core.community import Store

    Levels = (await Store().Get(member.guild.id))["levels"]
    return await Service().Check(member, Levels, IsBooster(member))


async def StaffMedals(member: discord.Member) -> list:
    """The staff medal roles the member has (highest first)."""
    from core.mail.config import Mail
    from core.staff.medals import MedalRoles

    try:
        return MedalRoles(member, await Mail().Get(member.guild.id))
    except Exception:
        return []


async def RoleIcon(role, size: int) -> Image.Image | None:
    Asset = getattr(role, "display_icon", None)
    if not Asset or isinstance(Asset, str):
        return None
    try:
        return Image.open(io.BytesIO(await Asset.read())).convert("RGBA").resize((size, size), Image.LANCZOS)
    except Exception:
        return None


async def FeaturedIcons(member: discord.Member, result: dict, size: int = 48) -> list[Image.Image]:
    """The featured medals as pictures, for the /perfil card."""
    Doc = result["doc"] or {}
    Tiers = Doc.get("tiers") or {}
    Staff = {R.id: R for R in await StaffMedals(member)}
    Out = []
    for Id in Doc.get("featured") or []:
        if Id.startswith("staff:"):
            Role = Staff.get(int(Id[6:]))
            Icon = await RoleIcon(Role, size) if Role else None
        elif Id == "booster":
            Icon = ART.Icon("booster", 0, size) if IsBooster(member) else None
        else:
            Icon = ART.Icon(Id, int(Tiers[Id]) - 1, size) if Tiers.get(Id) else None
        if Icon:
            Out.append(Icon)
    return Out


def Number(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def DrawAll(name: str, medals: list[dict], staff: list[tuple[str, Image.Image | None]]) -> bytes:
    """Every medal on one picture: earned ones in colour with their tier, the rest grey with their progress."""
    from core.rank_card import Font

    Cols, CW, CH, Pad = 4, 330, 150, 30
    Rows = (len(medals) + Cols - 1) // Cols
    StaffH = (60 + ((len(staff) + 5) // 6) * 110) if staff else 0
    W, H = Pad * 2 + Cols * CW, 110 + Rows * CH + StaffH + Pad
    Img = Image.new("RGBA", (W, H), (16, 11, 13, 255))
    D = ImageDraw.Draw(Img)
    D.text((Pad, 30), f"Medallas de {name}", font=Font(40), fill=(255, 255, 255))
    Got = sum(1 for M in medals if M["tier"])
    D.text((W - Pad, 42), f"{Got}/{len(medals)}", font=Font(28, "semi"), fill=(242, 193, 78), anchor="ra")
    for I, M in enumerate(medals):
        X, Y = Pad + (I % Cols) * CW, 100 + (I // Cols) * CH
        D.rounded_rectangle((X, Y, X + CW - 16, Y + CH - 16), radius=18, fill=(28, 19, 22), outline=(60, 40, 44), width=2)
        Icon = ART.Icon(M["id"], max(0, M["tier"] - 1), 72)
        if not M["tier"]:
            Grey = Icon.convert("LA").convert("RGBA")
            Grey.putalpha(Icon.getchannel("A").point(lambda a: a * 0.45))
            Icon = Grey
        Img.alpha_composite(Icon, (X + 16, Y + 26))
        D.text((X + 104, Y + 22), M["name"], font=Font(26), fill=(255, 255, 255) if M["tier"] else (170, 160, 160))
        if M["id"] == "booster":
            Sub = "Mejorando" if M["tier"] else "Mejora el servidor"
        else:
            Sub = MD.TIER_NAMES[M["tier"] - 1] if M["tier"] else "Aún no"
        D.text((X + 104, Y + 56), Sub, font=Font(20, "semi"), fill=(242, 193, 78) if M["tier"] else (140, 130, 130))
        if M["next"] is not None and M["unit"]:
            Done = min(1.0, M["value"] / M["next"]) if M["next"] else 0
            D.rounded_rectangle((X + 104, Y + 92, X + CW - 36, Y + 102), radius=5, fill=(50, 36, 40))
            if Done > 0:
                D.rounded_rectangle((X + 104, Y + 92, X + 104 + max(10, int((CW - 140) * Done)), Y + 102), radius=5, fill=(190, 40, 50))
            D.text((X + 104, Y + 108), f"{Number(M['value'])} / {Number(M['next'])} {M['unit']}", font=Font(16, "semi"), fill=(170, 160, 160))
        elif M.get("goal"):
            D.text((X + 104, Y + 96), M["goal"][:30], font=Font(16, "semi"), fill=(170, 160, 160))
        elif M["tier"] == M["tiers"] and M["id"] != "booster":
            D.text((X + 104, Y + 96), "¡Completa!", font=Font(18, "semi"), fill=(242, 193, 78))
    if staff:
        Y0 = 100 + Rows * CH + 10
        D.text((Pad, Y0), "Medallas de staff", font=Font(28), fill=(255, 255, 255))
        for I, (Title, Icon) in enumerate(staff):
            X, Y = Pad + (I % 6) * 220, Y0 + 50 + (I // 6) * 110
            if Icon:
                Img.alpha_composite(Icon, (X, Y))
            D.text((X + 72, Y + 18), Title[:16], font=Font(18, "semi"), fill=(230, 220, 220))
    Buffer = io.BytesIO()
    Img.save(Buffer, "PNG", optimize=True)
    return Buffer.getvalue()


async def AllFile(member: discord.Member) -> discord.File:
    from core.staff.medals import CleanName

    Result = await Check(member)
    Medals = MD.Public(Result["doc"], Result["progress"], IsBooster(member))
    Staff = [(CleanName(R.name), await RoleIcon(R, 60)) for R in await StaffMedals(member)]
    Data = await asyncio.to_thread(DrawAll, member.display_name, Medals, Staff)
    return discord.File(io.BytesIO(Data), filename="medallas.png")


class Medals(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
        self.slice = 0  # which 24th of the server the hourly check also looks at

    async def cog_load(self):
        await Service().Setup()
        self.Sweep.start()

    async def cog_unload(self):
        self.Sweep.cancel()

    @tasks.loop(hours=1)
    async def Sweep(self):
        from core import levels as L

        self.slice = (self.slice + 1) % 24
        for Guild in self.client.guilds:
            try:
                Recent = await Service().db[L.LEVELS].find(
                    {"guild_id": Guild.id, "last_at": {"$gte": MD.Now() - timedelta(hours=2)}}, {"user_id": 1}).to_list(length=None)
                Ids = {D["user_id"] for D in Recent} | {M.id for M in Guild.premium_subscribers}
                Ids |= {M.id for M in Guild.members if M.id % 24 == self.slice}
                for Uid in Ids:
                    M = Guild.get_member(Uid)
                    if M and not M.bot:
                        try:
                            await Check(M)
                        except Exception:
                            logger.exception(f"[Medals] Could not check {Uid}")
                        await asyncio.sleep(0.05)
            except Exception:
                logger.exception(f"[Medals] Sweep failed in {Guild.id}")

    @Sweep.before_loop
    async def Ready(self):
        await self.client.wait_until_ready()

    @app_commands.command(name="medallas", description="Tus medallas (o las de otra persona): las que tienes y cuánto te falta")
    @app_commands.guild_only()
    async def medallas(self, interaction: discord.Interaction, miembro: discord.Member | None = None):
        Member = miembro or interaction.user
        await interaction.response.defer()
        embed = discord.Embed(color=LOJI_RED)
        embed.set_image(url="attachment://medallas.png")
        embed.set_footer(text=f"Elige hasta {MD.FEATURED} para tu /perfil con /tarjeta medallas (o en la web)")
        await interaction.followup.send(embed=embed, file=await AllFile(Member))


async def setup(client: commands.Bot) -> None:
    await client.add_cog(Medals(client))
