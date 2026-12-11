"""The Plaza's loading screens' pictures (core/city/loading_art.py)."""
import numpy as np
from PIL import Image

from core.city import loading_art as LA


def test_the_pictures_are_up_to_date(tmp_path):
    # python -m core.city.loading_art draws them
    LA.Write(str(tmp_path))
    for name in ("amasar.png", "plaza.png"):
        A = np.asarray(Image.open(tmp_path / name).convert("RGBA"))
        B = np.asarray(Image.open(f"{LA.OUT_DIR}/{name}").convert("RGBA"))
        assert A.shape == B.shape and (A == B).all(), name


def test_the_cook_is_a_loop_of_frames_that_move():
    S = np.asarray(Image.open(f"{LA.OUT_DIR}/amasar.png").convert("RGBA"))
    assert S.shape == (LA.TALL, LA.SIZE * LA.FRAMES, 4)  # the page (loading.css) steps through 8 frames of 64x72
    frames = [S[:, i * LA.SIZE:(i + 1) * LA.SIZE] for i in range(LA.FRAMES)]
    assert all(f[..., 3].any() for f in frames)
    assert len({f.tobytes() for f in frames}) == LA.FRAMES  # every frame is different: it moves
    top = [np.nonzero(f[..., 3].any(1))[0][0] for f in frames]
    assert min(top) >= 1  # the toque isn't cut at the top
