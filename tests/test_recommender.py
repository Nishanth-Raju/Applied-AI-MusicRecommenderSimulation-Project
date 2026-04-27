import pytest

from src.recommender import Song, UserProfile, Recommender, load_songs, score_song, recommend_songs
from src.guardrails import validate_preferences, confidence_score, ValidationError


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

def make_small_recommender() -> Recommender:
    songs = [
        Song(
            id=1, title="Test Pop Track", artist="Test Artist",
            genre="pop", mood="happy", energy=0.8,
            tempo_bpm=120, valence=0.9, danceability=0.8, acousticness=0.2,
        ),
        Song(
            id=2, title="Chill Lofi Loop", artist="Test Artist",
            genre="lofi", mood="chill", energy=0.4,
            tempo_bpm=80, valence=0.6, danceability=0.5, acousticness=0.9,
        ),
    ]
    return Recommender(songs)


SAMPLE_SONGS = [
    {"id": "1", "title": "Pop Hit", "artist": "A", "genre": "pop", "mood": "happy", "energy": "0.8",
     "tempo_bpm": "120", "valence": "0.9", "danceability": "0.8", "acousticness": "0.2"},
    {"id": "2", "title": "Lofi Chill", "artist": "B", "genre": "lofi", "mood": "chill", "energy": "0.35",
     "tempo_bpm": "80", "valence": "0.6", "danceability": "0.5", "acousticness": "0.9"},
    {"id": "3", "title": "Rock Anthem", "artist": "C", "genre": "rock", "mood": "intense", "energy": "0.92",
     "tempo_bpm": "145", "valence": "0.7", "danceability": "0.6", "acousticness": "0.1"},
]


# ---------------------------------------------------------------------------
# Original OOP tests (kept intact)
# ---------------------------------------------------------------------------

def test_recommend_returns_songs_sorted_by_score():
    user = UserProfile(favorite_genre="pop", favorite_mood="happy",
                       target_energy=0.8, likes_acoustic=False)
    rec = make_small_recommender()
    results = rec.recommend(user, k=2)
    assert len(results) == 2
    assert results[0].genre == "pop"
    assert results[0].mood == "happy"


def test_explain_recommendation_returns_non_empty_string():
    user = UserProfile(favorite_genre="pop", favorite_mood="happy",
                       target_energy=0.8, likes_acoustic=False)
    rec = make_small_recommender()
    song = rec.songs[0]
    explanation = rec.explain_recommendation(user, song)
    assert isinstance(explanation, str)
    assert explanation.strip() != ""


# ---------------------------------------------------------------------------
# OOP scoring edge cases
# ---------------------------------------------------------------------------

def test_acoustic_bonus_applied_when_user_likes_acoustic():
    user = UserProfile(favorite_genre="lofi", favorite_mood="chill",
                       target_energy=0.4, likes_acoustic=True)
    rec = make_small_recommender()
    lofi_song = rec.songs[1]  # acousticness=0.9
    score = rec._score(user, lofi_song)
    # genre(2) + mood(1) + energy_proximity(~1) + acoustic_bonus(0.5)
    assert score > 4.0


def test_acoustic_bonus_not_applied_when_user_dislikes_acoustic():
    user = UserProfile(favorite_genre="lofi", favorite_mood="chill",
                       target_energy=0.4, likes_acoustic=False)
    rec = make_small_recommender()
    lofi_song = rec.songs[1]
    score = rec._score(user, lofi_song)
    assert score <= 4.0


def test_score_is_zero_for_total_mismatch():
    user = UserProfile(favorite_genre="jazz", favorite_mood="moody",
                       target_energy=0.5, likes_acoustic=False)
    rec = make_small_recommender()
    # pop, happy, 0.8 — genre and mood miss; energy 0.3 away from 0.5
    pop_song = rec.songs[0]
    score = rec._score(user, pop_song)
    # Only energy proximity contributes: 1 - |0.5 - 0.8| = 0.7
    assert abs(score - 0.7) < 0.01


