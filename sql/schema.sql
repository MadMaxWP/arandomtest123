-- Authored by Max (https://meta.wikimedia.org/wiki/User:Max)
-- SPDX-License-Identifier: GPL-3.0-or-later

CREATE TABLE IF NOT EXISTS category_events (
  id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  category varchar(255) NOT NULL,
  page_id int(10) unsigned DEFAULT NULL,
  page_name varchar(255) NOT NULL,
  actor varchar(255) NOT NULL,
  actor_id bigint(20) unsigned DEFAULT NULL,
  timestamp char(14) NOT NULL,
  action tinyint(3) unsigned NOT NULL,
  diff int(10) unsigned DEFAULT NULL,
  oldid int(10) unsigned DEFAULT NULL,
  comment text DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_category_time (category, timestamp, id),
  KEY idx_actor_time (actor, timestamp, id),
  KEY idx_page_time (page_id, timestamp, id),
  KEY idx_time (timestamp, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- copy is only above 0 for doubles in the old files
CREATE TABLE IF NOT EXISTS leaderboard (
  id bigint unsigned NOT NULL AUTO_INCREMENT,
  month char(6) NOT NULL,
  actor varchar(255) NOT NULL,
  diff int unsigned NOT NULL,
  copy tinyint unsigned NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY entry (month, actor, diff, copy)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS unref_pages (
  id bigint unsigned NOT NULL AUTO_INCREMENT,
  list tinyint unsigned NOT NULL,
  title varchar(255) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY entry (list, title)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS link_templates (
  id int unsigned NOT NULL AUTO_INCREMENT,
  name varchar(255) NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY entry (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS state (
  name varchar(50) NOT NULL,
  value text NOT NULL,
  updated timestamp NOT NULL DEFAULT current_timestamp() ON UPDATE current_timestamp(),
  PRIMARY KEY (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS job_runs (
  id bigint unsigned NOT NULL AUTO_INCREMENT,
  job varchar(50) NOT NULL,
  started datetime NOT NULL,
  finished datetime DEFAULT NULL,
  ok tinyint(1) DEFAULT NULL,
  note text DEFAULT NULL,
  PRIMARY KEY (id),
  KEY last_run (job, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
