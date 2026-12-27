from pathlib import Path

import pretty_midi
import numpy as np
import matplotlib.pyplot as plt
from deap import base, creator, tools, algorithms
import random

# ==========================================
# Global settings
# ==========================================
FS = 10                           # Piano-roll columns per second (100 ms each)
LOOP_SECONDS = 4                  # Length of each loop in seconds
LOOP_COLUMNS = LOOP_SECONDS * FS  # Columns per loop

# Genetic algorithm parameters
POP_SIZE = 60                     # Population size
NGEN = 50                         # Number of generations
CXPB = 0.6                        # Crossover probability
MUTPB = 0.8                       # Mutation probability

# Collect the best loop at each of these generations.
CHECKPOINTS = [5, 12, 20, 30, 40, 50]

MIDI_DIR = Path(__file__).resolve().parents[1] / "assets" / "midi"
SOURCE_MIDI = str(MIDI_DIR / "daft-punk-end-of-line.mid")
TARGET_MIDI = str(MIDI_DIR / "daft-punk-derezzed.mid")

# ==========================================
# MIDI and piano-roll utilities
# ==========================================
def extract_piano_roll(midi_path, start_seconds, end_seconds):
    """Merge non-drum tracks and extract a fixed-length piano roll."""
    midi_data = pretty_midi.PrettyMIDI(midi_path)

    end_time = end_seconds if end_seconds > 0 else midi_data.get_end_time()
    total_columns = int(round(end_time * FS)) + 1

    merged_roll = np.zeros((128, total_columns))

    for inst in midi_data.instruments:
        if not inst.is_drum:
            pr = inst.get_piano_roll(fs=FS)
            limit = min(pr.shape[1], merged_roll.shape[1])
            merged_roll[:, :limit] += pr[:, :limit]

    # Limit velocities to the MIDI range.
    merged_roll = np.clip(merged_roll, 0, 127)

    start_column = int(round(start_seconds * FS))
    end_column = int(round(end_seconds * FS))

    excerpt = merged_roll[:, start_column:end_column]

    # Pad short excerpts with silence.
    if excerpt.shape[1] < LOOP_COLUMNS:
        pad_width = LOOP_COLUMNS - excerpt.shape[1]
        excerpt = np.pad(excerpt, ((0, 0), (0, pad_width)))

    return excerpt[:, :LOOP_COLUMNS]

def save_piano_roll(pr, output_path):
    """Write contiguous runs of each pitch as single MIDI notes."""
    midi_out = pretty_midi.PrettyMIDI()
    inst_out = pretty_midi.Instrument(program=80)  # Lead 1 (square)

    for pitch in range(128):
        active_columns = np.where(pr[pitch, :] > 0)[0]
        if len(active_columns) > 0:
            note_start = active_columns[0]
            for i in range(1, len(active_columns)):
                # A gap starts a new note.
                if active_columns[i] != active_columns[i-1] + 1:
                    note_end = active_columns[i-1] + 1
                    vel = int(np.mean(pr[pitch, note_start:note_end]))
                    inst_out.notes.append(pretty_midi.Note(
                        velocity=min(vel, 127), pitch=pitch,
                        start=note_start / FS, end=note_end / FS))
                    note_start = active_columns[i]
            # Close the last note.
            note_end = active_columns[-1] + 1
            vel = int(np.mean(pr[pitch, note_start:note_end]))
            inst_out.notes.append(pretty_midi.Note(
                velocity=min(vel, 127), pitch=pitch,
                start=note_start / FS, end=note_end / FS))

    midi_out.instruments.append(inst_out)
    midi_out.write(output_path)

def get_allowed_pitches(source_roll, target_roll):
    """Use pitches from either input to constrain the search, following MusicBlox."""
    active_pitches = np.where((np.sum(source_roll, axis=1) + np.sum(target_roll, axis=1)) > 0)[0]
    return active_pitches if len(active_pitches) > 0 else np.arange(36, 84)


# ==========================================
# Genetic algorithm setup (DEAP)
# ==========================================
creator.create("FitnessMin", base.Fitness, weights=(-1.0,)) # Minimize the loss.
creator.create("Individual", np.ndarray, fitness=creator.FitnessMin)

toolbox = base.Toolbox()

