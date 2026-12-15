"""Generate PCM loops with Python, then import with UnrealEditor-Cmd.

Impact samples by Kenney, CC0 1.0, https://kenney.nl/assets/impact-sounds.
See public/licences/audio.txt. The other tracks are synthesized here from
the layer frequencies and horn harmonics in src/audio.js.
"""
from pathlib import Path
import subprocess
import wave

project = Path(__file__).resolve().parents[1]
folder = project / "Saved" / "DriveAudio"
loops = ("Wind", "Road", "Rain", "Slip", "Pads", "Horn")
rate = 32000


def generate():
    import numpy as np

    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(411)
    length = 4 * rate
    time = np.arange(length) / rate
    phase = 2 * np.pi * time
    spectrum = np.fft.rfftfreq(length, 1 / rate)

    def noise(center, width, source=None):
        # A periodic FFT gives continuous sample values across the loop.
        signal = source if source is not None else rng.standard_normal(length)
        band = np.exp(-0.5 * ((spectrum - center) / width) ** 2)
        band[0] = 0
        data = np.fft.irfft(np.fft.rfft(signal) * band)
        return data / np.std(data)

    def save(name, signal):
        signal = signal - signal.mean()
        pcm = np.clip(signal / np.abs(signal).max(), -1, 1)
        with wave.open(str(folder / (name + ".wav")), "wb") as stream:
            stream.setparams((1, 2, rate, 0, "NONE", "PCM"))
            stream.writeframes((pcm * 30000).astype("<i2").tobytes())

    gusts = 0.9 + 0.08 * noise(1.5, 0.5)
    save("Wind", gusts * (noise(410, 180) + 0.52 * noise(970, 330)))
    save("Road", noise(95, 29) + 0.7 * noise(245, 70) + 0.3 * noise(810, 190))

    drops = (rng.random(length) < 0.032) * rng.standard_normal(length)
    save("Rain", noise(3100, 1550) + 0.8 * noise(1600, 850, drops))

    # Modulated resonances over a band of rubber-on-asphalt noise.
    shimmy = 6 * np.sin(phase * 5) + 1.5 * np.sin(phase * 13.25)
    squeal = np.sin(phase * 980 + shimmy) + 0.45 * np.sin(phase * 1817 + shimmy)
    save("Slip", 0.58 * noise(1480, 280) + 0.4 * noise(720, 190) + squeal)
    save("Pads", noise(2450, 130) + 0.62 * noise(3120, 510) + 0.29 * np.sin(phase * 2482 + shimmy))

    horn = np.zeros_like(time)
    for note in (392, 494):
        for harmonic in range(1, 17):
            frequency = note * harmonic
            lowpass = 1 / np.sqrt(1 + (frequency / 2600) ** 4)
            horn += np.sin(phase * frequency) * lowpass / harmonic
    save("Horn", horn)

    source = project.parent / "src" / "sounds"
    for recording in source.glob("impact*.ogg"):
        output = folder / (recording.stem.split("_")[0] + ".wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(recording),
                        "-ac", "1", "-ar", str(rate), "-c:a", "pcm_s16le", str(output)], check=True)


def import_sounds(ue):
    tools = ue.AssetToolsHelpers.get_asset_tools()
    for path in folder.glob("*.wav"):
        task = ue.AssetImportTask()
        task.filename = str(path)
        task.destination_path = "/Game/DriveAudio"
        task.automated = True
        task.save = True
        task.replace_existing = True
        tools.import_asset_tasks([task])
        sound = ue.EditorAssetLibrary.load_asset(task.imported_object_paths[0])
        sound.set_editor_property("looping", path.stem in loops)
        ue.EditorAssetLibrary.save_loaded_asset(sound)
        ue.log("DriveAudio " + sound.get_path_name())


if __name__ == "__main__":
    try:
        import unreal
    except ModuleNotFoundError:
        generate()
    else:
        import_sounds(unreal)
