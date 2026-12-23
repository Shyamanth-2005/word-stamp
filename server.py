"""Word Stamp: local web page and API for word timestamps."""
from io import BytesIO
from pathlib import Path
from threading import Lock

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from aligner import ROOT, align, load_config

app = FastAPI(title="Word Stamp")
one_at_a_time = Lock()


@app.get("/api/config")
def public_config():
    config = load_config()
    return {key: config[key] for key in ("max_upload_mb", "low_confidence")}


@app.post("/api/align")
def align_upload(audio: UploadFile = File(), script: str = Form(), language: str = Form("auto")):
    config = load_config()
    if audio.size > config["max_upload_mb"] * 1024 * 1024:
        raise HTTPException(413, f"The file is larger than {config['max_upload_mb']} MB.")
    try:
        with one_at_a_time:
            result = align(BytesIO(audio.file.read()), script, language, config)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"audio": Path(audio.filename or "audio").name, **result}


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))

if __name__ == "__main__":
    settings = load_config()
    print(f"Open http://{settings['host']}:{settings['port']}")
    uvicorn.run(app, host=settings["host"], port=settings["port"], log_level="warning")
