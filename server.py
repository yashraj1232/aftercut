"""Run Aftercut on the Windows loopback interface."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import re
import shutil
import sys
from threading import RLock
from time import time
from urllib.parse import unquote, urlsplit
from uuid import uuid4
import webbrowser

import pipeline as media
import youtube


ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
DEMO = ROOT / "demo" / "coastal-run.mp4"
MAX_UPLOAD = 8 * 1024 ** 3
EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
IDENTIFIER = "[0-9a-f]{32}"
CLIP_FILE = r"(?:clip-\d+|preview-[0-9a-f]{32}|export-[0-9a-f]{32})\.(?:mp4|jpg|srt)"
PROFILES = {"balanced", "action", "reactions"}
MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".srt": "application/x-subrip; charset=utf-8",
        ".mp4": "video/mp4", ".ttf": "font/ttf"}


class BadRequest(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def number(value, low, high, label):
    if type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high:
        raise BadRequest(f"{label} must be between {low} and {high}.")
    return value


def analysis_settings(values):
    if not isinstance(values, dict):
        raise BadRequest("Invalid analysis settings.")
    length = number(values.get("length", 18), 5, 60, "Clip length")
    count = number(values.get("count", 3), 1, 6, "Clip count")
    profile = values.get("profile", "balanced")
    captions = values.get("captions", True)
    if not isinstance(profile, str) or profile not in PROFILES or not isinstance(captions, bool):
        raise BadRequest("Choose a valid analysis profile and caption option.")
    return {"length": float(length), "count": int(count), "profile": profile, "captions": captions}


class Studio:
    def __init__(self, data):
        self.data = data
        self.data.mkdir(exist_ok=True, parents=True)
        self.support = media.capabilities()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="aftercut")
        self.lock = RLock()
        self.projects = {}
        self.renders = {}
        for file in data.glob("*/project.json"):
            if not re.fullmatch(IDENTIFIER, file.parent.name):
                continue
            try:
                project = json.loads(file.read_text(encoding="utf-8"))
                if not isinstance(project, dict) or project["id"] != file.parent.name:
                    continue
                self.projects[project["id"]] = project
                if project["state"] in {"queued", "analyzing", "downloading", "exporting"}:
                    self.update(project["id"], state="error",
                                message="Analysis was interrupted. Import the recording again to retry.")
            except (OSError, ValueError, KeyError, TypeError):
                continue

    def update(self, ID, **fields):
        with self.lock:
            self.projects[ID].update(fields)
            target = self.data / ID / "project.json"
            temp = target.with_suffix(".json.tmp")
            temp.write_text(json.dumps(self.projects[ID], ensure_ascii=False), encoding="utf-8")
            temp.replace(target)

    def start(self, ID, name, saved_name, params, size, demo):
        with self.lock:
            self.projects[ID] = {}
            self.update(ID, id=ID, name=name, source=saved_name, size=size, demo=demo,
                        settings=params, created=time(), state="queued", progress=2, message="Queued for analysis")
            self.pool.submit(self.analyze, ID)
            return dict(self.projects[ID])

    def analyze(self, ID):
        project = self.get(ID)
        directory = self.data / ID
        self.update(ID, state="analyzing")
        try:
            if project.get("youtube"):
                self.update(ID, state="downloading")
                saved, title, size = youtube.download(
                    project["youtube"], directory,
                    lambda progress, message: self.update(ID, progress=progress, message=message))
                self.update(ID, source=saved, name=title, size=size, state="analyzing")
                project = self.get(ID)
            result = media.analyze(directory, directory / project["source"], project["settings"],
                                   self.support, lambda progress, message, **extras:
                                   self.update(ID, progress=progress, message=message, **extras))
            if project.get("youtube"):
                track = json.loads((directory / "track.json").read_text(encoding="utf-8"))
                for index, clip in enumerate(result["clips"]):
                    self.update(ID, state="exporting", progress=80 + round(19 * index / len(result["clips"])),
                                message=f"Exporting clip {index + 1} of {len(result['clips'])}")
                    name = f"export-{uuid4().hex}"
                    cues = media.srt_cues(clip["srt"], clip["end"] - clip["start"])
                    media.render(directory, directory / project["source"], track, clip, cues,
                                 f"{name}.mp4", 1080)
                    clip["export"] = f"{name}.mp4"
                    if cues:
                        (directory / f"{name}.srt").write_text(clip["srt"], encoding="utf-8")
                        clip["exportSrt"] = f"{name}.srt"
            self.update(ID, state="ready", progress=100, message="Highlights ready", **result)
        except Exception as exc:
            print(f"Analysis {ID}: {exc}", file=sys.stderr, flush=True)
            message = str(exc) if isinstance(exc, (media.MediaError, RuntimeError)) and not str(exc).startswith("[") else (
                "Could not analyze this recording. Try a shorter or standard H.264 MP4 recording.")
            self.update(ID, state="error", message=message[:230])

    def import_youtube(self, url, params):
        try:
            url = youtube.canonical_url(url)
        except ValueError as exc:
            raise BadRequest(str(exc)) from exc
        ID = uuid4().hex
        (self.data / ID).mkdir()
        with self.lock:
            self.projects[ID] = {}
            self.update(ID, id=ID, name="YouTube recording", source="", size=0, demo=False,
                        youtube=url, settings=params, created=time(), state="queued",
                        progress=0, message="Queued to import YouTube video")
            self.pool.submit(self.analyze, ID)
            return dict(self.projects[ID])

    def get(self, ID):
        with self.lock:
            if ID not in self.projects:
                raise BadRequest("Recording not found.", 404)
            return dict(self.projects[ID])

    def history(self):
        with self.lock:
            keys = ("id", "name", "state", "created", "demo")
            entries = sorted(self.projects.values(), key=lambda p: p["created"], reverse=True)
            return [{key: p[key] for key in keys} for p in entries[:30]]

    def queue_render(self, ID, clip_id, options):
        project = self.get(ID)
        if project["state"] != "ready":
            raise BadRequest("Wait for analysis to finish before rendering.", 409)
        clip = next((c for c in project["clips"] if c["id"] == clip_id), None)
        if not clip:
            raise BadRequest("Clip not found.", 404)
        duration = project["sourceInfo"]["duration"]
        start = float(number(options.get("start", clip["start"]), 0, duration, "Start"))
        end = float(number(options.get("end", clip["end"]), 0, duration, "End"))
        if not .49 <= end - start <= 60.001:
            raise BadRequest("Select a clip between 0.5 and 60 seconds.")
        mode = options.get("mode", clip["mode"])
        text = options.get("srt", clip["srt"])
        burn = options.get("burn", True)
        pan = number(options.get("pan", .5), 0, 1, "Horizontal position")
        quality = options.get("quality", 1080)
        if (not isinstance(mode, str) or mode not in {"auto", "center", "manual", "fit"} or
                not isinstance(text, str) or len(text) > 14000 or not isinstance(burn, bool) or
                type(quality) is not int or quality not in {640, 720, 1080}):
            raise BadRequest("Invalid reframe, caption, or resolution settings.")
        try:
            cues = media.srt_cues(text, end - start, strict=True)
        except media.MediaError as exc:
            raise BadRequest(str(exc)) from exc
        render_id = uuid4().hex
        settings = {"start": start, "end": end, "mode": mode, "pan": pan, "burn": burn,
                    "srt": media.subtitle_text(cues)}
        preview = quality == 640
        operation = {"id": render_id, "project": ID, "state": "queued", "message": "Queued to render"}
        with self.lock:
            self.renders[render_id] = operation
            self.pool.submit(self.render, render_id, project, clip_id, settings, cues, quality, preview)
            return dict(operation)

    def render(self, render_id, project, clip_id, settings, cues, quality, preview):
        ID = project["id"]
        directory = self.data / ID
        name = f"{'preview' if preview else 'export'}-{render_id}"
        with self.lock:
            self.renders[render_id].update(state="rendering", message="Encoding portrait video")
        try:
            track = json.loads((directory / "track.json").read_text(encoding="utf-8")) if settings["mode"] == "auto" else []
            media.render(directory, directory / project["source"], track, settings,
                         cues if settings["burn"] else [], f"{name}.mp4", quality, preview)
            if preview:
                thumb = f"{name}.jpg"
                media.poster(directory, f"{name}.mp4", min(.4, (settings["end"] - settings["start"]) / 2), thumb)
                with self.lock:
                    clips = self.projects[ID]["clips"]
                    updated = [{**c, **settings, "preview": f"{name}.mp4", "poster": thumb}
                               if c["id"] == clip_id else c for c in clips]
                    self.update(ID, clips=updated)
            if cues and not preview:
                (directory / f"{name}.srt").write_text(settings["srt"], encoding="utf-8")
            with self.lock:
                self.renders[render_id].update(state="ready", message="Render complete", video=f"{name}.mp4",
                                               srt=f"{name}.srt" if cues and not preview else "")
        except Exception as exc:
            print(f"Render {render_id}: {exc}", file=sys.stderr, flush=True)
            with self.lock:
                self.renders[render_id].update(state="error", message="Rendering failed. Check the clip settings and try again.")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Aftercut"

    @property
    def studio(self):
        return self.server.studio

    def log_message(self, *_):
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data:; media-src 'self'; object-src 'none'; frame-ancestors 'none'")
        super().end_headers()

    def guard(self):
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        if self.headers.get("Host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts}):
            raise BadRequest("Open Aftercut using its local address.", 403)

    def json_response(self, data, status=200, head=False):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def size(self, limit):
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError as exc:
            raise BadRequest("Content length is required.", 411) from exc
        if not 0 < size <= limit:
            raise BadRequest("The file or request exceeds the size limit.", 413)
        return size

    def values(self):
        if self.headers.get_content_type() != "application/json":
            raise BadRequest("Use application/json for this action.", 415)
        try:
            values = json.loads(self.rfile.read(self.size(30000)))
        except (ValueError, UnicodeError) as exc:
            raise BadRequest("Invalid settings.") from exc
        if not isinstance(values, dict):
            raise BadRequest("Invalid settings.")
        return values

    def file(self, path, head, attachment=None):
        if not path.is_file():
            raise BadRequest("File not found.", 404)
        size = path.stat().st_size
        first, last = 0, size - 1
        partial = self.headers.get("Range")
        if partial:
            match = re.fullmatch(r"bytes=(\d{0,19})-(\d{0,19})", partial)
            if match and match[1]:
                first = int(match[1])
                last = min(last, int(match[2])) if match[2] else last
            elif match and match[2]:
                first = max(0, size - int(match[2]))
            else:
                first = size
            if first > last:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", MIME.get(path.suffix) or mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(last - first + 1))
        self.send_header("Cache-Control", "private, max-age=3600" if path.suffix in {".mp4", ".jpg", ".webp", ".ttf"} else "no-cache")
        if partial:
            self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        self.end_headers()
        if not head:
            with path.open("rb") as stream:
                stream.seek(first)
                remaining = last - first + 1
                while remaining:
                    data = stream.read(min(remaining, 256 * 1024))
                    if not data:
                        break
                    self.wfile.write(data)
                    remaining -= len(data)

    def upload(self):
        if self.headers.get_content_type() != "application/octet-stream":
            raise BadRequest("Choose a recording to upload.", 415)
        size = self.size(MAX_UPLOAD)
        name = unquote(self.headers.get("X-Filename", "")).replace("\\", "/").split("/")[-1]
        suffix = Path(name).suffix.lower()
        if suffix not in EXTENSIONS or len(name) > 240 or any(ord(c) < 32 for c in name):
            raise BadRequest("Choose an MP4, MOV, MKV, WebM, or M4V recording.")
        try:
            params = analysis_settings(json.loads(self.headers.get("X-Analysis", "{}")))
        except ValueError as exc:
            raise BadRequest("Invalid analysis settings.") from exc
        if shutil.disk_usage(self.studio.data).free < size + 128 * 1024 ** 2:
            raise BadRequest("There is insufficient disk space for this recording and its clips.", 507)
        ID = uuid4().hex
        directory = self.studio.data / ID
        directory.mkdir()
        saved = f"source{suffix}"
        target = directory / saved
        try:
            with target.open("xb") as stream:
                remaining = size
                while remaining:
                    chunk = self.rfile.read(min(remaining, 1024 ** 2))
                    if not chunk:
                        raise BadRequest("The upload ended early. Select the file again.")
                    stream.write(chunk)
                    remaining -= len(chunk)
        except (OSError, BadRequest):
            target.unlink(missing_ok=True)
            directory.rmdir()
            raise
        return self.studio.start(ID, name, saved, params, size, False)

    def dispatch(self, head=False):
        self.guard()
        parts = urlsplit(self.path)
        path = parts.path
        if self.command == "POST":
            if path == "/api/youtube":
                values = self.values()
                self.json_response(self.studio.import_youtube(values.get("url"),
                                   analysis_settings(values.get("settings", {}))), 202)
                return
            if path == "/api/upload":
                self.json_response(self.upload(), 202)
                return
            if path == "/api/demo":
                params = analysis_settings(self.values())
                if not DEMO.is_file():
                    raise BadRequest("The original demo recording is missing.", 404)
                ID = uuid4().hex
                directory = self.studio.data / ID
                directory.mkdir()
                shutil.copyfile(DEMO, directory / "source.mp4")
                self.json_response(self.studio.start(ID, "Coastal run · synthetic demo.mp4", "source.mp4",
                                                      params, DEMO.stat().st_size, True), 202)
                return
            match = re.fullmatch(f"/api/projects/({IDENTIFIER})/clips/(\\d{{1,2}})/render", path)
            if match:
                self.json_response(self.studio.queue_render(match[1], int(match[2]), self.values()), 202)
                return
            raise BadRequest("Action not found.", 404)
        if path == "/api/health":
            self.json_response({"app": "Aftercut Studio", **self.studio.support,
                                "demo": DEMO.is_file(), "maxBytes": MAX_UPLOAD}, head=head)
        elif path == "/api/projects":
            self.json_response(self.studio.history(), head=head)
        elif match := re.fullmatch(f"/api/projects/({IDENTIFIER})", path):
            self.json_response(self.studio.get(match[1]), head=head)
        elif match := re.fullmatch(f"/api/renders/({IDENTIFIER})", path):
            with self.studio.lock:
                render = dict(self.studio.renders.get(match[1], {}))
            if not render:
                raise BadRequest("Render not found.", 404)
            self.json_response(render, head=head)
        elif match := re.fullmatch(f"/media/({IDENTIFIER})/({CLIP_FILE})", path):
            project = self.studio.get(match[1])
            filename = match[2]
            attachment = None
            if parts.query == "download":
                stem = re.sub(r"[^a-z0-9]+", "-", Path(project["name"]).stem.lower()).strip("-")[:60]
                file_id = filename.split("-")[1].split(".")[0][:8]
                attachment = f"aftercut-{stem or 'clip'}-{file_id}{Path(filename).suffix}"
            self.file(self.studio.data / match[1] / filename, head, attachment)
        elif path == "/":
            self.file(STATIC / "index.html", head)
        elif match := re.fullmatch(r"/static/([A-Za-z0-9._-]+)", path):
            if match[1] in {".", ".."}:
                raise BadRequest("File not found.", 404)
            self.file(STATIC / match[1], head)
        else:
            raise BadRequest("Page not found.", 404)

    def handle_request(self, head=False):
        try:
            self.connection.settimeout(300)
            self.dispatch(head)
        except BadRequest as exc:
            if self.command == "POST":
                self.close_connection = True
            self.json_response({"error": str(exc)}, exc.status, head)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as exc:
            print(f"Request error: {exc}", file=sys.stderr, flush=True)
            self.close_connection = True
            self.json_response({"error": "An unexpected local error occurred. Check the terminal and try again."}, 500, head)

    def do_GET(self):
        self.handle_request()

    def do_HEAD(self):
        self.handle_request(head=True)

    def do_POST(self):
        self.handle_request()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--data", type=Path, default=ROOT / "recordings", help="Folder for local recordings and clips")
    parser.add_argument("--open", action="store_true", help="Open the studio in the default browser")
    args = parser.parse_args()
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            studio = Studio(args.data.resolve())
            server.studio = studio
            local_url = f"http://127.0.0.1:{server.server_address[1]}"
            print(f"Aftercut Studio is running at {local_url}", flush=True)
            print("Speech captions: " + ("ready" if studio.support["speech"] else "manual only"), flush=True)
            if args.open:
                webbrowser.open(local_url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nAftercut stopped.")
    except (RuntimeError, OSError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == "__main__":
    main()
