import contextlib
import random
import tempfile
from functools import cache
from pathlib import Path

import cv2
import numpy as np
import pymupdf
from augraphy import (
    AugraphyPipeline,
    BadPhotoCopy,
    Brightness,
    ColorPaper,
    InkBleed,
    Jpeg,
    LightingGradient,
    LowInkRandomLines,
    NoiseTexturize,
    ShadowCast,
    SubtleNoise,
)

from generator.model import Variant

SCAN_DPI = 150
PHOTO_DPI = 130


def _pipeline(variant: Variant, seed: int) -> AugraphyPipeline:
    # Mild enough that a person can still read every digit: the ground truth must stay readable.
    ink = [
        InkBleed(intensity_range=(0.1, 0.3), severity=(0.1, 0.2), p=0.4),
        LowInkRandomLines(count_range=(3, 10), noise_probability=0.05, p=0.3),
    ]
    paper = [
        ColorPaper(hue_range=(20, 40), saturation_range=(5, 25), p=0.5),
        NoiseTexturize(sigma_range=(2, 4), turbulence_range=(2, 3), p=0.4),
    ]
    if variant is Variant.SCAN:
        post = [
            BadPhotoCopy(noise_iteration=(1, 1), noise_value=(64, 128), p=0.15),
            Brightness(brightness_range=(0.9, 1.1), p=0.5),
            SubtleNoise(subtle_range=8, p=0.6),
            Jpeg(quality_range=(55, 90), p=1),
        ]
    else:
        post = [
            LightingGradient(min_brightness=60, max_brightness=255, transparency=0.6, p=0.7),
            ShadowCast(shadow_opacity_range=(0.15, 0.35), shadow_iterations_range=(1, 1), p=0.4),
            SubtleNoise(subtle_range=12, p=0.8),
            Jpeg(quality_range=(45, 80), p=1),
        ]
    return AugraphyPipeline(ink_phase=ink, paper_phase=paper, post_phase=post, random_seed=seed)


def _render_page(page: pymupdf.Page, dpi: int) -> np.ndarray:
    pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    rgb = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, 3)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _skew(image: np.ndarray, variant: Variant, rng: random.Random) -> np.ndarray:
    # Augraphy's Geometric distorts text unevenly, so rotation and perspective are done here.
    h, w = image.shape[:2]
    if variant is Variant.SCAN:
        if rng.random() < 0.3:
            return image
        matrix = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-1, 1), 1)
        return cv2.warpAffine(image, matrix, (w, h), borderValue=(255, 255, 255))
    pad = int(w * 0.06)
    jitter = w * 0.035
    source = np.array([[0, 0], [w, 0], [w, h], [0, h]], dtype=np.float32)
    target = np.array(
        [[x + pad + rng.uniform(-jitter, jitter), y + pad + rng.uniform(-jitter, jitter)]
         for x, y in source],
        dtype=np.float32,
    )  # fmt: skip
    background = tuple(rng.randint(40, 120) for _ in range(3))
    matrix = cv2.getPerspectiveTransform(source, target)
    return cv2.warpPerspective(image, matrix, (w + 2 * pad, h + 2 * pad), borderValue=background)


@cache
def _augraphy_cache_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="augraphy-"))


def _degrade(image: np.ndarray, variant: Variant, seed: int) -> bytes:
    # Augraphy also draws from the global generators, so they are seeded for reproducibility.
    random.seed(seed)
    np.random.seed(seed)
    skewed = _skew(image, variant, random.Random(seed))
    # Every pipeline run saves its input to ./augraphy_cache; keep that out of the working dir.
    with contextlib.chdir(_augraphy_cache_dir()):
        result = _pipeline(variant, seed)(skewed)
    ok, jpeg = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return jpeg.tobytes()


def scan_pdf(pdf: bytes, seed: int) -> bytes:
    """Rasterizes every page with scanner noise into an image-only PDF of the same page size."""
    source = pymupdf.open(stream=pdf, filetype="pdf")
    output = pymupdf.open()
    for number in range(source.page_count):
        page = source[number]
        jpeg = _degrade(_render_page(page, SCAN_DPI), Variant.SCAN, (seed + number) % 2**31)
        target = output.new_page(width=page.rect.width, height=page.rect.height)
        target.insert_image(target.rect, stream=jpeg)
    data: bytes = output.tobytes(garbage=3, deflate=True)
    return data


def photo_jpeg(pdf: bytes, seed: int) -> bytes:
    """A phone photo of the first page."""
    source = pymupdf.open(stream=pdf, filetype="pdf")
    return _degrade(_render_page(source[0], PHOTO_DPI), Variant.PHOTO, seed)


def page_count(pdf: bytes) -> int:
    count: int = pymupdf.open(stream=pdf, filetype="pdf").page_count
    return count
