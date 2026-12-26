"""Reduces polyphony to one voice and moves it into the printer's playable range."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .midi import Note

OCTAVE = 12
MAX_OCTAVES_TRIED = 10
MIN_RANGE_SEMITONES = OCTAVE - 1  # any narrower and a folded note could have no octave that fits
TIME_EPSILON = 1e-9
MIN_SLICE_SECONDS = 0.06  # notes that start or end this close together count as simultaneous


@dataclass(frozen=True)
class Fitted:
    notes: list
    transpose: int
    folded: int


@dataclass(frozen=True)
class Chord:
    pitches: tuple
    start: float
    duration: float


@dataclass(frozen=True)
class FittedChords:
    chords: list
    transpose: int
    folded: int


def reduce_to_melody(notes: list) -> list:
    """Keeps the highest sounding note at each moment. A held lower note resumes when the top ends."""
    boundaries = sorted({time for note in notes for time in (note.start, note.start + note.duration)})
    pending = sorted(notes, key=lambda note: note.start)
    active: list = []
    result: list = []
    last_source = None
    for start, end in zip(boundaries, boundaries[1:]):
        while pending and pending[0].start <= start + TIME_EPSILON:
            active.append(pending.pop(0))
        active = [note for note in active if note.start + note.duration > start + TIME_EPSILON]
        if not active:
            last_source = None
            continue
        source = max(active, key=lambda note: (note.pitch, -note.start))
        if source is last_source:
            result[-1] = replace(result[-1], duration=result[-1].duration + end - start)
        else:
            result.append(Note(source.pitch, start, end - start, source.channel))
        last_source = source
    return result


def _slices(notes: list):
    """Yields (start, end, sounding notes) for each span where the set of notes stays the same."""
    boundaries = sorted({time for note in notes for time in (note.start, note.start + note.duration)})
    pending = sorted(notes, key=lambda note: note.start)
    active: list = []
    for start, end in zip(boundaries, boundaries[1:]):
        while pending and pending[0].start <= start + TIME_EPSILON:
            active.append(pending.pop(0))
        active = [note for note in active if note.start + note.duration > start + TIME_EPSILON]
        yield start, end, active


def _is_contiguous(chord: Chord, start: float) -> bool:
    return abs(chord.start + chord.duration - start) <= TIME_EPSILON


def _extend(chord: Chord, seconds: float) -> Chord:
    return replace(chord, duration=chord.duration + seconds)


def _pick_voices(active: list, voices: int) -> list:
    """The top and bottom carry the melody and the bass. A third voice takes the middle note."""
    by_pitch = sorted(active, key=lambda note: (note.pitch, note.start))
    distinct = {note.pitch: note for note in reversed(by_pitch)}  # the earliest note of a doubled pitch
    ordered = sorted(distinct.values(), key=lambda note: note.pitch, reverse=True)
    if voices == 3 and len(ordered) >= 3:
        return [ordered[0], ordered[len(ordered) // 2], ordered[-1]]
    return [ordered[0], ordered[-1]] if len(ordered) > 1 else ordered


def reduce_to_voices(notes: list, voices: int) -> list:
    """Reduces the song to chords of at most this many notes."""
    chords: list = []
    last_sources = None
    for start, end, active in _slices(notes):
        if not active:
            last_sources = None
            continue
        picked = _pick_voices(active, voices)
        sources = tuple(id(note) for note in picked)
        if sources == last_sources:
            chords[-1] = _extend(chords[-1], end - start)
        elif end - start < MIN_SLICE_SECONDS and chords and _is_contiguous(chords[-1], start):
            chords[-1] = _extend(chords[-1], end - start)  # loose timing in the file, not a real chord
            continue
        else:
            chords.append(Chord(tuple(note.pitch for note in picked), start, end - start))
        last_sources = sources
    return chords


def _lanes_for(picked: list, voices: int) -> list:
    """Top note to lane 0. With three lanes a lone pair puts its lower note on the bass lane."""
    if len(picked) == 1:
        return [0]
    if len(picked) == 2:
        return [0, voices - 1]
    return [0, 1, 2]


def _absorb_tiny(lane_notes: list) -> list:
    """Drops slivers left by loose timing in a file, lengthening the note before them when it touches."""
    kept: list = []
    for lane, pitch, start, duration in lane_notes:
        if duration >= MIN_SLICE_SECONDS:
            kept.append([lane, pitch, start, duration])
            continue
        previous = next((item for item in reversed(kept) if item[0] == lane), None)
        if previous and abs(previous[2] + previous[3] - start) <= TIME_EPSILON:
            previous[3] += duration
    return [tuple(item) for item in kept]


def reduce_to_lanes(notes: list, voices: int) -> list:
    """Like reduce_to_voices, but keeps each lane's notes apart: (lane, pitch, start, duration)."""
    open_notes: dict = {}
    result: list = []
    for start, end, active in _slices(notes):
        picked = _pick_voices(active, voices) if active else []
        lanes = _lanes_for(picked, voices)
        current = {}
        for lane, note in zip(lanes, picked):
            previous = open_notes.get(lane)
            if previous is not None and previous[0] is note and abs(previous[1][2] + previous[1][3] - start) <= TIME_EPSILON:
                previous[1][3] += end - start
            else:
                entry = [lane, note.pitch, start, end - start]
                result.append(entry)
                previous = (note, entry)
            current[lane] = previous
        open_notes = current
    return _absorb_tiny(sorted((tuple(entry) for entry in result), key=lambda item: (item[2], item[0])))


