# Word Stamp

Word Stamp gives you the start and end time of every word in a recording. Add the audio and its script, and it returns JSON with the timings and the total word count.

- Works in English and Tamil
- Runs on your own computer, with no API key and no paid service
- Handles MP3, WAV, M4A, FLAC, OGG and other common audio formats

## Setup

You need Windows 10 or 11, [Git](https://git-scm.com/downloads), [Python 3.12](https://www.python.org/downloads/) and about 3 GB of free disk space.

1. Download the project.

   ```powershell
   git clone https://github.com/Shyamanth-2005/word-stamp.git
   cd word-stamp
   ```

2. Install what it needs. This takes a few minutes.

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

3. Start it.

   ```powershell
   .\Start.cmd
   ```

4. Open http://127.0.0.1:7870 in your browser. Keep the terminal window open while you use the app.

The first time you press **Get timestamps**, the app downloads its timing model (1.26 GB) into the `models` folder. This happens once. After that it works offline.

## Use

1. Choose an audio file or drop it on the page.
2. Paste the script exactly as it is spoken.
3. Press **Get timestamps**. A 2.5 minute recording takes about a minute.
4. Click any word to hear it, then copy or download the JSON.

```json
{
  "audio": "about.en.mp3",
  "language": "en",
  "duration": 151.249,
  "total_words": 344,
  "words": [
    {
      "index": 1,
      "word": "About",
      "start": 0.05,
      "end": 0.37,
      "confidence": 0.999
    }
  ]
}
```

Times are in seconds. A word is anything between spaces, so a lone dash is not counted.

Every word in the script gets a time, even one the speaker skipped. Words with low confidence are outlined on the page, so check those by ear. Spoken numbers often score low even when their times are right.

### Use it from code

With the app running, send a `POST` request to `/api/align`. The form fields are `audio`, `script` and `language` (`auto`, `en` or `ta`).

```powershell
curl.exe -F "audio=@speech.mp3" -F "script=<script.txt" -F "language=auto" http://127.0.0.1:7870/api/align
```

Save `script.txt` as UTF-8.

## Settings

Edit `config.json`. Changes apply to the next run, except `host` and `port`, which need a restart.

| Setting                              | Meaning                                                                                                         |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------- |
| `host`, `port`                       | Address of the page                                                                                             |
| `cpu_threads`                        | Processor threads used                                                                                          |
| `max_upload_mb`, `max_audio_minutes` | Input limits. Memory use grows quickly with length                                                              |
| `chunk_seconds`                      | Longest stretch of audio processed at once                                                                      |
| `phrase_pause_ms`                    | Pause length that separates phrases                                                                             |
| `min_pause_ms`                       | Shortest silence left out of the words around it                                                                |
| `start_lead_ms`                      | Correction for the model reacting slightly after a sound begins                                                 |
| `shift_ms`                           | Moves every time. Use a lower number, such as `-60`, if words appear late, or a higher one if they appear early |
| `silence_db`                         | Loudness, relative to speech, below which audio counts as silence                                               |
| `decimals`                           | Decimal places in the times                                                                                     |
| `keep_punctuation`                   | `false` removes punctuation around words in the JSON                                                            |
| `low_confidence`                     | Words below this are outlined on the page                                                                       |
| `pronunciations`                     | How a word is spoken, for example `"Dr.": "doctor"`                                                             |
| `symbols`                            | How symbols are read in each language                                                                           |

## Problems

| Message                                   | What to do                                        |
| ----------------------------------------- | ------------------------------------------------- |
| The server is not reachable               | Run `Start.cmd` again and keep its window open    |
| The script is too long for this recording | Check that the script and audio match             |
| Cannot tell how a word is spoken          | Add the word to `pronunciations` in `config.json` |
| The port is already in use                | Change `port` in `config.json` and restart        |

## Project files

| File             | Purpose                                              |
| ---------------- | ---------------------------------------------------- |
| `server.py`      | Web page and API                                     |
| `aligner.py`     | Matches words to the audio                           |
| `script_text.py` | Splits the script and works out how each word sounds |
| `web/`           | The page                                             |
| `config.json`    | Settings                                             |

## Models

| Model                                                                                              | Used for                                              | Size    | Licence                               |
| -------------------------------------------------------------------------------------------------- | ----------------------------------------------------- | ------- | ------------------------------------- |
| [MMS_FA](https://docs.pytorch.org/audio/stable/generated/torchaudio.pipelines.MMS_FA.html) by Meta | Matching each word to the audio, in English and Tamil | 1.26 GB | CC BY-NC 4.0, non-commercial use only |

This is the only AI model in the app. It is a Wav2Vec2 speech model trained on 31,000 hours of audio in 1,130 languages, and it runs on the processor, so no graphics card is needed.

The model reads Latin letters, so [uroman](https://github.com/isi-nlp/uroman)
