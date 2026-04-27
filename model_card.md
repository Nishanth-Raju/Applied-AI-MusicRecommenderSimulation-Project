# Model Card: Music Recommender Simulation

## 1. Model Name

### VibeFinder 1.0

---

## 2. Intended Use

VibeFinder 1.0 is a classroom simulation of a content-based music recommender. Given a user's preferred genre, mood, and energy level, it scores every song in a small catalog and returns the top matches ranked by score.

**Intended for:**

- Educational exploration of how recommender systems work
- Classroom demonstration of scoring, ranking, and bias in AI systems
- Students learning Python data processing and algorithm design

**Not intended for:**

- Real users making actual music discovery decisions — the catalog is too small and the scoring too simplistic
- Any production or commercial music application
- Modeling users with complex, shifting, or multi-genre tastes
- Replacing platforms like Spotify or Apple Music — it has no listening history, no collaborative signal, and no feedback loop

---

## 3. How the Model Works

VibeFinder compares each song in the catalog to a user's stated preferences using three simple rules:

1. **Genre match** — if the song's genre matches the user's preferred genre, it earns 2 points. This is the strongest signal.
2. **Mood match** — if the song's mood matches the user's preferred mood, it earns 1 point.
3. **Energy proximity** — the system computes how close the song's energy level (a number between 0 and 1) is to the user's target. A perfect match earns 1 extra point; a song on the opposite end of the energy scale earns 0.

Songs are then ranked from highest to lowest total score, and the top results are returned with an explanation of why each was chosen.

Before any scoring runs, the **guardrails layer** (`src/guardrails.py`) validates the user's input and computes a **confidence score** (0.0–1.0) that reflects how well the catalog can serve that profile. A score below 0.5 triggers a logged warning.

---

## 4. Data

- The catalog contains **20 songs** in `data/songs.csv`.
- Each song has: title, artist, genre, mood, energy (0–1), tempo in BPM, valence, danceability, and acousticness.
- **Genres represented:** pop, lofi, rock, ambient, jazz, synthwave, indie pop, folk, electronic.
- **Moods represented:** happy, chill, intense, relaxed, focused, moody.
- Songs were hand-authored for the classroom exercise and do not reflect real streaming data.
- The catalog skews toward Western popular music styles. Genres like classical, hip-hop, R&B, Latin, and K-pop are absent, meaning users with those preferences will receive poor recommendations.

---

## 5. Strengths

- Works well for users who know exactly what they want and whose preference matches a genre and mood in the catalog (e.g., "pop + happy + high energy" reliably surfaces upbeat pop tracks).
- The scoring logic is fully transparent — every recommendation comes with a plain-language reason.
- Adding a new song to `songs.csv` immediately makes it recommendable; no retraining needed.
- Equal treatment of niche genres: a folk song and a pop song have an identical chance of scoring 4.0 if they match the user's preferences.
- The confidence score gives callers an honest signal about when the system is likely to underperform.

---

## 6. Limitations and Bias

| Limitation | Detail |
| --- | --- |
| **Genre over-weighting** | Genre accounts for 2 of a possible 4 points (~50% of max score). A genre-matching song with a mismatched mood will almost always beat a non-matching song with a perfect mood and energy score. |
| **Cold-start for unknown genres** | If a user enters a genre not in the catalog (e.g., "hip-hop"), no song earns the genre bonus and results degrade to mood + energy matching only. |
| **No collaborative signal** | The system has no awareness of what other listeners enjoy. It cannot discover cross-genre patterns (e.g., "jazz fans also love certain ambient artists"). |
| **Catalog underrepresentation** | 20 songs across 9 genres means some genres have only 1–2 representatives, making diverse recommendations within a genre impossible. |
| **Single-point preferences** | Users rarely have one exact energy target. A person who likes both calm mornings and intense workouts cannot be modeled by a single profile. |
| **No temporal or contextual awareness** | The system ignores time of day, device, or listening session context — signals that real recommenders weight heavily. |

---

## 7. Evaluation

Three user profiles were tested:

| Profile | Expected top result | Actual top result | Match? |
| --- | --- | --- | --- |
| High-Energy Pop Fan (pop, happy, 0.9) | Golden Hour or Sunrise City | Golden Hour (score 3.98) | Yes |
| Chill Lofi Listener (lofi, chill, 0.35) | Library Rain or Empty Hallways | Library Rain (score 4.00) | Yes |
| Deep Rock (rock, intense, 0.92) | Storm Runner or Thunder Road | Storm Runner (score 3.99) | Yes |

