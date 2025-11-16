-- Create database
CREATE DATABASE carbon_tracker;
USE carbon_tracker;

-- Table 1: Users (Normalized for user details)
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    business_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 2: Activities (Logs user activities; foreign key to users)
CREATE TABLE activities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    activity_type ENUM('travel', 'energy', 'waste') NOT NULL,
    value DECIMAL(10,2) NOT NULL CHECK (value > 0),  -- Positive values only
    date_logged DATE NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Table 3: Emissions (Stores calculated emissions; foreign key to activities)
CREATE TABLE emissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    activity_id INT NOT NULL,
    co2_emitted DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE
);

-- Table 4: Tips (Static table for eco-friendly tips)
CREATE TABLE tips (
    id INT AUTO_INCREMENT PRIMARY KEY,
    activity_type ENUM('travel', 'energy', 'waste') NOT NULL,
    tip_text TEXT NOT NULL
);

-- Insert sample tips
INSERT INTO tips (activity_type, tip_text) VALUES
('travel', 'Use public transport or carpool to reduce emissions.'),
('energy', 'Switch to LED bulbs and unplug unused devices.'),
('waste', 'Recycle materials and minimize packaging.');

-- Indexes for performance (on foreign keys and queried columns)
CREATE INDEX idx_user_id ON activities(user_id);
CREATE INDEX idx_activity_type ON activities(activity_type);
CREATE INDEX idx_date_logged ON activities(date_logged);

-- View: Monthly emission trends (simplifies queries for graphs)
CREATE VIEW monthly_emissions AS
SELECT u.business_name, YEAR(a.date_logged) AS year, MONTH(a.date_logged) AS month, SUM(e.co2_emitted) AS total_co2
FROM users u
JOIN activities a ON u.id = a.user_id
JOIN emissions e ON a.id = e.activity_id
GROUP BY u.id, YEAR(a.date_logged), MONTH(a.date_logged);

-- Trigger: Automatically calculate and insert emissions on activity insert
DELIMITER //
CREATE TRIGGER calculate_emissions AFTER INSERT ON activities
FOR EACH ROW
BEGIN
    DECLARE co2 DECIMAL(10,2);
    IF NEW.activity_type = 'travel' THEN
        SET co2 = NEW.value * 0.21;
    ELSEIF NEW.activity_type = 'energy' THEN
        SET co2 = NEW.value * 0.85;
    ELSEIF NEW.activity_type = 'waste' THEN
        SET co2 = NEW.value * 0.5;
    END IF;
    INSERT INTO emissions (activity_id, co2_emitted) VALUES (NEW.id, co2);
END;
//
DELIMITER ;

-- Stored Procedure: Calculate total emissions for a user
DELIMITER //
CREATE PROCEDURE get_total_emissions(IN user_id INT, OUT total_co2 DECIMAL(10,2))
BEGIN
    SELECT SUM(e.co2_emitted) INTO total_co2
    FROM activities a
    JOIN emissions e ON a.id = e.activity_id
    WHERE a.user_id = user_id;
END;
//
DELIMITER ;