-- MySQL 8 schema, generated from app/models.py.  CREATE DATABASE hirelens CHARACTER SET utf8mb4; USE hirelens;

CREATE TABLE skills (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(80) NOT NULL, 
	category VARCHAR(40), 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(160) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	`role` VARCHAR(20) NOT NULL, 
	is_active_user BOOL NOT NULL, 
	created_at DATETIME, 
	last_login_at DATETIME, 
	PRIMARY KEY (id)
);

CREATE TABLE candidates (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(20), 
	name VARCHAR(120) NOT NULL, 
	email VARCHAR(160) NOT NULL, 
	phone VARCHAR(30), 
	gender VARCHAR(20), 
	city VARCHAR(80), 
	education VARCHAR(40), 
	experience_years FLOAT, 
	source VARCHAR(40), 
	resume_score INTEGER, 
	resume_path VARCHAR(255), 
	resume_filename VARCHAR(255), 
	created_by INTEGER, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	UNIQUE (email), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE TABLE jobs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(24), 
	title VARCHAR(120) NOT NULL, 
	department VARCHAR(80), 
	location VARCHAR(80), 
	description TEXT, 
	min_experience FLOAT, 
	openings INTEGER, 
	status VARCHAR(10), 
	created_by INTEGER, 
	created_at DATETIME, 
	closed_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE TABLE applications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	candidate_id INTEGER NOT NULL, 
	job_id INTEGER NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	applied_at DATETIME, 
	updated_at DATETIME, 
	decided_at DATETIME, 
	skill_match FLOAT, 
	suitability FLOAT, 
	shortlist_prob FLOAT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_candidate_job UNIQUE (candidate_id, job_id), 
	FOREIGN KEY(candidate_id) REFERENCES candidates (id) ON DELETE CASCADE, 
	FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE TABLE candidate_skills (
	candidate_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	PRIMARY KEY (candidate_id, skill_id), 
	FOREIGN KEY(candidate_id) REFERENCES candidates (id) ON DELETE CASCADE, 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE job_skills (
	job_id INTEGER NOT NULL, 
	skill_id INTEGER NOT NULL, 
	is_mandatory BOOL NOT NULL, 
	PRIMARY KEY (job_id, skill_id), 
	FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE, 
	FOREIGN KEY(skill_id) REFERENCES skills (id)
);

CREATE TABLE resume_details (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	candidate_id INTEGER NOT NULL, 
	raw_text LONGTEXT, 
	parsed_name VARCHAR(120), 
	parsed_email VARCHAR(160), 
	parsed_phone VARCHAR(30), 
	education JSON, 
	experience_years FLOAT, 
	skills JSON, 
	quality_score INTEGER, 
	parsed_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (candidate_id), 
	FOREIGN KEY(candidate_id) REFERENCES candidates (id) ON DELETE CASCADE
);

CREATE TABLE application_history (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	application_id INTEGER NOT NULL, 
	from_status VARCHAR(24), 
	to_status VARCHAR(24) NOT NULL, 
	changed_by INTEGER, 
	changed_at DATETIME, 
	note VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id) ON DELETE CASCADE, 
	FOREIGN KEY(changed_by) REFERENCES users (id)
);

CREATE TABLE interviews (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	application_id INTEGER NOT NULL, 
	interviewer_id INTEGER, 
	round_no INTEGER, 
	scheduled_at DATETIME NOT NULL, 
	mode VARCHAR(20), 
	result VARCHAR(12), 
	rating INTEGER, 
	feedback TEXT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(application_id) REFERENCES applications (id) ON DELETE CASCADE, 
	FOREIGN KEY(interviewer_id) REFERENCES users (id)
);
