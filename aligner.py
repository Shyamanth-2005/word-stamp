"""Time every word of a known script against its recording, fully offline."""
import json
from functools import cache
from pathlib import Path

import av
import numpy as np
import torch
from torchaudio.functional import forced_align, merge_tokens
from torchaudio.pipelines import MMS_FA

from script_text import detect_language, spoken_letters, split_words, strip_punctuation

ROOT = Path(__file__).parent.resolve()
RATE = 16000
HOP = 320  # Samples per model frame: 20 ms.
FRAME_TAIL = 80  # Extra samples the model needs to complete a phrase's last frame.
CONTEXT = 2 * RATE  # Extra audio on both sides of a chunk so its edges stay accurate.
ENERGY_HOP = RATE // 100  # Loudness is measured every 10 ms.


def load_config(path=ROOT / "config.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@cache
def load_model():
    return MMS_FA.get_model(with_star=False,
                            dl_kwargs={"model_dir": str(ROOT / "models"), "weights_only": True})


def decode(source):
    """Read any common audio format as 16 kHz mono."""
    try:
        with av.open(source) as container:
            if not container.streams.audio:
                raise ValueError("This file has no audio track.")
            resampler = av.AudioResampler(format="flt", layout="mono", rate=RATE)
            blocks = [out.to_ndarray().reshape(-1)
                      for frame in container.decode(audio=0) for out in resampler.resample(frame)]
            blocks += [out.to_ndarray().reshape(-1) for out in resampler.resample(None)]
    except av.FFmpegError as error:
        raise ValueError("This audio file could not be read.") from error
    audio = np.concatenate(blocks) if blocks else np.zeros(0, dtype=np.float32)
    if len(audio) < RATE // 10:
        raise ValueError("The recording is empty or too short.")
    return audio


def phrases(quiet, length, min_pause):
    """Sample ranges between natural pauses, each cut in the middle of the pause."""
    cuts, run = [], None
    for index, is_quiet in enumerate([*quiet, False]):
        if is_quiet:
            run = index if run is None else run
        elif run is not None:
            if index - run >= min_pause * 100:
                cuts.append((run + index) // 2 * ENERGY_HOP // HOP * HOP)
            run = None
    edges = [0, *(cut for cut in cuts if 0 < cut < length), length]
    return list(zip(edges, edges[1:]))


def letter_probabilities(audio, ranges, chunk_seconds):
    """Model output for the whole recording, one phrase at a time.

    The model hears words best in whole phrases. Only phrases longer than
    chunk_seconds are cut further, with overlap so that no word is lost.
    """
    model = load_model()
    step = int(chunk_seconds * RATE) // HOP * HOP
    padded = np.concatenate([audio, np.zeros(FRAME_TAIL, dtype=np.float32)])
    pieces = []
    with torch.inference_mode():
        for phrase_start, phrase_end in ranges:
            for begin in range(phrase_start, phrase_end, step):
                left = max(phrase_start, begin - CONTEXT)
                right = min(phrase_end, begin + step + CONTEXT)
                output = model(torch.from_numpy(padded[left:right + FRAME_TAIL]).unsqueeze(0))[0][0]
                first = (begin - left) // HOP
                pieces.append(output[first:first + step // HOP])
    return torch.cat(pieces)


def letter_spans(probabilities, words):
    """Best path through the audio for the words' letters, grouped by word."""
    ids = MMS_FA.get_dict(star=None)
    letters = [ids[ch] for word in words for ch in word]
    repeats = sum(a == b for a, b in zip(letters, letters[1:]))
    if len(letters) + repeats > len(probabilities):
        raise ValueError("The script is too long for this recording. Check that they match.")
    path, scores = forced_align(probabilities.unsqueeze(0), torch.tensor([letters], dtype=torch.int32))
    spans = iter(merge_tokens(path[0], scores[0]))
    return [[next(spans) for _ in word] for word in words]


def loudness(audio):
    """Decibels per 10 ms, relative to the recording's loud speech."""
    count = max(1, len(audio) // ENERGY_HOP)
    frames = np.resize(audio, count * ENERGY_HOP).reshape(count, ENERGY_HOP)
    power = np.sqrt((frames ** 2).mean(axis=1)) + 1e-7
    return 20 * np.log10(power / np.percentile(power, 95))


def longest_pause(quiet, begin, end):
    """Longest quiet stretch between two times in seconds, or None."""
    best, run = (0, 0), None
    first, last = max(0, int(begin * 100)), min(len(quiet), int(np.ceil(end * 100)))
    for index in range(first, last + 1):
        if index < last and quiet[index]:
            run = index if run is None else run
        elif run is not None:
            best = max(best, (index - run, run))
            run = None
    length, start = best
    return (start / 100, (start + length) / 100) if length else None


def word_edges(spans, quiet, duration, min_pause, start_lead):
    """Word start and end times. Real pauses are left out of the words around them."""
    frame = HOP / RATE
    # The model reacts just after a sound begins, so move starts earlier by start_lead,
    # but never into the last letter of the previous word.
    floors = [0] + [word[-1].end for word in spans[:-1]]
    starts = [max(floor * frame, word[0].start * frame - start_lead)
              for floor, word in zip(floors, spans)]
    ends = starts[1:] + [duration]

    lead = longest_pause(quiet, 0, spans[0][0].end * frame)
    if lead and lead[1] - lead[0] >= min_pause:
        starts[0] = lead[1]
    for index, word in enumerate(spans):
        is_last = index == len(spans) - 1
        limit = duration if is_last else spans[index + 1][0].end * frame
        pause = longest_pause(quiet, word[-1].start * frame, limit)
        if pause and pause[1] - pause[0] >= min_pause:
            ends[index] = pause[0]
            if not is_last:
                starts[index + 1] = pause[1]
    return starts, ends


def shifted(times, shift, duration):
    """Move every time by the same amount, staying inside the recording."""
    return [min(duration, max(0, time + shift)) for time in times]


def align(source, script, language="auto", config=None):
    config = config or load_config()
    if not script or not script.strip():
        raise ValueError("Paste the script that is spoken in the recording.")
    if language == "auto":
        language = detect_language(script)
    if language not in ("en", "ta"):
        raise ValueError("Language must be auto, en or ta.")
    symbols = config["symbols"][language]
    words = split_words(script, symbols)
    if not words:
        raise ValueError("The script has no words.")
    letters = [spoken_letters(word, language, config["pronunciations"], symbols) for word in words]

    audio = decode(source)
    if len(audio) > config["max_audio_minutes"] * 60 * RATE:
        raise ValueError(f"The recording is longer than {config['max_audio_minutes']} minutes. "
                         "Split it, or raise max_audio_minutes in config.json.")
    torch.set_num_threads(config["cpu_threads"])
    quiet = loudness(audio) < config["silence_db"]
    ranges = phrases(quiet, len(audio), config["phrase_pause_ms"] / 1000)
    spans = letter_spans(letter_probabilities(audio, ranges, config["chunk_seconds"]), letters)
    starts, ends = word_edges(spans, quiet, len(audio) / RATE,
                              config["min_pause_ms"] / 1000, config["start_lead_ms"] / 1000)
    duration = len(audio) / RATE
    starts, ends = (shifted(times, config["shift_ms"] / 1000, duration) for times in (starts, ends))

    rows = []
    for index, (word, start, end, span) in enumerate(zip(words, starts, ends, spans), 1):
        rows.append({
            "index": index,
            "word": word if config["keep_punctuation"] else strip_punctuation(word),
            "start": round(start, config["decimals"]),
            "end": round(end, config["decimals"]),
            "confidence": round(float(np.exp(np.mean([letter.score for letter in span]))), 3),
        })
    return {
        "language": language,
        "duration": round(len(audio) / RATE, config["decimals"]),
        "total_words": len(rows),
        "words": rows,
    }
