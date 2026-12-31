"""Treasure hunt. All content is in the game/ folder, see README.md."""
import asyncio
import hashlib
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import edge_tts
import segno
from edge_tts.network import SSL_CTX
from flask import Flask, abort, jsonify, render_template, request, send_file, session
from imageio_ffmpeg import get_ffmpeg_exe

# Also trust the certificates Windows trusts; needed with antivirus web shields (e.g. AVG).
SSL_CTX.load_default_certs()

BASE = Path(__file__).resolve().parent
GAME, STAGES, CACHE = BASE / "game", BASE / "game" / "stages", BASE / "cache"
WRONG = GAME / "wrong"
CACHE.mkdir(exist_ok=True)
WRONG.mkdir(exist_ok=True)
PORT = 8000
LOOKALIKES = str.maketrans("ABEZHIKMNOPTYX", "ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ")

# Players wait until the voices are ready.
progress = {"ready": False, "done": 0, "total": 0, "failed": 0, "created": 0}

app = Flask(__name__)
app.secret_key = "treasure-hunt"  # only protects game progress; fixed so it survives restarts


# ---------- game files ----------

def read(path):
    return path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""


def settings():
    return json.loads(read(GAME / "settings.json"))


def find(folder, name, *extensions):
    return next((p for e in extensions if (p := folder / f"{name}.{e}").exists()), None)


def recording(folder, name):
    return find(folder, name, "mp3", "m4a", "wav")


def stages():
    """1.txt, 2.txt, 3.txt ... The highest number is the final page. 0 is the start page."""
    return sorted(int(p.stem) for p in STAGES.glob("*.txt") if p.stem.isdecimal() and int(p.stem) > 0)


def spoken_pages():
    return [0] * (STAGES / "0.txt").exists() + stages()


def codes():
    pairs = (line.split("=", 1) for line in read(GAME / "codes.txt").splitlines() if "=" in line)
    return {n.strip(): simplify(code) for n, code in pairs}


def simplify(code):
    """Ignore capitals, accents and spaces, and treat Latin A, B, E... like Greek Α, Β, Ε..."""
    code = unicodedata.normalize("NFD", code).upper().translate(LOOKALIKES)
    return "".join(c for c in code if c.isalnum())


def wrong_lines():
    return [line for line in read(GAME / "wrong.txt").splitlines() if line.strip()] or ["Λάθος!"]


# ---------- voices ----------

def cached(key, make, extension="mp3"):
    """Return cache/<key>.<extension>, calling make(path) to create it only the first time."""
    name = hashlib.sha256("|".join(key).encode()).hexdigest()[:24]
    path = CACHE / f"{name}.{extension}"
    if not path.exists():
        partial = CACHE / f"{name}.{threading.get_ident()}.part"
        try:
            make(str(partial))
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
    return path


def speak(text, voice, rate="+0%", pitch="+0Hz", echo="0%"):
    clip = cached([text, voice, rate, pitch], edge_tts.Communicate(
        text, voice, rate=rate, pitch=pitch, connect_timeout=5, receive_timeout=10).save_sync)
    strength = min(float(echo.strip("%")) / 100, 0.9)
    if strength <= 0:
        return clip
    # Three repeats, each one quieter than the one before.
    decays = "|".join(f"{max(strength ** n, 0.001):.3f}" for n in (1, 2, 3))
    return cached([clip.name, echo], lambda out: subprocess.run(
        [get_ffmpeg_exe(), "-v", "error", "-y", "-i", str(clip),
         "-af", f"apad=pad_dur=1,aecho=0.9:1.0:220|440|660:{decays},alimiter=limit=0.9",
         "-b:a", "64k", "-f", "mp3", out], check=True))


def narrator(n):
    """The voice that "stages" in settings.json gives to this page, or else the first voice."""
    voices = settings()["voices"]
    return voices.get(settings().get("stages", {}).get(str(n))) or next(iter(voices.values()))


def back_up(path):
    """Rename 1.mp3 to 1.mp3.bak, or .bak2, .bak3 ... so that no older backup is lost."""
    number = 1
    while (backup := path.with_name(f"{path.name}.bak{number if number > 1 else ''}")).exists():
        number += 1
    path.rename(backup)


