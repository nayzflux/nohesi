"""Read-only cross-resolution and tint checks for the slate roof."""
import json
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "Cache" / "matieres"
DIRS = [ROOT / key for key in ("ardoise", "ardoise4k")]
TEST_SRGB = (44, 56, 75)  # Synthetic test only. Real site targets come from the mesh.
LOOKUP = np.arange(256, dtype=np.float64) / 255.
LOOKUP = np.where(LOOKUP <= .04045, LOOKUP / 12.92, ((LOOKUP+.055)/1.055)**2.4)

def check_tint(data, record):
    means = np.array(record["linear"])
    target = LOOKUP[list(TEST_SRGB)]
    factors = target / means
    average = []
    clipped = []
    for channel, mult in zip((2, 1, 0), factors):
        counts = cv2.calcHist([data], [channel], None, [256], [0,256]).ravel().astype(float)
        weights = counts / counts.sum()
        average.append(np.dot(weights, LOOKUP * mult))
        clipped.append(weights[LOOKUP * mult > 1].sum())
    error = np.max(abs(np.array(average) - target))
    if error > 2e-6 or max(clipped) > .001:
        raise ValueError(f'Tint mismatch {error} or clipping {clipped}')
    print(f'{record["name"]} tint mean error {error:.3g}, clipped fraction {max(clipped):.5f}')

def check_periods(data):
    # A staggered pattern has 8 slates per course, 16 joint locations in projection.
    for index in (0, 1):
        a = data[::2,::2].astype(np.float32).swapaxes(0,index)
        jumps = np.abs(a - np.roll(a,1,axis=0)).mean(axis=(1,2))
        spectrum = np.abs(np.fft.rfft(jumps))
        fundamental = np.argmax(spectrum[1:]) + 1
        if fundamental != 16:
            raise ValueError(f'Unexpected pitch on axis {index} ({fundamental})')

def main():
    cv2.setNumThreads(1)
    meta = [json.loads((d/"meta.json").read_bytes()) for d in DIRS]
    if any(v["asset"]!="RoofingTiles003" or v["scale"]!=1.44 or v["normal_convention"]!="DirectX" for v in meta):
        raise ValueError("Check source, scale and orientation")
    for filename in ("color.jpg","normal.png","roughness.png"):
        a,b = [cv2.imread(str(d/filename), cv2.IMREAD_UNCHANGED) for d in DIRS]
        if a.shape[:2] != (2048,2048) or b.shape[:2] != (4096,4096):
            raise ValueError(f"Bad resolution {filename}")
        if filename=="color.jpg":
            check_periods(a)
            for image, record in zip((a,b),meta):
                check_tint(image,record)
            del image
        # Compare corresponding 2x2 footprints at one sample in four.
        low = a[::2,::2].astype(np.float32)
        high = (b[::4,::4].astype(np.float32)+b[1::4,::4]+b[::4,1::4]+b[1::4,1::4])*.25
        mae = np.abs(low - high).mean()
        if mae > 3.:
            raise ValueError(f'Resolution mismatch {filename} {mae}')
        print(f'{filename} sampled 2K/4K MAE {mae:.3f} / 255')
        del a,b,low,high

if __name__=="__main__":
    main()
