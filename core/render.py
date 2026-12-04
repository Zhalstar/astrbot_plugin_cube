from io import BytesIO

from PIL import Image, ImageDraw

from .config import PluginConfig
from .model import CubeFaces


class CubeRenderer:
    background = "black"
    # CubeCore returns the faces in F, B, L, R, U, D order.
    _NET_POSITIONS = ((1, 1), (3, 1), (0, 1), (2, 1), (1, 0), (1, 2))

    def __init__(self, config: PluginConfig) -> None:
        self.config = config

    def draw(self, faces: CubeFaces) -> bytes:
        """Render the six faces as a PNG net.

        Args:
            faces: Sticker IDs grouped by face and row.

        Returns:
            PNG image bytes.
        """
        image = Image.new("RGB", (512, 392), self.background)
        draw = ImageDraw.Draw(image)
        for (column, row), face in zip(self._NET_POSITIONS, faces):
            for y, line in enumerate(face):
                for x, sticker in enumerate(line):
                    left = 24 + 120 * column + 37 * x
                    top = 24 + 120 * row + 37 * y
                    draw.rounded_rectangle(
                        (left, top, left + 33, top + 33),
                        radius=5,
                        fill=self.config.colors[(sticker - 1) // 9],
                    )
        with BytesIO() as buffer:
            image.save(buffer, format="PNG")
            return buffer.getvalue()