def say(message):
    print(f"  {message}\n", end="", flush=True)  # one piece, so lines from parallel work do not mix


def saved_audio(folder, name, force, text, voice):
    """Return folder/name.mp3, your recording or a narrator. Created only if missing, or with force."""
    existing = recording(folder, name)
    if existing and not force:
        return existing
    say(f"Creating {folder.name}/{name}.mp3 with {voice['voice']} ...")
    clip = speak(text, **voice)
    while old := recording(folder, name):  # only now that the new clip is safely here
        back_up(old)
    path = folder / f"{name}.mp3"
    partial = folder / f"{name}.{threading.get_ident()}.part"
    shutil.copyfile(clip, partial)
    partial.replace(path)
    say(f"Created  {folder.name}/{name}.mp3")
    progress["created"] += 1
    return path


def stage_audio(n, force=False):
    return saved_audio(STAGES, n, force, read(STAGES / f"{n}.txt"), narrator(n))


def wrong_audio(i, force=False):
    return saved_audio(WRONG, i + 1, force, wrong_lines()[i], settings()["spooky_voice"])


def warn_about_old_audio():
    pairs = [(STAGES / f"{n}.txt", recording(STAGES, n)) for n in spoken_pages()]
    pairs += [(GAME / "wrong.txt", recording(WRONG, i + 1)) for i in range(len(wrong_lines()))]
    old = [(text.name, audio.relative_to(GAME).as_posix()) for text, audio in pairs
           if audio and text.exists() and audio.stat().st_mtime < text.stat().st_mtime]
    for text in dict.fromkeys(t for t, _ in old):
        names = ", ".join(a for t, a in old if t == text)
        print(f"  NOTE: {text} is newer than its audio. Where the text changed, delete the audio and restart: {names}")


def prepare_audio(force=False, page=None):
    """Generate everything at startup, so the game itself needs no internet. Or only one page."""
    jobs = [(stage_audio, n, force) for n in spoken_pages()]
    jobs += [(wrong_audio, i, force) for i in range(len(wrong_lines()))]
    if page is not None:
        jobs = [(stage_audio, page, force)]
    progress["total"] = len(jobs)
    with ThreadPoolExecutor(2) as pool:
        errors = [error for error in pool.map(prepare_one, jobs) if error]
    progress["ready"] = True  # even with errors: the phones then use their own voice
    if errors:
        print(f"  {len(errors)} of {len(jobs)} voice clips failed. Restart to try them again. {errors[0]}")
    else:
        print(f"  All voices are ready ({len(jobs)} in total, {progress['created']} created now).", flush=True)


def prepare_one(job):
    make, *args = job
    # The voice service sometimes drops a connection, so retry. Not if it looks fully offline.
    attempts = 4 if progress["failed"] < 2 else 1
    for attempt in range(1, attempts + 1):
        try:
            make(*args)
            error = None
            break
        except Exception as e:
            error = e
            if attempt < attempts:
                say(f"The voice service did not answer, trying again ({attempt + 1} of {attempts}) ...")
                time.sleep(attempt)
    progress["done"] += 1
    progress["failed"] += error is not None
    return error


def send_audio(make, *args):
    try:
        return send_file(make(*args))
    except Exception as error:
        print(f"  Voice problem: {error}")
        abort(503)  # the phone then uses its own built-in voice


# ---------- pages ----------

def state():
    """The stage this browser is at."""
    numbers = stages()
    n = session.get("stage")
    if n not in numbers:
        n = numbers[0]
    return {"stage": n, "first": n == numbers[0], "final": n == numbers[-1],
            "previous": max((m for m in numbers if m < n), default=None),
            "next": min((m for m in numbers if m > n), default=None),
            "text": read(STAGES / f"{n}.txt")}


@app.post("/back")
def back():
    session["stage"] = state()["previous"] or state()["stage"]
    return jsonify(state())


@app.get("/")
def player():
    if not progress["ready"]:
        return render_template("wait.html", title=settings()["title"], progress=progress)
    return render_template("player.html", settings=settings(), state=state(),
                           intro=read(STAGES / "0.txt"))


@app.get("/qr")
def qr():
    return render_template("qr.html", url=URL, progress=progress, title=settings()["title"],
                           qr=segno.make(URL).svg_data_uri(scale=10, light="white"))


