-- Сервіси проживання: ремонтні звернення v2, посилки, бронювання приміщень,
-- гості, безпека (укриття, статус будинку, екстрені контакти).

-- 1. Ремонтні звернення: фіксовані стани замість довідника статусів.
INSERT INTO request_categories (name, sort_order) VALUES
    ('Сантехніка', 1), ('Електрика', 2), ('Меблі', 3), ('Інтернет', 4),
    ('Опалення', 5), ('Прибирання', 6), ('Двері та замки', 7), ('Інше', 99)
ON CONFLICT (name) DO NOTHING;

ALTER TABLE maintenance_requests
    ADD COLUMN state TEXT,
    ADD COLUMN priority TEXT NOT NULL DEFAULT 'normal'
        CHECK (priority IN ('low', 'normal', 'high', 'emergency')),
    ADD COLUMN location TEXT NOT NULL DEFAULT 'room' CHECK (location IN ('room', 'common')),
    ADD COLUMN location_note TEXT NOT NULL DEFAULT '',
    ADD COLUMN permission_to_enter BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN assigned_to INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    ADD COLUMN resolved_at TIMESTAMPTZ,
    ADD COLUMN rating SMALLINT CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
    ADD COLUMN rating_comment TEXT NOT NULL DEFAULT '';

UPDATE maintenance_requests SET state = CASE status
    WHEN 'Прийнята' THEN 'assigned'
    WHEN 'В роботі' THEN 'in_progress'
    WHEN 'Виконана' THEN 'resolved'
    WHEN 'Закрита' THEN 'closed'
    WHEN 'Скасована' THEN 'cancelled'
    ELSE 'new' END;
ALTER TABLE maintenance_requests
    ALTER COLUMN state SET NOT NULL,
    ALTER COLUMN state SET DEFAULT 'new',
    ADD CONSTRAINT maintenance_requests_state_check
        CHECK (state IN ('new', 'assigned', 'in_progress', 'resolved', 'closed', 'cancelled')),
    DROP COLUMN status;

ALTER TABLE request_status_history ADD COLUMN state TEXT;
UPDATE request_status_history SET state = CASE status
    WHEN 'Прийнята' THEN 'assigned'
    WHEN 'В роботі' THEN 'in_progress'
    WHEN 'Виконана' THEN 'resolved'
    WHEN 'Закрита' THEN 'closed'
    WHEN 'Скасована' THEN 'cancelled'
    ELSE 'new' END;
ALTER TABLE request_status_history
    ALTER COLUMN state SET NOT NULL,
    ADD CONSTRAINT request_status_history_state_check
        CHECK (state IN ('new', 'assigned', 'in_progress', 'resolved', 'closed', 'cancelled')),
    DROP COLUMN status;
DROP TABLE request_statuses;

CREATE INDEX requests_property_state_idx
    ON maintenance_requests(property_id, state, created_at DESC);
CREATE INDEX requests_assignee_idx ON maintenance_requests(assigned_to) WHERE assigned_to IS NOT NULL;

-- 2. Посилки.
CREATE TABLE parcels (
    parcel_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    recipient_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    carrier TEXT NOT NULL CHECK (carrier IN ('nova_poshta', 'ukrposhta', 'meest', 'other')),
    tracking_number TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    pickup_code CHAR(4) NOT NULL CHECK (pickup_code ~ '^[0-9]{4}$'),
    status TEXT NOT NULL DEFAULT 'awaiting' CHECK (status IN ('awaiting', 'collected', 'returned')),
    received_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    handed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    collected_at TIMESTAMPTZ,
    CHECK (status <> 'collected' OR collected_at IS NOT NULL)
);
CREATE INDEX parcels_recipient_idx ON parcels(recipient_id, status);
CREATE INDEX parcels_property_idx ON parcels(property_id, status, received_at DESC);

-- 3. Спільні приміщення та їх бронювання.
CREATE TABLE facilities (
    facility_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (name = trim(name) AND name <> ''),
    kind TEXT NOT NULL CHECK (kind IN ('laundry', 'dryer', 'kitchen', 'study_room', 'gym', 'other')),
    floor SMALLINT,
    slot_minutes SMALLINT NOT NULL DEFAULT 60 CHECK (slot_minutes BETWEEN 15 AND 240),
    opens_at TIME NOT NULL DEFAULT '08:00',
    closes_at TIME NOT NULL DEFAULT '22:00',
    max_active_per_user SMALLINT NOT NULL DEFAULT 2 CHECK (max_active_per_user BETWEEN 1 AND 20),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (closes_at > opens_at),
    UNIQUE (property_id, name)
);

