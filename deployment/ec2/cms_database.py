"""Bootstrap only the isolated ROCSUR container database, never host MySQL."""
import os
import pymysql
from db import connect, initialize


def bootstrap():
    if os.environ.get('MYSQL_HOST') != 'mysql':
        raise SystemExit('Refusing CMS provisioning outside the isolated Compose database')
    initialize()
    password = os.environ['DIRECTUS_DB_PASSWORD']
    with connect(user='root', password=os.environ['MYSQL_ROOT_PASSWORD']) as db, db.cursor() as cursor:
        cursor.execute("CREATE USER IF NOT EXISTS 'rocsur_cms'@'%%' IDENTIFIED BY %s", (password,))
        cursor.execute("GRANT ALL PRIVILEGES ON rocsur.* TO 'rocsur_cms'@'%'")
        cursor.execute('''CREATE TABLE IF NOT EXISTS cms_content (
            id VARCHAR(120) PRIMARY KEY, kind VARCHAR(30) NOT NULL,
            title VARCHAR(200) NOT NULL, active BOOLEAN NOT NULL DEFAULT FALSE,
            payload JSON NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''')
        db.commit()


def harden():
    if os.environ.get('MYSQL_HOST') != 'mysql':
        raise SystemExit('Refusing CMS provisioning outside the isolated Compose database')
    with connect(user='root', password=os.environ['MYSQL_ROOT_PASSWORD']) as db, db.cursor() as cursor:
        try:
            cursor.execute("REVOKE ALL PRIVILEGES ON rocsur.* FROM 'rocsur_cms'@'%'")
        except pymysql.err.OperationalError as error:
            if error.args[0] != 1141:
                raise
        cursor.execute('SHOW TABLES')
        tables = [next(iter(row.values())) for row in cursor.fetchall()]
        if not any(table.startswith('directus_') for table in tables):
            raise RuntimeError('Directus bootstrap must finish before hardening')
        for table in tables:
            if table.startswith('directus_') or table in ('cms_content', 'storefront_settings', 'storefront_ads'):
                # No DDL at runtime. Upgrades need an explicit maintenance bootstrap.
                cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON rocsur.`{table}` TO 'rocsur_cms'@'%'")
        cursor.execute("GRANT SELECT ON rocsur.products TO 'rocsur_cms'@'%'")
        cursor.execute("GRANT UPDATE (name, brand, category, payload) ON rocsur.products TO 'rocsur_cms'@'%'")
        db.commit()


def harden_app():
    if os.environ.get('MYSQL_HOST') != 'mysql':
        raise SystemExit('Refusing provisioning outside the isolated Compose database')
    with connect(user='root', password=os.environ['MYSQL_ROOT_PASSWORD']) as db, db.cursor() as cursor:
        try:
            cursor.execute("REVOKE ALL PRIVILEGES ON rocsur.* FROM 'rocsur_app'@'%'")
        except pymysql.err.OperationalError as error:
            if error.args[0] != 1141:
                raise
        for table in ('products', 'orders', 'reviews', 'storefront_settings', 'customers', 'chat_sessions'):
            cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES ON rocsur.`{table}` TO 'rocsur_app'@'%'")
        cursor.execute("GRANT SELECT, CREATE, INDEX, REFERENCES ON rocsur.storefront_ads TO 'rocsur_app'@'%'")
        db.commit()


if __name__ == '__main__':
    import sys
    {'bootstrap': bootstrap, 'harden': harden, 'harden-app': harden_app}[sys.argv[1]]()
