"""Generate the alpha-tested cluster used for each bough of a tree."""
from math import sin, cos, pi
from pathlib import Path
import random
from PIL import Image, ImageDraw

rng = random.Random(144)
image = Image.new("RGBA", (1024, 1024), (105, 118, 80, 0))
draw = ImageDraw.Draw(image)


def twig(x, y, angle, length, level, light):
    end_x = x + sin(angle) * length
    end_y = y - cos(angle) * length
    draw.line((x, y, end_x, end_y), fill=(99, 87, 72, 255), width=1 + level ** 2)
    if level:
        for i in range(3):
            offset = (i - 1) * 0.63 + rng.uniform(-0.3, 0.3)
            twig(end_x, end_y, angle * 0.81 + offset, length * rng.uniform(.53, .78),
                 level - 1, light * rng.uniform(.84, 1.18))
        return
    for _ in range(18):
        a = rng.uniform(-pi, pi)
        r = rng.gauss(0, 27)
        cx = end_x + r * cos(a)
        cy = end_y + r * sin(a)
        size = rng.uniform(5, 14)
        u = cos(a) * size
        v = sin(a) * size
        value = min(246, int(rng.uniform(126, 238) * light))
        draw.polygon([(cx + u, cy + v), (cx - v * .55, cy + u * .55),
                      (cx - u, cy - v), (cx + v * .55, cy - u * .55)],
                     fill=(value, value, int(value * .84), 255))


for n in range(10):
    direction = (n - 4.5) * .25
    twig(512, 992, direction, 94 + 145 * cos(direction), 4, .74 + n * .042)
image.save(Path(__file__).with_name("leaves.png"))
