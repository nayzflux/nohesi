"""Generate a tileable aggregate texture for roads and masonry."""
from pathlib import Path
import numpy as np
from PIL import Image

rng = np.random.default_rng(42)
size = 1024
grain = rng.normal(219, 21, (size, size))
for frequency, amplitude in [(4, 9), (12, 8), (55, 7), (240, 13)]:
    samples = rng.normal(0, amplitude, (frequency, frequency))
    tile = Image.fromarray(np.tile(samples, (3, 3)).astype(np.float32))
    smooth = tile.resize((3 * size, 3 * size), Image.Resampling.BICUBIC)
    grain += np.asarray(smooth)[size:2 * size, size:2 * size]
image = Image.fromarray(grain.clip(10, 255).astype(np.uint8))
image.convert("RGB").save(Path(__file__).with_name("grain.png"))
