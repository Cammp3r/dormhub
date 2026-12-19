-- Житло: типи кімнат, навчальні періоди, заявки на поселення з пільгами,
-- пропозиції місць, договори, акти стану кімнати та підтвердження проживання.

CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_types (
    room_type_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (name = trim(name) AND name <> ''),
    kind TEXT NOT NULL DEFAULT 'shared'
        CHECK (kind IN ('shared', 'block', 'ensuite', 'studio', 'accessible')),
    beds_per_room SMALLINT NOT NULL CHECK (beds_per_room BETWEEN 1 AND 4),
    area_m2 NUMERIC(5, 1) CHECK (area_m2 IS NULL OR area_m2 > 0),
    price_month NUMERIC(10, 2) NOT NULL CHECK (price_month >= 0),
    description TEXT NOT NULL DEFAULT '',
    amenities TEXT[] NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order SMALLINT NOT NULL DEFAULT 0,
    UNIQUE (property_id, name),
    UNIQUE (room_type_id, property_id)
);

ALTER TABLE rooms ADD COLUMN room_type_id INTEGER;
ALTER TABLE rooms ADD CONSTRAINT rooms_room_type_fkey
    FOREIGN KEY (room_type_id, property_id) REFERENCES room_types(room_type_id, property_id);

-- Наявні кімнати отримують базовий тип за місткістю.
INSERT INTO room_types (property_id, name, kind, beds_per_room, price_month)
SELECT DISTINCT r.property_id,
       CASE r.capacity WHEN 1 THEN 'Одномісна кімната'
                       WHEN 2 THEN 'Двомісна кімната'
                       WHEN 3 THEN 'Тримісна кімната'
                       ELSE 'Чотиримісна кімната' END,
       'shared', r.capacity, 1000
FROM rooms r
ON CONFLICT DO NOTHING;
UPDATE rooms r SET room_type_id = t.room_type_id
FROM room_types t
WHERE t.property_id = r.property_id AND t.beds_per_room = r.capacity
  AND r.room_type_id IS NULL;

CREATE TABLE academic_periods (
    period_id SERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL REFERENCES organizations(organization_id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (name = trim(name) AND name <> ''),
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    applications_open BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (ends_on > starts_on),
    UNIQUE (organization_id, name)
);

CREATE TABLE housing_applications (
    application_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    room_type_id INTEGER,
    period_id INTEGER NOT NULL REFERENCES academic_periods(period_id) ON DELETE RESTRICT,
    status TEXT NOT NULL DEFAULT 'submitted' CHECK (status IN (
        'submitted', 'offered', 'accepted', 'signed', 'checked_in',
        'declined', 'rejected', 'cancelled', 'expired'
    )),
    benefits TEXT[] NOT NULL DEFAULT '{}',
    benefits_verified BOOLEAN NOT NULL DEFAULT FALSE,
    home_city TEXT NOT NULL DEFAULT '',
    distance_km INTEGER NOT NULL DEFAULT 0 CHECK (distance_km BETWEEN 0 AND 20000),
    message TEXT NOT NULL DEFAULT '',
    offered_place_id INTEGER REFERENCES room_places(place_id) ON DELETE RESTRICT,
    offer_expires_at TIMESTAMPTZ,
    decided_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    decided_at TIMESTAMPTZ,
    staff_note TEXT NOT NULL DEFAULT '',
    rejection_reason TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (room_type_id, property_id) REFERENCES room_types(room_type_id, property_id),
    CHECK (benefits <@ ARRAY['idp', 'orphan', 'disability', 'veteran_family', 'large_family', 'low_income']::TEXT[]),
    CHECK (status <> 'offered' OR (offered_place_id IS NOT NULL AND offer_expires_at IS NOT NULL))
);
-- Одна активна заявка на користувача та період.
CREATE UNIQUE INDEX one_active_application_per_period
    ON housing_applications(user_id, period_id)
    WHERE status IN ('submitted', 'offered', 'accepted', 'signed');
-- Одне місце не можна запропонувати двом заявникам одночасно.
CREATE UNIQUE INDEX one_offer_per_place
    ON housing_applications(offered_place_id)
    WHERE status IN ('offered', 'accepted', 'signed');
CREATE INDEX applications_queue_idx ON housing_applications(property_id, status, created_at);

CREATE TABLE contracts (
    contract_id SERIAL PRIMARY KEY,
    application_id INTEGER NOT NULL UNIQUE REFERENCES housing_applications(application_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE RESTRICT,
    place_id INTEGER NOT NULL REFERENCES room_places(place_id) ON DELETE RESTRICT,
    number TEXT NOT NULL UNIQUE,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    price_month NUMERIC(10, 2) NOT NULL CHECK (price_month >= 0),
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_signature'
        CHECK (status IN ('pending_signature', 'signed', 'terminated')),
    signed_at TIMESTAMPTZ,
    signed_name TEXT,
    signature_ip TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (ends_on > starts_on),
    CHECK (status <> 'signed' OR signed_at IS NOT NULL)
);

-- Проживання: зв'язок із договором і джерело запису.
ALTER TABLE residencies
    ADD COLUMN contract_id INTEGER REFERENCES contracts(contract_id) ON DELETE SET NULL,
    ADD COLUMN source TEXT NOT NULL DEFAULT 'native'
        CHECK (source IN ('native', 'application', 'claim', 'csv_import', 'api')),
    ADD COLUMN external_id TEXT;

-- Самостійна заявка «я вже живу в цьому гуртожитку».
CREATE TABLE residency_claims (
    claim_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    room_number VARCHAR(10) NOT NULL CHECK (room_number = trim(room_number) AND room_number <> ''),
    note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'cancelled')),
    decided_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    decided_at TIMESTAMPTZ,
    rejection_reason TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX one_pending_claim_per_user ON residency_claims(user_id) WHERE status = 'pending';

-- Акт стану кімнати під час заселення / виселення.
CREATE TABLE condition_reports (
    report_id SERIAL PRIMARY KEY,
    residency_id BIGINT NOT NULL REFERENCES residencies(residency_id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'move_in' CHECK (kind IN ('move_in', 'move_out')),
    items JSONB NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    submitted_by INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    submitted_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    UNIQUE (residency_id, kind)
);
