CREATE DATABASE IF NOT EXISTS cuti_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE cuti_db;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  nama VARCHAR(100),
  username VARCHAR(100) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  role ENUM('user','manager','admin') NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS cuti (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  tanggal_mulai DATE,
  tanggal_selesai DATE,
  alasan TEXT,
  status ENUM('pending','approved','rejected') DEFAULT 'pending',
  manager_id INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS attendance (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  tanggal DATE,
  check_in TIME,
  check_out TIME,
  note TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  username VARCHAR(100),
  action TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Seed default users (only if you want to use these default creds)
INSERT INTO users (nama, username, password, role)
VALUES
('Administrator','admin','$2b$12$placeholder','admin'), -- placeholder hashes (app seeds real ones)
('Manager','manager','$2b$12$placeholder','manager'),
('User','user','$2b$12$placeholder','user');

-- Note: When container init runs, our Flask app will create real hashed seeds if users table empty.
