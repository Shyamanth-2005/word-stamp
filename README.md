# Word Stamp

Word Stamp gives you the start and end time of every word in a recording. Add the audio and its script, and it returns JSON with the timings and the total word count.

- Works in English and Tamil
- Runs on your own computer, with no API key and no paid service
- Handles MP3, WAV, M4A, FLAC, OGG and other common audio formats

## Setup

Word Stamp runs on Windows, macOS and Linux. You need about 3 GB of free disk space, [Git](https://git-scm.com/downloads), [Python 3.12](https://www.python.org/downloads/) and one of these systems:

| System  | Supported                                                     |
| ------- | ------------------------------------------------------------- |
| Windows | Windows 10 or 11, 64-bit                                      |
| macOS   | macOS 14 or newer on Apple silicon (M1 or later), not Intel   |
| Linux   | 64-bit, with glibc 2.28 or newer, such as Ubuntu 24.04        |

On Ubuntu 24.04 you can install Git and Python support with `sudo apt install git python3.12-venv`.

1. Download the project.

   ```shell
   git clone https://github.com/Shyamanth-2005/word-stamp.git
   cd word-stamp
   ```

2. Install what it needs. This takes a few minutes.

   **Windows** (PowerShell)

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   **macOS**

   ```shell
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

   **Linux**

   ```shell
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
   ```

   The extra address picks the smaller processor-only version of PyTorch. Without it, Linux also downloads several gigabytes of graphics card files that the app does not use.

3. Start it.

   **Windows**

   ```powershell
   .\START.cmd
   ```

   **macOS and Linux**

   ```shell
   ./START.sh
   ```

4. Open http://127.0.0.1:7870 in your browser. Keep the terminal window open while you use the app.

The first time you press **Get timestamps**, the app downloads its timing model (1.26 GB) into the `models` folder. This happens once. After that it works offline.

## Use

1. Choose an audio file or drop it on the page.
2. Paste the script exactly as it is spoken.
3. Press **Get timestamps**. A 2.5 minute recording takes about a minute.
4. Copy or download the JSON.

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

Every word in the script gets a time, even one the speaker skipped. Check words with low confidence by ear. Spoken numbers often score low even when their times are right.

### Use it from code

With the app running, send a `POST` request to `/api/align`. The form fields are `audio`, `script` and `language` (`auto`, `en` or `ta`).

```shell
curl -F "audio=@speech.mp3" -F "script=<script.txt" -F "language=auto" http://127.0.0.1:7870/api/align
```

Save `script.txt` as UTF-8. In Windows PowerShell, type `curl.exe` instead of `curl`.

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
| `pronunciations`                     | How a word is spoken, for example `"Dr.": "doctor"`                                                             |
| `symbols`                            | How symbols are read in each language                                                                           |

## Problems

| Message                                   | What to do                                        |
| ----------------------------------------- | ------------------------------------------------- |
| The server is not reachable               | Start the app again and keep its window open      |
| The script is too long for this recording | Check that the script and audio match             |
| Cannot tell how a word is spoken          | Add the word to `pronunciations` in `config.json` |
| The port is already in use                | Change `port` in `config.json` and restart        |

## Project files

| File             | Purpose                                              |
| ---------------- | ---------------------------------------------------- |
| `START.cmd`      | Starts the app on Windows                            |
| `START.sh`       | Starts the app on macOS and Linux                    |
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
