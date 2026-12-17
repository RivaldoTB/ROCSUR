"""One-time setup for the dedicated loopback MySQL instance, port 3307."""
import sys,os,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from db import connect, initialize
schema=os.environ['MYSQL_DATABASE']; user=os.environ['MYSQL_USER']
assert re.fullmatch(r'[a-zA-Z0-9_]+',schema) and re.fullmatch(r'[a-zA-Z0-9_]+',user)
try: db=connect(False,user='root',password=os.environ['MYSQL_ROOT_PASSWORD'])
except Exception: db=connect(False,user='root',password='')
with db,db.cursor() as c:
    c.execute("ALTER USER 'root'@'localhost' IDENTIFIED BY %s",(os.environ['MYSQL_ROOT_PASSWORD'],))
    c.execute(f'CREATE DATABASE IF NOT EXISTS `{schema}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
    c.execute(f"CREATE USER IF NOT EXISTS '{user}'@'localhost' IDENTIFIED BY %s",(os.environ['MYSQL_PASSWORD'],))
    c.execute(f"GRANT SELECT,INSERT,UPDATE,DELETE,CREATE,INDEX,REFERENCES ON `{schema}`.* TO '{user}'@'localhost'")
    db.commit()
initialize()
print('MySQL database initialized; catalog imported. Credentials remain private.')
