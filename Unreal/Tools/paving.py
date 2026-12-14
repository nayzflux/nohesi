"""Procedural seamless road and sidewalk albedos for the campus."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

root = Path(__file__).parent
rng = np.random.default_rng(515)
size = 2048


def noise(frequency):
    values = rng.standard_normal((frequency, frequency)).astype(np.float32)
    image = Image.fromarray(np.tile(values, (3, 3)))
    image = image.resize((3 * size, 3 * size), Image.Resampling.BICUBIC)
    return np.asarray(image)[size:2 * size, size:2 * size]


def save(texture, name):
    pixels = texture.clip(8, 255).astype(np.uint8)
    Image.fromarray(pixels).convert("RGB").save(root / (name + ".png"))


grit = rng.normal(0, 29, (size, size))
coarse = noise(680) * 13 + noise(120) * 7
wear = noise(5) * 8 + noise(17) * 6
road = 213 + grit + coarse + wear
cracks = Image.new("L", (size, size))
draw = ImageDraw.Draw(cracks)


def fracture(x, y, angle, steps, width):
    for _ in range(steps):
        heading = angle + rng.normal(0, .48)
        length = rng.uniform(3, 14)
        end_x = x + np.cos(heading) * length
        end_y = y + np.sin(heading) * length
        for offset_x in (-size, 0, size):
            for offset_y in (-size, 0, size):
                draw.line((x + offset_x, y + offset_y, end_x + offset_x, end_y + offset_y),
                          fill=int(rng.uniform(38, 90)), width=width)
        if width > 1 and rng.random() < .08:
            fracture(x, y, angle + rng.choice([-1, 1]), 14, width - 1)
        x, y = end_x, end_y


for _ in range(10):
    fracture(*rng.uniform(0, size, 2), rng.uniform(0, 6.28), rng.integers(25, 108), 2)
save(road - np.asarray(cracks), "AsphaltGrain")

paving = 219 + grit * .57 + coarse * .6 + wear
y, x = np.indices(paving.shape)
x = (x + (y // 256 % 2) * 256) % size
distance = np.minimum.reduce([x % 512, 511 - x % 512, y % 256, 255 - y % 256])
paving += rng.normal(0, 7, (8, 4))[y // 256, x // 512]
paving -= 87 * np.exp(-distance / 1.75)
save(paving, "PavingSlabs")