def test_explain_fallback_for_no_match():
    user = UserProfile(favorite_genre="jazz", favorite_mood="moody",
                       target_energy=0.1, likes_acoustic=False)
    rec = make_small_recommender()
    # pop song: genre, mood, and energy all miss; energy diff = 0.7 so no proximity mention
    pop_song = rec.songs[0]
    explanation = rec.explain_recommendation(user, pop_song)
    assert "partially aligns" in explanation


# ---------------------------------------------------------------------------
# Functional API tests
# ---------------------------------------------------------------------------

def test_score_song_genre_match():
    prefs = {"genre": "pop", "mood": "chill", "energy": 0.8}
    song = SAMPLE_SONGS[0]
    score, reasons = score_song(prefs, song)
    assert score >= 2.0
    assert any("genre" in r for r in reasons)


def test_score_song_no_match():
    prefs = {"genre": "jazz", "mood": "moody", "energy": 0.5}
    song = SAMPLE_SONGS[0]  # pop, happy, 0.8
    score, reasons = score_song(prefs, song)
    assert score < 2.0  # no genre or mood bonus


def test_recommend_songs_returns_k_results():
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8}
    results = recommend_songs(prefs, SAMPLE_SONGS, k=2)
    assert len(results) == 2


def test_recommend_songs_sorted_descending():
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8}
    results = recommend_songs(prefs, SAMPLE_SONGS, k=3)
    scores = [r[1] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_recommend_songs_top_is_genre_match():
    prefs = {"genre": "rock", "mood": "intense", "energy": 0.92}
    results = recommend_songs(prefs, SAMPLE_SONGS, k=3)
    assert results[0][0]["genre"] == "rock"


# ---------------------------------------------------------------------------
# Guardrails: validate_preferences
# ---------------------------------------------------------------------------

def test_validate_passes_for_valid_prefs():
    validate_preferences({"genre": "pop", "mood": "happy", "energy": 0.8})


def test_validate_raises_for_missing_energy():
    with pytest.raises(ValidationError, match="Missing"):
        validate_preferences({"genre": "pop", "mood": "happy"})


def test_validate_raises_for_missing_genre():
    with pytest.raises(ValidationError, match="Missing"):
        validate_preferences({"mood": "happy", "energy": 0.5})


def test_validate_raises_for_energy_above_one():
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        validate_preferences({"genre": "pop", "mood": "happy", "energy": 1.5})


def test_validate_raises_for_energy_below_zero():
    with pytest.raises(ValidationError, match="between 0.0 and 1.0"):
        validate_preferences({"genre": "pop", "mood": "happy", "energy": -0.1})


def test_validate_raises_for_non_numeric_energy():
    with pytest.raises(ValidationError, match="must be a number"):
        validate_preferences({"genre": "pop", "mood": "happy", "energy": "loud"})


def test_validate_raises_for_empty_genre():
    with pytest.raises(ValidationError, match="non-empty string"):
        validate_preferences({"genre": "", "mood": "happy", "energy": 0.5})


# ---------------------------------------------------------------------------
# Guardrails: confidence_score
# ---------------------------------------------------------------------------

def test_confidence_high_for_known_genre_and_mood():
    prefs = {"genre": "pop", "mood": "happy", "energy": 0.8}
    conf, _ = confidence_score(prefs, SAMPLE_SONGS)
    assert conf >= 0.7


def test_confidence_low_for_unknown_genre():
    prefs = {"genre": "hip-hop", "mood": "happy", "energy": 0.8}
    conf, note = confidence_score(prefs, SAMPLE_SONGS)
    assert conf < 0.7
    assert "NOT in catalog" in note


def test_confidence_between_zero_and_one():
    for prefs in [
        {"genre": "pop", "mood": "happy", "energy": 0.8},
        {"genre": "hip-hop", "mood": "unknown", "energy": 0.5},
    ]:
        conf, _ = confidence_score(prefs, SAMPLE_SONGS)
        assert 0.0 <= conf <= 1.0
