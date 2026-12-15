
import os
import json
import time
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import requests
from dotenv import load_dotenv


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
POSTER_DIR = DATA_DIR / "posters"

ENV_FILE = BASE_DIR / ".env"

TARGET_MOVIES = 1000
MAX_API_PAGES = 500

API_DELAY = 0.20
IMAGE_DELAY = 0.10
MAX_RETRIES = 5

API_BASE_URL = "https://api.themoviedb.org/3"
DISCOVER_URL = f"{API_BASE_URL}/discover/movie"
GENRES_URL = f"{API_BASE_URL}/genre/movie/list"

# TMDB poster image size
POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"


# ============================================================
# 2. LOAD TMDB ACCESS TOKEN
# ============================================================

load_dotenv(ENV_FILE)

TMDB_TOKEN = os.getenv("TMDB_TOKEN", "").strip()

if not TMDB_TOKEN:
    raise SystemExit(
        "ERROR: TMDB_TOKEN not found.\n"
        "Check that .env is beside scraper.py."
    )


# ============================================================
# 3. CREATE TWO HTTP SESSIONS
# ============================================================

# API session: sends your private access token.
api_session = requests.Session()

api_session.headers.update({
    "Authorization": f"Bearer {TMDB_TOKEN}",
    "accept": "application/json"
})

# Image session: does NOT send your private token.
image_session = requests.Session()

image_session.headers.update({
    "User-Agent": "UniversityMovieDataProject/1.0",
    "Accept": "image/*,*/*"
})


# ============================================================
# 4. REQUEST FUNCTION WITH RETRIES
# ============================================================

def get_response(session, url, params=None):

    for attempt in range(1, MAX_RETRIES + 1):

        try:
            response = session.get(
                url,
                params=params,
                timeout=(10, 45)
            )

            if response.status_code == 401:
                raise SystemExit(
                    "TMDB authentication failed.\n"
                    "Check that .env contains your API Read Access Token, "
                    "not your shorter API Key."
                )

            # Handle rate limiting and temporary server errors.
            if (
                response.status_code == 429
                or response.status_code in (500, 502, 503, 504)
            ):

                if attempt == MAX_RETRIES:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")

                try:
                    wait = (
                        min(float(retry_after), 60)
                        if retry_after
                        else min(2 ** attempt, 30)
                    )
                except ValueError:
                    wait = min(2 ** attempt, 30)

                print(
                    f"Temporary HTTP {response.status_code}. "
                    f"Retrying in {wait:.1f} seconds..."
                )

                time.sleep(wait)
                continue

            response.raise_for_status()
            return response

        except requests.RequestException as error:

            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    f"Request failed after {MAX_RETRIES} attempts: {error}"
                ) from error

            wait = min(2 ** attempt, 30)

            print(f"Network error. Retrying in {wait} seconds...")
            time.sleep(wait)

    raise RuntimeError("Request failed unexpectedly.")


# ============================================================
# 5. IDENTIFY REAL IMAGE FILES
# ============================================================

