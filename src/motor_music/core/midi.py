"""A small Standard MIDI File reader: note timing only, standard library only."""
from __future__ import annotations

import bisect
import struct
from dataclasses import dataclass

MAX_MIDI_BYTES = 4 * 1024 * 1024
MAX_NOTES = 50_000
DEFAULT_MICROSECONDS_PER_BEAT = 500_000
PERCUSSION_CHANNEL = 9  # zero-based channel 10: untuned, so it cannot be played as pitch
SMPTE_DIVISION_FLAG = 0x8000
MAX_VLQ_BYTES = 4
STATUS_BIT = 0x80
NOTE_OFF, NOTE_ON = 0x80, 0x90
META, SYSEX_START, SYSEX_CONTINUE = 0xFF, 0xF0, 0xF7
META_END_OF_TRACK, META_TEMPO = 0x2F, 0x51
ONE_DATA_BYTE_KINDS = (0xC0, 0xD0)
MICROSECONDS_PER_SECOND = 1_000_000
MICROSECONDS_PER_MINUTE = 60_000_000
HEADER_PREFIX_BYTES = 8
MIN_HEADER_BYTES = 14
MIN_HEADER_LENGTH = 6
TEMPO_PAYLOAD_BYTES = 3


class MidiError(ValueError):
    """The file is not a MIDI file this reader can use."""


@dataclass(frozen=True)
class Note:
    pitch: int
    start: float
    duration: float
    channel: int


@dataclass(frozen=True)
class _TickNote:
    pitch: int
    start: int
    end: int
    channel: int


class _Reader:
    def __init__(self, data: bytes, position: int, end: int) -> None:
        self.data, self.position, self.end = data, position, end

    def more(self) -> bool:
        return self.position < self.end

    def byte(self) -> int:
        if self.position >= self.end:
            raise MidiError("MIDI track ends in the middle of an event")
        value = self.data[self.position]
        self.position += 1
        return value

    def data_byte(self) -> int:
        value = self.byte()
        if value & STATUS_BIT:
            raise MidiError("MIDI data byte has its status bit set")
        return value

    def variable_length(self) -> int:
        value = 0
        for _ in range(MAX_VLQ_BYTES):
            current = self.byte()
            value = (value << 7) | (current & 0x7F)
            if not current & STATUS_BIT:
                return value
        raise MidiError("MIDI variable-length number is too long")

    def take(self, count: int) -> bytes:
        if self.position + count > self.end:
            raise MidiError("MIDI event runs past the end of its track")
        chunk = self.data[self.position:self.position + count]
        self.position += count
        return chunk


class _TempoMap:
    """Converts ticks to seconds across tempo changes from every track."""

    def __init__(self, changes: list, ticks_per_beat: int) -> None:
        self.ticks, self.seconds, self.rates = [0], [0.0], [DEFAULT_MICROSECONDS_PER_BEAT]
        self.ticks_per_beat = ticks_per_beat
        for tick, rate in sorted(changes, key=lambda change: change[0]):
            self.seconds.append(self._seconds_since(len(self.ticks) - 1, tick))
            self.ticks.append(tick)
            self.rates.append(rate)

    def _seconds_since(self, index: int, tick: int) -> float:
        beats = (tick - self.ticks[index]) / self.ticks_per_beat
        return self.seconds[index] + beats * self.rates[index] / MICROSECONDS_PER_SECOND

    def at(self, tick: int) -> float:
        return self._seconds_since(bisect.bisect_right(self.ticks, tick) - 1, tick)


def _channel_event(reader: _Reader, status: int, tick: int, open_notes: dict, finished: list) -> None:
    kind, channel = status & 0xF0, status & 0x0F
    first = reader.data_byte()
    if kind in ONE_DATA_BYTE_KINDS:
        return
    second = reader.data_byte()
    if kind == NOTE_ON and second > 0:
        open_notes.setdefault((channel, first), []).append(tick)
    elif kind in (NOTE_ON, NOTE_OFF) and open_notes.get((channel, first)):
        finished.append(_TickNote(first, open_notes[(channel, first)].pop(0), tick, channel))


