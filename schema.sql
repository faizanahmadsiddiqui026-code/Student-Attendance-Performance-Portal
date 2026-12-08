-- SAPP database schema for MySQL 8 (Experiment 14).
-- Optional: the app creates these tables itself on first start; use this file to create them by hand.
CREATE DATABASE IF NOT EXISTS sapp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sapp;

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	username VARCHAR(50) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	email VARCHAR(120), 
	password_hash VARCHAR(100) NOT NULL, 
	`role` VARCHAR(10) NOT NULL, 
	active BOOL NOT NULL, 
	roll_no VARCHAR(30), 
	semester INTEGER, 
	employee_id VARCHAR(30), 
	department VARCHAR(60), 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_username ON users (username);

CREATE TABLE courses (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	code VARCHAR(20) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	credits INTEGER NOT NULL, 
	semester INTEGER, 
	teacher_id INTEGER, 
	active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (code), 
	FOREIGN KEY(teacher_id) REFERENCES users (id)
);

CREATE TABLE assessments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	course_id INTEGER NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	type VARCHAR(20) NOT NULL, 
	max_marks FLOAT NOT NULL, 
	weightage FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);
CREATE INDEX ix_assessments_course_id ON assessments (course_id);

CREATE TABLE attendance (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	course_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	class_date DATE NOT NULL, 
	status VARCHAR(1) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_attendance UNIQUE (course_id, student_id, class_date), 
	FOREIGN KEY(course_id) REFERENCES courses (id), 
	FOREIGN KEY(student_id) REFERENCES users (id)
);
CREATE INDEX ix_attendance_student_id ON attendance (student_id);
CREATE INDEX ix_attendance_course_id ON attendance (course_id);

CREATE TABLE enrollments (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	student_id INTEGER NOT NULL, 
	course_id INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_enrollment UNIQUE (student_id, course_id), 
	FOREIGN KEY(student_id) REFERENCES users (id), 
	FOREIGN KEY(course_id) REFERENCES courses (id)
);

CREATE TABLE marks (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	assessment_id INTEGER NOT NULL, 
	student_id INTEGER NOT NULL, 
	marks FLOAT NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_mark UNIQUE (assessment_id, student_id), 
	FOREIGN KEY(assessment_id) REFERENCES assessments (id), 
	FOREIGN KEY(student_id) REFERENCES users (id)
);
CREATE INDEX ix_marks_assessment_id ON marks (assessment_id);
CREATE INDEX ix_marks_student_id ON marks (student_id);
