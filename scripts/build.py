
import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

SOURCE = (
    "https://biskyt.github.io/"
    "legalFreeIPTVplaylist/playlist.m3u"
)

CONTENT_ORDER = {
    "LIVE TV": 0,
    "MOVIES": 1,
    "SERIES": 2,
}

def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTVBuilder/3.0"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read().decode("utf-8-sig", errors="replace")

def get_attr(line, name, default="Unknown"):
    match = re.search(
        rf'\b{re.escape(name)}="([^"]*)"', line
    )
    return match.group(1).strip() if match else default

def set_attr(line, name, value):
    value = value.replace('"', "'").replace(",", " ")
    pattern = rf'\b{re.escape(name)}="[^"]*"'

    if re.search(pattern, line):
        return re.sub(
            pattern,
            lambda _: f'{name}="{value}"',
            line,
            count=1
        )

    prefix, separator, title = line.partition(",")
    if not separator:
        return line

    return f'{prefix} {name}="{value}",{title}'

def classify(info):
    kind = get_attr(info, "tvg-type", "").lower()

    if kind == "movie":
        return "MOVIES"

    if kind == "series":
        return "SERIES"

    return "LIVE TV"

def parse_playlist(source):
    lines = source.splitlines()
    entries = []
    seen = set()
    header = "#EXTM3U"
    index = 0

    for line in lines:
        if line.strip().startswith("#EXTM3U"):
            header = line.strip()
            break

    while index < len(lines):
        line = lines[index].strip()
        index += 1

        if not line.startswith("#EXTINF:"):
            continue

        info = line
        extras = []
        stream = None

        while index < len(lines):
            item = lines[index].strip()
            index += 1

            if not item:
                continue

            if item.startswith("#EXTINF:"):
                index -= 1
                break

            if item.startswith("#"):
                if item.startswith("#EXTVLCOPT:"):
                    extras.append(item)
                continue

            stream = item
            break

        if not stream or stream in seen:
            continue

        seen.add(stream)

        content = classify(info)
        country = get_attr(info, "tvg-country")
        language = get_attr(info, "tvg-language")
        category = get_attr(info, "group-title", "General")

        group = (
            f"{content} | {country} | "
            f"{language} | {category}"
        )

        info = set_attr(info, "group-title", group)

        entries.append({
            "content": content,
            "country": country.lower(),
            "language": language.lower(),
            "category": category.lower(),
            "name": info.partition(",")[2].lower(),
            "lines": [info] + extras + [stream]
        })

    return header, entries

def build():
    errors = []

    try:
        source_text = download(SOURCE)
        header, entries = parse_playlist(source_text)
    except Exception as error:
        errors.append(f"{SOURCE}: {error}")
        entries = []
        header = "#EXTM3U"

    entries.sort(
        key=lambda item: (
            CONTENT_ORDER.get(item["content"], 9),
            item["country"],
            item["language"],
            item["category"],
            item["name"]
        )
    )

    playlist = header + "\n"

    for entry in entries:
        playlist += "\n".join(entry["lines"]) + "\n"

    (OUT / "playlist.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "index.m3u").write_text(
        playlist, encoding="utf-8"
    )

    report = (
        f"Build time: {datetime.now(timezone.utc).isoformat()}\n"
        f"Entries: {len(entries)}\n"
        f"Unique streams: {len(entries)}\n"
        f"Live TV: {sum(e['content'] == 'LIVE TV' for e in entries)}\n"
        f"Movies: {sum(e['content'] == 'MOVIES' for e in entries)}\n"
        f"Series: {sum(e['content'] == 'SERIES' for e in entries)}\n"
        f"Errors:\n" + "\n".join(errors)
    )

    (OUT / "build-report.txt").write_text(
        report, encoding="utf-8"
    )

    print(report)

    if errors:
        raise RuntimeError("Playlist source failed; see build report.")

if __name__ == "__main__":
    build()
