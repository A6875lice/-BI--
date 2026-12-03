-- Структура БД АИС «Аналитика ДПО» (СУБД MySQL 8.0)
-- Соответствует п. 2.5.4 отчета по преддипломной практике.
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
  enrollment_id INT AUTO_INCREMENT PRIMARY KEY,
  listener_id   INT NOT NULL,
  cohort_id     INT NOT NULL,
  enroll_date   DATE NOT NULL,
  status_id     TINYINT UNSIGNED NOT NULL,
  exclude_date  DATE,
  UNIQUE KEY uq_enroll (listener_id, cohort_id),
  FOREIGN KEY (listener_id) REFERENCES listeners (listener_id),
  FOREIGN KEY (cohort_id)   REFERENCES cohorts (cohort_id),
  FOREIGN KEY (status_id)   REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE learning_results (
  result_id       INT AUTO_INCREMENT PRIMARY KEY,
  enrollment_id   INT NOT NULL,
  module_id       INT NOT NULL,
  grade           TINYINT UNSIGNED,
  attendance      DECIMAL(5,2),
  completion_date DATE,
  status_id       TINYINT UNSIGNED NOT NULL,
  comment         VARCHAR(500),
  UNIQUE KEY uq_result (enrollment_id, module_id),
  FOREIGN KEY (enrollment_id) REFERENCES enrollments (enrollment_id),
  FOREIGN KEY (module_id)     REFERENCES modules (module_id),
  FOREIGN KEY (status_id)     REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE invoices (
  invoice_id INT AUTO_INCREMENT PRIMARY KEY,
  number     VARCHAR(30) NOT NULL UNIQUE,
  contract_id INT NOT NULL,
  amount     DECIMAL(12,2) NOT NULL,
  issue_date DATE NOT NULL,
  due_date   DATE NOT NULL,
  status_id  TINYINT UNSIGNED NOT NULL,
  FOREIGN KEY (contract_id) REFERENCES contracts (contract_id),
  FOREIGN KEY (status_id)   REFERENCES statuses (status_id)
) ENGINE=InnoDB;

CREATE TABLE payments (
  payment_id INT AUTO_INCREMENT PRIMARY KEY,
  invoice_id INT NOT NULL,
  amount     DECIMAL(12,2) NOT NULL,
  pay_date   DATE NOT NULL,
  purpose    VARCHAR(200),
  FOREIGN KEY (invoice_id) REFERENCES invoices (invoice_id)
) ENGINE=InnoDB;

CREATE TABLE report_log (
  log_id      INT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NOT NULL,
  report_type VARCHAR(50) NOT NULL,
  params      VARCHAR(500),
  created_at  DATETIME NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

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
CREATE INDEX idx_invoices_contract ON invoices (contract_id);
CREATE INDEX idx_invoices_due      ON invoices (due_date);
CREATE INDEX idx_payments_invoice  ON payments (invoice_id);
CREATE INDEX idx_users_role        ON users (role_id);
CREATE INDEX idx_users_client      ON users (client_id);
CREATE INDEX idx_log_user_date     ON report_log (user_id, created_at);
