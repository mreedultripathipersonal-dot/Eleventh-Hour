import os
import re
import json
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import urlopen
from urllib.error import URLError
from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Eleventh-Hour", version="0.1.0")


def identify(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    query = parse_qs(parsed.query)
    video = None
    if host == "youtu.be":
        video = parsed.path.strip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            video = query.get("v", [None])[0]
        elif parsed.path != "/playlist":
            raise ValueError("Paste a YouTube video or playlist link.")
    else:
        raise ValueError("Paste a YouTube video or playlist link.")
    playlist = query.get("list", [None])[0]
    if video and not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
        raise ValueError("Invalid video ID.")
    if playlist and not re.fullmatch(r"[\w-]{1,100}", playlist, re.ASCII):
        raise ValueError("Invalid playlist ID.")
    if not (video or playlist):
        raise ValueError("The link has no video or playlist ID.")
    return video, playlist


def youtube(resource, **params):
    key = os.getenv("YOUTUBE_API_KEY")
    if not key:
        raise HTTPException(503, "Set YOUTUBE_API_KEY on the API server to import live courses.")
    endpoint = "https://www.googleapis.com/youtube/v3/" + resource
    try:
        with urlopen(endpoint + "?" + urlencode(dict(params, key=key)), timeout=15) as result:
            return json.load(result)
    except (URLError, TimeoutError):
        raise HTTPException(502, "YouTube could not complete this import. Check quota and try again.") from None


def seconds(duration):
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", duration)
    if not match:
        return None
    return sum(int(value or 0) * unit for value, unit in zip(match.groups(), (86400, 3600, 60, 1)))


@app.get("/api/v1/preview")
def preview(url: str = Query(max_length=2048), scope: str = "auto"):
    try:
        video, playlist = identify(url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if video and playlist and scope == "auto":
        return {"chooseScope": True}
    if scope not in {"auto", "video", "playlist"}:
        raise HTTPException(422, "Invalid import scope.")
    use_list = scope == "playlist" or (scope == "auto" and playlist)
    if not (playlist if use_list else video):
        raise HTTPException(422, "Requested scope is absent from link.")
    ids = []
    title = ""
    if use_list:
        meta = youtube("playlists", part="snippet", id=playlist)["items"]
        if not meta:
            raise HTTPException(404, "Playlist is unavailable.")
        title = meta[0]["snippet"]["title"]
        token = ""
        while True:
            page = youtube("playlistItems", part="contentDetails", playlistId=playlist, maxResults=50, pageToken=token)
            ids.extend(item["contentDetails"]["videoId"] for item in page["items"])
            token = page.get("nextPageToken")
            if not token:
                break
    else:
        ids.append(video)
    videos = []
    for offset in range(0, len(ids), 50):
        batch = ids[offset:offset + 50]
        rows = youtube("videos", part="snippet,contentDetails,status", id=",".join(batch))["items"]
        lookup = {row["id"]: row for row in rows}
        for item in batch:
            row = lookup.get(item)
            if row and row["status"].get("embeddable"):
                videos.append({"id": item, "title": row["snippet"]["title"], "seconds": seconds(row["contentDetails"]["duration"])})
    if not videos:
        raise HTTPException(404, "No playable videos found.")
    return {"id": playlist if use_list else video, "title": title or videos[0]["title"], "videos": videos, "unavailable": len(ids)-len(videos)}

# A private device key grants access to one desk. Only its digest is stored.
from hashlib import sha256
from pathlib import Path
import secrets
import sqlite3
from fastapi import Header
from pydantic import BaseModel, Field


class DeviceSnapshot(BaseModel):
    desk: dict
    revision: int = Field(ge=0)


def device_db():
    location = Path(os.getenv("DESK_DB", "data/desks.sqlite3"))
    location.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(location)
    db.execute("CREATE TABLE IF NOT EXISTS desks (id TEXT PRIMARY KEY, revision INTEGER, body TEXT)")
    return db


def snapshot_body(snapshot):
    body = json.dumps(snapshot.desk, ensure_ascii=False)
    if len(body.encode()) > 2_000_000:
        raise HTTPException(413, "Desk exceeds the sync limit.")
    course = snapshot.desk.get("course", {})
    videos = course.get("videos", []) if isinstance(course, dict) else []
    index = snapshot.desk.get("index")
    if not isinstance(index, int) or not isinstance(videos, list) or not 0 <= index < len(videos):
        raise HTTPException(422, "Invalid desk.")
    return body


def key_id(authorization: str):
    scheme, _, key = authorization.partition(" ")
    if scheme != "Bearer" or not re.fullmatch(r"[A-Za-z0-9_-]{43}", key):
        raise HTTPException(401, "Invalid device key.")
    return sha256(key.encode()).hexdigest()


@app.post("/api/v1/device-desk", status_code=201)
def create_device_desk(snapshot: DeviceSnapshot):
    key = secrets.token_urlsafe(32)
    with device_db() as db:
        db.execute("INSERT INTO desks VALUES (?, 1, ?)", (key_id("Bearer " + key), snapshot_body(snapshot)))
    return {"key": key, "revision": 1}


@app.get("/api/v1/device-desk")
def read_device_desk(authorization: str = Header(default="")):
    with device_db() as db:
        row = db.execute("SELECT revision, body FROM desks WHERE id=?", (key_id(authorization),)).fetchone()
    if not row:
        raise HTTPException(404, "Desk not found.")
    return {"revision": row[0], "desk": json.loads(row[1])}


@app.put("/api/v1/device-desk")
def update_device_desk(snapshot: DeviceSnapshot, authorization: str = Header(default="")):
    with device_db() as db:
        result = db.execute("UPDATE desks SET revision=revision+1, body=? WHERE id=? AND revision=?",
                            (snapshot_body(snapshot), key_id(authorization), snapshot.revision))
        if result.rowcount != 1:
            raise HTTPException(409, "A newer copy exists or the key is invalid. Your local desk is preserved.")
    return {"revision": snapshot.revision + 1}