All three profiles returned the expected top result. However, "Deep Rock" exposed the catalog underrepresentation problem — only 2 rock songs exist, so after rank #2 the system falls back to non-rock intense songs, with scores dropping sharply from 3.99 to 1.99.

**Reliability testing (Module 4):** 21/21 unit tests passed. 8/8 automated harness cases passed, including 3 guardrail rejection cases. Average confidence across standard profiles: 0.83. Cold-start (hip-hop) confidence: 0.45 — correctly flagged as low.

---

## 8. Potential for Misuse

VibeFinder is a classroom toy with a 20-song catalog, so direct misuse is limited. However, the pattern it demonstrates — opaque weighted scoring — scales dangerously in production systems:

- **Filter bubble amplification:** A real system using these same fixed weights at scale would systematically lock users into narrow genre silos, reducing musical diversity and potentially disadvantaging niche-genre artists whose music never gets surfaced.
- **Demographic bias via proxy:** If "genre" is used as a proxy and certain genres are underrepresented (as hip-hop is here), the system effectively delivers a lower-quality experience to users whose cultural preferences aren't in the majority — a form of algorithmic discrimination.
- **False confidence:** A system that always returns 5 results without a confidence signal could mislead users into trusting recommendations that are actually low-quality fallbacks. The confidence score in VibeFinder 1.0 is one mitigation.

**Mitigations in this version:** Input validation rejects malformed preferences. The confidence score warns when catalog coverage is poor. Logging creates an audit trail. A production version would need learned weights, diversity injection, and regular catalog auditing for representation gaps.

---

## 9. Surprises During Reliability Testing

The biggest surprise during testing was how the adversarial profile "High Energy + Chill Mood (ambient, chill, 0.95)" behaved. Intuitively, a genre match should produce a high-confidence result — ambient is in the catalog. But the confidence score came out at 0.82, which seemed too high given how poorly the energy component aligned (no ambient song has energy above 0.45, yet the user asked for 0.95). This revealed that the confidence formula slightly overweights genre/mood presence and underweights the practical impact of an extreme energy mismatch. The top result (Spacewalk Thoughts, ambient, score 3.33) was technically correct by genre but felt wrong in practice — the song would be far too calm for a 0.95-energy user.

This confirmed a known limitation: confidence scores that measure catalog coverage are not the same as scores that measure recommendation quality. A future version should factor in the magnitude of the best available energy match, not just whether songs in the energy range exist.

---

## 10. AI Collaboration

**One instance where AI gave a helpful suggestion:**
When designing the confidence scoring function, the AI suggested breaking it into three independent sub-scores (genre coverage, mood coverage, energy coverage) and combining them with fixed weights (0.4 + 0.3 + 0.3) rather than using a binary present/absent flag. This was directly useful — it produced a graded signal that scales naturally as catalog size grows, instead of a step function that would flip from 0 to 1 as soon as any song of the genre was added.

**One instance where AI suggestion was flawed:**
The AI initially suggested using `round(score, 2)` for the confidence score return value, but did not account for floating-point edge cases where `1.0 - abs(diff)` can produce values like `-0.0` or very small negatives when the energy difference is exactly 1.0. The formula needed an explicit `max(score, 0.0)` floor and a `min(score, 1.0)` ceiling to be safe. Catching this required reading through the math manually rather than trusting the generated code — a reminder that AI-written formulas involving floating-point arithmetic should always be verified with boundary inputs.

---

## 11. Future Work

- **Expand the catalog** to 100+ songs covering more genres and moods, especially hip-hop, R&B, classical, and Latin.
- **Tune the weights** — allow genre, mood, and energy to have configurable weights rather than fixed point values.
- **Add tempo and valence scoring** — both are available in the CSV and could contribute to richer recommendations.
- **Support multiple moods and genres per user** — real listeners are not monolithic; a range-based preference model would be more realistic.
- **Add collaborative filtering** — track which songs users actually play (even in simulation) and use that signal to surface socially validated recommendations.
- **Diversity injection** — prevent the top-K results from being dominated by a single artist or very similar songs.
- **Improve confidence scoring** — weight energy match magnitude, not just energy coverage, so the confidence score better predicts actual recommendation quality.
