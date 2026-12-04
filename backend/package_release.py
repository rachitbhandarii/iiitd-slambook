"""Build a deployment ZIP from a strict allowlist. Never packages local data or secrets."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parent
output = root / 'dist' / 'slambook-backend.zip'
files = ('main.py', 'email_render.py', 'blob_store.py', 'manage.py', 'requirements.txt')
output.parent.mkdir(parents=True, exist_ok=True)
with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
    for name in files:
        archive.write(root / name, arcname=name)
print(f'Created {output}')
