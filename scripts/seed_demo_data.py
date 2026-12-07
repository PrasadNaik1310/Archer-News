
#!/usr/bin/env python3
"""Sequentially submit the synthetic Archer demo dataset through POST /ingest."""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path


DEFAULT_DATA = Path(__file__).with_name("seed_data.json")


def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.lower())
    return value.strip("-")


def make_story_key(story: dict) -> str:
    return f"demo:{story['category_id']}:{story['slug']}"


def make_event_key(story: dict, article: dict) -> str:
    story_key = make_story_key(story)
    article_slug = slugify(article["title"])
    return f"{story_key}:{article['date']}:{article_slug}"


def load_dataset(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    stories = payload.get("stories")

    if not isinstance(stories, list) or not stories:
        raise ValueError("Dataset must contain a non-empty 'stories' list.")

    categories = set()
    titles = set()
    headlines = set()
    bodies = set()
    urls = set()
    story_keys = set()
    event_keys = set()
    total = 0

    for story in stories:
        for field in (
            "category_id",
            "category",
            "story_title",
            "slug",
            "publisher",
        ):
            if not isinstance(story.get(field), str) or not story[field].strip():
                raise ValueError(f"Story is missing required field: {field}")

        if story["category_id"] in categories:
            raise ValueError(f"Duplicate category story: {story['category_id']}")
        categories.add(story["category_id"])

        if story["story_title"] in titles:
            raise ValueError(f"Duplicate story title: {story['story_title']}")
        titles.add(story["story_title"])

        story_key = make_story_key(story)

        if story_key in story_keys:
            raise ValueError(f"Duplicate story key: {story_key}")
        story_keys.add(story_key)

        articles = story.get("articles")

        if not isinstance(articles, list) or len(articles) != 6:
            raise ValueError(
                f"{story['category_id']} must contain exactly six articles."
            )

        previous_date = None

        for article in articles:
            for field in ("date", "title", "body"):
                if not isinstance(article.get(field), str) or not article[field].strip():
                    raise ValueError(
                        f"Article in {story['category_id']} is missing {field}."
                    )

            published = date.fromisoformat(article["date"])

            if previous_date and published <= previous_date:
                raise ValueError(
                    f"Dates must be strictly chronological in {story['category_id']}."
                )

            previous_date = published

            if len(article["body"].split()) > 80:
                raise ValueError(
                    f"Body exceeds the 80-word chunk limit: {article['title']}"
                )

            if article["title"] in headlines:
                raise ValueError(f"Duplicate article headline: {article['title']}")

            if article["body"] in bodies:
                raise ValueError(f"Duplicate article body: {article['title']}")

            headlines.add(article["title"])
            bodies.add(article["body"])

            event_key = make_event_key(story, article)

            if event_key in event_keys:
                raise ValueError(f"Duplicate event key: {event_key}")

            event_keys.add(event_key)

            url = (
                f"https://example.com/archer-demo/{story['slug']}/"
                f"{article['date']}-{slugify(article['title'])}"
            )

            if url in urls:
                raise ValueError(f"Duplicate demonstration URL: {url}")

            urls.add(url)
            total += 1

    if len(stories) != 8 or total != 48:
        raise ValueError(
            f"Expected 8 stories and 48 articles; "
            f"found {len(stories)} and {total}."
        )

    return stories


def make_request(story: dict, article: dict) -> dict:
    published = datetime.combine(
        date.fromisoformat(article["date"]),
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    return {
        "text": article["body"],
        "title": article["title"],
        "story_title": story["story_title"],
        "story_key": make_story_key(story),
        "event_key": make_event_key(story, article),
        "publisher": story["publisher"],
        "source_url": (
            f"https://example.com/archer-demo/{story['slug']}/"
            f"{article['date']}-{slugify(article['title'])}"
        ),
        "published_at": int(published.timestamp()),
        "category_id": story["category_id"],
    }


def submit(api_url: str, payload: dict, timeout: int) -> tuple[int, str]:
    request = urllib.request.Request(
        f"{api_url.rstrip('/')}/ingest",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8")

    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {detail}") from error

    except urllib.error.URLError as error:
        raise RuntimeError(f"request failed: {error.reason}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--api-url",
        default="http://localhost:8080",
        help="API base URL",
    )
    parser.add_argument(
        "--category",
        help="Seed just one category ID, for example cat-tech",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_DATA,
        help="Seed JSON path",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print without posting",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Per-request timeout in seconds",
    )

    args = parser.parse_args()

    try:
        stories = load_dataset(args.input)

        if args.category:
            stories = [
                story
                for story in stories
                if story["category_id"] == args.category
            ]

            if not stories:
                raise ValueError(f"Unknown category: {args.category}")

        total = sum(len(story["articles"]) for story in stories)

        print(f"Dataset valid: {len(stories)} stories, {total} articles.")

        success = 0

        for story in stories:
            for article in story["articles"]:
                payload = make_request(story, article)
                index = success + 1

                if args.dry_run:
                    print(
                        f"[dry-run {index}/{total}] "
                        f"{story['category_id']} | "
                        f"story_key={payload['story_key']} | "
                        f"event_key={payload['event_key']}"
                    )
                    success += 1
                    continue

                try:
                    status, response = submit(
                        args.api_url,
                        payload,
                        args.timeout,
                    )

                except RuntimeError as error:
                    print(
                        f"[{index}/{total}] FAILED "
                        f"{article['title']}: {error}",
                        file=sys.stderr,
                    )
                    print(
                        f"Stopped. submitted={success}, "
                        f"failed_at={index}, total={total}"
                    )
                    return 1

                if not 200 <= status < 300:
                    print(
                        f"[{index}/{total}] FAILED "
                        f"{article['title']}: HTTP {status}: {response}",
                        file=sys.stderr,
                    )
                    print(
                        f"Stopped. submitted={success}, "
                        f"failed_at={index}, total={total}"
                    )
                    return 1

                success += 1
                print(
                    f"[{index}/{total}] OK {status}: {article['title']}"
                )

        mode = "validated" if args.dry_run else "submitted"

        print(
            f"Finished: {mode}={success}, "
            f"failed=0, total={total}."
        )

        return 0

    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Seed error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
