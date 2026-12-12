import warnings
from pathlib import Path

from PIL import Image

from app.engines.source.options import ImportOptions
from app.engines.source.safety import ImportFailure, digest


def orientation(width: int, height: int) -> str:
    if width <= 0 or height <= 0:
        return "unknown"
    if width == height:
        return "square"
    return "landscape" if width > height else "portrait"


def inspect_image(path: Path, options: ImportOptions) -> dict:
    if path.stat().st_size == 0:
        raise ImportFailure("Zero-byte image")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as image:
            width, height = image.size
            if width * height > options.max_pixels or min(width, height) < 1:
                raise ImportFailure("Image dimensions exceed configured limits")
            if image.format not in {"JPEG", "PNG", "WEBP", "BMP", "TIFF"}:
                raise ImportFailure("Unsupported detected image format")
            metadata = {
                "width": width, "height": height, "aspect_ratio": width / height,
                "format": image.format, "mime": Image.MIME.get(image.format),
                "color_mode": image.mode, "exif_orientation": image.getexif().get(274),
                "frame_count": getattr(image, "n_frames", 1),
            }
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            for frame in range(getattr(image, "n_frames", 1)):
                image.seek(frame)
                if image.width * image.height > options.max_pixels:
                    raise ImportFailure("Image frame dimensions exceed configured limits")
                image.load()
            image.seek(0)
            thumbnail = image.copy()
            thumbnail.thumbnail((128, 128))
            extrema = thumbnail.convert("RGB").getextrema()
            metadata["blank"] = all(low == high for low, high in extrema)
    display_width, display_height = width, height
    if metadata["exif_orientation"] in {5, 6, 7, 8}:
        display_width, display_height = height, width
    metadata.update(
        display_width=display_width, display_height=display_height,
        orientation=orientation(width, height),
        display_orientation=orientation(display_width, display_height),
        sha256=digest(path), size_bytes=path.stat().st_size, validation_status="valid",
    )
    return metadata
