import io

from PIL import Image

from core import dossier as D

T = {"id": "SOT-0007", "number": 7, "title": "Evento ||secreto||", "text": "==Organizar== el evento.\nSegunda línea con ||datos||.",
     "class": "Leve", "level": 3, "dept": "Eventos", "who": "Ana, Leo", "deadline": "28/12 18:00", "by": "Mercury",
     "procedure": "Avisar en ||#gestion||.", "note": "Sin excusas.", "status": "claimed", "claimer": "Ana",
     "log": [{"at": "21:04", "text": "Empieza ||todo||."}]}


def test_every_format_draws_whole_and_censored():
    for F in D.FORMATS:
        for Censored in (False, True):
            Im = Image.open(io.BytesIO(D.Draw({**T, "format": F, "status": "done", "done_at": "26/12"}, Censored)))
            assert Im.width > 500 and Im.height > 500


def test_plain_text_and_classes():
    assert D.Plain("==Hola== ||x||") == "Hola [censurado]"
    assert D.CLASSES == {"high": "Crítica", "medium": "Moderada", "low": "Leve"}


def test_web_fields_are_checked():
    import pytest

    from core.web.staff import StaffError, _dossier_fields

    F = _dossier_fields({"format": "memo", "title": " Hola ", "text": "x", "level": 9, "priority": "nope", "assignees": ["123456789012345678", "x"]})
    assert F["title"] == "Hola" and F["level"] == 5 and F["priority"] == "medium" and F["assignees"] == [123456789012345678]
    with pytest.raises(StaffError):
        _dossier_fields({"format": "rara", "title": "a", "text": "b"})
