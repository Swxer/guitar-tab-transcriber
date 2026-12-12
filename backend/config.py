from __future__ import annotations

# Guitar tuning. Index 0 is the low E string, index 5 is the high e string.
OPEN_STRINGS_LOW_TO_HIGH = ["E2", "A2", "D3", "G3", "B3", "E4"]
STRING_LABELS_LOW_TO_HIGH = ["E", "A", "D", "G", "B", "e"]
OPEN_STRING_MIDI = [40, 45, 50, 55, 59, 64]
guitar_string_index = {name: i for i, name in enumerate(OPEN_STRINGS_LOW_TO_HIGH)}

# Legacy high-to-low alias for older code paths.
OPEN_STRINGS = list(reversed(OPEN_STRINGS_LOW_TO_HIGH))

# Note filtering
MIN_AMPLITUDE = 0.05
MIN_DURATION = 0.15
MIN_MIDI = 40  # E2
MAX_MIDI = 88  # E6, the highest note on a 24-fret guitar
MAX_FRET = 24
HARMONIC_INTERVALS = (12, 19, 24, 28, 31)
HARMONIC_TIME_WINDOW = 0.05
HARMONIC_AMPLITUDE_RATIO = 1.5

# Tempo and quantisation
DEFAULT_BPM = 120.0
MIN_BPM = 40.0
MAX_BPM = 240.0
GRID_DIVISIONS = 4  # 16th notes
STEPS_PER_BAR = 16  # 4/4 time
BARS_PER_LINE = 2
COLUMN_WIDTH = 2
MAX_COLUMNS = 80  # legacy ASCII chunk width
STRING_HEADERS = ["e |", "B |", "G |", "D |", "A |", "E |"]  # legacy display order

# The frontend sends octave shifts (-2..2); the backend works in semitones.
SEMITONES_PER_OCTAVE = 12

# Audio input
SUPPORTED_EXTENSIONS = [".mp3", ".wav", ".flac", ".ogg", ".m4a"]
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_AUDIO_DURATION = 600  # seconds
