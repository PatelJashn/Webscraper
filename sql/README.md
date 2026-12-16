# SQL Documentation – Movie & TV Content Data Engineering Project

## 1. Overview

This folder contains the MySQL database schema, data validation scripts, and seven final business analysis queries developed for our Movie & TV Content Data Engineering project.

The project combines movie and television content data collected from three sources:

- **TMDB**
- **TVmaze**
- **Wikidata**

The combined dataset contains **1,804 content records**.

## 2. Database Information

**Database name:** `movie_project`

The database contains five relational tables:

| Table | Description |
|---|---|
| `sources` | Stores the names of the data sources. |
| `content` | Stores movie and TV content details, including titles, release dates, ratings and other attributes. |
| `genres` | Stores genre information. |
| `content_genres` | Connects content records with their genres. |
| `media` | Stores media URLs and poster file references, including verified HDFS and local paths. |

## 3. SQL Files

| File | Purpose |
|---|---|
| `01_create_database_and_tables.sql` | Creates the database and five relational tables. |
| `02_validate_imported_data.sql` | Checks imported records, source contributions, genres and media. |
| `03_seven_business_queries.sql` | Contains the seven final business analysis queries. |

## 4. Data Import and Processing

The database workflow is:

1. Data is collected from TMDB, TVmaze and Wikidata.
2. Raw CSV data is stored in Hadoop HDFS.
3. Poster images are stored in HDFS.
4. A Python ETL script processes the CSV data and inserts records into MySQL.
5. The database stores the imported information across five related tables.
6. SQL queries are executed to analyse the combined dataset.

**Note:** CSV ingestion is performed by the Python ETL script, not by the SQL query files.

## 5. Data Validation

The validation script checks:

- Total content records.
- Records contributed by each source.
- Total genres.
- Content-to-genre relationships.
- Total media records.
- Media distribution by type and source.
- A preview of imported content.

Expected imported record counts:

| Source | Records |
|---|---:|
| TMDB | 804 |
| TVmaze | 500 |
| Wikidata | 500 |
| **Total** | **1,804** |

Other validation results from the completed import:

- Genres: 52
- Content-genre relationships: 3,582
- Media records: 1,303

## 6. Seven Business SQL Queries

### Query 1 – Data Source Contribution Percentage
Measures how much each data source contributes to the complete dataset.

### Query 2 – Most Popular Content
Identifies the ten most popular TMDB titles using the TMDB popularity metric.

### Query 3 – Top-Rated Content with Strong Audience Feedback
Identifies highly rated TMDB titles with at least 100 audience votes.

### Query 4 – Historical Release Decade Analysis
Groups TMDB content by release decade and analyses average ratings and audience votes.

### Query 5 – TV Network Catalogue Analysis
Identifies the TV networks contributing the most shows in the TVmaze dataset.

### Query 6 – Content Runtime Distribution
Groups records with available positive runtime into four project-defined duration categories and calculates their runtime statistics.

### Query 7 – Data Completeness Analysis
Compares the completeness of important fields, such as title, release date, description, rating and original language, across the three sources.

## 7. How to Run the SQL Files

### Step 1 – Create the database and tables

```bash
mysql -u YOUR_USERNAME -p < sql/01_create_database_and_tables.sql
```

### Step 2 – Import the dataset

Run the project's Python ETL script after creating the database tables.

### Step 3 – Validate the imported data

```bash
mysql -u YOUR_USERNAME -p movie_project < sql/02_validate_imported_data.sql
```

### Step 4 – Execute the seven business queries

```bash
mysql -u YOUR_USERNAME -p movie_project < sql/03_seven_business_queries.sql
```

Replace `YOUR_USERNAME` with your own MySQL username.

## 8. Important Notes

- TMDB popularity is a provider-specific metric and is different from audience rating.
- Query 3 uses a minimum of 100 votes to reduce the influence of ratings based on very few votes.
- Query 5 analyses network information from TVmaze.
- Query 6 uses project-defined runtime categories, not official industry classifications.
- Query 7 measures field completeness, not data accuracy.
- Some sources have missing values for certain attributes. These are reflected in the completeness analysis.

## 9. Technologies Used

- MySQL 8.0
- SQL
- Python
- Hadoop HDFS
- Pandas
- MySQL Connector for Python

---

**Project:** Movie & TV Content Data Engineering  
**Database:** `movie_project`  
**Total Sources:** 3  
**Total Content Records:** 1,804  
**Total Database Tables:** 5  
**Final Business Queries:** 7
