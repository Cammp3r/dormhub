-- Платформа: організації, резиденції, ролі, облікові записи з паролем,
-- сповіщення, медіафайли та журнал дій.

-- 1. Гуртожитки стають резиденціями (properties) у межах організацій.
CREATE TABLE organizations (
    organization_id SERIAL PRIMARY KEY,
    kind TEXT NOT NULL DEFAULT 'university'
        CHECK (kind IN ('university', 'college', 'private')),
    name TEXT NOT NULL CHECK (name = trim(name) AND name <> ''),
    short_name TEXT,
    city TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE dorms RENAME TO properties;
ALTER TABLE properties RENAME COLUMN dorm_id TO property_id;
ALTER TABLE properties RENAME COLUMN dorm_number TO number;
ALTER TABLE properties ALTER COLUMN number DROP NOT NULL;
ALTER TABLE users RENAME COLUMN dorm_id TO property_id;
ALTER TABLE rooms RENAME COLUMN dorm_id TO property_id;
ALTER TABLE maintenance_requests RENAME COLUMN dorm_id TO property_id;
ALTER TABLE parking_slots RENAME COLUMN dorm_id TO property_id;

ALTER TABLE properties
    ADD COLUMN organization_id INTEGER REFERENCES organizations(organization_id) ON DELETE RESTRICT,
    ADD COLUMN name TEXT,
    ADD COLUMN city TEXT,
    ADD COLUMN description TEXT NOT NULL DEFAULT '',
    ADD COLUMN lat NUMERIC(9, 6),
    ADD COLUMN lng NUMERIC(9, 6),
    ADD COLUMN amenities TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN nearby_universities TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN rules TEXT NOT NULL DEFAULT '',
    ADD COLUMN check_in_info TEXT NOT NULL DEFAULT '',
    ADD COLUMN floors SMALLINT CHECK (floors IS NULL OR floors BETWEEN 1 AND 60),
    ADD COLUMN contact_phone TEXT,
    ADD COLUMN contact_email TEXT,
    ADD COLUMN join_code TEXT UNIQUE,
    ADD COLUMN is_published BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN cover_media_id INTEGER,
    ADD COLUMN alert_region TEXT,
    ADD COLUMN alert_region_uid INTEGER,
    ADD COLUMN guest_hours_from TIME NOT NULL DEFAULT '08:00',
    ADD COLUMN guest_hours_to TIME NOT NULL DEFAULT '22:00',
    ADD COLUMN overnight_guest_limit SMALLINT NOT NULL DEFAULT 3
        CHECK (overnight_guest_limit BETWEEN 0 AND 31),
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP;

-- Наявні гуртожитки переносимо до організації за замовчуванням.
DO $$
DECLARE
    default_org INTEGER;
BEGIN
    IF EXISTS (SELECT 1 FROM properties) THEN
        INSERT INTO organizations (kind, name, short_name)
        VALUES ('university', 'Мій заклад освіти', 'ЗВО')
        RETURNING organization_id INTO default_org;
        UPDATE properties
        SET organization_id = default_org,
            name = 'Гуртожиток № ' || COALESCE(number::text, property_id::text),
            city = 'Не вказано',
            is_published = TRUE,
            join_code = upper(substr(md5(random()::text || property_id::text), 1, 8));
    END IF;
END $$;

ALTER TABLE properties
    ALTER COLUMN organization_id SET NOT NULL,
    ALTER COLUMN name SET NOT NULL,
    ALTER COLUMN city SET NOT NULL,
    ADD CONSTRAINT properties_name_check CHECK (name = trim(name) AND name <> '');
CREATE INDEX properties_org_idx ON properties(organization_id);
CREATE INDEX properties_city_idx ON properties(city) WHERE is_published;

-- 2. Облікові записи: пароль, контакти, навчальний профіль.
ALTER TABLE users
    ADD COLUMN password_hash TEXT,
    ADD COLUMN phone VARCHAR(20),
    ADD COLUMN university TEXT,
    ADD COLUMN faculty TEXT,
    ADD COLUMN study_year SMALLINT CHECK (study_year IS NULL OR study_year BETWEEN 1 AND 7),
    ADD COLUMN home_city TEXT,
    ADD COLUMN emergency_contact_name TEXT,
    ADD COLUMN emergency_contact_phone VARCHAR(20),
    ADD COLUMN avatar_media_id INTEGER,
    ADD COLUMN locale TEXT NOT NULL DEFAULT 'uk' CHECK (locale IN ('uk', 'en')),
    ADD COLUMN created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ADD COLUMN last_login_at TIMESTAMPTZ;

UPDATE users SET email = lower(email) WHERE email <> lower(email);
CREATE UNIQUE INDEX users_email_lower_idx ON users (lower(email));

CREATE TABLE password_resets (
    token_hash CHAR(64) PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ
);

ALTER TABLE api_sessions
    ADD COLUMN user_agent TEXT,
    ADD COLUMN last_seen_at TIMESTAMPTZ;

-- 3. Ролі персоналу замість dorm_admins.
CREATE TABLE role_assignments (
    assignment_id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('staff', 'technician', 'org_admin', 'superadmin')),
    property_id INTEGER REFERENCES properties(property_id) ON DELETE CASCADE,
    organization_id INTEGER REFERENCES organizations(organization_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        (role IN ('staff', 'technician') AND property_id IS NOT NULL AND organization_id IS NULL)
        OR (role = 'org_admin' AND organization_id IS NOT NULL AND property_id IS NULL)
        OR (role = 'superadmin' AND property_id IS NULL AND organization_id IS NULL)
    ),
    UNIQUE NULLS NOT DISTINCT (user_id, role, property_id, organization_id)
);
CREATE INDEX role_assignments_user_idx ON role_assignments(user_id);

INSERT INTO role_assignments (user_id, role, property_id)
SELECT user_id, 'staff', dorm_id FROM dorm_admins
ON CONFLICT DO NOTHING;
DROP TABLE dorm_admins;

-- 4. Медіафайли (фото, документи). Файли лежать у сховищі за storage_key.
CREATE TABLE media (
    media_id SERIAL PRIMARY KEY,
    storage_key TEXT NOT NULL UNIQUE,
    original_name TEXT NOT NULL DEFAULT '',
    mime TEXT NOT NULL,
    size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
    uploaded_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    owner_type TEXT,
    owner_id INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX media_owner_idx ON media(owner_type, owner_id);

ALTER TABLE properties
    ADD CONSTRAINT properties_cover_media_fkey
    FOREIGN KEY (cover_media_id) REFERENCES media(media_id) ON DELETE SET NULL;
ALTER TABLE users
    ADD CONSTRAINT users_avatar_media_fkey
    FOREIGN KEY (avatar_media_id) REFERENCES media(media_id) ON DELETE SET NULL;

-- 5. Сповіщення в застосунку.
CREATE TABLE notifications (
    notification_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    link TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at TIMESTAMPTZ
);
CREATE INDEX notifications_user_idx ON notifications(user_id, created_at DESC);
CREATE INDEX notifications_unread_idx ON notifications(user_id) WHERE read_at IS NULL;

-- 6. Журнал дій персоналу.
CREATE TABLE audit_log (
    audit_id BIGSERIAL PRIMARY KEY,
    actor_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    property_id INTEGER REFERENCES properties(property_id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id BIGINT,
    details JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX audit_log_property_idx ON audit_log(property_id, created_at DESC);
