ALTER TABLE maintenance_requests
    ALTER COLUMN dorm_id DROP NOT NULL,
    ALTER COLUMN room_id DROP NOT NULL;
