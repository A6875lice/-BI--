-- Структура БД АИС «Аналитика ДПО» (СУБД MySQL 8.0)
-- Соответствует п. 2.5.4 отчета по преддипломной практике.
-- Предметная область: отчётный контур корпоративного ДПО (контингент, прогресс
-- по этапам обучения, результаты аттестации, выдаваемые документы о квалификации,
-- учебная нагрузка преподавателей). Учёт счетов и оплат в систему не входит:
-- договор хранится как справочный разрез отчётности (поле total_amount — справочно).
-- Запуск: mysql -u root -p < data\schema.sql

CREATE DATABASE IF NOT EXISTS analytics_dpo CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE analytics_dpo;

CREATE TABLE statuses (
  status_id   TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  entity_type VARCHAR(30) NOT NULL,
  name        VARCHAR(50) NOT NULL,
  UNIQUE KEY uq_status (entity_type, name)
) ENGINE=InnoDB;

CREATE TABLE roles (
  role_id     TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  code        VARCHAR(30) NOT NULL UNIQUE,
  name        VARCHAR(50) NOT NULL,
  description VARCHAR(200),
  is_system   TINYINT(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE corporate_clients (
  client_id      INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(150) NOT NULL,
  inn            CHAR(10) NOT NULL UNIQUE,
  kpp            CHAR(9),
  industry       VARCHAR(100) NOT NULL,
  legal_address  VARCHAR(200) NOT NULL,
  contact_person VARCHAR(100) NOT NULL,
  contact_email  VARCHAR(100) NOT NULL,
  contact_phone  VARCHAR(20),
  reg_date       DATE NOT NULL
) ENGINE=InnoDB;

CREATE TABLE users (
  user_id       INT AUTO_INCREMENT PRIMARY KEY,
  full_name     VARCHAR(150) NOT NULL,
  email         VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role_id       TINYINT UNSIGNED NOT NULL,
  client_id     INT,
  created_at    DATETIME NOT NULL,
  is_active     TINYINT(1) NOT NULL DEFAULT 1,
  FOREIGN KEY (role_id) REFERENCES roles (role_id),
  FOREIGN KEY (client_id) REFERENCES corporate_clients (client_id)
) ENGINE=InnoDB;

CREATE TABLE programs (
  program_id  INT AUTO_INCREMENT PRIMARY KEY,
  code        VARCHAR(20) NOT NULL UNIQUE,
  title       VARCHAR(200) NOT NULL,
  category    VARCHAR(100) NOT NULL,
  hours       INT NOT NULL,
  description TEXT,
  tariff      DECIMAL(10,2) NOT NULL,
  status_id   TINYINT UNSIGNED NOT NULL,
  FOREIGN KEY (status_id) REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE modules (
  module_id INT AUTO_INCREMENT PRIMARY KEY,
  program_id INT NOT NULL,
  seq_num   TINYINT UNSIGNED NOT NULL,
  title     VARCHAR(200) NOT NULL,
  hours     INT NOT NULL,
  description TEXT,
  FOREIGN KEY (program_id) REFERENCES programs (program_id)
) ENGINE=InnoDB;

CREATE TABLE teachers (
  teacher_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name  VARCHAR(150) NOT NULL,
  degree     VARCHAR(100),
  position   VARCHAR(100) NOT NULL,
  email      VARCHAR(100),
  phone      VARCHAR(20)
) ENGINE=InnoDB;

-- Привязка учётной записи к данным её роли. В реализации (Django) учётные записи
-- взяты из штатной таблицы auth_user, поэтому поля users.client_id и ссылку на
-- преподавателя вынесены в отдельную таблицу профиля (accounts.UserProfile).
CREATE TABLE user_profiles (
  profile_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id    INT NOT NULL UNIQUE,
  client_id  INT,
  teacher_id INT,
  FOREIGN KEY (user_id)    REFERENCES users (user_id),
  FOREIGN KEY (client_id)  REFERENCES corporate_clients (client_id),
  FOREIGN KEY (teacher_id) REFERENCES teachers (teacher_id)
) ENGINE=InnoDB;

-- Договор — справочный объект (разрез) отчётности; расчёты в системе не ведутся.
CREATE TABLE contracts (
  contract_id       INT AUTO_INCREMENT PRIMARY KEY,
  contract_number   VARCHAR(30) NOT NULL UNIQUE,
  client_id         INT NOT NULL,
  sign_date         DATE NOT NULL,
  start_date        DATE NOT NULL,
  end_date          DATE NOT NULL,
  total_amount      DECIMAL(12,2) NOT NULL,
  planned_listeners INT NOT NULL,
  status_id         TINYINT UNSIGNED NOT NULL,
  contract_file     VARCHAR(255),
  notes             VARCHAR(500),
  FOREIGN KEY (client_id) REFERENCES corporate_clients (client_id),
  FOREIGN KEY (status_id) REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE cohorts (
  cohort_id         INT AUTO_INCREMENT PRIMARY KEY,
  name              VARCHAR(100) NOT NULL,
  program_id        INT NOT NULL,
  contract_id       INT NOT NULL,
  teacher_id        INT,
  start_date        DATE NOT NULL,
  end_date          DATE NOT NULL,
  planned_listeners INT NOT NULL,
  status_id         TINYINT UNSIGNED NOT NULL,
  FOREIGN KEY (program_id)  REFERENCES programs (program_id),
  FOREIGN KEY (contract_id) REFERENCES contracts (contract_id),
  FOREIGN KEY (teacher_id)  REFERENCES teachers (teacher_id),
  FOREIGN KEY (status_id)   REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE listeners (
  listener_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name   VARCHAR(150) NOT NULL,
  birth_date  DATE NOT NULL,
  position    VARCHAR(100) NOT NULL,
  client_id   INT NOT NULL,
  email       VARCHAR(100) NOT NULL,
  phone       VARCHAR(20),
  added_date  DATE NOT NULL,
  FOREIGN KEY (client_id) REFERENCES corporate_clients (client_id)
) ENGINE=InnoDB;

CREATE TABLE enrollments (
  enrollment_id  INT AUTO_INCREMENT PRIMARY KEY,
  listener_id    INT NOT NULL,
  cohort_id      INT NOT NULL,
  enroll_date    DATE NOT NULL,
  status_id      TINYINT UNSIGNED NOT NULL,
  exclude_date   DATE,
  replace_reason VARCHAR(200),
  UNIQUE KEY uq_enroll (listener_id, cohort_id),
  FOREIGN KEY (listener_id) REFERENCES listeners (listener_id),
  FOREIGN KEY (cohort_id)   REFERENCES cohorts (cohort_id),
  FOREIGN KEY (status_id)   REFERENCES statuses (status_id)
) ENGINE=InnoDB;

-- Номер попытки позволяет хранить пересдачи отдельными строками
-- и рассчитывать долю сдавших с первой попытки.
CREATE TABLE learning_results (
  result_id       INT AUTO_INCREMENT PRIMARY KEY,
  enrollment_id   INT NOT NULL,
  module_id       INT NOT NULL,
  attempt         TINYINT UNSIGNED NOT NULL DEFAULT 1,
  grade           TINYINT UNSIGNED,
  attendance      DECIMAL(5,2),
  completion_date DATE,
  status_id       TINYINT UNSIGNED NOT NULL,
  comment         VARCHAR(500),
  UNIQUE KEY uq_result (enrollment_id, module_id, attempt),
  FOREIGN KEY (enrollment_id) REFERENCES enrollments (enrollment_id),
  FOREIGN KEY (module_id)     REFERENCES modules (module_id),
  FOREIGN KEY (status_id)     REFERENCES statuses (status_id)
) ENGINE=InnoDB;

-- История переходов по унифицированной модели этапов обучения:
-- enrolled | access_granted | started | module_passed | attested | document_issued
CREATE TABLE progress_events (
  event_id      INT AUTO_INCREMENT PRIMARY KEY,
  enrollment_id INT NOT NULL,
  stage         VARCHAR(40) NOT NULL,
  event_date    DATE NOT NULL,
  user_id       INT,
  note          VARCHAR(300),
  FOREIGN KEY (enrollment_id) REFERENCES enrollments (enrollment_id),
  FOREIGN KEY (user_id)       REFERENCES users (user_id)
) ENGINE=InnoDB;

-- Основна расчёта учебной нагрузки преподавателей и заполненности потоков.
CREATE TABLE teaching_assignments (
  assignment_id INT AUTO_INCREMENT PRIMARY KEY,
  teacher_id    INT NOT NULL,
  cohort_id     INT NOT NULL,
  module_id     INT,
  planned_hours SMALLINT UNSIGNED NOT NULL,
  fact_hours    SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  period        CHAR(7),
  FOREIGN KEY (teacher_id) REFERENCES teachers (teacher_id),
  FOREIGN KEY (cohort_id)  REFERENCES cohorts (cohort_id),
  FOREIGN KEY (module_id)  REFERENCES modules (module_id)
) ENGINE=InnoDB;

CREATE TABLE issued_documents (
  document_id   INT AUTO_INCREMENT PRIMARY KEY,
  enrollment_id INT NOT NULL,
  doc_type      VARCHAR(40) NOT NULL,
  doc_number    VARCHAR(40) NOT NULL UNIQUE,
  issue_date    DATE NOT NULL,
  send_date     DATE,
  status_id     TINYINT UNSIGNED NOT NULL,
  user_id       INT,
  FOREIGN KEY (enrollment_id) REFERENCES enrollments (enrollment_id),
  FOREIGN KEY (status_id)     REFERENCES statuses (status_id),
  FOREIGN KEY (user_id)       REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE TABLE report_log (
  log_id      INT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NOT NULL,
  report_type VARCHAR(50) NOT NULL,
  file_format VARCHAR(10)  NOT NULL DEFAULT 'xlsx',
  params      VARCHAR(500),
  created_at  DATETIME NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

-- Публичный веб-ресурс (требование задания: не менее 10 страниц для посетителя)
CREATE TABLE news (
  news_id            INT AUTO_INCREMENT PRIMARY KEY,
  title              VARCHAR(200) NOT NULL,
  short_description  VARCHAR(300),
  body               TEXT NOT NULL,
  published_at       DATE NOT NULL,
  is_published       TINYINT(1) NOT NULL DEFAULT 1,
  created_at         DATETIME NOT NULL
) ENGINE=InnoDB;

CREATE TABLE feedback_messages (
  message_id   INT AUTO_INCREMENT PRIMARY KEY,
  name         VARCHAR(100) NOT NULL,
  email        VARCHAR(100) NOT NULL,
  phone        VARCHAR(20),
  subject      VARCHAR(150) NOT NULL,
  message      TEXT NOT NULL,
  created_at   DATETIME NOT NULL,
  is_processed TINYINT(1) NOT NULL DEFAULT 0
) ENGINE=InnoDB;

CREATE TABLE corporate_requests (
  request_id       INT AUTO_INCREMENT PRIMARY KEY,
  organization     VARCHAR(150) NOT NULL,
  inn              CHAR(12) NOT NULL,
  contact_person   VARCHAR(100) NOT NULL,
  email            VARCHAR(100) NOT NULL,
  phone            VARCHAR(20),
  program_id       INT NOT NULL,
  listeners_file   VARCHAR(255),
  comment          TEXT,
  created_at       DATETIME NOT NULL,
  is_processed     TINYINT(1) NOT NULL DEFAULT 0,
  FOREIGN KEY (program_id) REFERENCES programs (program_id)
) ENGINE=InnoDB;

-- Справочник отчётных форм: меню кабинетов и журнал выпусков строятся по нему
CREATE TABLE report_forms (
  form_id       TINYINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  form_code     VARCHAR(10) NOT NULL UNIQUE,
  title         VARCHAR(200) NOT NULL,
  role_code     VARCHAR(30) NOT NULL,
  periodicity   VARCHAR(50) NOT NULL,
  formats       VARCHAR(20) NOT NULL,
  is_active     TINYINT(1) NOT NULL DEFAULT 1
) ENGINE=InnoDB;

-- Журнал импортов списков слушателей (файловой доступ + построчная проверка)
CREATE TABLE import_batches (
  batch_id     INT AUTO_INCREMENT PRIMARY KEY,
  file_name    VARCHAR(255) NOT NULL,
  cohort_id    INT NOT NULL,
  user_id      INT NOT NULL,
  total_rows   INT NOT NULL,
  ok_rows      INT NOT NULL,
  error_rows   INT NOT NULL,
  report       VARCHAR(500),
  created_at   DATETIME NOT NULL,
  FOREIGN KEY (cohort_id) REFERENCES cohorts (cohort_id),
  FOREIGN KEY (user_id)   REFERENCES users (user_id)
) ENGINE=InnoDB;

-- Привязка учётных записей к объектной карточке: без неё личные кабинеты
-- слушателя и преподавателя нельзя ограничить «своими» данными.
ALTER TABLE users ADD COLUMN listener_id INT AFTER client_id;
ALTER TABLE users ADD COLUMN teacher_id  INT AFTER listener_id;
ALTER TABLE users
  ADD CONSTRAINT fk_users_listener FOREIGN KEY (listener_id) REFERENCES listeners (listener_id),
  ADD CONSTRAINT fk_users_teacher  FOREIGN KEY (teacher_id)  REFERENCES teachers (teacher_id);

-- Индексы (п. 2.5.4, «Установка индексов»)
CREATE INDEX idx_contracts_client  ON contracts (client_id);
CREATE INDEX idx_contracts_status  ON contracts (status_id);
CREATE INDEX idx_cohorts_program   ON cohorts (program_id);
CREATE INDEX idx_cohorts_contract  ON cohorts (contract_id);
CREATE INDEX idx_cohorts_teacher   ON cohorts (teacher_id);
CREATE INDEX idx_modules_program   ON modules (program_id);
CREATE INDEX idx_listeners_client  ON listeners (client_id);
CREATE INDEX idx_enroll_cohort     ON enrollments (cohort_id);
CREATE INDEX idx_enroll_listener   ON enrollments (listener_id);
CREATE INDEX idx_enroll_date       ON enrollments (enroll_date);
CREATE INDEX idx_results_enroll    ON learning_results (enrollment_id);
CREATE INDEX idx_results_module    ON learning_results (module_id);
CREATE INDEX idx_progress_enroll   ON progress_events (enrollment_id);
CREATE INDEX idx_progress_date     ON progress_events (event_date);
CREATE INDEX idx_progress_stage    ON progress_events (stage);
CREATE INDEX idx_assign_teacher    ON teaching_assignments (teacher_id);
CREATE INDEX idx_assign_cohort     ON teaching_assignments (cohort_id);
CREATE INDEX idx_assign_period     ON teaching_assignments (period);
CREATE INDEX idx_docs_enrollment   ON issued_documents (enrollment_id);
CREATE INDEX idx_docs_send_date    ON issued_documents (send_date);
CREATE INDEX idx_users_role        ON users (role_id);
CREATE INDEX idx_users_client      ON users (client_id);
CREATE INDEX idx_users_listener    ON users (listener_id);
CREATE INDEX idx_users_teacher     ON users (teacher_id);
CREATE INDEX idx_log_user_date     ON report_log (user_id, created_at);
CREATE INDEX idx_news_published    ON news (is_published, published_at);
CREATE INDEX idx_requests_program  ON corporate_requests (program_id);
CREATE INDEX idx_imports_cohort    ON import_batches (cohort_id);
CREATE INDEX idx_forms_role        ON report_forms (role_code);
