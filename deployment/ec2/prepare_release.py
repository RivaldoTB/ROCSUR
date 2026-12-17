"""Explicit secret-free release for the isolated EC2 staging deployment."""
import tarfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
target = root / 'runtime/ec2-update.tar.gz'
with tarfile.open(target, 'w:gz') as archive:
    for name in ['app.py', 'db.py', 'catalog_presentation.py', 'branding.py', 'merchandising.py', 'customer_chat.py', 'shopping_assistant.py', 'cms.py', 'mercado_pago.py', 'schema.sql', 'requirements.txt', '.dockerignore']:
        archive.add(root/name, arcname=name)
    for folder in ['templates', 'data', 'deployment', 'tests']:
        for path in (root/folder).rglob('*'):
            if path.is_file() and not any(x in path.parts for x in ['__pycache__', 'pages']) and not path.name.startswith('.env') and path.suffix not in ['.pem', '.pyc']:
                archive.add(path, arcname=path.relative_to(root))
    archive.add(root/'static/brands/manifest.json', arcname='static/brands/manifest.json')
    for pattern in ['*.js', '*.css']:
        for path in (root/'static').glob(pattern):
            archive.add(path, arcname=path.relative_to(root))
print('Prepared runtime/ec2-update.tar.gz without credentials or product media.')
