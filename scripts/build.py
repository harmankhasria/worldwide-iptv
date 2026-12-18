import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUT = Path("dist")
OUT.mkdir(exist_ok=True)

EPG = "https://teleonline.github.io/epg/epg.xml.gz"

SOURCES = [
    (
        "LIVE",
        "https://biskyt.github.io/legalFreeIPTVplaylist/live.m3u"
    ),
    (
        "MOVIES",
        "https://biskyt.github.io/legalFreeIPTVplaylist/movies.m3u"
    ),
    (
        "MOVIES",
        "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/movies.m3u"
    ),
    (
        "SERIES",
        "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/series.m3u"
    ),
]

def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTVBuilder/1.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode(
            "utf-8-sig", errors="replace"
        )

def attribute(line, name, default="Unknown"):
    match = re.search(
        rf'{re.escape(name)}="([^"]*)"', line
    )
    return match.group(1).strip() if match else default

def build():
    entries = []
    seen = set()
    errors = []

    for content_type, url in SOURCES:
        try:
            source = download(url)
            lines = source.splitlines()
            i = 0

            while i < len(lines):
                line = lines[i].strip()

                if not line.startswith("#EXTINF:"):
                    i += 1
                    continue

                info = line
                media = None

                for j in range(i + 1, len(lines)):
                    candidate = lines[j].strip()
                    if candidate and not candidate.startswith("#"):
                        media = candidate
                        i = j
                        break

                if not media:
                    i += 1
                    continue

                if media in seen:
                    i += 1
                    continue

                seen.add(media)

                country = attribute(info, "tvg-country")
                language = attribute(info, "tvg-language")
                category = attribute(
                    info, "group-title", content_type
                )

                if category == "Unknown":
                    category = content_type

                group = " | ".join([
                    content_type,
                    country,
                    language,
                    category
                ])

                info = re.sub(
                    r'group-title="[^"]*"',
                    '',
                    info
                )

                info = info.replace(
                    "#EXTINF:",
                    '#EXTINF: group-title="' + group + '" ',
                    1
                )

                entries.extend([info, media])
                i += 1

        except Exception as error:
            errors.append(f"{url}: {error}")

    header = (
        '#EXTM3U x-tvg-url="' + EPG + '"\n'
        '#PLAYLIST: Worldwide Legal IPTV\n'
    )

    playlist = header + "\n".join(entries) + "\n"

    (OUT / "playlist.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "index.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "build-report.txt").write_text(
        "Build time: "
        + datetime.now(timezone.utc).isoformat()
        + "\nEntries: "
        + str(len(entries) // 2)
        + "\nUnique streams: "
        + str(len(seen))
        + "\nErrors:\n"
        + "\n".join(errors),
        encoding="utf-8"
    )

    print("Playlist entries:", len(entries) // 2)
    print("Unique streams:", len(seen))
    print("Source errors:", len(errors))

if __name__ == "__main__":
    build()
