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
