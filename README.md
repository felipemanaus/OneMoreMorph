# One More Morph

One More Morph uses a genetic algorithm to evolve a four-second loop from one Daft Punk track into the opening loop of another. The interactive player lets you compare six recorded transitions and follow each morph on an animated pixel-art stage.

Developed for the first practical assignment in DCC831, Generative AI for Music.

## Listen locally

Open [index.html](index.html) in a browser. Choose a track pair and a mutation rate, then press **Play**. Use **Previous** and **Next** to cycle through all six recordings. The player runs directly from the project folder with no installation required.

| Source → Target | Mutation rates | Recordings and plots |
| --- | --- | --- |
| End of Line → Derezzed | 0.1, 0.4, 0.8 | [Browse results](transitions/end-of-line-to-derezzed/) |
| High Life → Voyager | 0.1, 0.4, 0.8 | [Browse results](transitions/high-life-to-voyager/) |

Each `mutation-*` folder contains the rendered audio (`transition.wav`), the symbolic transition (`transition.mid`) and the convergence plot in [PNG](transitions/end-of-line-to-derezzed/mutation-0.8/convergence.png) and [PDF](transitions/end-of-line-to-derezzed/mutation-0.8/convergence.pdf) formats.

## How the morph works

The algorithm represents a loop as a piano roll with 128 pitches and 40 time steps. It scores candidates by their distance from the target, pitches outside the combined pitch vocabulary and changes between adjacent time steps. It keeps the best candidate at generations 5, 12, 20, 30, 40 and 50.

The player timeline covers the entire WAV. The pyramid shows progress through the six intermediate loops, calculated from the audio playback position.

| Playback time | Stage |
| --- | --- |
| 0–4 s | Source loop, 0% |
| 4–28 s | Six consecutive four-second loops, 0–100% |
| 28 s to the end | Target loop and synthesizer tail, 100% |

The WAV files contain a single mix. The two deck meters use the prototype's visual animation. If you change loop length or checkpoint count, update the timing in [player.js](frontend/player.js).

## Run an experiment

Install the Python dependencies from the repository root in a virtual environment.

```sh
python -m pip install -r requirements.txt
python scripts/generate_transition.py
```

The default experiment uses **End of Line → Derezzed** and a mutation probability of 0.8. Edit `SOURCE_MIDI`, `TARGET_MIDI` and `MUTPB` in [generate_transition.py](scripts/generate_transition.py) to select another experiment. The input files are in [assets/midi](assets/midi/). Each run writes `transition.mid`, `convergence.png` and `convergence.pdf` to the working directory. Random selection and mutation can produce different results across runs.

### Render the audio

Install FluidSynth and make the `fluidsynth` executable available on your PATH. Run the following command from the directory containing the generated `transition.mid`.

```sh
python scripts/render_audio.py
```

The script uses the bundled [Vintage Dreams Waves v2 SoundFont](assets/soundfonts/vintage-dreams-waves-v2.sf2) and writes `transition.wav` at 44.1 kHz. The player reads the archived WAV files under [transitions](transitions/).

## Test the player

Install Node.js 20 or later and Google Chrome. Run the following commands from the repository root.

```sh
npm ci
npm test
```

Playwright checks all six recordings, playback and seeking, playlist navigation, responsive layouts, error recovery and the stage animation loop.

## Academic disclosure

Under the course guidelines, the original project authors used Google Gemini for research and project organization. Its contributions included literature search prompts for MusicBlox, TraSe, and the model by Komarov et al., discussion of the checkpoint trajectory, suggestions for modular fitness and mutation functions, plot formatting and editorial review of the ISMIR paper.

The authors wrote the final paper and abstract, integrated the original algorithm, conducted the experiments and chose the musical material. The original disclosure states that AI did not generate the full implementation or write the final abstract. [Original Gemini conversation](https://share.gemini.google/lJ7ay2NE6Jas)

Codex assisted with the subsequent web player, stage adaptation, browser tests, English translation and repository organization.
