
import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

EPG = "https://teleonline.github.io/epg/epg.xml.gz"

SOURCES = [
    "https://theitguyglobal.github.io/legalFreeIPTVplaylist/playlist.m3u",
]

def download(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTV/1.0"}
    )
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read().decode("utf-8-sig", errors="replace")

def build():
    entries = []
    seen = set()
    errors = []

    for url in SOURCES:
        try:
            lines = download(url).splitlines()
            i = 0

            while i < len(lines):
                line = lines[i].strip()

                if not line.startswith("#EXTINF:"):
                    i += 1
                    continue

                block = [line]
                i += 1

                while i < len(lines):
                    item = lines[i].strip()
                    i += 1

                    if not item:
                        continue

                    if item.startswith("#"):
                        block.append(item)
                        continue

                    if item in seen:
                        break

                    seen.add(item)
                    entries.extend(block)
                    entries.append(item)
                    break

        except Exception as error:
            errors.append(f"{url}: {error}")

    header = f'#EXTM3U x-tvg-url="{EPG}"\n'

    playlist = header + "\n".join(entries) + "\n"

    (OUT / "playlist.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "index.m3u").write_text(
        playlist, encoding="utf-8"
    )

    report = (
        f"Build time: {datetime.now(timezone.utc).isoformat()}\n"
        f"Entries: {len(entries) // 2}\n"
        f"Unique streams: {len(seen)}\n"
        f"Errors:\n" + "\n".join(errors)
    )

    (OUT / "build-report.txt").write_text(
        report, encoding="utf-8"
    )

    print(report)

if __name__ == "__main__":
    build()