def _read_meta(reader: _Reader, tick: int, tempo_changes: list) -> bool:
    """Returns True at the end of the track."""
    kind = reader.byte()
    payload = reader.take(reader.variable_length())
    if kind == META_TEMPO and len(payload) == TEMPO_PAYLOAD_BYTES:
        tempo_changes.append((tick, int.from_bytes(payload, "big")))
    return kind == META_END_OF_TRACK


def _read_track(reader: _Reader) -> tuple:
    tick, running = 0, None
    open_notes, finished, tempo_changes = {}, [], []
    while reader.more():
        tick += reader.variable_length()
        status = reader.byte()
        if status == META:
            if _read_meta(reader, tick, tempo_changes):
                break
        elif status in (SYSEX_START, SYSEX_CONTINUE):
            reader.take(reader.variable_length())
        else:
            if status & STATUS_BIT:
                running = status
            elif running is None:
                raise MidiError("MIDI data appears before any status byte")
            else:
                reader.position -= 1
            _channel_event(reader, running, tick, open_notes, finished)
    for (channel, pitch), starts in open_notes.items():
        finished.extend(_TickNote(pitch, start, tick, channel) for start in starts)
    return finished, tempo_changes


def _read_header(data: bytes) -> tuple:
    if len(data) < MIN_HEADER_BYTES or data[:4] != b"MThd":
        raise MidiError("not a MIDI file")
    length, midi_format, _, division = struct.unpack(">IHHH", data[4:MIN_HEADER_BYTES])
    if length < MIN_HEADER_LENGTH:
        raise MidiError("MIDI header is too short")
    if division & SMPTE_DIVISION_FLAG:
        raise MidiError("SMPTE time division is not supported")
    if midi_format > 1:
        raise MidiError("MIDI format 2 is not supported")
    if division == 0:
        raise MidiError("MIDI header has a zero time division")
    return HEADER_PREFIX_BYTES + length, division


def _chunks(data: bytes, position: int):
    while position < len(data):
        if position + HEADER_PREFIX_BYTES > len(data):
            raise MidiError("MIDI file ends inside a chunk header")
        chunk_id = data[position:position + 4]
        length = struct.unpack(">I", data[position + 4:position + HEADER_PREFIX_BYTES])[0]
        body = position + HEADER_PREFIX_BYTES
        if body + length > len(data):
            raise MidiError("MIDI chunk runs past the end of the file")
        yield chunk_id, body, body + length
        position = body + length


def parse_midi(data: bytes) -> list:
    """Returns pitched notes in time order. Percussion is dropped; malformed files raise MidiError."""
    if len(data) > MAX_MIDI_BYTES:
        raise MidiError("MIDI file is too large")
    position, division = _read_header(data)
    tick_notes, tempo_changes = [], []
    for chunk_id, start, end in _chunks(data, position):
        if chunk_id == b"MTrk":
            notes, changes = _read_track(_Reader(data, start, end))
            tick_notes.extend(notes)
            tempo_changes.extend(changes)
    if len(tick_notes) > MAX_NOTES:
        raise MidiError("MIDI file has too many notes")
    tempo = _TempoMap(tempo_changes, division)
    notes = [
        Note(item.pitch, tempo.at(item.start), tempo.at(item.end) - tempo.at(item.start), item.channel)
        for item in tick_notes
        if item.channel != PERCUSSION_CHANNEL and item.end > item.start
    ]
    return sorted(notes, key=lambda note: (note.start, note.pitch))


def first_tempo_bpm(data: bytes) -> float:
    """The tempo at the start of the file, in beats per minute. Files without one use the MIDI default."""
    position, _ = _read_header(data)
    changes = []
    for chunk_id, start, end in _chunks(data, position):
        if chunk_id == b"MTrk":
            changes.extend(_read_track(_Reader(data, start, end))[1])
    rate = min(changes)[1] if changes else DEFAULT_MICROSECONDS_PER_BEAT
    return MICROSECONDS_PER_MINUTE / rate
