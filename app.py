"""Treasure hunt. All content is in the game/ folder, see README.md."""
import asyncio
import hashlib
import json
import random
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
CACHE.mkdir(exist_ok=True)
PORT = 8000
DRAW = random.random()  # new at every start: decides which narrator reads which stage
LOOKALIKES = str.maketrans("ABEZHIKMNOPTYX", "ΑΒΕΖΗΙΚΜΝΟΡΤΥΧ")

# Players wait until the voices are ready.
progress = {"ready": False, "done": 0, "total": 0, "failed": 0}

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

def cached(key, make):
    """Return cache/<key>.mp3, calling make(path) to create it only the first time."""
    name = hashlib.sha256("|".join(key).encode()).hexdigest()[:24]
    path = CACHE / f"{name}.mp3"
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
    """A random narrator for each page. All are used once before any repeats."""
    voices = list(settings()["voices"].values())
    draw = random.Random(DRAW)
    for _ in range(200):  # draw again while two neighbours are variants of the same voice
        draw.shuffle(voices)
        if all(a["voice"] != b["voice"] for a, b in zip(voices, voices[1:] + voices[:1])):
            break
    return voices[spoken_pages().index(n) % len(voices)]


def stage_audio(n, voice):
    return recording(STAGES, n) or speak(read(STAGES / f"{n}.txt"), **voice)


def wrong_audio(i):
    return recording(GAME, f"wrong-{i + 1}") or speak(wrong_lines()[i], **settings()["spooky_voice"])


def prepare_audio():
    """Generate everything at startup, so the game itself needs no internet."""
    jobs = [(stage_audio, n, voice) for n in spoken_pages() for voice in settings()["voices"].values()]
    jobs += [(wrong_audio, i) for i in range(len(wrong_lines()))]
    progress["total"] = len(jobs)
    with ThreadPoolExecutor(2) as pool:
        errors = [error for error in pool.map(prepare_one, jobs) if error]
    progress["ready"] = True  # even with errors: the phones then use their own voice
    if errors:
        print(f"  {len(errors)} of {len(jobs)} voice clips failed. Restart to try them again. {errors[0]}")
    else:
        print(f"  All voices are ready ({len(jobs)} clips).")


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
    numbers = stages()
    n = session.get("stage")
    if n not in numbers:
        n = numbers[0]
    return {"stage": n, "first": n == numbers[0], "final": n == numbers[-1],
            "text": read(STAGES / f"{n}.txt")}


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
        session["stage"] = next(n for n in stages() if n > now["stage"])
        return jsonify(correct=True, state=state())
    i = random.randrange(len(wrong_lines()))
    return jsonify(correct=False, message=wrong_lines()[i], audio=f"/wrong/{i}")


@app.post("/restart")
def restart():
    session.clear()
    return jsonify(state())


@app.get("/image/<int:n>")
def image(n):
    if n > state()["stage"]:
        abort(404)
    return send_file(find(STAGES, n, "jpg", "jpeg", "png", "webp") or abort(404))


@app.get("/audio/<int:n>")
def audio(n):
    if n not in spoken_pages() or n > state()["stage"]:
        abort(404)
    return send_audio(stage_audio, n, narrator(n))


@app.get("/wrong/<int:i>")
def wrong(i):
    return send_audio(wrong_audio, i)


def my_ip():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 80))  # sends nothing, only finds this computer's address
        return s.getsockname()[0]


if __name__ == "__main__":
    if sys.argv[1:] == ["voices"]:  # start.bat voices
        for v in asyncio.run(edge_tts.list_voices()):
            print(v["ShortName"], v["Gender"])
        sys.exit()
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            sys.exit("The game is already running. Close its other window first.")
    if not stages():
        sys.exit("There are no pages yet. Create game/stages/1.txt first, see README.md.")
    # The address can be given by hand: start.bat 192.168.1.20
    URL = f"http://{sys.argv[1] if len(sys.argv) > 1 else my_ip()}:{PORT}/"
    print(f"\n  Players: {URL}\n  QR code: http://localhost:{PORT}/qr\n")
    for n in stages()[:-1]:
        if not codes().get(str(n)):
            print(f"  WARNING: stage {n} has no code in codes.txt")
    threading.Thread(target=prepare_audio, daemon=True).start()
    threading.Timer(1, webbrowser.open, [f"http://localhost:{PORT}/qr"]).start()
    app.run(host="0.0.0.0", port=PORT)
