"""One-time least-privilege application user, only when a bootstrap secret is supplied."""
import os,re
from db import connect

def bootstrap_mysql():
    password=os.environ.pop('MYSQL_BOOTSTRAP_PASSWORD',None)
    if not password:return
    database=os.environ['MYSQL_DATABASE'];user=os.environ['MYSQL_USER']
    if not re.fullmatch(r'[A-Za-z0-9_]+',database) or not re.fullmatch(r'[A-Za-z0-9_]+',user):raise ValueError('Invalid production database identity')
    with connect(database=False,user='root',password=password,connect_timeout=5) as db,db.cursor() as cur:
        cur.execute(f'CREATE DATABASE IF NOT EXISTS `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
        cur.execute('CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s',(user,'%',os.environ['MYSQL_PASSWORD']))
        cur.execute(f'GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES ON `{database}`.* TO %s@%s',(user,'%'))
        db.commit()
