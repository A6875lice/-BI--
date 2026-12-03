-- Тестовые данные АИС «Аналитика ДПО» (фрагмент, п. 2.5.4 отчета).
-- Выполнять ПОСЛЕ data\schema.sql: mysql -u root -p analytics_dpo < data\seed.sql
USE analytics_dpo;

INSERT INTO statuses (entity_type, name) VALUES
('contract','проект'),('contract','согласован'),('contract','подписан'),('contract','исполнен'),
('cohort','набор'),('cohort','идет обучение'),('cohort','завершен'),
('enrollment','обучается'),('enrollment','завершил'),('enrollment','пересдача'),('enrollment','отчислен'),
('invoice','ожидает оплаты'),('invoice','оплачен частично'),('invoice','оплачен'),('invoice','просрочен'),
('result','не зачтено'),('result','зачтено'),('result','пересдача'),
('program','актуальна'),('program','архив');

INSERT INTO roles (code, name, description, is_system) VALUES
('admin','Администратор','Полный доступ к системе',1),
('manager','Менеджер университета','Ведение данных процесса',1),
('client','Представитель заказчика','Доступ к данным своей организации',1);

INSERT INTO users (full_name, email, password_hash, role_id, client_id, created_at) VALUES
('Гамова А.О.','admin@muiv.ru','<хеш>',1,NULL,NOW()),
('Иванова М.С.','manager@muiv.ru','<хеш>',2,NULL,NOW()),
('Петров И.В.','client@opttorg.ru','<хеш>',3,1,NOW());

INSERT INTO corporate_clients (name, inn, kpp, industry, legal_address, contact_person, contact_email, reg_date) VALUES
('ООО «ОптТорг»','7701234567','770101001','оптовая торговля','г. Москва, ул. Складская, 1','Петров И.В.','client@opttorg.ru','2026-11-20'),
('ООО «СтройБаза»','7702345678','770101002','оптовая торговля','г. Москва, ш. Энтузиастов, 5','Сидорова Е.А.','client@stroybaza.ru','2026-11-25');

INSERT INTO programs (code, title, category, hours, description, tariff, status_id) VALUES
('PK-BUH-72','Бухгалтерский учет и налогообложение в оптовой торговле','повышение квалификации',72,'Программа для бухгалтеров торговых организаций',24000.00,19),
('PK-LOG-36','Логистика склада оптовой компании','повышение квалификации',36,'Учет и документооборот складских операций',18000.00,19),
('PP-ZAK-504','Управление закупками: профессиональная переподготовка','профессиональная переподготовка',504,'ДПП для сотрудников отделов закупок',78000.00,19);

INSERT INTO modules (program_id, seq_num, title, hours, description) VALUES
(1,1,'Основы бухгалтерского учета в торговле',24,'Документы, счета, проводки'),
(1,2,'Налоговый учет оптовой торговли',24,'НДС, налог на прибыль'),
(1,3,'Итоговая аттестация',24,'Экзамен'),
-- … (дополнить модулями программ 2 и 3)
(2,1,'Складская логистика: основы',18,''),
(2,2,'Итоговая аттестация',18,'');

INSERT INTO teachers (full_name, degree, position, email, phone) VALUES
('Смирнова О.П.','к.э.н.','доцент','smirnova@muiv.ru','+7-495-000-00-01'),
('Кузнецов Д.А.','—','преподаватель','kuznetsov@muiv.ru','+7-495-000-00-02');

INSERT INTO contracts (contract_number, client_id, sign_date, start_date, end_date, total_amount, planned_listeners, status_id, notes) VALUES
('ДОГ-2026-001',1,'2026-11-24','2026-12-01','2027-03-01',240000.00,10,3,'Партия: заявка ООО «ОптТорг» №1'),
('ДОГ-2026-002',1,'2026-11-26','2026-12-05','2027-04-01',360000.00,15,2,'Партия: заявка ООО «ОптТорг» №1'),
('ДОГ-2026-003',2,'2026-11-28','2027-01-10','2027-05-10',54000.00,3,3,'');

INSERT INTO cohorts (name, program_id, contract_id, teacher_id, start_date, end_date, planned_listeners, status_id) VALUES
('ПК-БУХ-72/2026-1',1,1,1,'2026-12-01','2027-03-01',10,6),
('ПК-ЛОГ-36/2026-1',2,2,2,'2026-12-05','2027-04-01',15,5),
('ПП-ЗАК-504/2027-1',3,3,NULL,'2027-01-10','2027-05-10',3,5);

INSERT INTO listeners (full_name, birth_date, position, client_id, email, phone, added_date) VALUES
('Соколов А.В.','1990-03-12','бухгалтер',1,'sokolov@opttorg.ru','+7-916-000-00-01','2026-11-24'),
('Морозова Т.И.','1988-07-30','ст. бухгалтер',1,'morozova@opttorg.ru','+7-916-000-00-02','2026-11-24'),
('Волков П.С.','1995-01-22','логист',1,'volkov@opttorg.ru','+7-916-000-00-03','2026-11-26'),
('Егорова Н.Н.','1992-09-05','логист',1,'egorova@opttorg.ru','+7-916-000-00-04','2026-11-26'),
('Зайцев И.К.','1985-12-01','нач. отдела закупок',2,'zaytsev@stroybaza.ru','+7-916-000-00-05','2026-11-28');

INSERT INTO enrollments (listener_id, cohort_id, enroll_date, status_id) VALUES
(1,1,'2026-11-24',8),
(2,1,'2026-11-24',8),
(3,2,'2026-11-26',8),
(4,2,'2026-11-26',8),
(5,3,'2026-11-28',8);

INSERT INTO learning_results (enrollment_id, module_id, grade, attendance, completion_date, status_id) VALUES
(1,1,5,100.00,'2026-12-15',17),
(2,1,4,90.00,'2026-12-15',17),
(3,4,NULL,60.00,NULL,16),
(4,4,3,80.00,'2026-12-20',17);
-- … (дополнить по мере прохождения модулей)

INSERT INTO invoices (number, contract_id, amount, issue_date, due_date, status_id) VALUES
('СЧ-2026-001',1,240000.00,'2026-11-24','2026-12-05',13),
('СЧ-2026-002',2,360000.00,'2026-11-26','2026-12-15',14),
('СЧ-2026-003',3,54000.00,'2026-11-28','2026-12-20',15);

INSERT INTO payments (invoice_id, amount, pay_date, purpose) VALUES
(1,240000.00,'2026-12-01','Оплата по счету СЧ-2026-001 (ДОГ-2026-001)'),
(2,150000.00,'2026-12-10','Частичная оплата по счету СЧ-2026-002 (ДОГ-2026-002)');

INSERT INTO report_log (user_id, report_type, params, created_at) VALUES
(1,'contract_report','{"contract_id": 1}',NOW()),
(1,'listeners_xlsx','{"cohort_id": 1}',NOW());
