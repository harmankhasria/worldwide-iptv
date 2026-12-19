
import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

SOURCES = [
    {
        "name": "Nexonic Live",
        "url": "https://nexonic-technologies.github.io/nexonic-iptv/playlists/all.m3u",
        "type": "LIVE TV",
    },
    {
        "name": "IPTV Org Live",
        "url": "https://iptv-org.github.io/iptv/index.m3u",
        "type": "LIVE TV",
    },
    {
        "name": "Nexonic Movies",
        "url": "https://nexonic-technologies.github.io/nexonic-iptv/playlists/vod/movies.m3u",
        "type": "MOVIES",
    },
    {
        "name": "Nexonic Series",
        "url": "https://nexonic-technologies.github.io/nexonic-iptv/playlists/vod/series.m3u",
        "type": "SERIES",
    },
    {
        "name": "Public Domain Movies",
        "url": "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/movies.m3u",
        "type": "MOVIES",
    },
    {
        "name": "Public Domain Series",
        "url": "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/series.m3u",
        "type": "SERIES",
    },
]

ORDER = {"LIVE TV": 0, "MOVIES": 1, "SERIES": 2}

def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTVBuilder/4.0"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read().decode("utf-8-sig", errors="replace")

def attr(line, name, default="Unknown"):
    match = re.search(
        rf'\b{re.escape(name)}="([^"]*)"', line
    )
    return match.group(1).strip() if match else default

def set_attr(line, name, value):
    value = value.replace('"', "'").replace(",", " ")
    pattern = rf'\b{re.escape(name)}="[^"]*"'
    replacement = f'{name}="{value}"'

    if re.search(pattern, line):
        return re.sub(pattern, lambda _: replacement, line, count=1)

    prefix, sep, title = line.partition(",")
    if not sep:
        return line
    return f'{prefix} {replacement},{title}'

def parse(text, forced_type):
    lines = text.splitlines()
    results = []
    guides = set()
    i = 0

    for line in lines:
        if line.strip().startswith("#EXTM3U"):
            for key in ("url-tvg", "x-tvg-url"):
                value = attr(line, key, "")
                if value:
                    guides.update(value.split(","))

    while i < len(lines):
        line = lines[i].strip()
        i += 1

        if not line.startswith("#EXTINF:"):
            continue

        info = line
        extras = []
        stream = None

        while i < len(lines):
            item = lines[i].strip()
            i += 1

            if not item:
                continue

            if item.startswith("#EXTINF:"):
                i -= 1
                break

            if item.startswith("#"):
                extras.append(item)
                continue

            stream = item
            break

        if not stream:
            continue

        content = forced_type

        country = attr(info, "tvg-country")
        language = attr(info, "tvg-language")
        category = attr(info, "group-title", "General")

        if country == "Unknown":
            country = "Unknown"
        if language == "Unknown":
            language = "Unknown"

        group = (
            f"{content} | {country} | "
            f"{language} | {category}"
        )

        info = set_attr(info, "group-title", group)
        info = set_attr(info, "tvg-type", content.lower().replace(" ", ""))

        results.append({
            "type": content,
            "country": country.lower(),
            "language": language.lower(),
            "category": category.lower(),
            "title": info.partition(",")[2].lower(),
            "url": stream,
            "lines": [info] + extras + [stream],
        })

    return results, guides

def build():
    all_entries = []
    seen = set()
    errors = []
    source_counts = Counter()
    guides = set()

    for source in SOURCES:
        try:
            text = download(source["url"])
            entries, source_guides = parse(text, source["type"])

            guides.update(source_guides)

            added = 0

            for entry in entries:
                key = entry["url"]

                if key in seen:
                    continue

                seen.add(key)
                all_entries.append(entry)
                source_counts[source["name"]] += 1
                added += 1

            print(source["name"], "added:", added)

        except Exception as error:
            message = f'{source["name"]}: {error}'
            errors.append(message)
            print("SOURCE ERROR:", message)

    all_entries.sort(
        key=lambda e: (
            ORDER.get(e["type"], 9),
            e["country"],
            e["language"],
            e["category"],
            e["title"],

    EPG_URL = "https://teleonline.github.io/epg/epg.xml.gz"

    header = (
        f'#EXTM3U url-tvg="{EPG_URL}" '
        f'x-tvg-url="{EPG_URL}"'
    )

    output = [header]

    for entry in all_entries:
        output.extend(entry["lines"])

    playlist = "\n".join(output) + "\n"

    (OUT / "playlist.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "index.m3u").write_text(
        playlist, encoding="utf-8"
    )

    counts = Counter(e["type"] for e in all_entries)

    report = [
        "Build time: " + datetime.now(timezone.utc).isoformat(),
        "Total entries: " + str(len(all_entries)),
        "Unique streams: " + str(len(seen)),
        "Live TV: " + str(counts["LIVE TV"]),
        "Movies: " + str(counts["MOVIES"]),
        "Series: " + str(counts["SERIES"]),
        "EPG feed URLs: " + str(len(guides)),
        "",
        "SOURCE COUNTS:",
    ]

    for name, count in source_counts.items():
        report.append(f"{name}: {count}")

    report.extend(["", "Errors:"])
    report.extend(errors if errors else ["None"])

    (OUT / "build-report.txt").write_text(
        "\n".join(report) + "\n", encoding="utf-8"
    )

    print("\n".join(report))

    if not all_entries:
        raise RuntimeError("No playlist entries were downloaded.")

if __name__ == "__main__":
    build()
