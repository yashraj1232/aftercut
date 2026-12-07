# Aftercut Studio

This project includes a responsive SaaS site, dashboard/admin UI, Supabase migrations, and a protected local clipping studio. On this Windows machine Supabase Auth is configured through the ignored `.env`; never commit or display that file. The app is a local beta, and public deployment is blocked pending the checks in [security](docs/SECURITY_REPORT.md) and [deployment](docs/DEPLOYMENT.md). See [setup](docs/SETUP.md), [performance](docs/PERFORMANCE_REPORT.md) and [billing](docs/BILLING.md). Payments remain disabled.

Aftercut turns local gameplay recordings into editable 9:16 highlights. It is an independent creator tool geared toward long open-world sessions and GTA VI recordings.

## Launch on Windows

Double-click `Launch Aftercut.cmd` or open PowerShell in this folder and run:

```powershell
python -B server.py --open
```

The studio listens at [127.0.0.1:8766](http://127.0.0.1:8766/). If you started it in a terminal, keep that terminal open and use Ctrl+C to stop it. If another app is using the port, run `python -B server.py --port 8768 --open`.

This PC has Python 3.13.17 and full FFmpeg/FFprobe 9.1 on PATH. The application uses the Python standard library. An FFmpeg build with H.264 encoding via `libx264` and subtitle rendering via `libass` is required. Use a build with the `whisper` audio filter for automatic captions. The model files are included.

## Make a clip

Paste a YouTube video link and choose **Create clips automatically**. Aftercut imports the video, selects highlights, reframes them, generates English captions, and prepares 1080p MP4 and SRT downloads automatically. Each highlight has a ready download when processing finishes. Use videos you own or have permission to reuse. This import uses the bundled open-source yt-dlp and requires internet access. YouTube restrictions or sign-in requirements can prevent an import. Completed public videos up to three hours are supported, with downloads limited to 1080p and a 2 GiB default size cap.

1. Open **Try sample** to run the pipeline on the original synthetic recording, or import an authorized gameplay recording and select **Analyze recording**.
2. Choose a highlight. Play its portrait preview and review the source in and out points, signal labels, and captions.
3. Choose **Follow motion**, **Center crop**, **Manual position**, or **Fit with blurred fill**. Open **Edit captions** to correct or add SRT cues. Cue times are relative to the in point. Adjust them after trimming if needed.
4. Choose **Update preview** to save those edits to the recording workspace. Choose **Render MP4** and download the portrait video and optional SRT. Exports use H.264 at 30 fps with AAC audio when present.

**Recordings** reopens analyzed sessions. Copies of imported recordings, generated previews, and exports are stored under `recordings/` in this folder. Use `--data "D:\Aftercut Media"` to direct new sessions to another folder. Local-file analysis works offline. YouTube imports contact YouTube to retrieve the selected video, and all subsequent analysis runs on this PC.

## What the analyzer does

- Samples frame changes, cut-like transitions, audio energy, and sudden audio changes. Profiles adjust how those signals are weighted. The recording overview shows relative activity. Clip scores are relative signal rankings.
- Ranks candidate windows, gives them lead-in time, and suppresses substantially overlapping windows. A quiet recording gets a clip labeled **Manual review**.
- Estimates a horizontally smoothed portrait crop from regions with concentrated visual movement. Large camera pans, embedded HUDs, overlays, and scenes with several moving subjects can mislead the crop. Center, manual, and fit modes provide alternatives.
- Runs the bundled English Whisper model on the selected clips when there is audio, with local voice activity detection. Overlapping voices, loud game audio, accents, and short speech can reduce accuracy.

The heuristics were developed against the bundled 44-second synthetic recording. GTA VI footage is needed to assess their accuracy for the game. The scanner does not identify individual missions, characters, chases, or other game events. Supported file extensions are MP4, MOV, MKV, WebM, and M4V, subject to FFmpeg codec support. The uploader defaults to 2 GiB (configurable up to the 8 GiB server cap); the analyzer accepts videos from 0.5 seconds to the configured duration limit. Analysis is CPU-based. Encoding probes NVENC and falls back to libx264; this laptop needs the CPU fallback.

## Verified on this PC

- The YouTube form, URL validation, automatic captions, 1080p exports, and persisted download links passed using a synthetic source substituted for the download. A live public YouTube metadata request succeeded. A complete download-to-export run from a user-provided YouTube link remains unverified.

- In Microsoft Edge, the sample produced three candidate clips covering the planted activity near 10, 26, and 40 seconds. The end-to-end check included local file upload, portrait playback, an edited fit-mode preview, 720 × 1280 MP4 and SRT downloads, and reopening a recording from history. The page also loaded at a mobile viewport without horizontal overflow.
- A silent portrait fixture produced a manual-review clip. FFprobe verified the 1080 × 1920 H.264 export. A decoded-frame comparison confirmed burned captions, and the SRT remained downloadable with burn-in off. The app rejected a corrupt recording and invalid trim and caption settings.
- Whisper transcribed the sample offline. Some words were misheard, so the studio exposes the generated SRT for correction.

## Design and assets

- Unreal Engine 5.8.4 and the Pixel Streaming 2 plugin files were found on this PC. The site uses browser-native CSS perspective and parallax with original rendered artwork. FFmpeg handles the media pipeline locally.
- `static/coastal-run.webp` is original artwork created for this project with built-in image generation. Its brief was a fictional coastal boulevard at blue hour, with a de-badged wedge sports car, palms, wet pavement, and violet lighting. The demo uses digital camera moves over this artwork, synthetic audio, and Windows speech synthesis.
- Barlow Condensed and Geist are included with their SIL Open Font License files. [Barlow Condensed source](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) · [Geist source](https://github.com/google/fonts/tree/main/ofl/geist)
- The MIT-licensed Whisper Tiny English weights and Silero voice-activity model are stored under `models/` with their license notices. [Whisper model](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-tiny.en-q5_1.bin) · [Silero model](https://huggingface.co/ggml-org/whisper-vad/blob/main/ggml-silero-v5.1.2.bin) · [FFmpeg filter documentation](https://ffmpeg.org/ffmpeg-filters.html)
- The bundled yt-dlp executable handles YouTube imports using the installed Node.js runtime. Its license is included in `tools/`. [yt-dlp](https://github.com/yt-dlp/yt-dlp)
