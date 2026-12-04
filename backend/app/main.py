
import os
import asyncio
import httpx

from typing import Optional
from dotenv import load_dotenv
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

app = FastAPI(title="NikkiMUSE API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Для разработки. В production ограничить доменом.
    allow_methods=["*"],
    allow_headers=["*"],
)

telegram_client = None
telegram_lock = asyncio.Lock()


def telegram_enabled():
    required = [
        "TELEGRAM_API_ID",
        "TELEGRAM_API_HASH",
        "TELEGRAM_SOURCES",
    ]

    return all(os.getenv(key) for key in required)


async def get_telegram():
    global telegram_client

    async with telegram_lock:
        if telegram_client and telegram_client.is_connected():
            return telegram_client

        from telethon import TelegramClient

        telegram_client = TelegramClient(
            os.getenv("TELEGRAM_SESSION", "nikki_muse"),
            int(os.environ["TELEGRAM_API_ID"]),
            os.environ["TELEGRAM_API_HASH"],
        )

        await telegram_client.start()
        return telegram_client


def edition_label(text):
    text = text.lower()

    if any(x in text for x in [
        "explicit", "uncensored", "uncut", "original version"
    ]):
        return "Explicit / Original"

    if any(x in text for x in [
        "clean", "radio edit", "censored"
    ]):
        return "Clean / Edited"

    return "Version unverified"


async def search_telegram(query):
    if not telegram_enabled():
        return []

    try:
        client = await get_telegram()
    except Exception as error:
        print("Telegram unavailable:", error)
        return []

    client = await get_telegram()
    sources = [
        x.strip().lstrip("@")
        for x in os.getenv("TELEGRAM_SOURCES", "").split(",")
        if x.strip()
    ]

    results = []

    for source in sources:
        try:
            entity = await client.get_entity(source)

            async for message in client.iter_messages(
                entity, search=query, limit=30
            ):
                media = message.audio or message.document

                if not media:
                    continue

                attrs = getattr(media, "attributes", [])
                title = ""
                artist = ""
                duration = None

                for attr in attrs:
                    title = getattr(attr, "title", None) or title
                    artist = getattr(attr, "performer", None) or artist
                    duration = getattr(attr, "duration", None) or duration

                caption = message.message or ""
                title = title or caption[:100] or "Telegram audio"

                results.append({
                    "id": f"telegram-{entity.id}-{message.id}",
                    "source": "telegram",
                    "title": title,
                    "artist": artist or "Unknown artist",
                    "duration": duration,
                    "edition": edition_label(title + " " + caption),
                    "chat_id": str(entity.id),
                    "message_id": message.id,
                    "source_name": getattr(entity, "title", source),
                })

        except Exception as error:
            print("Telegram source error:", source, error)

    return results


async def search_itunes(query):
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(
            "https://itunes.apple.com/search",
            params={
                "term": query,
                "entity": "song",
                "limit": 25,
            },
        )
        response.raise_for_status()
        data = response.json()

    results = []

    for track in data.get("results", []):
        name = track.get("trackName", "Unknown")
        artist = track.get("artistName", "Unknown")

        results.append({
            "id": f"itunes-{track.get('trackId')}",
            "source": "itunes",
            "title": name,
            "artist": artist,
            "duration": (
                round(track["trackTimeMillis"] / 1000)
                if track.get("trackTimeMillis") else None
            ),
            "edition": edition_label(
                name + " " + track.get("collectionName", "")
            ),
            "preview_url": track.get("previewUrl"),
            "artwork": track.get("artworkUrl100"),
            "store_url": track.get("trackViewUrl"),
        })

    return results


@app.get("/api/health")
async def health():
    return {"status": "online", "app": "NikkiMUSE"}


@app.get("/api/search")
async def search(q: str = Query(min_length=1, max_length=160)):
    telegram_task = search_telegram(q)
    itunes_task = search_itunes(q)

    telegram, itunes = await asyncio.gather(
        telegram_task,
        itunes_task,
        return_exceptions=True,
    )

    telegram = [] if isinstance(telegram, Exception) else telegram
    itunes = [] if isinstance(itunes, Exception) else itunes

    results = telegram + itunes

    # Не подменяем clean-версию оригинальной.
    # Явные метки Explicit/Original повышают приоритет.
    results.sort(
        key=lambda item: (
            "explicit" in item["edition"].lower()
            or "original" in item["edition"].lower(),
            item["source"] == "telegram",
        ),
        reverse=True,
    )

    return {"results": results}


@app.get("/api/lyrics")
async def lyrics(
    track_name: str,
    artist_name: str = "",
    duration: Optional[int] = None,
):
    params = {
        "track_name": track_name,
        "artist_name": artist_name,
    }

    if duration:
        params["duration"] = duration

    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get(
            "https://lrclib.net/api/get",
            params=params,
        )

    if response.status_code == 404:
        return {"found": False, "synced": False}

    response.raise_for_status()
    data = response.json()

    return {
        "found": True,
        "synced": bool(data.get("syncedLyrics")),
        "plainLyrics": data.get("plainLyrics"),
        "syncedLyrics": data.get("syncedLyrics"),
    }
