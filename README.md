# Webscraper

Collects 1,000 records each from TMDB, Wikidata, and TVmaze.

## Setup

1. Create and activate a virtual environment:
   - Windows PowerShell: `py -m venv .venv` then ` .\.venv\Scripts\Activate.ps1`
   - macOS/Linux: `python -m venv .venv` then `source .venv/bin/activate`
2. Install dependencies: `python -m pip install -r requirements_movie_sources.txt`
3. Install Playwright's browser: `python -m playwright install chromium`
4. Put your TMDB read access token in `.env` as `TMDB_TOKEN=your_token`.
5. Run: `python scraper.py`

## Output

- `data/movies_3000.csv`: 3,000 combined records, with 1,000 from each source.
- `data/images/`: exactly 50 downloaded TMDB poster images, referenced by the CSV.

If any source cannot provide its full requested count or the 50 images cannot be
collected, the scraper reports a failure and does not write a partial combined
CSV. Targets can be adjusted with `--tmdb-target`, `--wikidata-target`, and
`--tvmaze-target` for smaller test runs.