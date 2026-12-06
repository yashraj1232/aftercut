"""Local gameplay signal analysis, reframing, speech captions, and encoding."""

from array import array
from contextlib import contextmanager
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import config
import resources


ROOT = Path(__file__).resolve().parent
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
MODEL = ROOT / "models" / "ggml-tiny.en-q5_1.bin"
VAD = ROOT / "models" / "ggml-silero-v5.1.2.bin"
FORMATS = "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm"
MAX_DURATION = 3 * 60 * 60
RATE, WIDTH, HEIGHT = 4, 64, 36
SAMPLE_RATE = 4000


class MediaError(Exception):
    pass


def command(executable, args, cwd=None, timeout=2400):
    result = resources.run(
        [executable, *map(str, args)], cwd=cwd, capture_output=True,
        timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        raise MediaError(result.stderr.decode("utf-8", "replace").strip()[-1600:])
    return result.stdout


def source_options(path):
    return ["-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATS, "-i", path]


def ffmpeg(args, cwd=None, timeout=2400):
    return command(FFMPEG, ["-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args], cwd, timeout)


def capabilities():
    if not FFMPEG or not FFPROBE:
        raise RuntimeError("Install FFmpeg and FFprobe and make them available on PATH.")
    filters = command(FFMPEG, ["-hide_banner", "-filters"], timeout=20).decode()
    encoders = command(FFMPEG, ["-hide_banner", "-encoders"], timeout=20).decode()
    if not re.search(r"\bass\s+V->V", filters) or "libx264 " not in encoders:
        raise RuntimeError("Aftercut requires a full FFmpeg build with libass and libx264.")
    return {"speech": bool(MODEL.is_file() and re.search(r"\bwhisper\s+A->A", filters))}


def describe(path):
    try:
        data = json.loads(command(FFPROBE, [
            "-v", "error", *source_options(path), "-show_streams", "-show_format", "-of", "json",
        ], timeout=45))
        streams = data["streams"]
        video = next(s for s in streams if s["codec_type"] == "video" and not s["disposition"]["attached_pic"])
        duration = float(video.get("duration") or data["format"]["duration"])
        width, height = video["width"], video["height"]
    except (KeyError, ValueError, StopIteration, MediaError, subprocess.TimeoutExpired) as exc:
        raise MediaError("This file could not be read as a supported video recording.") from exc
    if not .5 <= duration <= MAX_DURATION or min(width, height) < 2 or max(width, height) > 8192:
        raise MediaError("Use a video between 0.5 seconds and 3 hours, up to 8192 pixels on either side.")
    rotation = next((s.get("rotation", 0) for s in video.get("side_data_list", []) if "rotation" in s), 0)
    try:
        sar = float(Fraction(video.get("sample_aspect_ratio", "1:1").replace(":", "/")))
        fps = float(Fraction(video["avg_frame_rate"]))
    except (ValueError, ZeroDivisionError, KeyError):
        sar, fps = 1, 0
    if sar <= 0:
        sar = 1
    width = round(width * sar)
    if abs(round(rotation / 90)) % 2:
        width, height = height, width
    return {"duration": round(duration, 3), "width": width, "height": height,
            "fps": round(fps, 1), "audio": any(s["codec_type"] == "audio" for s in streams)}


@contextmanager
def samples(path, options, size):
    with tempfile.TemporaryFile() as log, subprocess.Popen(
        [FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error",
         *map(str, source_options(path)), "-t", str(MAX_DURATION), *map(str, options), "pipe:1"],
        stdout=subprocess.PIPE, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as process:
        with resources.watching(process):
            try:
                yield iter(lambda: process.stdout.read(size), b"")
                if process.wait(timeout=30):
                    log.seek(0)
                    raise MediaError(log.read().decode("utf-8", "replace")[-1000:])
            finally:
                if process.poll() is None:
                    process.kill()


def motion_track(path):
    events = []
    prior = None
    position = .5
    options = ["-map", "0:V:0", "-an", "-vf",
               f"fps={RATE},scale={WIDTH}:{HEIGHT}:flags=area,format=gray", "-f", "rawvideo"]
    with samples(path, options, WIDTH * HEIGHT) as frames:
        for frame in frames:
            if len(frame) != WIDTH * HEIGHT:
                break
            if prior is None:
                prior = frame
                events.append((0, 0, position))
                continue
            # Ignoring the outer bands reduces changes from common HUD placements.
            changes = [0] * 8
            for y in range(5, HEIGHT - 5):
                row = y * WIDTH
                for x in range(4, WIDTH - 4):
                    changes[x // 8] += abs(frame[row + x] - prior[row + x])
            counts = [104, 208, 208, 208, 208, 208, 208, 104]
            density = [total / count for total, count in zip(changes, counts)]
            delta = sum(changes) / sum(counts)
            # Sudden global luminance changes are more useful as cuts than for tracking.
            mean_shift = abs(sum(frame) - sum(prior)) / len(frame)
            cut = min(1, max(0, (delta - 23) / 30))
            motion = max(0, delta - mean_shift * .68) * (1 - .55 * cut)
            floor = statistics.median(density)
            weights = [max(0, value - floor - 2) * .72 ** abs(i - 3.5) for i, value in enumerate(density)]
            total = sum(weights)
            anchor = sum((i + .5) / 8 * w for i, w in enumerate(weights)) / total if total > 8 and cut < .5 else .5
            position += min(.065, max(-.065, (anchor - position) * .22))
            events.append((motion, cut, round(position, 3)))
            prior = frame
    if not events:
        raise MediaError("No decodable video frames were found.")
    return events


def audio_track(path):
    energies = []
    with samples(path, ["-map", "0:a:0", "-vn", "-ac", "1", "-ar", SAMPLE_RATE, "-f", "s16le"],
                 SAMPLE_RATE // RATE * 2) as chunks:
        for chunk in chunks:
            pcm = array("h", chunk[:len(chunk) // 2 * 2])
            if pcm:
                energies.append(math.sqrt(sum(value * value for value in pcm) / len(pcm)) / 32768)
    return energies


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * fraction)]


def make_candidates(track, energies, duration, length, count, profile):
    motion = [entry[0] for entry in track]
    motion_base = percentile(motion, .5)
    motion_scale = max(7, percentile(motion, .9) - motion_base)
    audio = [energies[i] if i < len(energies) else 0 for i in range(len(track))]
    audio_base = percentile(audio, .5)
    audio_scale = max(.05, percentile(audio, .9) - audio_base)
    wm, wa, wc = {"balanced": (.52, .35, .13), "action": (.68, .24, .08),
                  "reactions": (.32, .58, .10)}[profile]
    scores, signals = [], []
    for i, (movement, cut, _) in enumerate(track):
        baseline = audio[max(0, i - RATE * 2):i]
        local_audio = statistics.median(baseline) if baseline else audio_base
        visual = min(1.3, max(0, movement - motion_base * .67) / motion_scale)
        loudness = max(0, audio[i] - audio_base * .75)
        onset = max(0, audio[i] - max(.012, local_audio))
        sound = min(1.3, (.52 * loudness + .48 * onset) / audio_scale)
        scores.append(visual * wm + sound * wa + cut * wc)
        signals.append((visual, sound, cut))
    smoothed = []
    for i, score in enumerate(scores):
        vicinity = scores[max(0, i - 3):i + 4]
        sustained = scores[max(0, i - RATE):i + RATE + 1]
        smoothed.append(.34 * score + .43 * statistics.fmean(vicinity) + .23 * statistics.fmean(sustained))
    # Exclude neighboring windows so a single sustained event does not fill the list.
    indices = sorted(range(len(track)), key=lambda i: smoothed[i], reverse=True)
    clips = []
    length = min(length, duration)
    threshold = max(.105, percentile(smoothed, .55) * 1.33)
    for idx in indices:
        if len(clips) >= count or smoothed[idx] < threshold:
            break
        peak = min(duration, idx / RATE)
        start = max(0, min(duration - length, peak - length * .34))
        end = min(duration, start + length)
        if any(max(0, min(end, c["end"]) - max(start, c["start"])) > length * .28 for c in clips):
            continue
        moment = signals[max(0, idx - 3):idx + 4]
        visual, sound, cut = (max(part) for part in zip(*moment))
        if visual >= .32 and sound >= .35:
            title = "Motion + audio spike"
        elif sound * wa > visual * wm and sound * wa >= cut * wc:
            title = "Audio spike"
        else:
            title = "Scene change" if cut * wc > visual * wm else "Fast movement"
        reasons = [label for value, label in [(visual, "Motion burst"), (sound, "Audio spike"),
                   (cut, "Scene change")] if value >= .32]
        clips.append({"start": round(start, 3), "end": round(end, 3), "peak": round(peak, 2),
                      "score": round(100 * min(1, smoothed[idx] / 1.1)), "title": title, "reasons": reasons})
    if not clips:
        clips.append({"start": 0, "end": length, "peak": min(length / 2, duration), "score": 0,
                      "title": "Manual review", "reasons": ["No strong signal"]})
    for index, clip in enumerate(clips, 1):
        clip["id"] = index
    # Max pooling preserves short peaks when rendering a long recording's overview.
    bins = min(120, len(smoothed))
    envelope = [round(max(smoothed[i * len(smoothed) // bins:(i + 1) * len(smoothed) // bins]), 3)
                for i in range(bins)]
    return clips, envelope


def clock_value(text):
    hours, minutes, seconds = text.replace(",", ".").split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def srt_cues(content, duration, strict=False):
    content = content.strip().lstrip("\ufeff")
    cues = []
    for block in re.split(r"\n\s*\n", content.replace("\r", "")):
        if not block.strip():
            continue
        lines = block.splitlines()
        timing = re.fullmatch(
            r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}[,.]\d{3})",
            lines[1].strip() if len(lines) > 1 and lines[0].strip().isdigit() else lines[0].strip(),
        )
        if not timing:
            if strict:
                raise MediaError("Each caption needs an SRT timestamp, followed by its text.")
            continue
        start, end = map(clock_value, timing.groups())
        text = " ".join(lines[2:] if lines[0].strip().isdigit() else lines[1:]).strip()
        if start >= end or start >= duration or (strict and end > duration + .05):
            if strict:
                raise MediaError("Caption times must be in order and inside the selected clip.")
            continue
        if text:
            cues.append((start, min(end, duration), text[:200]))
    return sorted(cues)


def timestamp(seconds, vtt=False):
    ms = round(seconds * 1000)
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    sec, ms = divmod(ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{sec:02d}{'.' if vtt else ','}{ms:03d}"


def subtitle_text(cues, vtt=False):
    content = "\n\n".join(
        f"{i}\n{timestamp(start, vtt)} --> {timestamp(end, vtt)}\n{text}"
        for i, (start, end, text) in enumerate(cues, 1)
    )
    return ("WEBVTT\n\n" if vtt else "") + content + ("\n" if content else "")


def transcribe(source, start, length):
    model = MODEL.relative_to(ROOT).as_posix()
    vad = f":vad_model={VAD.relative_to(ROOT).as_posix()}" if VAD.is_file() else ""
    content = ffmpeg(
        ["-filter_threads", "4", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", *source_options(source),
         "-map", "0:a:0", "-vn", "-af",
         f"whisper=model={model}:language=en:queue=20:use_gpu=false:format=srt:destination=-{vad}",
         "-f", "null", os.devnull], ROOT, timeout=300,
    )
    return srt_cues(content.decode("utf-8-sig", "replace"), length)


def refine_caption_onsets(cues, energy, clip_start):
    adjusted = []
    for start, end, text in cues:
        first = math.ceil((clip_start + start) * RATE)
        last = min(len(energy), math.ceil((clip_start + end) * RATE))
        # Trim obvious leading silence without guessing speech positions in noisy footage.
        audible = next((i for i in range(first, last) if energy[i] > .009), None)
        if audible is not None and audible - first >= 2:
            start = max(start, audible / RATE - clip_start - .125)
        adjusted.append((start, end, text))
    return adjusted


def crop_curve(track, start, length):
    if not track:
        return ".5"
    step = 1.5
    points = [min(length, i * step) for i in range(math.ceil(length / step) + 1)]
    positions = []
    for moment in points:
        index = min(len(track) - 1, round((start + moment) * RATE))
        positions.append(statistics.fmean(track[max(0, index - 3):index + 4]))
    # Ramp between smoothed positions, using escaped commas for FFmpeg expressions.
    expr = f"{positions[0]:.3f}"
    for i, (a, b) in enumerate(zip(points, points[1:])):
        delta = positions[i + 1] - positions[i]
        if abs(delta) >= .004:
            expr += f"+({delta:.4f})*clip((t-{a:.3f})/{b-a:.3f}\\,0\\,1)"
    return expr


def ass_text(cues):
    from textwrap import wrap

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 540
PlayResY: 960
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Gameplay,Arial,35,&H00FFFFFF,&H00FFFFFF,&H00100915,&H90100915,-1,0,0,0,100,100,0,0,1,3,1,2,44,44,138,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for start, end, value in cues:
        plain = value.replace("\\", "＼").replace("{", "｛").replace("}", "｝")
        # Split long Whisper segments into short, readable overlays.
        wrapped = wrap(plain, width=24)
        pairs = [wrapped[i:i + 2] for i in range(0, len(wrapped), 2)]
        for i, pair in enumerate(pairs):
            a = timestamp(start + (end - start) * i / len(pairs), True)[:-1]
            b = timestamp(start + (end - start) * (i + 1) / len(pairs), True)[:-1]
            if a != b:
                text = r"\N".join(pair)
                lines.append(f"Dialogue: 0,{a},{b},Gameplay,,0,0,0,,{text}\n")
    return header + "".join(lines)


def render(directory, source, track, settings, cues, output, resolution, preview=False):
    width, height = {640: (360, 640), 720: (720, 1280), 1080: (1080, 1920)}[resolution]
    start, end = settings["start"], settings["end"]
    length = end - start
    mode = settings["mode"]
    filtergraph = "scale=trunc(iw*sar/2)*2:trunc(ih/2)*2,setsar=1"
    if mode == "fit":
        filtergraph += (f",split[full][fg];[full]scale={width}:{height}:force_original_aspect_ratio=increase:"
                        f"force_divisible_by=2,crop={width}:{height},gblur=sigma=18,eq=brightness=-0.18[bg];"
                        f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2"
                        "[front];[bg][front]overlay=(W-w)/2:(H-h)/2")
    else:
        anchor = (crop_curve(track, start, length) if mode == "auto" else
                  f"{settings.get('pan', .5):.4f}" if mode == "manual" else ".5")
        filtergraph += (",crop=w='max(2,trunc(min(iw,ih*9/16)/2)*2)':"
                        "h='max(2,trunc(min(ih,iw*16/9)/2)*2)':"
                        f"x='clip(iw*({anchor})-ow/2,0,iw-ow)':y='(ih-oh)/2',scale={width}:{height}")
    filtergraph += ",setsar=1,fps=30"
    if cues:
        caption_file = output.replace(".mp4", ".ass")
        (directory / caption_file).write_text(ass_text(cues), encoding="utf-8")
        filtergraph += f",ass={caption_file}"
    filtergraph += ",format=yuv420p[out]"
    temporary = output.replace(".mp4", ".part.mp4")
    encoding = ["-c:v","libx264","-threads","4","-preset","ultrafast" if preview else "veryfast",
                "-crf","23" if preview else "20"]
    if not preview and config.ENCODER in {"auto","nvenc"} and nvenc_available():
        encoding = ["-c:v","h264_nvenc","-preset","p4","-rc","vbr","-cq","23","-b:v","0"]
    try:
        ffmpeg(["-ss", f"{start:.3f}", *source_options(source.name), "-t", f"{length:.3f}",
                "-filter_complex_threads", "2", "-filter_complex", f"[0:V:0]{filtergraph}",
                "-map", "[out]", "-map", "0:a:0?", *encoding,
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-map_metadata", "-1",
                "-map_chapters", "-1", temporary], directory)
        (directory / temporary).replace(directory / output)
    finally:
        (directory / temporary).unlink(missing_ok=True)
        (directory / output.replace(".mp4", ".ass")).unlink(missing_ok=True)


def poster(directory, output, time, filename):
    ffmpeg(["-ss", f"{time:.3f}", *source_options(output), "-frames:v", "1", "-q:v", "4", filename], directory)


def analyze(directory, source, params, support, update):
    data = describe(source)
    if data["duration"]>params.get("max_duration",MAX_DURATION):
        raise MediaError("Recording exceeds the configured duration limit.")
    update(12, "Scanning frame motion and cuts", sourceInfo=data)
    track = motion_track(source)
    update(40, "Measuring audio peaks")
    energies = audio_track(source) if data["audio"] else []
    clips, envelope = make_candidates(track, energies, data["duration"], params["length"],
                                      params["count"], params["profile"])
    (directory / "track.json").write_text(json.dumps([row[2] for row in track]), encoding="utf-8")
    for index, clip in enumerate(clips):
        progress = 51 + round(index * 46 / len(clips))
        current = f"highlight {index + 1} of {len(clips)}"
        length = clip["end"] - clip["start"]
        cues = []
        warning = ""
        if params["captions"] and support["speech"] and data["audio"]:
            update(progress, f"Transcribing {current}")
            try:
                cues = refine_caption_onsets(transcribe(source, clip["start"], length),
                                             energies, clip["start"])
                if not cues:
                    warning = "No speech was detected in this cut."
            except (MediaError, subprocess.TimeoutExpired):
                warning = "Automatic captions failed for this cut. You can add captions manually."
        elif params["captions"]:
            warning = ("This recording has no audio track." if not data["audio"]
                       else "Local speech model unavailable. You can add captions manually.")
        clip["srt"] = subtitle_text(cues)
        clip["captionNote"] = warning
        clip["mode"] = "auto"
        clip["pan"] = .5
        clip["burn"] = True
        clip["preview"] = f"clip-{clip['id']}.mp4"
        clip["poster"] = f"clip-{clip['id']}.jpg"
        update(progress + 5, f"Reframing {current}")
        render(directory, source, [entry[2] for entry in track], clip, cues, clip["preview"], 640, True)
        poster(directory, clip["preview"], min(max(.02, length - .15), clip["peak"] - clip["start"]), clip["poster"])
    return {"clips": clips, "envelope": envelope}


_nvenc = None


def nvenc_available():
    global _nvenc
    if _nvenc is None:
        try:
            ffmpeg(["-f","lavfi","-i","color=s=128x128:d=0.1","-c:v","h264_nvenc","-f","null",os.devnull],timeout=20)
            _nvenc=True
        except (MediaError,subprocess.TimeoutExpired):
            _nvenc=False
    return _nvenc
