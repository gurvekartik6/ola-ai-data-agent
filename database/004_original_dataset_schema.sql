-- Original CSV fields. Separate raw storage from the AI-visible views.
CREATE SCHEMA source_data;
CREATE SCHEMA analytics;
CREATE TABLE source_data.users (
 user_id bigint PRIMARY KEY, first_name text NOT NULL, last_name text NOT NULL,
 email text NOT NULL, phone text NOT NULL, city text NOT NULL, province text NOT NULL,
 user_type text NOT NULL CHECK (user_type IN ('rider','driver')),
 signup_date date NOT NULL, is_active boolean NOT NULL
);
CREATE TABLE source_data.vehicles (
 vehicle_id bigint PRIMARY KEY, driver_id bigint NOT NULL REFERENCES source_data.users(user_id),
 make text NOT NULL, model text NOT NULL, year integer NOT NULL,
 license_plate text NOT NULL, color text NOT NULL, is_active boolean NOT NULL
);
CREATE TABLE source_data.rides (
 ride_id bigint PRIMARY KEY, rider_id bigint NOT NULL REFERENCES source_data.users(user_id),
 driver_id bigint NOT NULL REFERENCES source_data.users(user_id),
 requested_at timestamp NOT NULL, pickup_time timestamp, dropoff_time timestamp,
 pickup_latitude numeric NOT NULL, pickup_longitude numeric NOT NULL,
 dropoff_latitude numeric NOT NULL, dropoff_longitude numeric NOT NULL,
 distance_km numeric NOT NULL CHECK(distance_km >= 0), fare numeric NOT NULL CHECK(fare >= 0),
 surge_multiplier numeric NOT NULL CHECK(surge_multiplier > 0),
 status text NOT NULL CHECK(status IN ('completed','cancelled','in_progress','requested')),
 cancellation_reason text
);
CREATE TABLE source_data.payments (
 payment_id bigint PRIMARY KEY, ride_id bigint NOT NULL UNIQUE REFERENCES source_data.rides(ride_id),
 user_id bigint NOT NULL REFERENCES source_data.users(user_id),
 amount numeric NOT NULL CHECK(amount >= 0), payment_method text NOT NULL,
 payment_status text NOT NULL CHECK(payment_status IN ('completed','failed','refunded')),
 transaction_id text NOT NULL, payment_time timestamp NOT NULL
);
CREATE TABLE source_data.ratings (
 rating_id bigint PRIMARY KEY, ride_id bigint NOT NULL UNIQUE REFERENCES source_data.rides(ride_id),
 rider_id bigint NOT NULL REFERENCES source_data.users(user_id),
 driver_id bigint NOT NULL REFERENCES source_data.users(user_id),
 rating integer NOT NULL CHECK(rating BETWEEN 1 AND 5), comment text, rated_at timestamp NOT NULL
);
CREATE INDEX source_vehicles_driver_idx ON source_data.vehicles(driver_id);
CREATE INDEX source_rides_rider_idx ON source_data.rides(rider_id);
CREATE INDEX source_rides_driver_idx ON source_data.rides(driver_id);
CREATE INDEX source_rides_requested_idx ON source_data.rides(requested_at);
CREATE INDEX source_payments_user_idx ON source_data.payments(user_id);
CREATE INDEX source_ratings_driver_idx ON source_data.ratings(driver_id);
-- Only these projections are exposed to the AI reader.
CREATE VIEW analytics.users WITH (security_barrier=true) AS SELECT user_id,city,province,user_type,signup_date,is_active FROM source_data.users;
CREATE VIEW analytics.vehicles WITH (security_barrier=true) AS SELECT vehicle_id,driver_id,make,model,year,color,is_active FROM source_data.vehicles;
CREATE VIEW analytics.rides WITH (security_barrier=true) AS SELECT ride_id,rider_id,driver_id,requested_at::date AS requested_date, EXTRACT(hour FROM requested_at)::integer AS requested_hour, EXTRACT(epoch FROM (dropoff_time-pickup_time))/60 AS duration_minutes,distance_km,fare,surge_multiplier,status,cancellation_reason FROM source_data.rides;
CREATE VIEW analytics.payments WITH (security_barrier=true) AS SELECT payment_id,ride_id,user_id,amount,payment_method,payment_status,payment_time::date AS payment_date FROM source_data.payments;
CREATE VIEW analytics.ratings WITH (security_barrier=true) AS SELECT rating_id,ride_id,rider_id,driver_id,rating,rated_at::date AS rated_date FROM source_data.ratings;
GRANT USAGE ON SCHEMA analytics TO datahelm_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO datahelm_reader;
