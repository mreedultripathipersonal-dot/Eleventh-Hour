# Run the first study desk

Use Python 3.11+ and Node 22+. From apps/api, install requirements with `python -m pip install -r requirements.txt`, set YOUTUBE_API_KEY in the server environment (YouTube Data API v3 enabled), and run `python -m uvicorn main:app --port 8000`. From apps/web, run `npm install` and `npm run dev`. Open http://localhost:3000. API_ORIGIN can override the default API address.

Preview a video or playlist, open it, select a lecture and enter a timestamp in seconds to save a note or resume point. The first iteration keeps one active course in browser storage. Account sync, automatic playback tracking, AI study tools, lesson segmentation, timers and groups are future milestones.

## Use a phone or tablet

Run the API and web app on the same computer. Start the web client with `npm run dev -- --hostname 0.0.0.0`. On a trusted Wi-Fi network, open http://HOST_LAN_IP:3000 on both devices (replace HOST_LAN_IP with that computer's local address). The host must stay running and allow incoming connections on port 3000. Keep the API on loopback.

After opening a course, choose **Save desk for other devices** and **Show saved key**. On the other device, enter the key and choose **Load saved desk**. Save again after edits and load on the next device. Conflicting saves preserve the local copy. The server uses SQLite at data/desks.sqlite3 by default. Set DESK_DB to a durable file path for hosting. For access across networks, host the web app behind HTTPS with the API reachable through its same-origin rewrite. Treat the key like a password.
