import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

# Free public RSS/JSON feeds configurable via environment variable (comma-separated URLs).
# Never fabricates pay, deadlines, or listings when a feed omits them.
DEFAULT_FEEDS = [
    # Example: "https://remoteok.com/api" or custom RSS feeds you supply
]


def clean_html(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text or "").strip()


def is_relevant(title: str, summary: str) -> bool:
    haystack = f"{title} {summary}".lower()
    keywords = [
        "digital marketing", "growth", "social media", "content marketing",
        "brand marketing", "performance marketing", "intern"
    ]
    return any(k in haystack for k in keywords)


def fetch_rss(url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": "KjrScout/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_data = resp.read()
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = clean_html(item.findtext("description") or "")
        if not title or not link or not is_relevant(title, desc):
            continue
        items.append({
            "id": f"rss_{abs(hash(link))}",
            "company": title.split(" at ")[-1].strip() if " at " in title else "RSS Listing",
            "role": title,
            "pay": "Not specified",
            "duration": "Not specified",
            "location": "",
            "deadline": "",
            "url": link,
            "notes": desc[:220],
        })
    return items


def main() -> None:
    env_feeds = [u.strip() for u in os.environ.get("KJR_FEED_URLS", "").split(",") if u.strip()]
    feeds = env_feeds or DEFAULT_FEEDS
    collected = []
    seen_urls = set()

    for url in feeds:
        try:
            for job in fetch_rss(url):
                if job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    collected.append(job)
        except Exception as exc:
            print(f"Feed warning ({url}): {exc}")

    output_path = "jobs.json"
    existing_jobs = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, list):
                    existing_jobs = loaded
                elif isinstance(loaded, dict) and isinstance(loaded.get("jobs"), list):
                    existing_jobs = loaded["jobs"]
        except Exception:
            existing_jobs = []

    final_jobs = collected if collected else existing_jobs
    payload = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "intervalHours": 6,
        "jobs": final_jobs,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Wrote {len(final_jobs)} jobs to {output_path}")


if __name__ == "__main__":
    main()
