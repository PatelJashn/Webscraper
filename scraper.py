"""Collect 3,000 movie/TV records from TMDB, Wikidata, and TVmaze.

TMDB: official API (requires TMDB_TOKEN in .env)
Wikidata: public SPARQL Query Service
TVmaze: public HTML pages scraped with Playwright + BeautifulSoup (no TVmaze API)

Outputs are written under ./data as one combined CSV and up to 50 TMDB images.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

import pandas as pd
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
IMAGE_DIR = DATA_DIR / "images"
ENV_FILE = BASE_DIR / ".env"
MAX_IMAGES = 50

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_DISCOVER_URL = f"{TMDB_API_BASE}/discover/movie"
TMDB_GENRES_URL = f"{TMDB_API_BASE}/genre/movie/list"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

WIKIDATA_ENDPOINT = "https://query.wikidata.org/sparql"
TVMAZE_SHOWS_URL = "https://www.tvmaze.com/shows"

USER_AGENT = os.getenv(
    "SCRAPER_USER_AGENT",
    "UniversityMovieDataProject/2.0 (educational data collection; respectful rate limiting)",
)
REQUEST_TIMEOUT = (15, 70)
MAX_RETRIES = 5

DEFAULT_TMDB_TARGET = int(os.getenv("TMDB_TARGET", "1000"))
DEFAULT_WIKIDATA_TARGET = int(os.getenv("WIKIDATA_TARGET", "1000"))
DEFAULT_TVMAZE_TARGET = int(os.getenv("TVMAZE_TARGET", "1000"))

TMDB_API_DELAY = 0.20
TMDB_IMAGE_DELAY = 0.10
WIKIDATA_BATCH_SIZE = 50
WIKIDATA_BATCH_DELAY = 3.0
TVMAZE_PAGE_DELAY = 1.0
TVMAZE_DETAIL_DELAY = 0.5


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def make_session(extra_headers: dict[str, str] | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": USER_AGENT,
            "Accept": "application/json,text/html,application/xhtml+xml,*/*;q=0.8",
        }
    )
    if extra_headers:
        session.headers.update(extra_headers)
    return session


def request_with_retries(
    session: requests.Session,
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    timeout: tuple[int, int] = REQUEST_TIMEOUT,
    allow_statuses: tuple[int, ...] = (),
) -> requests.Response:
    """HTTP request with conservative retry handling for transient errors."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.request(
                method,
                url,
                params=params,
                data=data,
                timeout=timeout,
            )

            if response.status_code in allow_statuses:
                return response

            if response.status_code == 429 or response.status_code in (500, 502, 503, 504):
                if attempt == MAX_RETRIES:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After", "")
                try:
                    wait_seconds = min(float(retry_after), 90) if retry_after else min(2**attempt, 30)
                except ValueError:
                    wait_seconds = min(2**attempt, 30)
                print(f"  HTTP {response.status_code}; retrying in {wait_seconds:.1f}s")
                time.sleep(wait_seconds)
                continue

            response.raise_for_status()
            return response

        except requests.RequestException as exc:
            if attempt == MAX_RETRIES:
                raise RuntimeError(f"Request failed after {MAX_RETRIES} attempts: {exc}") from exc
            wait_seconds = min(2**attempt, 30)
            print(f"  Network/request error; retrying in {wait_seconds}s: {exc}")
            time.sleep(wait_seconds)

    raise RuntimeError("Request failed unexpectedly.")


def csv_safe_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return " | ".join(str(item) for item in value if item is not None)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return value


