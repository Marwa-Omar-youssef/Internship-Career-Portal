-- ICP local demo data for internship_career_portal_test only.
-- Safety: connect to the test database, run SELECT DATABASE(), and continue only
-- when it returns internship_career_portal_test. This file has no USE statement.
-- Every write is schema-qualified and gated by DATABASE(); running it while
-- connected to another database inserts no rows. It never deletes or updates data.
-- Local demo credentials are documented in README.md.

-- Skills used by opportunity search and student profiles.
INSERT IGNORE INTO internship_career_portal_test.skills (skill_name)
SELECT 'Python' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Flask' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'SQL' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Data Analysis' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Statistics' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Machine Learning' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Pandas' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'NumPy' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'scikit-learn' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'JavaScript' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'HTML' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'CSS' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'React' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Git' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Problem Solving' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Data Visualization' WHERE DATABASE() = 'internship_career_portal_test'
UNION ALL SELECT 'Software Engineering' WHERE DATABASE() = 'internship_career_portal_test';

-- Demo accounts. Hashes use Werkzeug's scrypt format, verified by the app login.
INSERT INTO internship_career_portal_test.users (name, email, password_hash, role)
SELECT 'Amira Hassan', 'student.amira@example.test',
       'scrypt:32768:8:1$08Oyv0r5T1Jmijbh$f6c9b9a2ed20acea54329477ec411b2c8c82dea437177e57f7e93a4b2ca48e94b0a7a0c1ed059a53b0ec6c20eefe966a093a3fd3f5d9e210e8db7b89c151a361',
       'Student'
WHERE DATABASE() = 'internship_career_portal_test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.users WHERE email = 'student.amira@example.test');

INSERT INTO internship_career_portal_test.users (name, email, password_hash, role)
SELECT 'Omar Khaled', 'student.omar@example.test',
       'scrypt:32768:8:1$8EbzfS2niEGVpzGX$a153952b15c248cd56b1655dcd85f73de69d7be6a706befbdf3104b55ad09c1bdf4a91403b7be46d00248c53d5cf477e5481ca3c7354b829e4ac0e63a6b44345',
       'Student'
WHERE DATABASE() = 'internship_career_portal_test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.users WHERE email = 'student.omar@example.test');

INSERT INTO internship_career_portal_test.users (name, email, password_hash, role)
SELECT 'Nour El-Sayed', 'recruiter.nour@example.test',
       'scrypt:32768:8:1$mTAbGoTbiDW3mOZn$2da76f24b56de8f8c4f64d7abda87dd6ec7c43db7c58063b1819f6f6d4fbd4ddcad47a49ff9d498fae968520a9d329607e9d5de133a7c56a5ae8bd569d271799',
       'Recruiter'
WHERE DATABASE() = 'internship_career_portal_test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.users WHERE email = 'recruiter.nour@example.test');

INSERT INTO internship_career_portal_test.users (name, email, password_hash, role)
SELECT 'Ahmed Farouk', 'recruiter.ahmed@example.test',
       'scrypt:32768:8:1$5YY2vMjIi9ZbKCsS$e566fc29141c1dcb92f623d491874eea9df99178c4c13c1c28f6518b859ed009a1507a28397308ad7052d8d80df76dc40aa5b4596388a405913957d8e7bf4086',
       'Recruiter'
WHERE DATABASE() = 'internship_career_portal_test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.users WHERE email = 'recruiter.ahmed@example.test');

-- Role-specific profiles are keyed by users.user_id, as required by the schema.
INSERT INTO internship_career_portal_test.students
    (user_id, university, major, graduation_year, career_interests)
SELECT u.user_id, 'Cairo University', 'Computer Science', 2027,
       'Backend development, data science, and machine learning'
FROM internship_career_portal_test.users u
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'student.amira@example.test'
  AND u.role = 'Student'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.students s WHERE s.user_id = u.user_id);

INSERT INTO internship_career_portal_test.students
    (user_id, university, major, graduation_year, career_interests)
SELECT u.user_id, 'Alexandria University', 'Information Systems', 2028,
       'Frontend development, software engineering, and analytics'
FROM internship_career_portal_test.users u
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'student.omar@example.test'
  AND u.role = 'Student'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.students s WHERE s.user_id = u.user_id);

INSERT INTO internship_career_portal_test.recruiters
    (user_id, company_name, industry, description, contact_information)
SELECT u.user_id, 'Nile Technology', 'Software',
       'Cairo-based product team building digital services and data platforms.',
       'careers@nile-technology.example.test'
FROM internship_career_portal_test.users u
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND u.role = 'Recruiter'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.recruiters r WHERE r.user_id = u.user_id);

INSERT INTO internship_career_portal_test.recruiters
    (user_id, company_name, industry, description, contact_information)
SELECT u.user_id, 'Alexandria Digital Labs', 'Technology',
       'A small engineering group working on web products and applied analytics.',
       'talent@alexandria-digital.example.test'
FROM internship_career_portal_test.users u
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND u.role = 'Recruiter'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.recruiters r WHERE r.user_id = u.user_id);

