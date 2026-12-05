import io


def Jpeg(image, width: int = 1500, quality: int = 85) -> bytes:
    """The banner as a JPEG for the website (at most `width` px wide)."""
    if image.width > width:
        image = image.resize((width, round(image.height * width / image.width)))
    Out = io.BytesIO()
    image.convert("RGB").save(Out, "JPEG", quality=quality, optimize=True, progressive=True)
    return Out.getvalue()
