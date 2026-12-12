import asyncio
import io
from types import SimpleNamespace as N

import pytest
from PIL import Image

from core import levels as L
from core import rank_card as R


def Png(size=(1600, 640), color=(200, 30, 40)) -> bytes:
    B = io.BytesIO()
    Image.new("RGB", size, color).save(B, "PNG")
    return B.getvalue()


def test_banners_text_and_uploads():
    assert len(R.BANNER_LIST) == 12 and all(R.BannerImage(I).size == (1500, 600) for I, _ in R.BANNER_LIST)
    assert R.Clean("𝐕𝐢𝐧𝐜𝐞 Charlotte 🪭") == "Vince Charlotte 🪭"
    assert [K for K, _ in R.Runs("Hola 🪭 Ω", R.Font(30))] == ["text", "emoji", "text"]
    assert R.Fit("x" * 200, R.Font(30), 300).endswith("…")
    Out = Image.open(io.BytesIO(R.PrepareUpload(Png((3000, 2000)))))
    assert Out.size == (1500, 600) and Out.format == "JPEG"
    with pytest.raises(ValueError):
        R.PrepareUpload(b"no soy una imagen")
    with pytest.raises(ValueError):
        R.PrepareUpload(Png((300, 100)))
    Card = R.Draw(R.BannerImage("04_sakura_mankai"), Png((256, 256)), "who.ismercury", 18, 1305922, 500000, None, None, "Daimyō",
                  (231, 76, 60), (42, 3101006), "El Sótano Social")
    assert Image.open(io.BytesIO(Card)).size == (1500, 600)
    assert Image.open(io.BytesIO(R.Gallery())).size[0] > 1000


@pytest.fixture
def X(monkeypatch):
    import cogs.Modules.Growth.cards as cc
    import core.supporters as Sup
    from tests.economy.fakes import DB

    D = DB()
    monkeypatch.setattr(cc, "Db", lambda: D)
    Levels = {**L.SETTINGS, "roles": [{"role": 101, "xp": 5000}, {"role": 102, "xp": 15000}], "approval_channel": 77}

    async def Get(guild_id):
        return {"levels": Levels}
    monkeypatch.setattr(cc, "Store", lambda: N(Get=Get))
    Tags = {}
    monkeypatch.setattr(Sup, "HasTag", lambda member, guild_id: Tags.get(member.id, False))
    Posted = []

    class Channel:
        async def send(self, **kw):
            Posted.append(kw)

    class Role:
        def __init__(self, id, name):
            self.id, self.name, self.colour = id, name, N(value=0x9B59B6, to_rgb=lambda: (155, 89, 182))
    Roles = {101: Role(101, "Visitante"), 102: Role(102, "Asentado")}
    Guild = N(id=1, name="El Sótano Social", get_role=lambda i: Roles.get(i), get_channel=lambda i: Channel() if i == 77 else None)

    class Avatar:
        def replace(self, **kw):
            return self

        async def read(self):
            return Png((256, 256))
    Dms = []

    async def Send(text=None, **kw):
        Dms.append(text)
    Ana = N(id=500000000000000005, guild=Guild, display_name="Ana 🌸", display_avatar=Avatar(), mention="<@5>", send=Send, dms=Dms)
    Guild.get_member = lambda i: Ana if i == Ana.id else None
    return N(cc=cc, D=D, Guild=Guild, Ana=Ana, Tags=Tags, Posted=Posted)


def run(c):
    return asyncio.run(c)


def test_card_and_choosing_a_banner(X):
    run(X.D[L.LEVELS].insert_one({"_id": "1:500000000000000005", "guild_id": 1, "user_id": 500000000000000005, "xp": 9000}))
    File = run(X.cc.CardFile(X.Ana))
    assert File.filename == "tarjeta.webp" and Image.open(File.fp).size == (1500, 600)
    Edits = []

    class Interaction:
        user, data = X.Ana, {"values": ["06_espacio"]}

        class response:
            async def defer():
                pass

            async def send_message(text, **kw):
                Edits.append(text)

        async def edit_original_response(self, content=None, **kw):
            Edits.append(content)
    Picker = X.cc.BannerPicker.__new__(X.cc.BannerPicker)
    run(X.cc.BannerPicker.Choose(Picker, Interaction()))
    Doc = run(X.D[X.cc.CARDS].find_one({"_id": "1:500000000000000005"}))
    assert Doc["banner"] == Doc["preset"] == "06_espacio" and "Espacio" in Edits[-1]
    I = Interaction()
    I.data = {"values": ["custom"]}
    run(X.cc.BannerPicker.Choose(Picker, I))  # no tag: can't use their own
    assert "tag" in Edits[-1] and run(X.D[X.cc.CARDS].find_one({"_id": "1:500000000000000005"}))["banner"] == "06_espacio"


