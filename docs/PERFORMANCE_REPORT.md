# Performance and workflow verification

Windows laptop: Intel Core 5 210H, RTX 3050 Laptop GPU with 4 GB VRAM, 16 GB RAM. Reused Python 3.13.17, FFmpeg/FFprobe 9.1, Node.js, local tiny English Whisper and Silero models. No runtime Python packages or paid inference APIs added.

- One heavy worker serializes input analysis and rendering. Default admission queue: four inputs, one active input per Supabase user; owners retain these hardware limits. Default input size 2 GiB and duration three hours, configurable within server caps.
- Three recent synthetic 44-second sample analyses finished in approximately 59–62 seconds each, including portrait previews and local captions. These are observations on this machine, not estimates for arbitrary gameplay or long uploads.
- The browser workflow produced actual H.264 720×1280 downloads; prior synthetic tests also verified 1080×1920, captions, SRT and silent input handling. Actual GTA VI highlight quality has not been evaluated. Highlight selection uses visual activity, cuts and audio heuristics, not a GTA VI event detector.
- NVENC was probed and failed: installed FFmpeg requires NVENC API 13.1, while the installed driver exposes 13.0. Automatic CPU/libx264 fallback works. No GPU driver was changed. GPU metrics are available; one observed idle temperature was approximately 43°C.
- Latest browser test output and status are recorded in `.ai-handoff/PROJECT_STATUS.md`. Screenshots and downloaded test media are local under ignored `runtime/test-artifacts/`.
- No full three-hour stress test, sustained thermal test, real hosted multi-user load test or live authorized YouTube download-to-export test was completed. Earlier YouTube integration used a synthetic download substitute and a separate real metadata request. Provider restrictions can block imports.
- Percentage/stage progress is implemented; calibrated remaining-time estimates are still pending. RAM is measured, but there is no hard per-process RAM/VRAM sandbox limit.

Development dependencies only: `@electric-sql/pglite@0.6.1`, `playwright-core@1.65.2`. `npm ci` installs the pinned verification tools; application launch itself does not require npm.
