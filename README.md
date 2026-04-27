# VibeFinder 1.0 — Music Recommender Simulation

## Base Project

This project extends **Module 3: Music Recommender Simulation** — a content-based recommender that scores every song in a small catalog against a user's stated genre, mood, and energy preferences and returns the top-ranked matches with plain-language explanations. The Module 3 version had a working scoring engine and CLI but no input validation, no confidence feedback, and only 2 unit tests.

---

## Project Summary

VibeFinder 1.0 is an applied AI system built for AI110 Module 4. It takes a user preference profile (genre, mood, energy level) and returns ranked song recommendations with explanations. The Module 4 extension adds a **Reliability and Testing System**: input guardrails that catch bad preferences before they reach the recommender, confidence scoring that communicates how well the catalog can serve a given profile, structured logging throughout the pipeline, and a comprehensive automated test harness (21 unit tests + 8 end-to-end harness cases).

---

## Architecture Overview

The system has four layers:

1. **Guardrails** (`src/guardrails.py`) — validates input before anything else runs; computes a 0–1 confidence score based on genre/mood catalog coverage and energy distribution.
2. **Recommender** (`src/recommender.py`) — scores all songs against the validated profile, ranks them, and generates explanations. Supports both an OOP API (`Recommender` class) and a functional API (`score_song` / `recommend_songs`).
3. **Runner** (`src/main.py`) — orchestrates the pipeline, wires logging to stdout + file, and handles ValidationErrors gracefully.
4. **Reliability Layer** (`tests/`) — unit tests (`pytest`) and an automated end-to-end test harness (`tests/test_harness.py`) that prints a structured pass/fail + confidence report.

```mermaid
flowchart LR
    A[User Preferences\ngenre / mood / energy] --> B[validate_preferences\nsrc/guardrails.py]
    B -->|ValidationError| E1[SKIP + log error]
    B --> C[confidence_score\nsrc/guardrails.py]
    C --> D[load_songs\ndata/songs.csv]
    D --> F[score_song\nfor each song]
    F --> G{Genre match?\nMood match?\nEnergy proximity?}
    G --> H[total_score + reasons]
    H --> I[recommend_songs\nsort descending]
    I --> J[Top K Results\ntitle / score / explanation / confidence]
    J --> K[logging\nrecommender.log + stdout]
```

![System Architecture Diagram](assets/architecture.png)

---

## How The System Works

### Song features used

| Field | Type | Role in scoring |
| --- | --- | --- |
| `genre` | string | Primary match signal (+2.0 points) |
| `mood` | string | Secondary match signal (+1.0 point) |
| `energy` | float 0–1 | Proximity score (1.0 – \|target – song\|) |
| `acousticness` | float 0–1 | Acoustic bonus +0.5 in OOP API |
| `tempo_bpm`, `valence`, `danceability` | float | Stored; not currently scored |

### Scoring rule

```text
score = 0.0
if song.genre == user.genre  ->  score += 2.0   (genre match)
if song.mood  == user.mood   ->  score += 1.0   (mood match)
score += 1.0 - |user.energy - song.energy|      (energy proximity)
```

Max possible score: **4.0** (genre + mood + perfect energy match).

### Confidence scoring

Before recommendations run, `confidence_score()` returns a 0.0–1.0 value:

- +0.4 if the requested genre exists in the catalog
- +0.3 if the requested mood exists in the catalog
- +0.3 weighted by how many songs are within energy +/-0.2 of the target

Scores below 0.5 trigger a logged warning that results may be poor (e.g., unknown genres).

---

## Sample Interactions

### 1. High-Energy Pop Fan

**Input:** `{"genre": "pop", "mood": "happy", "energy": 0.9}`

**Output (top 3):**

```text
Profile: High-Energy Pop Fan
Confidence: 0.83  (genre 'pop' found (3 songs); mood 'happy' found (5 songs); ...)
======================================
  #1  Golden Hour  --  Solar Drift
       Genre: pop  |  Mood: happy  |  Energy: 0.88
       Score: 3.98
       Why:   genre match (pop) | mood match (happy) | energy proximity 0.98
  #2  Sunrise City  --  Neon Echo
       Genre: pop  |  Mood: happy  |  Energy: 0.82
       Score: 3.92
  #3  Rhythm Highway  --  The Static
       Genre: pop  |  Mood: happy  |  Energy: 0.76
       Score: 3.86
```

---

### 2. Unknown Genre (cold-start edge case)

**Input:** `{"genre": "hip-hop", "mood": "happy", "energy": 0.8}`

**Output:**

```text
Profile: ADVERSARIAL: Unknown Genre
Confidence: 0.45  (genre 'hip-hop' NOT in catalog (cold-start); ...)
[WARNING] Low confidence (0.45) for profile 'Unknown Genre'
  #1  Sunrise City  --  Neon Echo
       Genre: pop  |  Mood: happy  |  Energy: 0.82
       Score: 1.98
       Why:   mood match (happy) | energy proximity 0.98
```

No song gets the +2.0 genre bonus; results degrade to mood + energy only. The confidence score (0.45) flags this automatically.

### 3. Guardrail rejection

**Input:** `{"genre": "pop", "mood": "happy", "energy": 1.5}`

**Output:**

```text
[SKIPPED] High-Energy Pop Fan: 'energy' must be between 0.0 and 1.0, got 1.5
```

The invalid input never reaches the recommender.

---

## Getting Started

### Setup

1. Create and activate a virtual environment (optional but recommended):

   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Mac / Linux
   .venv\Scripts\activate         # Windows
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the recommender:

   ```bash
   python -m src.main
   ```