def create_individual(source_roll, target_roll):
    """Seed the population with the source and occasional target fragments."""
    ind = source_roll.copy()
    width = random.randint(2, 5)
    col = random.randint(0, LOOP_COLUMNS - width)
    if random.random() < 0.3:
        ind[:, col:col+width] = target_roll[:, col:col+width]
    return creator.Individual(ind)

def clone_individual(ind):
    """Copy the individual and its fitness for elitist selection."""
    clone = creator.Individual(ind.copy())
    clone.fitness.values = ind.fitness.values
    return clone

def evaluate_transition(individual, target_roll, invalid_mask, target_weight=1.0, tonal_weight=2.0, smoothness_weight=0.5):
    """Score target distance, out-of-vocabulary pitches and temporal roughness."""
    active_notes = (individual > 0).astype(float)
    target_notes = (target_roll > 0).astype(float)

    # Weight note activation by 70% and velocity by 30%.
    note_error = np.mean(np.abs(active_notes - target_notes))
    velocity_error = np.mean(np.abs(individual - target_roll)) / 127.0
    target_distance = 0.7 * note_error + 0.3 * velocity_error

    # Penalize pitches outside the combined vocabulary.
    tonal_penalty = np.mean(active_notes[invalid_mask, :]) if np.any(invalid_mask) else 0.0

    # Favor sustained notes by comparing adjacent columns.
    temporal_changes = np.mean(np.abs(np.diff(active_notes, axis=1)))

    total_error = (target_weight * target_distance) + (tonal_weight * tonal_penalty) + (smoothness_weight * temporal_changes)
    return (total_error,)

def crossover_loops(ind1, ind2):
    """Swap the ends of two loops at a random time step."""
    split = random.randint(1, LOOP_COLUMNS - 1)
    temp = ind1[:, split:].copy()
    ind1[:, split:] = ind2[:, split:]
    ind2[:, split:] = temp
    return ind1, ind2

def mutate_loop(ind, target_roll, allowed_pitches):
    """Mutate blocks of 0.4 to 1.0 seconds to preserve rhythmic structure."""
    operation = random.choice(["add_remove_target", "transpose_block", "merge_duration", "phase_shift"])
    width = random.randint(4, 10)
    col = random.randint(0, ind.shape[1] - width)

    if operation == "add_remove_target":
        # Copy one pitch from the target loop (TraSe Add/Remove).
        pitch = random.choice(allowed_pitches)
        ind[pitch, col:col+width] = target_roll[pitch, col:col+width]

    elif operation == "transpose_block":
        # Move a rhythmic block to another allowed pitch.
        if len(allowed_pitches) >= 2:
            n1, n2 = random.sample(list(allowed_pitches), 2)
            ind[n2, col:col+width] = ind[n1, col:col+width]
            ind[n1, col:col+width] = 0

    elif operation == "merge_duration":
        # Join fragments by sustaining a note (TraSe Divide/Merge).
        pitch = random.choice(allowed_pitches)
        if np.any(ind[pitch, col:col+width] > 0):
            mean_velocity = int(np.mean(ind[pitch, col:col+width][ind[pitch, col:col+width] > 0]))
            ind[pitch, col:col+width] = mean_velocity

    elif operation == "phase_shift":
        # Shift a block in time (TraSe Phase).
        ind[:, col:col+width] = np.roll(ind[:, col:col+width], shift=2, axis=1)

    return ind,


