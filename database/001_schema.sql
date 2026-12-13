-- Core ride-hailing schema. Run as a database administrator.
CREATE TABLE users (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE vehicles (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, category text NOT NULL);
CREATE TABLE rides (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, user_id bigint NOT NULL REFERENCES users(id), vehicle_id bigint NOT NULL REFERENCES vehicles(id), distance_km numeric(10,2) NOT NULL CHECK(distance_km >= 0), status text NOT NULL CHECK(status IN ('completed','cancelled','pending')), started_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE payments (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, ride_id bigint NOT NULL UNIQUE REFERENCES rides(id), amount numeric(12,2) NOT NULL CHECK(amount >= 0), status text NOT NULL CHECK(status IN ('paid','pending','failed')));
CREATE TABLE ratings (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, ride_id bigint NOT NULL UNIQUE REFERENCES rides(id), score integer NOT NULL CHECK(score BETWEEN 1 AND 5));
CREATE INDEX rides_started_at_idx ON rides(started_at);
CREATE INDEX rides_user_id_idx ON rides(user_id);
CREATE INDEX rides_vehicle_id_idx ON rides(vehicle_id);
-- An unprivileged role is used by the analytics application.
CREATE ROLE datahelm_reader LOGIN PASSWORD 'local-development';
GRANT CONNECT ON DATABASE datahelm TO datahelm_reader;
GRANT USAGE ON SCHEMA public TO datahelm_reader;
GRANT SELECT ON vehicles, rides, payments, ratings TO datahelm_reader;
GRANT SELECT (id, created_at) ON users TO datahelm_reader;
