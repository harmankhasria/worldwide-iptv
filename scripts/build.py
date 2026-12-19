
import re
import urllib.request
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

OUT = Path("dist")
OUT.mkdir(parents=True, exist_ok=True)

EPG_URL = "https://teleonline.github.io/epg/epg.xml.gz"

SOURCES = [
    ("Nexonic Live", "https://nexonic-technologies.github.io/nexonic-iptv/playlists/all.m3u", "LIVE TV"),
    ("IPTV Org Live", "https://iptv-org.github.io/iptv/index.m3u", "LIVE TV"),
    ("Nexonic Movies", "https://nexonic-technologies.github.io/nexonic-iptv/playlists/vod/movies.m3u", "MOVIES"),
    ("Nexonic Series", "https://nexonic-technologies.github.io/nexonic-iptv/playlists/vod/series.m3u", "SERIES"),
    ("Public Domain Movies", "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/movies.m3u", "MOVIES"),
    ("Public Domain Series", "https://raw.githubusercontent.com/OnlineM3U/publicdomainm3u/main/series.m3u", "SERIES"),
]

ORDER = {"LIVE TV": 0, "MOVIES": 1, "SERIES": 2}


def download(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "WorldwideIPTVBuilder/5.0"}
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


def parse_playlist(text, content_type):
    lines = text.splitlines()
    entries = []
    i = 0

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

        country = get_attr(info, "tvg-country")
        language = get_attr(info, "tvg-language")
        category = get_attr(info, "group-title", "General")

        group = (
            f"{content_type} | {country} | "
            f"{language} | {category}"
        )

        info = set_attr(info, "group-title", group)

        entries.append({
            "type": content_type,
            "country": country.lower(),
            "language": language.lower(),
            "category": category.lower(),
            "title": info.partition(",")[2].lower(),
            "url": stream,
            "lines": [info] + extras + [stream],
        })

    return entries


def build():
    entries = []
    seen = set()
    errors = []
    source_counts = Counter()

    for name, url, content_type in SOURCES:
        try:
            data = download(url)
            source_entries = parse_playlist(data, content_type)

            added = 0

            for entry in source_entries:
                if entry["url"] in seen:
                    continue

                seen.add(entry["url"])
                entries.append(entry)
                source_counts[name] += 1
                added += 1

            print(f"{name}: {added} entries")

        except Exception as error:
            errors.append(f"{name}: {error}")
            print(f"SOURCE ERROR: {name}: {error}")

    entries.sort(
        key=lambda e: (
            ORDER.get(e["type"], 9),
            e["country"],
            e["language"],
            e["category"],
            e["title"],
        )
    )

    header = (
        f'#EXTM3U url-tvg="{EPG_URL}" '
        f'x-tvg-url="{EPG_URL}"'
    )

    output = [header]

    for entry in entries:
        output.extend(entry["lines"])

    playlist = "\n".join(output) + "\n"

    (OUT / "playlist.m3u").write_text(
        playlist, encoding="utf-8"
    )

    (OUT / "index.m3u").write_text(
        playlist, encoding="utf-8"
    )

    counts = Counter(e["type"] for e in entries)

    report = [
        "Build time: " + datetime.now(timezone.utc).isoformat(),
        "Total entries: " + str(len(entries)),
        "Unique streams: " + str(len(seen)),
        "Live TV: " + str(counts["LIVE TV"]),
        "Movies: " + str(counts["MOVIES"]),
        "Series: " + str(counts["SERIES"]),
        "EPG URL: " + EPG_URL,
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

    if not entries:
        raise RuntimeError("No playlist entries downloaded.")


if __name__ == "__main__":
    build()
