"""Drops (core/drops.py) and the team's templates (core/fun_templates.py)."""

import random
from datetime import datetime, timedelta, timezone

import pytest

from core import drops as D
from core import giveaways as G
from core.community import FillJson, ParseCardJson
from core.fun_templates import DROP, GIVEAWAY, DropMedia, Lines

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def Drop(**over):
    return {"_id": "ABCD1234", "guild_id": 1, "host": 5, "prize": "Nitro", "mode": "palabra", "keyword": "LOJI", "winners_count": 1,
            "coins": 0, "role": None, "window": 10, "at": NOW, "channel_id": 77, "status": "scheduled", "winners": [], **over}


def test_keywords_ignore_case_accents_and_punctuation():
    assert D.Matches("  loji!! ", "LOJI") and D.Matches("Árbol  de   Navidad", "arbol de navidad")
    assert not D.Matches("loji loji", "LOJI") and not D.Matches("", "LOJI")
    for Bad in ("", "   ", "a" * 41, "<@123>", "https://x.y"):
        with pytest.raises(ValueError):
            D.CleanKeyword(Bad)


def test_the_clock_starts_and_closes_drops():
    d = Drop()
    assert D.Due(d, NOW - timedelta(seconds=1)) is None and D.Due(d, NOW) == "start"
    d.update(status="live", started_at=NOW)
    assert D.Due(d, NOW + timedelta(minutes=9)) is None and D.Due(d, NOW + timedelta(minutes=10)) == "close"
    assert D.Due({**d, "status": "ended"}, NOW + timedelta(days=1)) is None


def test_full_only_counts_for_the_fast_modes():
    assert D.Full(Drop(winners=[1])) and not D.Full(Drop(winners=[1], winners_count=2))
    assert not D.Full(Drop(mode="sorteo", winners=[1, 2, 3]))
    assert sorted(D.Pick([1, 2, 2, 3], 5, random.Random(1))) == [1, 2, 3]


def test_the_form_is_checked():
    Ok = D.Check({"mode": "boton", "prize": " Nitro  Basic ", "winners": "2", "coins": "1.000"}, NOW)
    assert Ok["prize"] == "Nitro Basic" and Ok["coins"] == 1000 and Ok["at"] == NOW and Ok["keyword"] is None and Ok["window"] == 10
    for Bad, Why in (({"mode": "x"}, "cómo"), ({"mode": "boton"}, "premio"), ({"mode": "palabra", "prize": "a"}, "palabra"),
                     ({"mode": "boton", "prize": "a", "winners": 21}, "Ganadores"), ({"mode": "boton", "prize": "a", "window": 0}, "minutos"),
                     ({"mode": "boton", "prize": "a", "at": NOW - timedelta(hours=1)}, "pasó"),
                     ({"mode": "boton", "prize": "a", "at": NOW + timedelta(days=31)}, "30 días"),
                     ({"mode": "boton", "prize": "a", "banner": "ftp://x"}, "https")):
        with pytest.raises(ValueError, match=Why):
            D.Check(Bad, NOW)


def test_the_signal_has_the_right_button_and_ends_with_the_winners():
    assert "Escribe **LOJI**" in D.Signal({**Drop(), "status": "live"})[0]["components"][0]["content"]
    Button = D.Signal({**Drop(mode="boton"), "status": "live"})[0]["components"][-1]["components"][0]
    assert Button["custom_id"] == "drop:ABCD1234:claim"
    Join = D.Signal({**Drop(mode="sorteo"), "status": "live"}, 7)[0]["components"][-1]["components"][0]
    assert Join["custom_id"] == "drop:ABCD1234:join" and "7" in Join["label"]
    Done = D.Signal({**Drop(), "status": "ended", "winners": [9]})[0]["components"]
    assert "<@9>" in Done[0]["content"] and all(C["type"] != 1 for C in Done)


def test_the_team_drop_template_is_filled_and_loses_the_empty_image():
    Out = D.Announcement({**Drop(json=DROP), "status": "scheduled"})
    Text = str(Out)
    assert "**Nitro**" in Text and "<#77>" in Text and f"<t:{int(NOW.timestamp())}:R>" in Text and "**LOJI**" in Text
    assert "{" not in Text.replace("{'", "").replace("': ", "") or "{botones}" not in Text
    assert Out[0]["components"][0]["type"] == 10  # no banner: no image and no line on top
    With = D.Announcement({**Drop(json=DROP, banner="https://img/x.png"), "status": "scheduled"})
    assert With[0]["components"][0]["items"][0]["media"]["url"] == "https://img/x.png"


def test_the_team_giveaway_template_says_what_really_happens():
    gw = {"_id": "AB12CD34", "prize": "Nitro", "winners_count": 2, "ends_at": NOW + timedelta(days=1), "host": 1, "status": "active",
          "cost": 500, "required": [123456789012345678], "conditions": ["Seguir a LOJI en IG"], "banner": "https://img/s.png", "json": GIVEAWAY}
    Out = G.Components(gw, 3)
    Text = str(Out)
    assert "la entrada cuesta **500** monedas" in Text and "**Pulsa Participar**" in Text and "<@&123456789012345678>" in Text
    assert "**Seguir a LOJI en IG**" in Text and "<t:%d:F>" % int(gw["ends_at"].timestamp()) in Text
    Buttons = [C for C in Out[0]["components"] if C["type"] == 1]
    assert Buttons and Buttons[0]["components"][0]["custom_id"] == "gw:join:AB12CD34"
    ParseCardJson(GIVEAWAY) and ParseCardJson(DROP)


def test_lines_and_empty_media():
    assert Lines(["a"]) == "╰・a" and Lines(["a", "b", "c"]) == "╭・a\n┊\n┊・b\n┊\n╰・c" and Lines([]) == ""
    Out = DropMedia([{"type": 17, "components": [{"type": 12, "items": [{"media": {"url": ""}}]}, {"type": 14}, {"type": 10, "content": "x"}]}])
    assert Out == [{"type": 17, "components": [{"type": 10, "content": "x"}]}]
    assert FillJson({"a": "{x}"}, {"x": "1"}) == {"a": "1"}