def detect_image_extension(content):

    # JPEG
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"

    # PNG
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"

    # GIF
    if content[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"

    # WEBP
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"

    return None


def find_existing_poster(movie_id):

    # Avoid downloading the same poster again when rerunning.
    for file_path in POSTER_DIR.glob(f"{movie_id}.*"):

        try:
            content = file_path.read_bytes()[:16]

            if detect_image_extension(content):
                return file_path

            # Delete an invalid or incomplete image file.
            file_path.unlink(missing_ok=True)

        except OSError:
            continue

    return None


# ============================================================
# 6. DOWNLOAD A MOVIE POSTER
# ============================================================

def download_poster(movie):

    movie_id = movie["id"]
    poster_path = movie.get("poster_path")

    if not poster_path:
        return None, "no_poster_path"

    # Check whether a valid poster already exists.
    existing_file = find_existing_poster(movie_id)

    if existing_file:
        return f"posters/{existing_file.name}", "already_present"

    # Build the actual image URL.
    poster_url = (
        f"{POSTER_BASE_URL}/{poster_path.lstrip('/')}"
    )

    try:
        response = get_response(
            image_session,
            poster_url
        )

        image_data = response.content

        # Check that the response is actually an image.
        extension = detect_image_extension(image_data)

        if not extension:
            raise ValueError(
                "The server response was not a recognized image."
            )

        # Save using the movie's TMDB ID.
        filename = f"{movie_id}{extension}"

        image_path = POSTER_DIR / filename

        image_path.write_bytes(image_data)

        return f"posters/{filename}", "downloaded"

    except (requests.RequestException, RuntimeError, ValueError, OSError) as error:

        return None, f"failed: {str(error)[:200]}"


# ============================================================
# 7. MAIN SCRAPER
# ============================================================

def main():

    DATA_DIR.mkdir(exist_ok=True)
    POSTER_DIR.mkdir(exist_ok=True)

    print("=" * 60)
    print("TMDB MOVIE SCRAPER")
    print(f"Target: {TARGET_MOVIES} unique movies")
    print("=" * 60)


    # --------------------------------------------------------
    # STEP A: GET GENRE NAMES
    # --------------------------------------------------------

    print("\nLoading movie genres...")

    genre_data = get_response(
        api_session,
        GENRES_URL,
        params={"language": "en-US"}
    ).json()

    genre_lookup = {
        genre["id"]: genre["name"]
        for genre in genre_data.get("genres", [])
    }

    print(f"Genres loaded: {len(genre_lookup)}")


    # --------------------------------------------------------
    # STEP B: GET FIRST MOVIE PAGE
    # --------------------------------------------------------

    print("\nStarting movie collection...")

    params = {
        "language": "en-US",
        "sort_by": "vote_count.desc",
        "include_adult": "false",
        "include_video": "false"
    }

    first_page = get_response(
        api_session,
        DISCOVER_URL,
        params={**params, "page": 1}
    ).json()

    total_pages = int(first_page.get("total_pages") or 1)

    pages_to_scan = min(total_pages, MAX_API_PAGES)

    print(f"Pages available: {total_pages}")
    print(f"Maximum pages to scan: {pages_to_scan}")


    # --------------------------------------------------------
    # STEP C: COLLECT 1000 UNIQUE MOVIES
    # --------------------------------------------------------

    movies_by_id = {}

    duplicate_count = 0
    pages_scanned = 0

    for page in range(1, pages_to_scan + 1):

        if page == 1:
            page_data = first_page

        else:
            page_data = get_response(
                api_session,
                DISCOVER_URL,
                params={**params, "page": page}
            ).json()

        pages_scanned += 1

        for movie in page_data.get("results", []):

            movie_id = movie.get("id")

            if movie_id is None:
                continue

            if movie_id in movies_by_id:
                duplicate_count += 1
                continue

            movies_by_id[movie_id] = movie

        # Display progress every five pages.
        if page == 1 or page % 5 == 0:

            print(
                f"Page {page}/{pages_to_scan} completed | "
                f"Unique movies: {len(movies_by_id)} | "
                f"Duplicates skipped: {duplicate_count}"
            )

        if len(movies_by_id) >= TARGET_MOVIES:
            break

        if not page_data.get("results"):
            break

        time.sleep(API_DELAY)

    # Keep exactly 1000 unique movies.
    movie_list = list(movies_by_id.values())[:TARGET_MOVIES]


    # --------------------------------------------------------
    # STEP D: CLEAN AND ENRICH MOVIE DATA
    # --------------------------------------------------------

    print("\nPreparing movie metadata...")

    for movie in movie_list:

        genre_ids = movie.get("genre_ids") or []

        genre_names = [
            genre_lookup[genre_id]
            for genre_id in genre_ids
            if genre_id in genre_lookup
        ]

        release_date = movie.get("release_date") or ""

        poster_path = movie.get("poster_path")

        movie["genre_names"] = genre_names

        movie["genres"] = ", ".join(genre_names)

        movie["release_year"] = (
            release_date[:4]
            if len(release_date) >= 4
            else None
        )

        movie["poster_url"] = (
            f"{POSTER_BASE_URL}/{poster_path.lstrip('/')}"
            if poster_path
            else None
        )

        movie["poster_file"] = None

        movie["poster_download_status"] = (
            "pending"
            if poster_path
            else "no_poster_path"
        )


    # --------------------------------------------------------
    # STEP E: DOWNLOAD ACTUAL POSTER IMAGES
    # --------------------------------------------------------

    print("\nDownloading actual movie poster images...")

    downloaded = 0
    already_present = 0
    missing_posters = 0
    failed = 0

    failed_movies = []

    for index, movie in enumerate(movie_list, start=1):

        poster_file, status = download_poster(movie)

        movie["poster_file"] = poster_file

        movie["poster_download_status"] = status

        if status == "downloaded":
            downloaded += 1

        elif status == "already_present":
            already_present += 1

        elif status == "no_poster_path":
            missing_posters += 1

        else:
            failed += 1

            failed_movies.append({
                "movie_id": movie["id"],
                "title": movie.get("title"),
                "error": status
            })

        if status in ("downloaded", "failed:"):
            time.sleep(IMAGE_DELAY)
        elif status.startswith("failed:"):
            time.sleep(IMAGE_DELAY)

        # Show image download progress every 50 movies.
        if index % 50 == 0 or index == len(movie_list):

            print(
                f"Posters: {index}/{len(movie_list)} | "
                f"Downloaded: {downloaded} | "
                f"Already present: {already_present} | "
                f"Missing: {missing_posters} | "
                f"Failed: {failed}"
            )


    # --------------------------------------------------------
    # STEP F: SAVE JSON
    # --------------------------------------------------------

    print("\nSaving JSON dataset...")

    json_path = DATA_DIR / "movies.json"

    with json_path.open("w", encoding="utf-8") as file:

        json.dump(
            movie_list,
            file,
            ensure_ascii=False,
            indent=2
        )


    # --------------------------------------------------------
    # STEP G: SAVE CSV
    # --------------------------------------------------------

    print("Saving CSV dataset...")

    csv_records = []

    for movie in movie_list:

        row = dict(movie)

        # Convert lists into readable CSV text.
        row["genre_ids"] = ", ".join(
            str(value)
            for value in (movie.get("genre_ids") or [])
        )

        row["genre_names"] = ", ".join(
            movie.get("genre_names") or []
        )

        csv_records.append(row)

    csv_path = DATA_DIR / "movies.csv"

    dataframe = pd.DataFrame(csv_records)

    dataframe.to_csv(
        csv_path,
        index=False,
        encoding="utf-8-sig"
    )


    # --------------------------------------------------------
    # STEP H: SAVE SCRAPING REPORT
    # --------------------------------------------------------

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),

        "target_movies": TARGET_MOVIES,

        "unique_movies_collected": len(movie_list),

        "pages_scanned": pages_scanned,

        "duplicate_records_skipped": duplicate_count,

        "posters_downloaded_this_run": downloaded,

        "posters_already_present": already_present,

        "poster_files_present_total": downloaded + already_present,

        "movies_without_poster_path": missing_posters,

        "poster_download_failures": failed,

        "failed_poster_examples": failed_movies[:20],

        "csv_file": str(csv_path),

        "json_file": str(json_path),

        "poster_directory": str(POSTER_DIR)
    }

    report_path = DATA_DIR / "scrape_report.json"

    with report_path.open("w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=2
        )


    # --------------------------------------------------------
    # STEP I: FINAL RESULTS
    # --------------------------------------------------------

    print("\n" + "=" * 60)
    print("SCRAPING COMPLETED")
    print("=" * 60)

    print(
        f"Unique movies collected: "
        f"{len(movie_list)} / {TARGET_MOVIES}"
    )

    print(f"Poster images downloaded: {downloaded}")

    print(f"Existing poster images reused: {already_present}")

    print(f"Total poster files available: {downloaded + already_present}")

    print(f"Movies without poster: {missing_posters}")

    print(f"Poster download failures: {failed}")

    print("\nFILES CREATED:")

    print(f"CSV: {csv_path}")

    print(f"JSON: {json_path}")

    print(f"POSTERS: {POSTER_DIR}")

    print(f"REPORT: {report_path}")

    if len(movie_list) < TARGET_MOVIES:

        print(
            "\nWARNING: The scraper could not reach "
            f"{TARGET_MOVIES} unique movies."
        )

    print("=" * 60)


# ============================================================
# 8. RUN PROGRAM
# ============================================================

if __name__ == "__main__":
    main()
