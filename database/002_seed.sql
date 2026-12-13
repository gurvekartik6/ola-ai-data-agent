-- Synthetic records for local demonstration only.
INSERT INTO users(name) VALUES ('Demo Rider A'), ('Demo Rider B');
INSERT INTO vehicles(category) VALUES ('Mini'), ('Sedan');
INSERT INTO rides(user_id, vehicle_id, distance_km, status) VALUES (1,1,5.2,'completed'),(2,2,12.5,'completed'),(1,2,3,'cancelled');
INSERT INTO payments(ride_id, amount, status) VALUES (1,120,'paid'),(2,280,'paid');
INSERT INTO ratings(ride_id, score) VALUES (1,5),(2,4);