CREATE TABLE facility_bookings (
    booking_id SERIAL PRIMARY KEY,
    facility_id INTEGER NOT NULL REFERENCES facilities(facility_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_at > starts_at),
    -- Два активні бронювання одного приміщення не можуть перетинатися в часі.
    EXCLUDE USING gist (
        facility_id WITH =,
        tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status = 'active')
);
CREATE INDEX facility_bookings_user_idx ON facility_bookings(user_id, starts_at);

-- 4. Гості.
CREATE TABLE guest_visits (
    visit_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    host_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    guest_name TEXT NOT NULL CHECK (guest_name = trim(guest_name) AND guest_name <> ''),
    guest_phone VARCHAR(20) NOT NULL DEFAULT '',
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ NOT NULL,
    overnight BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN (
        'pending', 'approved', 'rejected', 'cancelled', 'checked_in', 'checked_out'
    )),
    decided_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    decided_at TIMESTAMPTZ,
    staff_note TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_at > starts_at)
);
CREATE INDEX guest_visits_property_idx ON guest_visits(property_id, starts_at);
CREATE INDEX guest_visits_host_idx ON guest_visits(host_id, starts_at DESC);

-- 5. Безпека.
CREATE TABLE shelters (
    shelter_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (name = trim(name) AND name <> ''),
    address TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    capacity INTEGER CHECK (capacity IS NULL OR capacity > 0),
    walk_minutes SMALLINT CHECK (walk_minutes IS NULL OR walk_minutes >= 0),
    has_power BOOLEAN NOT NULL DEFAULT FALSE,
    has_water BOOLEAN NOT NULL DEFAULT FALSE,
    has_internet BOOLEAN NOT NULL DEFAULT FALSE,
    is_accessible BOOLEAN NOT NULL DEFAULT FALSE,
    lat NUMERIC(9, 6),
    lng NUMERIC(9, 6)
);

CREATE TABLE building_status (
    property_id INTEGER PRIMARY KEY REFERENCES properties(property_id) ON DELETE CASCADE,
    power TEXT NOT NULL DEFAULT 'on' CHECK (power IN ('on', 'off', 'generator')),
    water TEXT NOT NULL DEFAULT 'ok' CHECK (water IN ('ok', 'limited', 'off')),
    heating TEXT NOT NULL DEFAULT 'ok' CHECK (heating IN ('ok', 'limited', 'off')),
    internet TEXT NOT NULL DEFAULT 'ok' CHECK (internet IN ('ok', 'limited', 'off')),
    alert_active BOOLEAN NOT NULL DEFAULT FALSE,
    note TEXT NOT NULL DEFAULT '',
    updated_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO building_status (property_id) SELECT property_id FROM properties;

CREATE TABLE emergency_contacts (
    contact_id SERIAL PRIMARY KEY,
    property_id INTEGER REFERENCES properties(property_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('emergency', 'support', 'staff')),
    title TEXT NOT NULL CHECK (title = trim(title) AND title <> ''),
    phone TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    sort_order SMALLINT NOT NULL DEFAULT 0
);
-- Загальнонаціональні номери (property_id IS NULL) показуються всім.
INSERT INTO emergency_contacts (property_id, kind, title, phone, description, sort_order) VALUES
    (NULL, 'emergency', 'Єдиний номер екстрених служб', '112', 'Будь-яка надзвичайна ситуація', 1),
    (NULL, 'emergency', 'ДСНС (пожежна служба)', '101', 'Пожежа, обвал, загроза життю', 2),
    (NULL, 'emergency', 'Поліція', '102', '', 3),
    (NULL, 'emergency', 'Швидка медична допомога', '103', '', 4),
    (NULL, 'emergency', 'Аварійна газова служба', '104', 'Запах газу', 5),
    (NULL, 'support', 'Lifeline Ukraine', '7333', 'Цілодобова лінія психологічної підтримки та запобігання самогубствам', 10);
