-- Тестовые данные АИС «Аналитика ДПО» (фрагмент, п. 2.5.4 отчета).
-- Выполнять ПОСЛЕ data\schema.sql: mysql -u root -p analytics_dpo < data\seed.sql
USE analytics_dpo;

-- status_id: 1–4 договор, 5–7 поток, 8–13 зачисление,
-- 14–16 результат, 17–19 выдаваемый документ, 20–21 программа
INSERT INTO statuses (entity_type, name) VALUES
('contract','проект'),('contract','согласован'),('contract','подписан'),('contract','исполнен'),
('cohort','набор'),('cohort','идет обучение'),('cohort','завершен'),
('enrollment','зачислен'),('enrollment','обучается'),('enrollment','завершил'),
('enrollment','пересдача'),('enrollment','отчислен'),('enrollment','заменён'),
('result','не зачтено'),('result','зачтено'),('result','пересдача'),
('document','оформлен'),('document','выдан'),('document','задержан'),
('program','актуальна'),('program','архив');

INSERT INTO roles (code, name, description, is_system) VALUES
('admin','Администратор','Полный доступ к системе',1),
('manager','Менеджер университета','Ведение данных процесса',1),
('teacher','Преподаватель (тьютор)','Результаты по своим потокам, просмотр нагрузки',1),
('client','Представитель заказчика','Доступ к данным своей организации',1);

INSERT INTO users (full_name, email, password_hash, role_id, client_id, created_at) VALUES
('Гамова А.О.','admin@muiv.ru','<хеш>',1,NULL,NOW()),
('Иванова М.С.','manager@muiv.ru','<хеш>',2,NULL,NOW()),
('Смирнова О.П.','teacher@muiv.ru','<хеш>',3,NULL,NOW()),
('Петров И.В.','client@opttorg.ru','<хеш>',4,1,NOW());

INSERT INTO corporate_clients (name, inn, kpp, industry, legal_address, contact_person, contact_email, reg_date) VALUES
('ООО «ОптТорг»','7701234567','770101001','оптовая торговля','г. Москва, ул. Складская, 1','Петров И.В.','client@opttorg.ru','2026-11-20'),
('ООО «СтройБаза»','7702345678','770101002','оптовая торговля','г. Москва, ш. Энтузиастов, 5','Сидорова Е.А.','client@stroybaza.ru','2026-11-25');

INSERT INTO programs (code, title, category, hours, description, tariff, status_id) VALUES
('PK-BUH-72','Бухгалтерский учет и налогообложение в оптовой торговле','повышение квалификации',72,'Программа для бухгалтеров торговых организаций',24000.00,20),
('PK-LOG-36','Логистика склада оптовой компании','повышение квалификации',36,'Учет и документооборот складских операций',18000.00,20),
('PP-ZAK-504','Управление закупками: профессиональная переподготовка','профессиональная переподготовка',504,'ДПП для сотрудников отделов закупок',78000.00,20);

INSERT INTO modules (program_id, seq_num, title, hours, description) VALUES
(1,1,'Основы бухгалтерского учета в торговле',24,'Документы, проводки'),
(1,2,'Налоговый учет оптовой торговли',24,'НДС, налог на прибыль'),
(1,3,'Итоговая аттестация',24,'Экзамен'),
-- … (дополнить модулями программы 2 и 3)
(2,1,'Складская логистика: основы',18,''),
(2,2,'Итоговая аттестация',18,'');

INSERT INTO teachers (full_name, degree, position, email, phone) VALUES
('Смирнова О.П.','к.э.н.','доцент','smirnova@muiv.ru','+7-495-000-00-01'),
('Кузнецов Д.А.','—','преподаватель','kuznetsov@muiv.ru','+7-495-000-00-02');

-- Договор — справочный разрез отчётности (сумма хранится справочно, расчёты не ведутся)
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

-- enrollment.status_id: 9 — обучается, 10 — завершил
INSERT INTO enrollments (listener_id, cohort_id, enroll_date, status_id) VALUES
(1,1,'2026-11-24',10),
(2,1,'2026-11-24',9),
(3,2,'2026-11-26',9),
(4,2,'2026-11-26',9),
(5,3,'2026-11-28',8);

-- Прогресс-события по унифицированной модели этапов:
-- enrolled → access_granted → started → module_passed → attested → document_issued
INSERT INTO progress_events (enrollment_id, stage, event_date, user_id, note) VALUES
(1,'enrolled','2026-11-24',2,NULL),
(1,'access_granted','2026-11-27',2,'Доступ на платформе открыт'),
(1,'started','2026-11-30',2,NULL),
(1,'module_passed','2026-12-15',3,'Модуль 1'),
(1,'attested','2026-12-26',3,'Итоговая аттестация сдана'),
(2,'enrolled','2026-11-24',2,NULL),
(2,'access_granted','2026-11-27',2,NULL),
(2,'started','2026-12-02',2,NULL),
(2,'module_passed','2026-12-15',3,'Модуль 1'),
(3,'enrolled','2026-11-26',2,NULL),
(3,'access_granted','2026-12-03',2,NULL),
(3,'started','2026-12-10',2,NULL),
(4,'enrolled','2026-11-26',2,NULL),
(4,'access_granted','2026-12-03',2,NULL),
(5,'enrolled','2026-11-28',2,'Обучение ещё не начато');

