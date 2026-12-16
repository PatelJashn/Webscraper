
-- =====================================================
-- MOVIE & TV CONTENT DATA ENGINEERING PROJECT
-- 02 - DATA VALIDATION AFTER PYTHON ETL IMPORT
-- =====================================================

USE movie_project;

-- 1. Check all database tables
SHOW TABLES;

-- 2. Check total content records
SELECT COUNT(*) AS total_content
FROM content;

-- 3. Check records contributed by each source
SELECT
    s.source_name,
    COUNT(*) AS total_records
FROM content c
JOIN sources s
    ON c.source_id = s.source_id
GROUP BY s.source_name
ORDER BY total_records DESC;

-- 4. Check total genres
SELECT COUNT(*) AS total_genres
FROM genres;

-- 5. Check content-genre relationships
SELECT COUNT(*) AS total_genre_relationships
FROM content_genres;

-- 6. Check media records
SELECT COUNT(*) AS total_media_records
FROM media;

-- 7. Check media records by type
SELECT
    media_type,
    COUNT(*) AS total_records
FROM media
GROUP BY media_type;

-- 8. Check records by source and media
SELECT
    s.source_name,
    COUNT(m.media_id) AS total_media_records
FROM sources s
JOIN content c
    ON s.source_id = c.source_id
LEFT JOIN media m
    ON c.content_id = m.content_id
GROUP BY s.source_name
ORDER BY total_media_records DESC;

-- 9. Preview imported content
SELECT
    title,
    release_year,
    rating,
    rating_votes
FROM content
LIMIT 10;
