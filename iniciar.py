"""Local Windows launcher. Uses installed MySQL without modifying its services."""
import os,sys,socket,subprocess,time,secrets,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
def run(args):subprocess.run([str(a) for a in args],check=True,cwd=ROOT)
def listening(port):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=.3):return True
    except OSError:return False
if not (ROOT/'.env').exists():
    (ROOT/'.env').write_text('SECRET_KEY='+secrets.token_hex(32)+'\nADMIN_PASSWORD='+secrets.token_urlsafe(20)+'\nMYSQL_HOST=127.0.0.1\nMYSQL_PORT=3307\nMYSQL_DATABASE=rocsur\nMYSQL_USER=rocsur_app\nMYSQL_PASSWORD='+secrets.token_urlsafe(32)+'\nMYSQL_ROOT_PASSWORD='+secrets.token_urlsafe(32)+'\nPORT=3000\nAPP_URL=http://127.0.0.1:3000\n',encoding='utf8')
config=dict(line.split('=',1) for line in (ROOT/'.env').read_text(encoding='utf8').splitlines() if '=' in line and not line.startswith('#'))
python=ROOT/'.venv/Scripts/python.exe' if os.name=='nt' else ROOT/'.venv/bin/python'
if not python.exists():
    run([sys.executable,'-m','venv',ROOT/'.venv']);run([python,'-m','pip','install','-r','requirements.txt'])
data=ROOT/'runtime/mysql';data.parent.mkdir(exist_ok=True)
port=int(config.get('MYSQL_PORT','3307'))
mysql=os.getenv('MYSQLD_PATH') or shutil.which('mysqld') or 'C:/Program Files/MySQL/MySQL Server 8.0/bin/mysqld.exe'
mysql=Path(mysql)
if not listening(port):
    if not mysql.is_file():raise SystemExit('Instala MySQL 8 o configura MYSQLD_PATH. Para un servidor existente, configura .env y ejecuta python app.py.')
    new=not (data/'auto.cnf').exists()
    if new:
        if any(data.iterdir()) if data.exists() else False:raise SystemExit('La carpeta MySQL no está vacía. Revísala antes de inicializar.')
        run([mysql,'--no-defaults','--initialize-insecure','--basedir='+str(mysql.parent.parent),'--datadir='+str(data)])
    log=open(ROOT/'runtime/mysql-local.log','ab')
    subprocess.Popen([str(mysql),'--no-defaults','--basedir='+str(mysql.parent.parent),'--datadir='+str(data),'--bind-address=127.0.0.1','--port='+str(port),'--mysqlx=OFF'],cwd=ROOT,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    for _ in range(100):
        if listening(port):break
        time.sleep(.3)
    else:raise SystemExit('MySQL no arrancó. Revisa runtime/mysql-local.log.')
    if new:run([python,'scripts/bootstrap_local.py'])
else:
    # Do not try root credentials against an unrelated existing server.
    run([python,'-c','from db import connect; connect().close()'])
run([python,'-c','from db import initialize; initialize()'])
app_port=int(config.get('PORT','3000'))
if listening(app_port):raise SystemExit(f'El puerto {app_port} está ocupado. Abre http://127.0.0.1:{app_port} o cambia PORT en .env.')
print(f'Abre http://127.0.0.1:{app_port} — Ctrl+C detiene la web. MySQL sigue activo.',flush=True)
run([python,'app.py'])