-- Five future published opportunities, one expired listing, and one draft are
-- included. A second entry-level listing makes type filtering useful to students.
INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Python Developer Internship',
       'Build and test Python services with support from an experienced product team.',
       'Python, basic SQL, Git, and clear communication.', 'Internship', 'Cairo',
       'Remote', '3 months', DATE_ADD(CURDATE(), INTERVAL 45 DAY),
       DATE_SUB(NOW(), INTERVAL 2 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Python Developer Internship');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Data Science Internship',
       'Explore datasets, build clear analyses, and present findings to product teams.',
       'Python, statistics, Pandas, and curiosity about data.', 'Internship', 'Giza',
       'Hybrid', '4 months', DATE_ADD(CURDATE(), INTERVAL 35 DAY),
       DATE_SUB(NOW(), INTERVAL 1 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Data Science Internship');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Machine Learning Internship',
       'Prototype and evaluate machine learning models for real product questions.',
       'Python, Machine Learning, NumPy, and introductory scikit-learn.', 'Internship', 'Cairo',
       'On-site', '3 months', DATE_ADD(CURDATE(), INTERVAL 60 DAY),
       DATE_SUB(NOW(), INTERVAL 4 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Machine Learning Internship');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Frontend Developer Internship',
       'Implement responsive pages and collaborate with designers and backend developers.',
       'JavaScript, HTML, CSS, React fundamentals, and Git.', 'Internship', 'Alexandria',
       'Remote', '3 months', DATE_ADD(CURDATE(), INTERVAL 50 DAY),
       DATE_SUB(NOW(), INTERVAL 3 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Frontend Developer Internship');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Software Engineering Internship',
       'A past opportunity kept in the demo data to show how expired listings are excluded.',
       'Programming fundamentals, problem solving, and teamwork.', 'Internship', 'Giza',
       'Hybrid', '3 months', DATE_SUB(CURDATE(), INTERVAL 7 DAY),
       DATE_SUB(NOW(), INTERVAL 20 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Software Engineering Internship');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Entry-level Data Analyst',
       'Prepare reports and dashboards that help teams make evidence-based decisions.',
       'SQL, Data Analysis, statistics, and data visualization.', 'Entry-level Job', 'Alexandria',
       'On-site', NULL, DATE_ADD(CURDATE(), INTERVAL 40 DAY), NULL, 'Draft'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Entry-level Data Analyst');

INSERT INTO internship_career_portal_test.job_listings
    (recruiter_id, title, description, requirements, opportunity_type, location,
     work_mode, duration, deadline, published_at, status)
SELECT r.recruiter_id, 'Junior Data Analyst',
       'Support reporting, clean data, and build dashboards with an analytics team.',
       'SQL, Data Analysis, statistics, and data visualization.', 'Entry-level Job', 'Alexandria',
       'On-site', NULL, DATE_ADD(CURDATE(), INTERVAL 42 DAY),
       DATE_SUB(NOW(), INTERVAL 5 DAY), 'Published'
FROM internship_career_portal_test.recruiters r
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND NOT EXISTS (SELECT 1 FROM internship_career_portal_test.job_listings j
                  WHERE j.recruiter_id = r.recruiter_id AND j.title = 'Junior Data Analyst');

-- Searchable opportunity skills. All foreign keys resolve by stable natural keys.
INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('Python', 'Flask', 'SQL', 'Git')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND j.title = 'Python Developer Internship';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('Python', 'Data Analysis', 'Statistics', 'Pandas')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND j.title = 'Data Science Internship';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('Python', 'Machine Learning', 'NumPy', 'scikit-learn')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND j.title = 'Machine Learning Internship';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('JavaScript', 'HTML', 'CSS', 'React', 'Git')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND j.title = 'Frontend Developer Internship';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('Software Engineering', 'Python', 'Git', 'Problem Solving')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.nour@example.test'
  AND j.title = 'Software Engineering Internship';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('SQL', 'Data Analysis', 'Statistics', 'Data Visualization')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND j.title = 'Entry-level Data Analyst';

INSERT IGNORE INTO internship_career_portal_test.listing_skills (listing_id, skill_id)
SELECT j.listing_id, s.skill_id
FROM internship_career_portal_test.job_listings j
JOIN internship_career_portal_test.recruiters r ON r.recruiter_id = j.recruiter_id
JOIN internship_career_portal_test.users u ON u.user_id = r.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('SQL', 'Data Analysis', 'Statistics', 'Data Visualization')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'recruiter.ahmed@example.test'
  AND j.title = 'Junior Data Analyst';

-- Student skills are optional but make profile and skill-gap pages useful.
INSERT IGNORE INTO internship_career_portal_test.student_skills (student_id, skill_id)
SELECT st.student_id, s.skill_id
FROM internship_career_portal_test.students st
JOIN internship_career_portal_test.users u ON u.user_id = st.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('Python', 'SQL', 'Data Analysis', 'Git')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'student.amira@example.test';

INSERT IGNORE INTO internship_career_portal_test.student_skills (student_id, skill_id)
SELECT st.student_id, s.skill_id
FROM internship_career_portal_test.students st
JOIN internship_career_portal_test.users u ON u.user_id = st.user_id
JOIN internship_career_portal_test.skills s ON s.skill_name IN ('JavaScript', 'HTML', 'CSS', 'Python')
WHERE DATABASE() = 'internship_career_portal_test'
  AND u.email = 'student.omar@example.test';