-- result.status_id: 14 — не зачтено, 15 — зачтено; attempt 2 — пересдача
INSERT INTO learning_results (enrollment_id, module_id, attempt, grade, attendance, completion_date, status_id) VALUES
(1,1,1,5,100.00,'2026-12-15',15),
(1,3,1,5,100.00,'2026-12-26',15),
(2,1,1,4,90.00,'2026-12-15',15),
(3,4,1,NULL,60.00,NULL,14),
(4,4,1,3,80.00,'2026-12-20',15),
(4,4,2,4,85.00,'2027-01-15',15);
-- … (дополнить по мере прохождения модулей)

-- Назначения преподавателей — основа показателя учебной нагрузки
INSERT INTO teaching_assignments (teacher_id, cohort_id, module_id, planned_hours, fact_hours, period) VALUES
(1,1,1,24,24,'2026-12'),
(1,1,3,24,0,NULL),
(2,2,4,18,10,'2026-12'),
(1,2,5,18,0,NULL);
-- … (дополнить назначениями по программе 3)

-- document.status_id: 17 — оформлен, 18 — выдан, 19 — задержан
INSERT INTO issued_documents (enrollment_id, doc_type, doc_number, issue_date, send_date, status_id, user_id) VALUES
(1,'удостоверение о повышении квалификации','УД-72-000124','2026-12-29','2027-01-12',18,2),
(2,'удостоверение о повышении квалификации','УД-72-000125','2027-01-20',NULL,17,2);

INSERT INTO report_log (user_id, report_type, params, created_at) VALUES
(2,'progress_report','{"contract_id": 1}',NOW()),
(2,'listeners_xlsx','{"cohort_id": 1}',NOW()),
(3,'teacher_load','{"teacher_id": 1,"period":"2026-12"}',NOW());

-- Справочник отчётных форм (перечень таблицы 1.4а отчёта, ред. 3 от 12.12.2026)
INSERT INTO report_forms (form_code, title, role_code, periodicity, formats, is_active) VALUES
('Р-М1','Сводный отчёт по договорам: контингент и этапы обучения','manager','ежемесячно и по запросу','docx,xlsx',1),
('Р-М2','Реестр выдаваемых документов о квалификации','manager','по запросу','docx,xlsx',1),
('Р-М3','Нагрузка преподавателей','manager','ежемесячно','xlsx',1),
('Р-М4','Ведомость результатов и итоговой аттестации','manager','по завершении потока','docx,xlsx',1),
('Р-М5','Динамика наборов и завершаемости','manager','ежеквартально','xlsx',1),
('Р-С1','Ход обучения сотрудников','client','в любой момент','xlsx',1),
('Р-С2','Выданные документы о квалификации','client','по запросу','xlsx',1),
('Р-С3','Сводный отчёт по договору к закрытию периода','client','по окончании потока','docx,xlsx',1),
('Р-Л1','Мой прогресс по программе','listener','в любой момент','просмотр',1),
('Р-Л2','Мои результаты','listener','в любой момент','docx',1),
('Р-Л3','Мои документы о квалификации','listener','в любой момент','просмотр',1);

-- Контент публичного веб-ресурса
INSERT INTO news (title, short_description, body, published_at, is_published, created_at) VALUES
('Открыт набор на программу «1С-бухгалтерия: praktikum»','Занятия вечерние, формат дистанционный.',
 'Институт дополнительного образования объявляет набор на программу повышения квалификации. Обучение проходит на электронной образовательной платформе Университета, отчётность о ходе обучения доступна заказчику в личном кабинете.',
 '2026-12-01',1,NOW()),
('Корпоративное обучение: отчёт о ходе обучения теперь в личном кабинете','Формы Р-С1–Р-С3.',
 'Корпорации-заказчики могут в любой момент увидеть, на каком этапе обучения находится каждый сотрудник, какие программы освоены и какие документы о квалификации выданы, — без запроса менеджеру института.',
 '2026-12-08',1,NOW());

INSERT INTO feedback_messages (name, email, subject, message, created_at, is_processed) VALUES
('Иванова М.И','hr@opttorg.ru','Доступ к отчётности','Прошу доступ к кабинету для второго представителя организации.',NOW(),0),
('Петров С.С','s.petrov@muiv.ru','Вопрос по импорту Excel','Не проходит строка с датой в формате ДД/ММ/ГГГГ.',NOW(),1);

INSERT INTO corporate_requests (organization, inn, contact_person, email, phone, program_id, listeners_file, comment, created_at, is_processed) VALUES
('ООО «ОптТорг»','7712345678','Иванова Мария Игоревна','hr@opttorg.ru','+7 900 000-00-01',1,'requests/2026/12/opttorg.xlsx','Группа 12 человек, удобное время — вечер.',NOW(),0),
('АО «Север»','7812345670','Кузнецов П.А','training@sever.ru',NULL,2,NULL,'Нужна программа под запрос по закупкам.',NOW(),0);

-- Журнал импортов: одна успешная партия и одна с ошибками (негативный сценарий ТК-19)
INSERT INTO import_batches (file_name, cohort_id, user_id, total_rows, ok_rows, error_rows, report, created_at) VALUES
('opttorg.xlsx',1,2,5,5,0,'Все строки корректны',NOW()),
('listeners_bad.xlsx',1,2,5,4,1,'Строка 3: e-mail без символа “@”; строка 4: дата в формате ДД/ММ/ГГГГ',NOW());
