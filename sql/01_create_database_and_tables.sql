
-- =====================================================
-- MOVIE & TV CONTENT DATA ENGINEERING PROJECT
-- 01 - DATABASE AND TABLE CREATION
-- =====================================================

CREATE DATABASE IF NOT EXISTS movie_project;

USE movie_project;

-- 1. Sources table
CREATE TABLE IF NOT EXISTS sources (
    source_id INT AUTO_INCREMENT PRIMARY KEY,
    source_name VARCHAR(50) NOT NULL UNIQUE
);

-- 2. Content table
CREATE TABLE IF NOT EXISTS content (
    content_id INT AUTO_INCREMENT PRIMARY KEY,
    source_id INT NOT NULL,
    external_id VARCHAR(100) NOT NULL,
    record_type VARCHAR(50),
    title TEXT NOT NULL,
    release_date DATE,
    release_year INT,
    description TEXT,
    original_language VARCHAR(50),
    rating DECIMAL(5,2),
    rating_votes INT,
    popularity DECIMAL(12,3),
    country VARCHAR(255),
    runtime_minutes INT,
    network VARCHAR(255),
    status VARCHAR(100),
    show_type VARCHAR(100),
    source_url TEXT,
    cast TEXT,
    UNIQUE (source_id, external_id),
    FOREIGN KEY (source_id) REFERENCES sources(source_id)
);

-- 3. Genres table
CREATE TABLE IF NOT EXISTS genres (
    genre_id INT AUTO_INCREMENT PRIMARY KEY,
    source_id INT NOT NULL,
    genre_value VARCHAR(100) NOT NULL,
    UNIQUE (source_id, genre_value),
    FOREIGN KEY (source_id) REFERENCES sources(source_id)
);

-- 4. Content-Genres relationship table
CREATE TABLE IF NOT EXISTS content_genres (
    content_id INT NOT NULL,
    genre_id INT NOT NULL,
    PRIMARY KEY (content_id, genre_id),
    FOREIGN KEY (content_id) REFERENCES content(content_id),
    FOREIGN KEY (genre_id) REFERENCES genres(genre_id)
);

-- 5. Media table
CREATE TABLE IF NOT EXISTS media (
    media_id INT AUTO_INCREMENT PRIMARY KEY,
    content_id INT NOT NULL,
    media_type VARCHAR(50),
    media_url TEXT,
    poster_filename VARCHAR(255),
    hdfs_path TEXT,
    local_path TEXT,
    FOREIGN KEY (content_id) REFERENCES content(content_id)
);

-- Display created tables
SHOW TABLES;
