"""Measured media checks. This module does not claim semantic/identity evaluation."""

from __future__ import annotations

from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import ShotSpec, now


def inspect_media(path: Path, mime: str, shot: ShotSpec):
    result = {
        "checked_at": now(),
        "kind": "technical_media_checks",
        "verdict": "pass",
        "measurements": {},
        "expected": {"aspect_ratio": shot.aspect_ratio, "duration": shot.duration, "fps": shot.fps},
        "checks": [],
        "limitations": ["No face, style, spatial or temporal AI consistency score was measured."],
    }

    def check(name, ok, detail, severity="warning"):
        status = "pass" if ok else severity
        result["checks"].append({"name": name, "status": status, "detail": detail})
        if not ok:
            if severity == "fail":
                result["verdict"] = "fail"
            elif result["verdict"] != "fail":
                result["verdict"] = "warning"

    try:
        if mime.startswith("image/"):
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                image = ImageOps.exif_transpose(image)
                width, height = image.size
                result["measurements"] = {"width": width, "height": height, "format": image.format or mime}
            check("decode", True, "Image decoded successfully")
        elif mime.startswith("video/"):
            reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgb24")
            try:
                metadata = next(reader)
                width, height = metadata["size"]
                if width > 16384 or height > 16384:
                    raise ValueError("Frame exceeds supported inspection dimensions")
                frame = next(reader)
                check("decode", len(frame) == width * height * 3, "First frame decoded", "fail")
            finally:
                reader.close()
            duration, fps = metadata.get("duration", 0), metadata.get("fps", 0)
            result["measurements"] = {
                "width": width,
                "height": height,
                "duration": duration,
                "fps": fps,
                "codec": metadata.get("codec", "unknown"),
            }
            check(
                "duration",
                duration >= shot.duration - max(0.1, 1 / shot.fps),
                f"Measured {duration:g}s; shot requests {shot.duration:g}s",
            )
            check("fps", abs(fps - shot.fps) <= 0.1, f"Measured {fps:g}fps; shot requests {shot.fps}fps")
        else:
            raise ValueError("Only image and video takes support this inspection")
        a, b = map(float, shot.aspect_ratio.split(":"))
        ratio = width / height
        check(
            "aspect_ratio",
            abs(ratio - a / b) / (a / b) <= 0.03,
            f"Measured {width}×{height} ({ratio:.3f}:1); shot requests {shot.aspect_ratio}",
        )
        check(
            "resolution",
            min(width, height) >= 480,
            f"Measured {width}×{height}; preview baseline short side is 480px",
        )
    except (OSError, ValueError, RuntimeError, StopIteration, UnidentifiedImageError) as exc:
        check("decode", False, str(exc)[:1500] or "No readable video frame", "fail")
    return result
