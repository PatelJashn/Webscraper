
import json
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"

sources = {
    "tmdb": "movies_1000.json",
    "tvmaze": "tvmaze_shows.json",
    "wikidata": "wikidata_movies.json",
}

all_records = []

for source, filename in sources.items():
    path = DATA_DIR / filename

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    for record in records:
        record["source"] = source

    all_records.extend(records)
    print(f"{source}: {len(records)} records loaded")

# Save combined JSON
json_path = DATA_DIR / "all_sources_1804.json"

with json_path.open("w", encoding="utf-8") as file:
    json.dump(all_records, file, ensure_ascii=False, indent=2)

# Save combined CSV
csv_path = DATA_DIR / "all_sources_1804.csv"
pd.DataFrame(all_records).to_csv(csv_path, index=False)

print("\nCombined dataset created.")
print(f"Total records: {len(all_records)}")
print(f"JSON: {json_path}")
print(f"CSV:  {csv_path}")