def test_uploading_needs_staff_and_the_tag(X):
    Cog = X.cc.ProfileCards.__new__(X.cc.ProfileCards)
    Data = R.PrepareUpload(Png())
    Note = run(Cog.Submit(X.Ana, Data))
    assert "Enviado" in Note and X.Posted and X.Posted[0]["file"].filename == "banner.jpg"
    Said = []

    class Message:
        embeds = [N(color=None, add_field=lambda **kw: Said.append(kw["value"]))]

        async def edit(self, **kw):
            pass

    class Response:
        def is_done(self):
            return False

        async def edit_message(self, **kw):
            Said.append("edited")

        async def send_message(self, text, **kw):
            Said.append(text)
    Staff = N(mention="<@9>", id=9)
    run(X.cc.Review(N(guild=X.Guild, user=Staff, message=Message(), response=Response()), 500000000000000005, True, None))
    Doc = run(X.D[X.cc.CARDS].find_one({"_id": "1:500000000000000005"}))
    assert bytes(Doc["custom"]) == Data and Doc["banner"] == "custom" and Doc["pending"] is None
    assert "aprobado" in X.Ana.dms[-1]
    run(X.cc.Review(N(guild=X.Guild, user=Staff, message=Message(), response=Response()), 500000000000000005, True, None))
    assert "ya se revisó" in Said[-1]  # never twice
    # Their own banner only with the tag; without it, the last server banner (or the default).
    Back = run(X.cc.Background(X.Ana, Doc))
    assert Back.size == R.BannerImage(R.DEFAULT_BANNER).size and Back.getpixel((750, 300)) == R.BannerImage(R.DEFAULT_BANNER).getpixel((750, 300))
    X.Tags[500000000000000005] = True
    assert run(X.cc.Background(X.Ana, Doc)).getpixel((750, 300))[0] > 150  # the red upload
    X.Tags[500000000000000005] = False
    X.Ana.premium_since = object()  # boosting is enough too
    assert run(X.cc.Background(X.Ana, Doc)).getpixel((750, 300))[0] > 150
    X.Ana.premium_since = None
    from core import vip
    vip.Remember(1, {**vip.SETTINGS, "role_icono": 4242})
    X.Ana.roles = [N(id=4242)]  # and so is any VIP tier
    assert X.cc.CanCustom(X.Ana)
    X.Ana.roles = []
    assert not X.cc.CanCustom(X.Ana)


def test_the_profile_card_and_bio(X):
    from core.economy.constants import USERS
    from core.staff.profiles import PROFILES

    assert X.cc.CleanBio("hola <@123> mira https://x.com  y @everyone   ") == "hola mira y"
    assert X.cc.CleanBio("   ") is None and len(X.cc.CleanBio("a" * 500)) == X.cc.BIO_MAX
    Uid = X.Ana.id
    run(X.D[L.LEVELS].insert_one({"_id": f"1:{Uid}", "guild_id": 1, "user_id": Uid, "xp": 16000}))
    run(X.D[L.TATSU].insert_one({"_id": f"1:{Uid}", "guild_id": 1, "user_id": Uid, "score": 99000, "rank": 7}))
    run(X.D[USERS].insert_one({"guild_id": 1, "user_id": Uid, "balance": 4200}))
    run(X.D[PROFILES].insert_one({"guild_id": 1, "staff": Uid, "active": True}))
    X.Tags[Uid] = True
    Names = [B[0] for B in run(X.cc.Badges(X.Ana, {"rank": 7}))]
    assert Names == ["Era Tatsu #7", "Tag", "Staff"]
    Booster = N(id=1, guild=N(id=1, premium_subscriber_role=N(id=3)), roles=[N(id=3)], premium_since=None)  # Discord's booster role is enough
    assert "Booster" in [B[0] for B in run(X.cc.Badges(Booster, None))]
    File, Color = run(X.cc.ProfileFile(X.Ana))
    assert File.filename == "perfil.webp" and Image.open(File.fp).size == (1500, 920) and Color == 0x9B59B6  # Asentado's color


def test_the_chosen_color_and_the_profile_extras(X):
    from core import profile_extras as PX

    Uid = X.Ana.id
    run(X.D[L.LEVELS].insert_one({"_id": f"1:{Uid}", "guild_id": 1, "user_id": Uid, "xp": 16000}))
    run(X.D[X.cc.CARDS].insert_one({"_id": f"1:{Uid}", "guild_id": 1, "user_id": Uid, "color": 0x3498DB,
                                    "song": {"platform": "youtube", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                                             "embed": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ", "title": "Mi [tema]"}}))
    run(X.D["plaza_sacks"].insert_one({"_id": f"1:{Uid}", "guild_id": 1, "best": 212}))
    _, Color = run(X.cc.ProfileFile(X.Ana))
    assert Color == 0x3498DB  # theirs, over the rank's
    Data, Color = run(X.cc.ProfileImage(X.Ana, {"color": 0xFF0000, "bio": "probando"}))
    assert Color == 0xFF0000 and Data[:4] == b"RIFF"
    assert run(X.D[X.cc.CARDS].find_one({"_id": f"1:{Uid}"}))["color"] == 0x3498DB  # the preview saves nothing
    PX._SEEN.clear()
    run(PX.SeenFor(X.D).Where(1, Uid, "plaza"))
    Lines, View = run(X.cc.ProfileExtras(X.Ana))
    assert Lines[0] == "🟢 **En la Plaza** ahora mismo"
    assert Lines[1].startswith("🎵 [Mi (tema)](https://www.youtube.com/watch?v=dQw4w9WgXcQ)")
    assert Lines[2] == "🏆 👑 Atrapabolsas **212** (#1)"