def reduce_to_two_voices(notes: list) -> list:
    return reduce_to_voices(notes, 2)


def fit_third(chords: list, low: int, high: int) -> list:
    """Folds each third voice by octaves into the Z motor's own range."""
    return [
        replace(chord, pitches=(*chord.pitches[:2], fold(chord.pitches[2], low, high)))
        if len(chord.pitches) > 2 else chord
        for chord in chords
    ]


def _in_range_count(pitches: list, shift: int, low: int, high: int) -> int:
    return sum(low <= pitch + shift <= high for pitch in pitches)


def fold(pitch: int, low: int, high: int) -> int:
    while pitch > high:
        pitch -= OCTAVE
    while pitch < low:
        pitch += OCTAVE
    return pitch


def best_transpose(pitches: list, low: int, high: int) -> int:
    if high - low < MIN_RANGE_SEMITONES:
        raise ValueError("playable range is narrower than an octave")
    shifts = [octave * OCTAVE for octave in range(-MAX_OCTAVES_TRIED, MAX_OCTAVES_TRIED + 1)]
    return max(shifts, key=lambda shift: (_in_range_count(pitches, shift, low, high), -abs(shift)))


def fit_chords(chords: list, low: int, high: int) -> FittedChords:
    """The same octave handling as fit_range, applied to every voice of every chord."""
    transpose = best_transpose([pitch for chord in chords for pitch in chord.pitches], low, high)
    folded = 0
    fitted = []
    for chord in chords:
        finals = tuple(fold(pitch + transpose, low, high) for pitch in chord.pitches)
        folded += sum(final != pitch + transpose for final, pitch in zip(finals, chord.pitches))
        fitted.append(replace(chord, pitches=finals))
    return FittedChords(fitted, transpose, folded)


def fit_range(notes: list, low: int, high: int) -> Fitted:
    """Transposes the whole song by whole octaves, then folds any stragglers by octaves."""
    transpose = best_transpose([note.pitch for note in notes], low, high)
    folded = 0
    fitted = []
    for note in notes:
        shifted = note.pitch + transpose
        final = fold(shifted, low, high)
        folded += final != shifted
        fitted.append(replace(note, pitch=final))
    return Fitted(fitted, transpose, folded)
