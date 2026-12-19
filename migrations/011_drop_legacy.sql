-- 011: прибираємо таблиці курсового прототипу, які не входять у продукт
-- (вакансії, заявки на вакансії, паркінг). Нові функції їх не використовують.
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS vacancies;
DROP TABLE IF EXISTS parking_slots;
