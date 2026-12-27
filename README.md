# One More Morph

I'm a huge Daft Punk fan, and I wanted to see if I could hear the exact moment one loop starts to sound like another. If you start with **End of Line** and gradually change the notes and rhythm, when do you start hearing **Derezzed**?

One More Morph is my personal project to explore that question. I used a genetic algorithm to evolve short MIDI loops, then built a pixel-art stage inspired by Daft Punk's live shows. The two decks on the pyramid show where the music starts and where it's headed.

## Listen to the transitions

Open [index.html](index.html) in your browser and press **Play**. The player runs locally with no installation required.

Try the same pair at mutation rates **0.1** and **0.8**. Listen for which parts of the original rhythm stick around and when the next track becomes recognizable. **Previous** and **Next** cycle through all six recordings.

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

## Behind the project

One More Morph started as a university assignment for DCC831, Generative AI for Music. I kept working on it as a personal project and added the stage so you can listen to the experiments and watch the transition unfold.

For the original coursework, we used Google Gemini to help with literature searches, algorithm design discussions, suggestions for fitness and mutation functions, plot formatting and paper editing. We chose the music, integrated the algorithm, ran the experiments and wrote the final paper and abstract. [Original Gemini conversation](https://share.gemini.google/lJ7ay2NE6Jas)

I used Codex to help adapt the stage prototype, build and test the player, translate the project into English and organize the repository.
