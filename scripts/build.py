import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUT = Path("dist")
OUT.mkdir(exist_ok=True)

EPG = "https://teleonline.github.io/epg/epg.xml.gz"

SOURCES = [
    "https://theitguyglobal.github.io/legalFreeIPTVplaylist/playlist.m3u",
]

def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTVBuilder/2.0"}
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read().decode(
            "utf-8-sig", errors="replace"
        )

def get_attr(line, name):
    match = re.search(
        rf'\b{re.escape(name)}="([^"]*)"', line
    )
    return match.group(1).strip() if match else ""

def set_attr(line, name, value):
    pattern = rf'\b{re.escape(name)}="[^"]*"'
    replacement = f'{name}="{value}"'

    if re.search(pattern, line):
        return re.sub(pattern, lambda _: replacement, line, count=1)

    prefix, separator, title = line.partition(",")
    if not separator:
        return line

    return f'{prefix} {replacement},{title}'

def build():
    entries = []
    seen = set()
    errors = []

    for url in SOURCES:
        try:
            lines = download(url).splitlines()
            i = 0

            while i < len(lines):
                info = lines[i].strip()

                if not info.startswith("#EXTINF:"):
                    i += 1
                    continue

                media = None

                for j in range(i + 1, len(lines)):
                    candidate = lines[j].strip()

                    if candidate.startswith("#EXTVLCOPT:"):
                        continue

                    if candidate and not candidate.startswith("#"):
                        media = candidate
                        i = j
                        break

                if not media:
                    i += 1
                    continue

                i += 1

                if media in seen:
                    continue

                seen.add(media)

                content_type = get_attr(info, "tvg-type") or "live"
                country = get_attr(info, "tvg-country") or "Unknown"
                language = get_attr(info, "tvg-language") or "Unknown"
                category = get_attr(info, "group-title") or "General"

                if content_type == "movie":
                    section = "Movies"
                elif content_type == "series":
                    section = "Series"
                else:
                    section = "Live"

                group = (
                    f"{section} | {country} | "
                    f"{language} | {category}"
                )

                info = set_attr(info, "group-title", group)

                entries.extend([info, media])

        except Exception as error:
            errors.append(f"{url}: {error}")

    header = (
        f'#EXTM3U url-tvg="{EPG}"\n'
        "#PLAYLIST: Worldwide Legal IPTV\n"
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
