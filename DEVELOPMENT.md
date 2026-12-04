# Run the first study desk

Use Python 3.11+ and Node 22+. From apps/api, install requirements with `python -m pip install -r requirements.txt`, set YOUTUBE_API_KEY in the server environment (YouTube Data API v3 enabled), and run `python -m uvicorn main:app --port 8000`. From apps/web, run `npm install` and `npm run dev`. Open http://localhost:3000. API_ORIGIN can override the default API address.

Preview a video or playlist, open it, select a lecture and enter a timestamp in seconds to save a note or resume point. The first iteration keeps one active course in browser storage. Account sync, automatic playback tracking, AI study tools, lesson segmentation, timers and groups are future milestones.
