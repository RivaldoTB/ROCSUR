CREATE TABLE IF NOT EXISTS mp_checkouts (
    order_id CHAR(36) PRIMARY KEY,
    provider_id VARCHAR(80) NOT NULL UNIQUE,
    checkout_url VARCHAR(2048) NOT NULL,
    state VARCHAR(24) NOT NULL DEFAULT 'pendiente',
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

GRANT SELECT, INSERT, UPDATE ON rocsur.mp_checkouts TO 'rocsur_app'@'%';
