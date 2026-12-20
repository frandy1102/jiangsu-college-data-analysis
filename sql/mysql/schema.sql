CREATE DATABASE IF NOT EXISTS course_js_majors CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE course_js_majors;

CREATE TABLE IF NOT EXISTS schools (
  moe_school_id CHAR(10) PRIMARY KEY,
  school_name VARCHAR(200) NOT NULL,
  province VARCHAR(50), province_short VARCHAR(50),
  city VARCHAR(100), city_short VARCHAR(100), level VARCHAR(50),
  id_province_code CHAR(2), id_valid BOOLEAN, id_province_match BOOLEAN,
  source_url TEXT, collected_at DATETIME,
  INDEX idx_school_name (school_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS majors (
  major_code VARCHAR(8) PRIMARY KEY,
  code_body CHAR(6), code_suffix VARCHAR(2),
  is_special BOOLEAN, is_state_controlled BOOLEAN, code_valid BOOLEAN,
  major_name VARCHAR(200) NOT NULL,
  discipline VARCHAR(100), discipline_valid BOOLEAN,
  major_category VARCHAR(100), study_years VARCHAR(50),
  study_years_status VARCHAR(50), degree_category VARCHAR(100),
  degree_primary VARCHAR(100), degree_alt VARCHAR(100),
  catalog_year SMALLINT, source_url TEXT,
  INDEX idx_major_name (major_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sources (
  source_hash CHAR(64) PRIMARY KEY,
  source_type VARCHAR(100), publisher_std VARCHAR(200),
  publisher VARCHAR(200), source_title VARCHAR(500),
  source_url TEXT NOT NULL, published_year SMALLINT,
  http_status SMALLINT, fetched_at DATETIME,
  raw_file VARCHAR(500), raw_file_exists BOOLEAN, note TEXT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS school_major (
  relation_id BIGINT AUTO_INCREMENT PRIMARY KEY,
  school_name VARCHAR(200) NOT NULL,
  major_name VARCHAR(200) NOT NULL,
  major_code VARCHAR(8), code_level VARCHAR(80),
  moe_school_id CHAR(10), id_valid BOOLEAN,
  in_schools BOOLEAN, in_majors BOOLEAN, is_vocational BOOLEAN,
  analysis_ready BOOLEAN, data_year SMALLINT,
  year_basis VARCHAR(100), data_year_verified BOOLEAN,
  relation_type VARCHAR(200), relation_note TEXT,
  source_url TEXT, source_hash CHAR(64),
  collected_at DATETIME, raw_file VARCHAR(500),
  catalog_major_code VARCHAR(8),
  CONSTRAINT fk_relation_school FOREIGN KEY (moe_school_id) REFERENCES schools(moe_school_id),
  CONSTRAINT fk_relation_major FOREIGN KEY (catalog_major_code) REFERENCES majors(major_code),
  CONSTRAINT fk_relation_source FOREIGN KEY (source_hash) REFERENCES sources(source_hash),
  UNIQUE KEY uq_relation (school_name, major_name, data_year),
  INDEX idx_relation_school (school_name),
  INDEX idx_relation_major (major_name),
  INDEX idx_relation_year (data_year)
) ENGINE=InnoDB;
