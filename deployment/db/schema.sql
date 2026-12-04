
-- ============================================
-- Internship & Career Portal (ICP)
-- Phase 4 - Database Schema
-- MySQL 8.0+
-- ============================================

CREATE DATABASE IF NOT EXISTS internship_career_portal
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE internship_career_portal;

-- 1. USERS
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Student', 'Recruiter') NOT NULL,
    registration_date DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. STUDENTS
CREATE TABLE students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    university VARCHAR(100),
    major VARCHAR(100),
    graduation_year YEAR,
    career_interests TEXT,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. RECRUITERS
CREATE TABLE recruiters (
    recruiter_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    company_name VARCHAR(150) NOT NULL,
    industry VARCHAR(100),
    description TEXT,
    contact_information VARCHAR(255),
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. SKILLS
CREATE TABLE skills (
    skill_id INT AUTO_INCREMENT PRIMARY KEY,
    skill_name VARCHAR(80) NOT NULL UNIQUE
) ENGINE=InnoDB;

-- 5. JOB LISTINGS
CREATE TABLE job_listings (
    listing_id INT AUTO_INCREMENT PRIMARY KEY,
    recruiter_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    description TEXT NOT NULL,
    requirements TEXT NOT NULL,
    opportunity_type ENUM('Internship', 'Entry-level Job') NOT NULL,
    location VARCHAR(100) NOT NULL,
    work_mode ENUM('On-site', 'Remote', 'Hybrid') NOT NULL,
    duration VARCHAR(50),
    deadline DATE NOT NULL,
    published_at DATETIME,
    status ENUM('Draft', 'Published', 'Closed')
        NOT NULL DEFAULT 'Draft',
    FOREIGN KEY (recruiter_id)
        REFERENCES recruiters(recruiter_id)
        ON DELETE RESTRICT,
    INDEX idx_listing_status (status),
    INDEX idx_listing_deadline (deadline),
    INDEX idx_listing_type (opportunity_type),
    INDEX idx_listing_location (location)
) ENGINE=InnoDB;

-- 6. STUDENT_SKILLS
CREATE TABLE student_skills (
    student_id INT NOT NULL,
    skill_id INT NOT NULL,
    PRIMARY KEY (student_id, skill_id),
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    FOREIGN KEY (skill_id)
        REFERENCES skills(skill_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 7. LISTING_SKILLS
CREATE TABLE listing_skills (
    listing_id INT NOT NULL,
    skill_id INT NOT NULL,
    PRIMARY KEY (listing_id, skill_id),
    FOREIGN KEY (listing_id)
        REFERENCES job_listings(listing_id)
        ON DELETE CASCADE,
    FOREIGN KEY (skill_id)
        REFERENCES skills(skill_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 8. RESUMES
CREATE TABLE resumes (
    resume_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 9. FAVORITES
CREATE TABLE favorites (
    favorite_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    listing_id INT NOT NULL,
    saved_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, listing_id),
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    FOREIGN KEY (listing_id)
        REFERENCES job_listings(listing_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 10. APPLICATIONS
CREATE TABLE applications (
    application_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    listing_id INT NOT NULL,
    resume_id INT NOT NULL,
    status ENUM(
        'Submitted',
        'Under Review',
        'Shortlisted',
        'Interview Scheduled',
        'Accepted',
        'Rejected',
        'Withdrawn'
    ) NOT NULL DEFAULT 'Submitted',
    review_group ENUM(
        'New Applicants',
        'Under Evaluation',
        'Shortlisted',
        'Final Candidates'
    ) NOT NULL DEFAULT 'New Applicants',
    student_feedback TEXT,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    last_updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE (student_id, listing_id),
    FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (listing_id)
        REFERENCES job_listings(listing_id)
        ON DELETE RESTRICT,
    FOREIGN KEY (resume_id)
        REFERENCES resumes(resume_id)
        ON DELETE RESTRICT,
    INDEX idx_application_status (status),
    INDEX idx_application_group (review_group)
) ENGINE=InnoDB;

-- 11. EVALUATION NOTES
CREATE TABLE evaluation_notes (
    note_id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    recruiter_id INT NOT NULL,
    content TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (application_id)
        REFERENCES applications(application_id)
        ON DELETE CASCADE,
    FOREIGN KEY (recruiter_id)
        REFERENCES recruiters(recruiter_id)
        ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 12. INTERVIEWS
CREATE TABLE interviews (
    interview_id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL UNIQUE,
    date_time DATETIME NOT NULL,
    format VARCHAR(30) NOT NULL,
    location_or_link VARCHAR(255) NOT NULL,
    FOREIGN KEY (application_id)
        REFERENCES applications(application_id)
        ON DELETE CASCADE
) ENGINE=InnoDB;

-- 13. NOTIFICATIONS
CREATE TABLE notifications (
    notification_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    message VARCHAR(500) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    is_read BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE CASCADE,
    INDEX idx_notification_user (user_id, is_read)
) ENGINE=InnoDB;

-- END OF SCHEMA

