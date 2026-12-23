import io
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import aligner
import script_text as text

CONFIG = aligner.load_config()
SYMBOLS = CONFIG["symbols"]


def letters(word, language="en", **pronunciations):
    return text.spoken_letters(word, language, pronunciations, SYMBOLS[language])


def wav(samples):
    stream = io.BytesIO()
    with wave.open(stream, "wb") as out:
        out.setnchannels(1), out.setsampwidth(2), out.setframerate(16000)
        out.writeframes((np.asarray(samples) * 32767).astype("<i2").tobytes())
    stream.seek(0)
    return stream


class ScriptTests(unittest.TestCase):
    def test_words(self):
        self.assertEqual(text.split_words("Sri Kapaleeswarar — a title\n\n(Venus) - • end."),
                         ["Sri", "Kapaleeswarar", "a", "title", "(Venus)", "end."])
        self.assertEqual(text.split_words("name—rooted 5 & 6", {"&": "and"}),
                         ["name—", "rooted", "5", "&", "6"])
        self.assertEqual(text.split_words("ஸ்ரீ கபாலீஸ்வரர் கோயில், - "),
                         ["ஸ்ரீ", "கபாலீஸ்வரர்", "கோயில்,"])

    def test_file_marker_is_not_part_of_the_first_word(self):
        self.assertEqual(text.split_words("\ufeffAbout the"), ["About", "the"])

    def test_punctuation_keeps_tamil_signs(self):
        self.assertEqual(text.strip_punctuation("“கோயில்,”"), "கோயில்")
        self.assertEqual(text.strip_punctuation("(Karpagavalli),"), "Karpagavalli")

    def test_language(self):
        self.assertEqual(text.detect_language("Welcome to Chennai"), "en")
        self.assertEqual(text.detect_language("சென்னை கோயில் Temple"), "ta")

    def test_english_letters(self):
        for word, expected in {"24th": "twentyfourth", "7th-century": "seventhcentury", "1566": "fifteensixtysix",
                               "2,000": "twothousand", "2.5": "twopointfive", "63": "sixtythree",
                               "Parvati’s": "parvati's", "50%": "fiftypercent", "&": "and"}.items():
            self.assertEqual(letters(word), expected, word)

    def test_pronunciation_override(self):
        self.assertEqual(letters("Mylapore,", mylapore="mayilapoor"), "mayilapoor")

    def test_tamil_letters(self):
        self.assertEqual(letters("கோயில்,", "ta"), "kooyil")
        self.assertEqual(text.tamil_number(63), "அறுபத்தி மூன்று")
        self.assertEqual(text.tamil_number(1950), "ஆயிரத்து தொள்ளாயிரத்து ஐம்பது")
        self.assertEqual(text.tamil_number(2000), "இரண்டு ஆயிரம்")
        self.assertEqual(letters("௭", "ta"), letters("7", "ta"))

    def test_unreadable_word(self):
        with self.assertRaisesRegex(ValueError, "pronunciations"):
            text.spoken_letters("½", "en", {"½": "!"}, {})


class EdgeTests(unittest.TestCase):
    def test_pause_is_not_part_of_a_word(self):
        tone = np.sin(np.arange(16000) * 0.3) * 0.5
        audio = np.concatenate([np.zeros(3200), tone, np.zeros(8000), tone, np.zeros(3200)])
        span = lambda a, b: SimpleNamespace(start=round(a * 50), end=round(b * 50))
        spans = [[span(0.24, 0.3), span(0.6, 0.62)], [span(0.7, 0.72), span(1.1, 1.12)],
                 [span(1.74, 1.78), span(2.5, 2.54)]]
        quiet = aligner.loudness(audio) < -38
        starts, ends = aligner.word_edges(spans, quiet, len(audio) / 16000, 0.09, 0)
        np.testing.assert_allclose(starts, [0.2, 0.7, 1.7], atol=0.011)
        np.testing.assert_allclose(ends, [0.7, 1.2, 2.7], atol=0.011)

    def test_start_lead_stops_at_previous_letter(self):
        span = lambda a, b: SimpleNamespace(start=a, end=b)
        spans = [[span(5, 6)], [span(10, 11)], [span(12, 13)]]
        starts, ends = aligner.word_edges(spans, np.zeros(100, bool), 1.0, 0.09, 0.03)
        np.testing.assert_allclose(starts, [0.07, 0.17, 0.22])
        np.testing.assert_allclose(ends, [0.17, 0.22, 1.0])

    def test_every_frame_is_covered_once(self):
        def model(batch):  # Reports each frame's own position, like the real model's framing.
            return batch[:, 0:batch.shape[1] - 399:320].unsqueeze(-1), None
        audio = np.arange(16000 * 7 + 100, dtype=np.float32)
        quiet = np.zeros(701, bool)
        quiet[100:140] = quiet[600:640] = True
        ranges = aligner.phrases(quiet, len(audio), 0.3)
        self.assertEqual(ranges, [(0, 19200), (19200, 99200), (99200, 112100)])
        with patch.object(aligner, "load_model", return_value=model):
            output = aligner.letter_probabilities(audio, ranges, 2)
        np.testing.assert_array_equal(output[:, 0], np.arange(350) * 320)

    def test_no_pause(self):
        self.assertIsNone(aligner.longest_pause(np.zeros(100, bool), 0, 1))


class InputTests(unittest.TestCase):
    def test_bad_input(self):
        silence = np.zeros(16000)
        for source, script, language in [(wav(silence), "  ", "auto"), (wav(silence), "— …", "auto"),
                                         (io.BytesIO(b"not audio"), "Hello", "auto"),
                                         (wav([]), "Hello", "auto"), (wav(silence), "Hello", "fr")]:
            with self.subTest(script=script, language=language), self.assertRaises(ValueError):
                aligner.align(source, script, language, CONFIG)

    def test_too_long(self):
        with self.assertRaisesRegex(ValueError, "max_audio_minutes"):
            aligner.align(wav(np.zeros(32000)), "Hello", "en", {**CONFIG, "max_audio_minutes": 0.01})

    def test_api(self):
        from fastapi.testclient import TestClient
        import server
        client = TestClient(server.app)
        with patch.object(server, "align", return_value={"total_words": 1, "words": []}) as run:
            reply = client.post("/api/align", files={"audio": ("a.mp3", b"x")}, data={"script": "வணக்கம்"})
            self.assertEqual(reply.json(), {"audio": "a.mp3", "total_words": 1, "words": []})
            self.assertEqual(run.call_args.args[1:3], ("வணக்கம்", "auto"))
        reply = client.post("/api/align", files={"audio": ("a.mp3", b"x")}, data={"script": "Hello"})
        self.assertEqual(reply.status_code, 422)
        self.assertIn("could not be read", reply.json()["detail"])


if __name__ == "__main__":
    unittest.main()
