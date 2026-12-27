"""Render the generated transition using FluidSynth at 44.1 kHz."""

import subprocess
from pathlib import Path

SOUNDFONT = Path(__file__).resolve().parents[1] / "assets" / "soundfonts" / "vintage-dreams-waves-v2.sf2"
MIDI_INPUT = Path("transition.mid")
WAV_OUTPUT = Path("transition.wav")


def main():
    for file in (SOUNDFONT, MIDI_INPUT):
        if not file.is_file():
            raise SystemExit(f"Missing file: {file}")

    print("Rendering audio with FluidSynth...")
    subprocess.run(
        ["fluidsynth", "-ni", "-F", WAV_OUTPUT, "-r", "44100", SOUNDFONT, MIDI_INPUT],
        check=True,
    )
    if not WAV_OUTPUT.is_file():
        raise SystemExit("FluidSynth did not create the WAV file.")
    print(f"Saved audio to {WAV_OUTPUT}.")


if __name__ == "__main__":
    main()