@app.post("/answer")
def answer():
    now, data = state(), request.get_json()
    if now["final"] or data["stage"] != now["stage"]:  # e.g. a double tap
        return jsonify(correct=True, state=now)
    code = simplify(data["code"])
    if code and code == codes().get(str(now["stage"])):
        session.permanent = True  # keep the progress when the browser is closed
        session["stage"] = now["next"]
        return jsonify(correct=True, state=state())
    i = random.randrange(len(wrong_lines()))
    return jsonify(correct=False, message=wrong_lines()[i], audio=f"/wrong/{i}")


@app.post("/restart")
def restart():
    session.clear()
    return jsonify(state())


@app.get("/image/<int:n>")
def image(n):
    now = state()
    if n > (now["next"] or now["stage"]):  # the next picture may be loaded in advance
        abort(404)
    picture = find(STAGES, n, "png", "jpg", "jpeg", "webp") or abort(404)
    return send_file(light_picture(picture))


def light_picture(picture):
    """Phones get a smaller copy of heavy pictures. The original file is not changed."""
    info = picture.stat()
    if info.st_size < 700_000:
        return picture
    try:
        return cached([picture.name, str(info.st_mtime_ns), str(info.st_size)], lambda out: subprocess.run(
            [get_ffmpeg_exe(), "-v", "error", "-y", "-i", str(picture), "-frames:v", "1",
             "-vf", "scale='min(2400,iw)':-2", "-q:v", "3", "-f", "mjpeg", out], check=True), "jpg")
    except Exception as error:
        print(f"  Could not make a lighter copy of {picture.name}: {error}")
        return picture


@app.get("/audio/<int:n>")
def audio(n):
    if n not in spoken_pages() or n > state()["stage"]:
        abort(404)
    return send_audio(stage_audio, n)


@app.get("/wrong/<int:i>")
def wrong(i):
    return send_audio(wrong_audio, i)


def stop(*_):
    """Ctrl+C: stop at once, even while voices are still being created."""
    print("\n  Stopped. You can close this window.", flush=True)
    os._exit(0)


def my_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 80))  # sends nothing, only finds this computer's address
        return s.getsockname()[0]


if __name__ == "__main__":
    signal.signal(signal.SIGINT, stop)
    args = sys.argv[1:]
    if args == ["voices"]:  # start.bat voices
        for v in asyncio.run(edge_tts.list_voices()):
            print(v["ShortName"], v["Gender"])
        sys.exit()
    if not stages():
        sys.exit("There are no pages yet. Create game/stages/1.txt first, see README.md.")
    try:
        voices, chosen = settings()["voices"], settings().get("stages", {})
    except (ValueError, KeyError) as error:
        sys.exit(f"There is a mistake in game/settings.json: {error}")
    for n in spoken_pages():
        if chosen.get(str(n)) not in voices:
            print(f"  WARNING: settings.json has no valid voice for stage {n}, so it gets the first one, {next(iter(voices))}.")
    if args[:1] == ["force_voices"]:  # force_voices.bat: only create the voices, do not start the game
        page = None
        if args[1:]:
            if not args[1].isdecimal() or int(args[1]) not in spoken_pages():
                sys.exit(f"There is no page {args[1]}. Pages: {', '.join(map(str, spoken_pages()))}")
            page = int(args[1])
        what = "all the voices" if page is None else f"the voice of page {page}"
        print(f"\n  Creating {what} again. This can take a while...", flush=True)
        prepare_audio(force=True, page=page)
        sys.exit()
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit("The game is already running. Close its other window first.")
    # The address can be given by hand: start.bat 192.168.1.20
    URL = f"http://{args[0] if args else my_ip()}:{PORT}/"
    print(f"\n  Players: {URL}\n  QR code: http://localhost:{PORT}/qr\n\n  To stop: press Ctrl+C or close this window.\n")
    for n in stages()[:-1]:
        if not codes().get(str(n)):
            print(f"  WARNING: stage {n} has no code in codes.txt")
    warn_about_old_audio()
    threading.Thread(target=prepare_audio, daemon=True).start()
    threading.Timer(1, webbrowser.open, [f"http://localhost:{PORT}/qr"]).start()
    app.run(host="0.0.0.0", port=PORT)
