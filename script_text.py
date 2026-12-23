"""Turn a written script into words and the letters the alignment model listens for."""
import re
import unicodedata
from functools import cache

from num2words import num2words

NUMBER = re.compile(r"(\d+(?:,\d+)*(?:\.\d+)?)(st|nd|rd|th)?(?![a-z])", re.IGNORECASE)

TA_ONES = ["", "ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து", "ஆறு", "ஏழு", "எட்டு", "ஒன்பது"]
TA_TEENS = ["பத்து", "பதினொன்று", "பன்னிரண்டு", "பதின்மூன்று", "பதினான்கு", "பதினைந்து",
            "பதினாறு", "பதினேழு", "பதினெட்டு", "பத்தொன்பது"]
TA_TENS = ["", "", "இருபது", "முப்பது", "நாற்பது", "ஐம்பது", "அறுபது", "எழுபது", "எண்பது", "தொண்ணூறு"]
TA_TENS_JOIN = ["", "", "இருபத்தி", "முப்பத்தி", "நாற்பத்தி", "ஐம்பத்தி", "அறுபத்தி", "எழுபத்தி",
                "எண்பத்தி", "தொண்ணூற்றி"]
TA_HUNDREDS = ["", "நூறு", "இருநூறு", "முந்நூறு", "நானூறு", "ஐந்நூறு", "அறுநூறு", "எழுநூறு",
               "எண்ணூறு", "தொள்ளாயிரம்"]
TA_HUNDREDS_JOIN = ["", "நூற்றி", "இருநூற்றி", "முந்நூற்றி", "நானூற்றி", "ஐந்நூற்றி", "அறுநூற்றி",
                    "எழுநூற்றி", "எண்ணூற்றி", "தொள்ளாயிரத்து"]


def tamil_number(value):
    """Spoken Tamil for 0 to 99,999. Larger numbers are read digit by digit."""
    if value == 0:
        return "பூஜ்ஜியம்"
    if value > 99_999:
        return " ".join(tamil_number(int(digit)) for digit in str(value))
    parts = []
    thousands, rest = divmod(value, 1000)
    if thousands:
        if thousands > 1:
            parts.append(tamil_number(thousands))
        parts.append("ஆயிரத்து" if rest else "ஆயிரம்")
    hundreds, rest = divmod(rest, 100)
    if hundreds:
        parts.append((TA_HUNDREDS_JOIN if rest else TA_HUNDREDS)[hundreds])
    tens, ones = divmod(rest, 10)
    if tens == 1:
        parts.append(TA_TEENS[ones])
    else:
        if tens:
            parts.append((TA_TENS_JOIN if ones else TA_TENS)[tens])
        if ones:
            parts.append(TA_ONES[ones])
    return " ".join(parts)


def spoken_number(match, language):
    written, ordinal = match.groups()
    digits = written.replace(",", "")
    if language == "ta":
        return " ".join(tamil_number(int(part)) for part in digits.split("."))
    if "." in digits:
        return num2words(float(digits))
    value = int(digits)
    if ordinal:
        return num2words(value, to="ordinal")
    is_year = "," not in written and 1100 <= value <= 1999
    return num2words(value, to="year" if is_year else "cardinal")


def detect_language(script):
    tamil = sum("\u0b80" <= ch <= "\u0bff" for ch in script)
    latin = sum(ch.isascii() and ch.isalpha() for ch in script)
    return "ta" if tamil > latin else "en"


def is_spoken(token, symbols):
    return any(ch.isalnum() or ch in symbols for ch in token)


def split_words(script, symbols=()):
    """Whitespace-separated words. A lone dash or bullet is not a word.

    An em dash without spaces joins two spoken words, so it separates them here.
    """
    script = script.removeprefix("\ufeff")  # Marker some Windows editors add to text files.
    tokens = re.sub(r"([—–])(?=\w)", r"\1 ", script).split()
    return [token for token in tokens if is_spoken(token, symbols)]


def strip_punctuation(word):
    start, end = 0, len(word)
    # Tamil vowel signs are combining marks, so they must count as part of the word.
    def belongs(ch):
        return ch.isalnum() or unicodedata.category(ch).startswith("M")
    while start < end and not belongs(word[start]):
        start += 1
    while end > start and not belongs(word[end - 1]):
        end -= 1
    return word[start:end] or word


@cache
def romanizer():
    import uroman
    return uroman.Uroman()


def spoken_letters(word, language, pronunciations, symbols):
    """The word as spoken, reduced to the a-z and apostrophe the model knows."""
    lookup = {key.casefold(): value for key, value in pronunciations.items()}
    core = strip_punctuation(word)
    text = lookup.get(word.casefold()) or lookup.get(core.casefold()) or core
    if text == core:
        # Symbols are often stripped with the punctuation, so read them from the full word.
        text = "".join(f" {symbols[ch]} " if ch in symbols else ch for ch in word)
    text = "".join(str(unicodedata.digit(ch)) if ch.isdigit() else ch for ch in text)
    text = NUMBER.sub(lambda match: f" {spoken_number(match, language)} ", text)
    roman = romanizer().romanize_string(text, lcode="tam" if language == "ta" else "eng")
    letters = re.sub(r"[^a-z']", "", roman.lower().replace("’", "'")).strip("'")
    if not letters:
        raise ValueError(f"Cannot tell how “{word}” is spoken. Add it to pronunciations in config.json.")
    return letters
