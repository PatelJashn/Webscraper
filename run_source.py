
import json
import sys
from pathlib import Path

import scraper

DATA_DIR = Path(__file__).resolve().parent / "data"

def save_source(name, records):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    csv_path = DATA_DIR / f"{name}.csv"
    json_path = DATA_DIR / f"{name}.json"

    scraper.save_csv(csv_path, records)

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(records, file, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(records)} records:")
    print(f"CSV:  {csv_path}")
    print(f"JSON: {json_path}")


def main():
    if len(sys.argv) != 3:
        print("Usage: python run_source.py tvmaze 500")
        print("   or: python run_source.py wikidata 500")
        return 1

    source = sys.argv[1].lower()
    target = int(sys.argv[2])

    if target < 1:
        print("Target must be at least 1.")
        return 1

    collectors = {
        "tvmaze": scraper.scrape_tvmaze,
        "wikidata": scraper.scrape_wikidata,
    }

    if source not in collectors:
        print("Choose tvmaze or wikidata.")
        return 1

    records, report = collectors[source](target)

    if len(records) != target:
        print(f"\nWARNING: Requested {target}, but collected {len(records)}.")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    save_source(
        "tvmaze_shows" if source == "tvmaze" else "wikidata_movies",
        records,
    )

    print("\nScraping completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
