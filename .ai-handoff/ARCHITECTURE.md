# Architecture

Project root is outputs/aftercut within the current workspace.

- server.py serves local HTTP, uploaded recordings, job progress, previews and exports.
- pipeline.py uses installed FFmpeg and local Whisper/Silero models for signal ranking, captions, reframe and render.
- youtube.py uses bundled yt-dlp and installed Node.js for authorized YouTube imports.
- static/index.html, studio.js and studio.css implement the existing editor.
- recordings/ contains private inputs, project metadata and outputs. Never commit it.
- models/ contains existing small speech models. tools/ contains yt-dlp.

Python 3.13.17 and FFmpeg/FFprobe 9.1 are installed. One processing worker already serializes heavy jobs.
