"""Prepare a minimal, secret-free build context for Railway."""
from pathlib import Path
import shutil,json
root=Path(__file__).resolve().parents[1];stage=root/'runtime/railway-release';stage.mkdir(parents=True,exist_ok=True)
for name in ['Dockerfile','requirements.txt','app.py','db.py', 'catalog_presentation.py','branding.py','merchandising.py','customer_chat.py', 'shopping_assistant.py','cms.py','schema.sql']:shutil.copy2(root/name,stage/name)
for name in ['data','templates']:shutil.copytree(root/name,stage/name,dirs_exist_ok=True)
(stage/'static/brands').mkdir(parents=True,exist_ok=True);shutil.copy2(root/'static/brands/manifest.json',stage/'static/brands/manifest.json')
(stage/'deployment').mkdir(exist_ok=True)
for name in ['__init__.py','serve.py','proxy_headers.py','bootstrap_mysql.py']:shutil.copy2(root/'deployment'/name,stage/'deployment'/name)
(stage/'railway.json').write_text(json.dumps({'$schema':'https://railway.com/railway.schema.json','build':{'builder':'DOCKERFILE','dockerfilePath':'Dockerfile'},'deploy':{'healthcheckPath':'/healthz','healthcheckTimeout':300,'restartPolicyType':'ON_FAILURE','restartPolicyMaxRetries':3}},indent=2),encoding='utf8')
print('Prepared minimal backend context at runtime/railway-release')
