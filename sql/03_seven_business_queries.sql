
-- ============================================================
-- MOVIE & TV CONTENT DATA ENGINEERING PROJECT
-- 03 - SEVEN FINAL BUSINESS SQL QUERIES
-- Database: movie_project
-- ============================================================

USE movie_project;


-- ============================================================
-- QUERY 1: DATA SOURCE CONTRIBUTION PERCENTAGE
-- How much does each data source contribute to the dataset?
-- ============================================================

SELECT
    s.source_name,
    COUNT(c.content_id) AS total_records,
    ROUND(
        100.0 * COUNT(c.content_id) /
        (SELECT COUNT(*) FROM content), 2
    ) AS contribution_percentage
FROM sources s
JOIN content c
    ON s.source_id = c.source_id
GROUP BY s.source_name
ORDER BY total_records DESC;


-- ============================================================
-- QUERY 2: MOST POPULAR CONTENT
-- Which TMDB titles have the highest popularity?
-- ============================================================

SELECT
    c.title,
    c.release_year,
    c.rating,
    c.rating_votes,
    c.popularity,
    RANK() OVER (
        ORDER BY c.popularity DESC
    ) AS popularity_rank
FROM content c
JOIN sources s
    ON c.source_id = s.source_id
WHERE s.source_name = 'tmdb'
  AND c.popularity IS NOT NULL
ORDER BY c.popularity DESC
LIMIT 10;


-- ============================================================
-- QUERY 3: TOP-RATED CONTENT WITH STRONG AUDIENCE FEEDBACK
-- Which TMDB titles have high ratings and at least 100 votes?
-- ============================================================

SELECT
    title,
    release_year,
    rating,
    rating_votes,
    popularity,
    DENSE_RANK() OVER (
        ORDER BY rating DESC, rating_votes DESC
    ) AS performance_rank
FROM content
WHERE rating IS NOT NULL
  AND rating_votes >= 100
  AND source_id = (
      SELECT source_id
      FROM sources
      WHERE source_name = 'tmdb'
  )
ORDER BY rating DESC, rating_votes DESC
LIMIT 15;


-- ============================================================
-- QUERY 4: HISTORICAL RELEASE DECADE ANALYSIS
-- How do average ratings and votes vary by release decade?
-- ============================================================

SELECT
    CONCAT(decade_start, 's') AS release_decade,
    COUNT(*) AS total_content,
    ROUND(AVG(rating), 2) AS average_rating,
    ROUND(AVG(rating_votes), 0) AS average_votes
FROM (
    SELECT
        FLOOR(c.release_year / 10) * 10 AS decade_start,
        c.rating,
        c.rating_votes
    FROM content c
    JOIN sources s
        ON c.source_id = s.source_id
    WHERE s.source_name = 'tmdb'
      AND c.release_year IS NOT NULL
      AND c.rating IS NOT NULL
) AS decade_data
GROUP BY decade_start
ORDER BY decade_start;


-- ============================================================
-- QUERY 5: TV NETWORK CATALOGUE ANALYSIS
-- Which TV networks contribute the most shows in TVmaze?
-- ============================================================

SELECT
    TRIM(c.network) AS network_name,
    COUNT(DISTINCT c.content_id) AS total_shows,
    ROUND(
        100.0 * COUNT(DISTINCT c.content_id) /
        (
            SELECT COUNT(*)
            FROM content c2
            JOIN sources s2
                ON c2.source_id = s2.source_id
            WHERE s2.source_name = 'tvmaze'
              AND c2.network IS NOT NULL
              AND TRIM(c2.network) <> ''
        ),
        2
    ) AS catalogue_share_percentage,
    RANK() OVER (
        ORDER BY COUNT(DISTINCT c.content_id) DESC
    ) AS network_rank
FROM content c
JOIN sources s
    ON c.source_id = s.source_id
WHERE s.source_name = 'tvmaze'
  AND c.network IS NOT NULL
  AND TRIM(c.network) <> ''
GROUP BY TRIM(c.network)
ORDER BY total_shows DESC
LIMIT 10;


-- ============================================================
-- QUERY 6: CONTENT RUNTIME DISTRIBUTION
-- How is content distributed across runtime categories?
-- ============================================================

SELECT
    CASE
        WHEN runtime_minutes < 30 THEN 'Short-form'
        WHEN runtime_minutes BETWEEN 30 AND 59 THEN 'Short episodes'
        WHEN runtime_minutes BETWEEN 60 AND 119 THEN 'Feature-length'
        ELSE 'Extended-length'
    END AS duration_category,
    COUNT(*) AS total_content,
    ROUND(AVG(runtime_minutes), 2) AS average_runtime,
    MIN(runtime_minutes) AS shortest_runtime,
    MAX(runtime_minutes) AS longest_runtime
FROM content
WHERE runtime_minutes IS NOT NULL
  AND runtime_minutes > 0
GROUP BY
    CASE
        WHEN runtime_minutes < 30 THEN 'Short-form'
        WHEN runtime_minutes BETWEEN 30 AND 59 THEN 'Short episodes'
        WHEN runtime_minutes BETWEEN 60 AND 119 THEN 'Feature-length'
        ELSE 'Extended-length'
    END
ORDER BY average_runtime DESC;


-- ============================================================
-- QUERY 7: DATA COMPLETENESS ANALYSIS
-- How complete are important data fields across the sources?
-- ============================================================

SELECT
    s.source_name,
    COUNT(*) AS total_records,
    ROUND(
        100.0 * SUM(
            c.title IS NOT NULL
            AND TRIM(c.title) <> ''
        ) / COUNT(*), 2
    ) AS title_completeness,
    ROUND(
        100.0 * SUM(
            c.release_date IS NOT NULL
        ) / COUNT(*), 2
    ) AS release_date_completeness,
    ROUND(
        100.0 * SUM(
            c.description IS NOT NULL
            AND TRIM(c.description) <> ''
        ) / COUNT(*), 2
    ) AS description_completeness,
    ROUND(
        100.0 * SUM(
            c.rating IS NOT NULL
        ) / COUNT(*), 2
    ) AS rating_completeness,
    ROUND(
        100.0 * SUM(
            c.original_language IS NOT NULL
            AND TRIM(c.original_language) <> ''
        ) / COUNT(*), 2
    ) AS language_completeness
FROM content c
JOIN sources s
    ON c.source_id = s.source_id
GROUP BY s.source_name
ORDER BY description_completeness DESC;
