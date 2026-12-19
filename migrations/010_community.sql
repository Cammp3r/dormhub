-- Спільнота: офіційні оголошення з підтвердженням ознайомлення, чати
-- резиденції та поверхів, скарги, події, барахолка.

CREATE TABLE announcements (
    announcement_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    floor SMALLINT,
    title TEXT NOT NULL CHECK (title = trim(title) AND title <> '' AND length(title) <= 150),
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    priority TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('normal', 'important', 'urgent')),
    requires_ack BOOLEAN NOT NULL DEFAULT FALSE,
    pinned BOOLEAN NOT NULL DEFAULT FALSE,
    author_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ
);
CREATE INDEX announcements_property_idx
    ON announcements(property_id, created_at DESC) WHERE deleted_at IS NULL;

CREATE TABLE announcement_reads (
    announcement_id INTEGER NOT NULL REFERENCES announcements(announcement_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    read_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TIMESTAMPTZ,
    PRIMARY KEY (announcement_id, user_id)
);

-- Канали чату. Доступ визначається поточним проживанням: канал резиденції
-- бачать усі мешканці, канал поверху - мешканці цього поверху, персонал - усі.
CREATE TABLE channels (
    channel_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('property', 'floor')),
    floor SMALLINT,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((kind = 'floor') = (floor IS NOT NULL)),
    UNIQUE NULLS NOT DISTINCT (property_id, kind, floor)
);

CREATE TABLE messages (
    message_id BIGSERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(channel_id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    body TEXT NOT NULL CHECK (length(trim(body)) > 0 AND length(body) <= 4000),
    reply_to_id BIGINT REFERENCES messages(message_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    deleted_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL
);
CREATE INDEX messages_channel_idx ON messages(channel_id, message_id DESC);

CREATE TABLE channel_reads (
    channel_id INTEGER NOT NULL REFERENCES channels(channel_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    last_read_message_id BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (channel_id, user_id)
);

CREATE TABLE message_reports (
    report_id SERIAL PRIMARY KEY,
    message_id BIGINT NOT NULL REFERENCES messages(message_id) ON DELETE CASCADE,
    reporter_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    reason TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved', 'dismissed')),
    resolved_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
    resolved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (message_id, reporter_id)
);

CREATE TABLE events (
    event_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (title = trim(title) AND title <> ''),
    description TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    starts_at TIMESTAMPTZ NOT NULL,
    ends_at TIMESTAMPTZ,
    capacity INTEGER CHECK (capacity IS NULL OR capacity > 0),
    created_by INTEGER NOT NULL REFERENCES users(user_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMPTZ,
    CHECK (ends_at IS NULL OR ends_at > starts_at)
);
CREATE INDEX events_property_idx ON events(property_id, starts_at);

CREATE TABLE event_rsvps (
    event_id INTEGER NOT NULL REFERENCES events(event_id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (event_id, user_id)
);

CREATE TABLE market_items (
    item_id SERIAL PRIMARY KEY,
    property_id INTEGER NOT NULL REFERENCES properties(property_id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('give', 'sell', 'want')),
    title TEXT NOT NULL CHECK (title = trim(title) AND title <> '' AND length(title) <= 120),
    description TEXT NOT NULL DEFAULT '',
    price NUMERIC(10, 2) CHECK (price IS NULL OR price >= 0),
    contact TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (kind = 'sell' OR price IS NULL)
);
CREATE INDEX market_items_property_idx ON market_items(property_id, status, created_at DESC);