def save_csv(path: Path, rows: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    csv_rows = [{key: csv_safe_value(value) for key, value in row.items()} for row in rows]
    pd.DataFrame(csv_rows).to_csv(path, index=False, encoding="utf-8-sig")
    return path


def clean_text(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def parse_year(date_value: str | None) -> int | None:
    if not date_value:
        return None
    match = re.search(r"\b(18|19|20|21)\d{2}\b", date_value)
    return int(match.group(0)) if match else None


def safe_float(value: Any) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def safe_int(value: Any) -> int | None:
    try:
        return int(float(value)) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def canonical_record(
    *,
    source: str,
    source_id: str | int,
    record_type: str,
    title: str | None,
    source_url: str | None,
    release_date: str | None = None,
    genres: list[str] | str | None = None,
    rating: float | None = None,
    rating_votes: int | None = None,
    description: str | None = None,
    director: str | None = None,
    cast: list[str] | None = None,
    country: str | None = None,
    original_language: str | None = None,
    runtime_minutes: int | None = None,
    network: str | None = None,
    status: str | None = None,
    image_url: str | None = None,
    poster_file: str | None = None,
) -> dict[str, Any]:
    if isinstance(genres, str):
        genre_values = [part.strip() for part in re.split(r"[,|]", genres) if part.strip()]
    else:
        genre_values = genres or []
    return {
        "source": source,
        "source_id": str(source_id),
        "record_type": record_type,
        "title": clean_text(title),
        "release_date": release_date,
        "release_year": parse_year(release_date),
        "genres": genre_values,
        "rating": rating,
        "rating_votes": rating_votes,
        "description": clean_text(description),
        "director": clean_text(director),
        "cast": cast or [],
        "country": clean_text(country),
        "original_language": clean_text(original_language),
        "runtime_minutes": runtime_minutes,
        "network": clean_text(network),
        "status": clean_text(status),
        "source_url": source_url,
        "image_url": image_url,
        "poster_file": poster_file,
    }


# ---------------------------------------------------------------------------
# Source 1: TMDB API scraper (preserves the original poster workflow)
# ---------------------------------------------------------------------------
def detect_image_extension(content: bytes) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    return None


def find_existing_image(movie_id: int) -> Path | None:
    for file_path in IMAGE_DIR.glob(f"{movie_id}.*"):
        try:
            if detect_image_extension(file_path.read_bytes()[:16]):
                return file_path
            file_path.unlink(missing_ok=True)
        except OSError:
            continue
    return None


def scrape_tmdb(target: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    load_dotenv(ENV_FILE)
    token = os.getenv("TMDB_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "TMDB_TOKEN is missing. Put TMDB_TOKEN=your_read_access_token in the .env file beside this script."
        )

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)

    session = make_session({
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    })

    print(f"\n[TMDB] Collecting up to {target} movies...")
    genre_payload = request_with_retries(
        session, "GET", TMDB_GENRES_URL, params={"language": "en-US"}
    ).json()
    genre_lookup = {
        item["id"]: item["name"] for item in genre_payload.get("genres", [])
    }

    params = {
        "language": "en-US",
        "sort_by": "vote_count.desc",
        "include_adult": "false",
        "include_video": "false",
    }
    first_page = request_with_retries(
        session, "GET", TMDB_DISCOVER_URL, params={**params, "page": 1}
    ).json()
    total_pages = max(1, safe_int(first_page.get("total_pages")) or 1)
    max_pages = min(total_pages, 500)

    by_id: dict[int, dict[str, Any]] = {}
    pages_scanned = 0
    for page_number in range(1, max_pages + 1):
        if page_number == 1:
            payload = first_page
        else:
            payload = request_with_retries(
                session,
                "GET",
                TMDB_DISCOVER_URL,
                params={**params, "page": page_number},
            ).json()
        pages_scanned += 1

        for movie in payload.get("results", []):
            movie_id = safe_int(movie.get("id"))
            if movie_id is not None:
                by_id.setdefault(movie_id, movie)
                if len(by_id) >= target:
                    break

        if page_number == 1 or page_number % 5 == 0 or len(by_id) >= target:
            print(f"  page {page_number}: {len(by_id)}/{target} unique movies")
        if len(by_id) >= target or not payload.get("results"):
            break
        time.sleep(TMDB_API_DELAY)

    movies = list(by_id.values())[:target]
    failed_images = 0
    downloaded_images = 0
    reused_images = 0
    image_session = make_session({"Accept": "image/*,*/*"})

    for index, movie in enumerate(movies, start=1):
        movie_id = int(movie["id"])
        genre_names = [genre_lookup[g] for g in (movie.get("genre_ids") or []) if g in genre_lookup]
        poster_path = movie.get("poster_path")
        poster_file = None
        poster_status = "no_poster_path"

        if poster_path and downloaded_images + reused_images < MAX_IMAGES:
            existing = find_existing_image(movie_id)
            if existing:
                poster_file = f"images/{existing.name}"
                poster_status = "already_present"
                reused_images += 1
            else:
                image_url = f"{TMDB_IMAGE_BASE}/{str(poster_path).lstrip('/')}"
                try:
                    image_response = request_with_retries(
                        image_session, "GET", image_url
                    )
                    extension = detect_image_extension(image_response.content)
                    if not extension:
                        raise ValueError("TMDB returned content that was not a supported image format")
                    file_name = f"{movie_id}{extension}"
                    (IMAGE_DIR / file_name).write_bytes(image_response.content)
                    poster_file = f"images/{file_name}"
                    poster_status = "downloaded"
                    downloaded_images += 1
                except Exception as exc:  # one poster failure should not stop the dataset
                    poster_status = f"failed: {str(exc)[:180]}"
                    failed_images += 1
                time.sleep(TMDB_IMAGE_DELAY)

        movie["genre_names"] = genre_names
        movie["genres"] = ", ".join(genre_names)
        release_date = movie.get("release_date") or ""
        movie["release_year"] = parse_year(release_date)
        movie["poster_url"] = f"{TMDB_IMAGE_BASE}/{str(poster_path).lstrip('/')}" if poster_path else None
        movie["poster_file"] = poster_file
        movie["poster_download_status"] = poster_status
        movie["source"] = "tmdb"
        movie["source_url"] = f"https://www.themoviedb.org/movie/{movie_id}"

        if index % 50 == 0 or index == len(movies):
            print(
                f"  images {index}/{len(movies)} | new {downloaded_images} | "
                f"reused {reused_images} | failed {failed_images}"
            )

    if downloaded_images + reused_images < MAX_IMAGES:
        raise RuntimeError(
            f"Expected {MAX_IMAGES} images, but collected "
            f"{downloaded_images + reused_images}."
        )

    canonical = [
        canonical_record(
            source="tmdb",
            source_id=movie.get("id"),
            record_type="movie",
            title=movie.get("title"),
            source_url=movie.get("source_url"),
            release_date=movie.get("release_date"),
            genres=movie.get("genre_names"),
            rating=safe_float(movie.get("vote_average")),
            rating_votes=safe_int(movie.get("vote_count")),
            description=movie.get("overview"),
            original_language=movie.get("original_language"),
            image_url=movie.get("poster_url"),
            poster_file=movie.get("poster_file"),
        )
        for movie in movies
    ]

    report = {
        "records": len(movies),
        "pages_scanned": pages_scanned,
        "images_downloaded_this_run": downloaded_images,
        "images_reused": reused_images,
        "image_failures": failed_images,
    }
    print(f"[TMDB] Finished: {len(movies)} movies.")
    return canonical, report


# ---------------------------------------------------------------------------
# Source 2: Wikidata SPARQL Query Service
# ---------------------------------------------------------------------------
def make_wikidata_query(limit: int, offset: int) -> str:
    # The subquery selects a stable page of film IDs first. OPTIONAL properties
    # are then attached; SAMPLE keeps one row per film if multiple values exist.
    return f"""
SELECT ?movie ?movieLabel
       (SAMPLE(?releaseDateValue) AS ?releaseDate)
       (SAMPLE(?directorValueLabel) AS ?director)
       (SAMPLE(?countryValueLabel) AS ?country)
       (SAMPLE(?genreValueLabel) AS ?genre)
       (SAMPLE(?languageValueLabel) AS ?originalLanguage)
WHERE {{
  {{
    SELECT ?movie WHERE {{
      ?movie wdt:P31 wd:Q11424.
    }}
    ORDER BY ?movie
    LIMIT {int(limit)} OFFSET {int(offset)}
  }}
  OPTIONAL {{ ?movie wdt:P577 ?releaseDateValue. }}
  OPTIONAL {{ ?movie wdt:P57 ?directorValue. }}
  OPTIONAL {{ ?movie wdt:P495 ?countryValue. }}
  OPTIONAL {{ ?movie wdt:P136 ?genreValue. }}
  OPTIONAL {{ ?movie wdt:P364 ?languageValue. }}
  SERVICE wikibase:label {{
    bd:serviceParam wikibase:language "en".
  }}
}}
GROUP BY ?movie ?movieLabel
ORDER BY ?movie
"""


def scrape_wikidata(target: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    session = make_session(
        {
            "Accept": "application/sparql-results+json",
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        }
    )
    print(f"\n[WIKIDATA] Collecting up to {target} film records via SPARQL...")

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    offset = 0
    batch_size = min(WIKIDATA_BATCH_SIZE, max(1, target))
    while len(records) < target:
        query = make_wikidata_query(batch_size, offset)
        response = request_with_retries(
            session,
            "POST",
            WIKIDATA_ENDPOINT,
            data={"query": query, "format": "json"},
            timeout=(20, 75),
        )
        payload = response.json()
        bindings = payload.get("results", {}).get("bindings", [])
        if not bindings:
            break

        for item in bindings:
            entity_uri = item.get("movie", {}).get("value", "")
            qid = entity_uri.rsplit("/", 1)[-1] if entity_uri else ""
            if not qid or qid in seen_ids:
                continue
            seen_ids.add(qid)

            release_date_raw = item.get("releaseDate", {}).get("value")
            release_date = release_date_raw[:10] if release_date_raw else None
            record = canonical_record(
                source="wikidata",
                source_id=qid,
                record_type="movie",
                title=item.get("movieLabel", {}).get("value"),
                source_url=f"https://www.wikidata.org/wiki/{qid}",
                release_date=release_date,
                genres=[item["genre"]["value"]] if item.get("genre", {}).get("value") else [],
                director=item.get("director", {}).get("value"),
                country=item.get("country", {}).get("value"),
                original_language=item.get("originalLanguage", {}).get("value"),
            )
            records.append(record)
            if len(records) >= target:
                break

        print(f"  collected {len(records)}/{target} Wikidata films (offset {offset})")
        if len(bindings) < batch_size:
            break
        offset += batch_size
        time.sleep(WIKIDATA_BATCH_DELAY)

    if not records:
        raise RuntimeError("Wikidata returned zero film records. Check the query service or try again later.")

    report = {
        "records": len(records),
        "method": "SPARQL query to Wikidata Query Service",
    }
    print(f"[WIKIDATA] Finished: {len(records)} films.")
    return records, report


# ---------------------------------------------------------------------------
# Source 3: TVmaze public website HTML scraping (not the TVmaze API)
# ---------------------------------------------------------------------------
def extract_tvmaze_show_links(html: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, str] = {}
    for anchor in soup.select("a[href]"):
        href = anchor.get("href", "").strip()
        absolute_url = urljoin("https://www.tvmaze.com", href)
        path = urlsplit(absolute_url).path
        match = re.match(r"^/shows/(\d+)/[^/]+/?$", path)
        if match:
            show_id = match.group(1)
            found.setdefault(show_id, absolute_url.split("?")[0])
    return list(found.items())


def find_tvmaze_genres(soup: BeautifulSoup, full_text: str) -> list[str]:
    genres: list[str] = []
    for anchor in soup.select('a[href*="/genres/"]'):
        label = clean_text(anchor.get_text(" ", strip=True))
        if label and label not in genres:
            genres.append(label)
    if genres:
        return genres

    # Fallback for pages where genre names are plain text rather than links.
    match = re.search(
        r"Genres:\s*(.*?)\s*(?:Episodes ordered:|Created by:|Official site:|Show Type:|Status:)",
        full_text,
        flags=re.IGNORECASE,
    )
    if match:
        return [part.strip() for part in re.split(r"[,|]", match.group(1)) if part.strip()] if "," in match.group(1) or "|" in match.group(1) else [part.strip() for part in match.group(1).split() if part.strip()]
    return []


def extract_tvmaze_show(html: str, show_id: str, page_url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    page_text = clean_text(soup.get_text(" ", strip=True)) or ""

    h1 = soup.find("h1")
    og_title = soup.find("meta", attrs={"property": "og:title"})
    title = clean_text(h1.get_text(" ", strip=True) if h1 else None)
    if not title and og_title:
        title = clean_text(og_title.get("content", "").replace(" | TVmaze", ""))
    if title:
        title = re.sub(r"\s*\|\s*TVmaze\s*$", "", title, flags=re.IGNORECASE)

    description = None
    for attrs in (
        {"property": "og:description"},
        {"name": "description"},
    ):
        node = soup.find("meta", attrs=attrs)
        if node and node.get("content"):
            description = clean_text(node.get("content"))
            break

    image_url = None
    for attrs in ({"property": "og:image"}, {"name": "twitter:image"}):
        node = soup.find("meta", attrs=attrs)
        if node and node.get("content"):
            image_url = node.get("content")
            break

    rating_match = re.search(r"\b(\d{1,2}(?:\.\d+)?)\s*\(([\d,]+)\s+votes?\)", page_text, re.IGNORECASE)
    rating = safe_float(rating_match.group(1)) if rating_match else None
    rating_votes = safe_int(rating_match.group(2).replace(",", "")) if rating_match else None

    genres = find_tvmaze_genres(soup, page_text)

    status_match = re.search(
        r"Status:\s*(.*?)(?=\s+(?:Show Type:|Genres:|Episodes ordered:|Created by:|Official site:|Network:|Schedule:)|$)",
        page_text,
        flags=re.IGNORECASE,
    )
    show_type_match = re.search(
        r"Show Type:\s*(.*?)(?=\s+(?:Genres:|Episodes ordered:|Created by:|Official site:)|$)",
        page_text,
        flags=re.IGNORECASE,
    )
    runtime_match = re.search(r"\((\d{1,3})\s*min\)", page_text, flags=re.IGNORECASE)

    network = None
    for selector in ('a[href^="/networks/"]', 'a[href^="/webchannels/"]'):
        node = soup.select_one(selector)
        if node:
            network = clean_text(node.get_text(" ", strip=True))
            if network:
                break

    cast: list[str] = []
    for anchor in soup.select('a[href^="/people/"]'):
        person_name = clean_text(anchor.get_text(" ", strip=True))
        if person_name and person_name not in cast:
            cast.append(person_name)
        if len(cast) >= 20:
            break

    premiered = None
    ended = None
    # TVmaze pages may expose dates as time elements or date attributes.
    time_values = []
    for time_node in soup.select("time[datetime]"):
        value = time_node.get("datetime")
        if value and value not in time_values:
            time_values.append(value[:10])
    if time_values:
        premiered = time_values[0]
        if len(time_values) > 1:
            ended = time_values[-1]

    premiered_match = re.search(r"Premiered:\s*(\d{4}-\d{2}-\d{2})", page_text, re.IGNORECASE)
    if premiered_match:
        premiered = premiered_match.group(1)

    network_country = None
    country_img = soup.select_one('img[alt][src*="flag"], img[alt][src*="country"]')
    if country_img:
        network_country = clean_text(country_img.get("alt"))

    return {
        "source": "tvmaze",
        "source_id": str(show_id),
        "record_type": "tv_show",
        "title": title,
        "release_date": premiered,
        "release_year": parse_year(premiered),
        "genres": genres,
        "rating": rating,
        "rating_votes": rating_votes,
        "description": description,
        "director": None,
        "cast": cast,
        "country": network_country,
        "original_language": None,
        "runtime_minutes": safe_int(runtime_match.group(1)) if runtime_match else None,
        "network": network,
        "status": clean_text(status_match.group(1)) if status_match else None,
        "show_type": clean_text(show_type_match.group(1)) if show_type_match else None,
        "ended": ended,
        "source_url": page_url,
        "image_url": image_url,
        "poster_file": None,
    }


def scrape_tvmaze(target: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Run: py -m pip install playwright && py -m playwright install chromium"
        ) from exc

    print(f"\n[TVMAZE] Collecting up to {target} shows from public HTML pages...")
    show_links: dict[str, str] = {}
    list_pages_loaded = 0
    errors: list[str] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=USER_AGENT,
            locale="en-US",
            viewport={"width": 1365, "height": 900},
        )
        list_page = context.new_page()
        list_page.set_default_navigation_timeout(45000)

        # First page is /shows; further pages use the visible site's page query.
        for page_number in range(1, 100):
            url = TVMAZE_SHOWS_URL if page_number == 1 else f"{TVMAZE_SHOWS_URL}?page={page_number}"
            try:
                response = list_page.goto(url, wait_until="domcontentloaded")
                if response and response.status >= 400:
                    if page_number == 1:
                        raise RuntimeError(f"TVmaze show directory returned HTTP {response.status}")
                    break
                list_page.wait_for_timeout(250)
                page_html = list_page.content()
                page_links = extract_tvmaze_show_links(page_html)
                list_pages_loaded += 1
                before_count = len(show_links)
                for show_id, show_url in page_links:
                    show_links.setdefault(show_id, show_url)
                    if len(show_links) >= target:
                        break
                print(f"  directory page {page_number}: {len(show_links)}/{target} unique show pages")
                if len(show_links) >= target:
                    break
                if not page_links or len(show_links) == before_count:
                    # No new show links usually means the directory has ended.
                    break
                time.sleep(TVMAZE_PAGE_DELAY)
            except Exception as exc:
                errors.append(f"directory page {page_number}: {str(exc)[:160]}")
                if page_number == 1:
                    browser.close()
                    raise RuntimeError(f"Could not load TVmaze show directory: {exc}") from exc
                break

        detail_page = context.new_page()
        detail_page.set_default_navigation_timeout(45000)
        records: list[dict[str, Any]] = []
        items = list(show_links.items())[:target]
        for index, (show_id, show_url) in enumerate(items, start=1):
            try:
                response = detail_page.goto(show_url, wait_until="domcontentloaded")
                if response and response.status >= 400:
                    raise RuntimeError(f"HTTP {response.status}")
                detail_page.wait_for_timeout(100)
                record = extract_tvmaze_show(detail_page.content(), show_id, show_url)
                if record.get("title"):
                    records.append(record)
                else:
                    errors.append(f"show {show_id}: page loaded but title was not found")
            except Exception as exc:
                errors.append(f"show {show_id}: {str(exc)[:160]}")

            if index % 25 == 0 or index == len(items):
                print(f"  detail pages {index}/{len(items)} | extracted {len(records)} records")
            time.sleep(TVMAZE_DETAIL_DELAY)

        browser.close()

    if not records:
        raise RuntimeError(
            "TVmaze returned zero show records. The website layout may have changed, "
            "Playwright may be blocked, or the directory pages did not load correctly."
        )

    report = {
        "records": len(records),
        "directory_pages_loaded": list_pages_loaded,
        "show_pages_found": len(show_links),
        "failed_or_incomplete_pages": len(errors),
        "error_examples": errors[:15],
        "method": "Playwright + BeautifulSoup scraping of public TVmaze HTML pages; no TVmaze API used",
    }
    print(f"[TVMAZE] Finished: {len(records)} show records.")
    return records, report


# ---------------------------------------------------------------------------
# Main orchestration
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collect 1,000 records each from TMDB, Wikidata and TVmaze."
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=("tmdb", "wikidata", "tvmaze"),
        default=["tmdb", "wikidata", "tvmaze"],
        help="Choose which sources to run. Default: all three.",
    )
    parser.add_argument("--tmdb-target", type=int, default=DEFAULT_TMDB_TARGET)
    parser.add_argument("--wikidata-target", type=int, default=DEFAULT_WIKIDATA_TARGET)
    parser.add_argument("--tvmaze-target", type=int, default=DEFAULT_TVMAZE_TARGET)
    args = parser.parse_args()

    targets = {
        "tmdb": max(1, args.tmdb_target),
        "wikidata": max(1, args.wikidata_target),
        "tvmaze": max(1, args.tvmaze_target),
    }
    collectors = {
        "tmdb": scrape_tmdb,
        "wikidata": scrape_wikidata,
        "tvmaze": scrape_tvmaze,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    all_records: list[dict[str, Any]] = []
    source_results: dict[str, dict[str, Any]] = {}
    failed_sources = []

    print("=" * 68)
    print("THREE-SOURCE MOVIE / TV DATA COLLECTION")
    print("TMDB API | Wikidata SPARQL | TVmaze website HTML")
    print("=" * 68)

    for source in args.sources:
        try:
            rows, source_report = collectors[source](targets[source])
            if len(rows) != targets[source]:
                raise RuntimeError(
                    f"Expected {targets[source]} records, but collected {len(rows)}."
                )
            all_records.extend(rows)
            source_results[source] = {"status": "success", **source_report}
        except Exception as exc:
            failed_sources.append(source)
            source_results[source] = {
                "status": "failed",
                "error": str(exc),
            }
            print(f"\n[{source.upper()}] FAILED: {exc}")
            print("  Continuing with the other selected sources.")

    output_path = DATA_DIR / "movies_3000.csv"
    if not failed_sources and len(all_records) == sum(targets[source] for source in args.sources):
        save_csv(output_path, all_records)

    print("\n" + "=" * 68)
    print("COLLECTION SUMMARY")
    print("=" * 68)
    for source in args.sources:
        result = source_results.get(source, {})
        print(f"{source.upper():10} {result.get('status', 'unknown'):8} {result.get('records', 0)} records")
    print(f"TOTAL: {len(all_records)} records")
    if failed_sources:
        print("\nSome sources failed or returned fewer records than requested; no combined CSV was written.")
        return 1
    print(f"Dataset: {output_path}")
    print(f"Images:  {IMAGE_DIR} ({MAX_IMAGES} files)")
    print("\nAll selected sources completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