# ==========================================
# Run the experiment
# ==========================================
if __name__ == "__main__":
    print("Loading MIDI files and extracting four-second loops...")

    # Use the end of the source and the beginning of the target.
    source_midi = pretty_midi.PrettyMIDI(SOURCE_MIDI)
    source_duration = source_midi.get_end_time()
    source_start = max(0.0, source_duration - LOOP_SECONDS)
    source_end = source_duration

    source_roll = extract_piano_roll(SOURCE_MIDI, source_start, source_end)
    target_roll = extract_piano_roll(TARGET_MIDI, 0.0, LOOP_SECONDS)

    # Build the combined pitch vocabulary.
    allowed_pitches = get_allowed_pitches(source_roll, target_roll)
    invalid_mask = np.ones(128, dtype=bool)
    invalid_mask[allowed_pitches] = False

    print(f"Source loop A: {source_start:.1f}s to {source_end:.1f}s | Target loop B: 0.0s to {LOOP_SECONDS:.1f}s")
    print(f"Distinct pitches in both loops: {len(allowed_pitches)}")

    # Register the DEAP operators.
    toolbox.register("individual", create_individual, source_roll=source_roll, target_roll=target_roll)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)
    toolbox.register("evaluate", evaluate_transition, target_roll=target_roll, invalid_mask=invalid_mask)
    toolbox.register("mate", crossover_loops)
    toolbox.register("mutate", mutate_loop, target_roll=target_roll, allowed_pitches=allowed_pitches)
    toolbox.register("select", tools.selTournament, tournsize=3)
    toolbox.register("clone", clone_individual)

    pop = toolbox.population(n=POP_SIZE)

    # Track fitness statistics.
    stats = tools.Statistics(lambda ind: ind.fitness.values)
    stats.register("min", np.min)
    stats.register("avg", np.mean)

    logbook = tools.Logbook()
    logbook.header = ["gen", "min", "avg"]

    # Evaluate the initial population (generation zero).
    fits = toolbox.map(toolbox.evaluate, pop)
    for fit, ind in zip(fits, pop):
        ind.fitness.values = fit

    record = stats.compile(pop)
    logbook.record(gen=0, **record)
    print(logbook.stream)

    # Start the sequence with the source loop.
    transition_frames = [source_roll.copy()]

    # Evolution
    for gen in range(1, NGEN + 1):
        # Keep the best individual from the current generation.
        elite = toolbox.clone(tools.selBest(pop, k=1)[0])

        # Apply crossover and mutation.
        offspring = algorithms.varAnd(pop, toolbox, cxpb=CXPB, mutpb=MUTPB)

        # Reevaluate modified individuals.
        invalid_ind = [ind for ind in offspring if not ind.fitness.valid]
        fits = toolbox.map(toolbox.evaluate, invalid_ind)
        for fit, ind in zip(fits, invalid_ind):
            ind.fitness.values = fit

        # Select the next population and restore the elite.
        pop = toolbox.select(offspring, k=len(pop) - 1)
        pop.append(elite)

        record = stats.compile(pop)
        logbook.record(gen=gen, **record)
        print(logbook.stream)

        # Save the best loop at each checkpoint.
        if gen in CHECKPOINTS:
            best_loop = np.array(tools.selBest(pop, k=1)[0], copy=True)
            transition_frames.append(best_loop)

    transition_frames.append(target_roll.copy())

    # Concatenate the loops in chronological order.
    final_roll = np.hstack(transition_frames)
    output_path = "transition.mid"
    save_piano_roll(final_roll, output_path)

    print(f"\nSaved a {final_roll.shape[1]/FS:.1f}s transition to '{output_path}'.")

    # ==========================================
    # Plot convergence
    # ==========================================
    generations = logbook.select("gen")
    min_fitness = logbook.select("min")
    avg_fitness = logbook.select("avg")

    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 10,
        "axes.labelsize": 11,
        "axes.titlesize": 11,
        "legend.fontsize": 9,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.autolayout": True
    })

    fig, ax = plt.subplots(figsize=(6.5, 3.5), dpi=300)

    # Plot the best and mean fitness for each generation.
    ax.plot(generations, min_fitness, label="Best Fitness (Minimum Error)", color="#1b9e77", linewidth=1.8)
    ax.plot(generations, avg_fitness, label="Mean Population Fitness", color="#386cb0", linestyle="--", linewidth=1.4)

    # Mark the generations sampled for the transition.
    for i, cp in enumerate(CHECKPOINTS):
        ax.axvline(
            x=cp,
            color="#7f7f7f",
            linestyle=":",
            linewidth=1.0,
            alpha=0.7,
            label="Morphing Checkpoint" if i == 0 else ""
        )

    ax.set_xlabel("Generation")
    ax.set_ylabel("Fitness Value (Total Objective Loss)")
    ax.set_title("Genetic Algorithm Convergence Curve", pad=10)

    ax.set_xlim(0, NGEN)
    ax.grid(True, linestyle="--", alpha=0.4, color="gray")
    ax.legend(frameon=True, fancybox=False, edgecolor="#cccccc", loc="upper right")

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.savefig("convergence.png", dpi=300, bbox_inches="tight")
    plt.savefig("convergence.pdf", bbox_inches="tight")
    print("Scientific plots saved as 'convergence.png' and 'convergence.pdf'.")
    plt.show()