4. A log file `recommender.log` is written to the project root on each run.

### Running Tests

```bash
# Unit tests (21 cases)
pytest

# Automated end-to-end test harness (8 cases, prints pass/fail + confidence report)
python -m tests.test_harness
```

---

## Design Decisions

**Why a Reliability/Testing System as the advanced AI feature?**
The existing scoring engine was deterministic and well-scoped, making it an ideal candidate for systematic reliability testing rather than probabilistic generation. Adding guardrails and confidence scoring makes the system honest about its own limitations — a pattern that scales to any AI system.

**Why separate validation from scoring?**
`validate_preferences` runs before any song is touched, so bad inputs fail fast and cleanly. This mirrors production API design: validate at the boundary, trust internal logic.

**Why confidence scoring?**
A recommender that silently returns poor results for an unknown genre is more dangerous than one that warns you upfront. The confidence score gives the caller a numeric signal they can act on (e.g., "low confidence — try a neighboring genre").

**Why both OOP and functional APIs?**
The OOP `Recommender` class is better suited for testing (isolated, injectable) and for future extensions (e.g., a stateful session). The functional API is simpler for scripting and is what `main.py` uses. Both are tested independently.

**Genre weight (2.0) tradeoff:**
Genre carries 50% of the max score by design — it's the clearest signal a user gives. The downside is genre over-weighting (see Limitations). A future version could make weights configurable.

---

## Testing Summary

| Layer | Tool | Results |
| --- | --- | --- |
| Unit tests (OOP + functional + guardrails) | `pytest` | 21/21 passed |
| End-to-end harness (standard + adversarial + guardrail cases) | `tests/test_harness.py` | 8/8 passed |
| Average harness confidence | — | 0.75 |

Key findings:

- All 3 standard profiles returned their expected top genre match (pop, lofi, rock).
- Unknown genre (hip-hop) correctly produced confidence 0.45 and triggered a logged warning.
- All 3 guardrail cases (out-of-range energy, missing field, empty string) were caught before reaching the recommender.
- "Deep Rock" exposed catalog underrepresentation: only 2 rock songs, so scores drop sharply from rank #2 onward.

---

## Experiments

### Experiment 1 — Doubled energy weight

**Change:** `energy_score = 2.0 * (1.0 - energy_diff)` instead of `1.0 - energy_diff`

**Result for "Chill Lofi Listener" (lofi, chill, 0.35):**

| Rank | Song | Original score | Doubled-energy score |
| --- | --- | --- | --- |
| 1 | Library Rain (energy 0.35) | 4.00 | 5.00 |
| 2 | Empty Hallways (energy 0.30) | 3.95 | 4.90 |
| 3 | Midnight Coding (energy 0.42) | 3.93 | 4.86 |

Rankings stayed the same here, but for the hip-hop cold-start profile, doubling energy weight would promote high-energy songs above mood-matched ones — inflating energy beyond cultural fit.

**Takeaway:** Over-weighting energy causes the system to prioritize intensity over genre or mood coherence.

### Experiment 2 — Adversarial profiles

**"High Energy + Chill Mood" (ambient, chill, 0.95):** No catalog song has both high energy and chill mood. The system gives mood bonus to chill songs but penalizes their energy heavily. Top result: Spacewalk Thoughts (ambient, score ~3.33) — genre match wins despite energy mismatch.

**"Unknown Genre: hip-hop" (hip-hop, happy, 0.8):** No genre bonus fires. Top result: Sunrise City (pop, happy) because mood + energy score outweighs everything else. Confidence: 0.45.

---

## Limitations and Bias

- **Genre over-weighting:** Genre is 50% of the max score. A genre-matched song with wrong mood outranks a mood-matched song of a different genre.
- **Filter bubble:** No diversity injection; top-5 results cluster around one genre.
- **No collaborative signal:** Cannot discover cross-genre patterns or socially validated gems.
- **Cold-start for unknown genres:** Genre bonus never fires; confidence score flags this.
- **Single-point preferences:** Real listeners shift moods; a single energy target cannot model a morning study + evening workout user.

See [model_card.md](model_card.md) for the full bias and evaluation analysis.

---

## Demo Walkthrough

> **Loom video link — https://www.loom.com/share/c5cfdbb99d1c4ddfa82c7bd2164a49e6**

---

## Portfolio

**GitHub:** [github.com/Nishanth-Raju/Applied-AI-MusicRecommenderSimulation-Project](https://github.com/Nishanth-Raju/Applied-AI-MusicRecommenderSimulation-Project)

**What this project says about me as an AI engineer:**
I care about honesty in AI systems as much as I care about capability. It's easy to build something that returns an answer — what's harder, and more important, is building something that tells you when it shouldn't be trusted. Adding confidence scoring and guardrails to VibeFinder wasn't a feature request; it was a design principle. I believe every AI output should come with a signal about how reliable it is, and this project is my attempt to build that from scratch. That instinct — to make AI systems transparent about their own limits — is something I want to carry into every system I build.

---

## Reflection

VibeFinder 1.0 made the reliability gap in AI systems concrete. The Module 3 recommender returned results confidently even when the catalog had nothing useful — an "unknown genre" user got pop recommendations with no warning. Adding confidence scoring and guardrails made the system honest: it now tells you when it's likely to fail, rather than failing silently.

The most transferable lesson: validation and confidence signaling are not optional polish — they are what separates a prototype from a trustworthy system. Real recommenders at Spotify or Netflix have entire teams dedicated to measuring and communicating result quality. The confidence score in this project is a one-number version of that same idea.
