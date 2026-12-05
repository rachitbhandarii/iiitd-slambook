"""Owner-only CLI: list or export responses using configured private storage."""
import argparse
import json
import os
import re
from pathlib import Path
from main import STORAGE_BACKEND, connect, init_db

parser = argparse.ArgumentParser(description='List or export stored slam book responses.')
subparsers = parser.add_subparsers(dest='command', required=True)
subparsers.add_parser('list', help='List response IDs and delivery status.')
export = subparsers.add_parser('export', help='Export one response to a new directory.')
export.add_argument('id', help='Response ID from the list command')
export.add_argument('directory', type=Path, help='New directory to create for the exported files')
args = parser.parse_args()
if args.command == 'export' and not re.fullmatch(r'[a-fA-F0-9-]{36}', args.id):
    parser.error('Invalid response ID.')

if STORAGE_BACKEND == 'azure_blob':
    from blob_store import AzureBlobStore
    store = AzureBlobStore(os.environ.get('AZURE_BLOB_CONTAINER',''), account_url=os.environ.get('AZURE_STORAGE_ACCOUNT_URL',''), connection_string=os.environ.get('AZURE_STORAGE_CONNECTION_STRING',''))
    store.verify()
    if args.command == 'list':
        for response_id in store.list_ids():
            record = store.get(response_id)
            print(f"{response_id}  {record['created_at']}  owner={bool(record['owner_sent'])} guest={bool(record['guest_sent'])}")
    else:
        record = store.get(args.id)
else:
    init_db()
    with connect() as db:
        if args.command == 'list':
            for row in db.execute('SELECT id, created_at, owner_sent, guest_sent FROM responses ORDER BY created_at DESC'):
                print(f"{row['id']}  {row['created_at']}  owner={bool(row['owner_sent'])} guest={bool(row['guest_sent'])}")
        else:
            record = db.execute('SELECT * FROM responses WHERE id = ?', (args.id,)).fetchone()
            if record is None:
                parser.error('Response ID not found.')
            record = dict(record)

if args.command == 'export':
    args.directory.mkdir(parents=True, exist_ok=False)
    suffixes = {'image/jpeg':'.jpg', 'image/png':'.png', 'image/webp':'.webp', 'image/heic':'.heic', 'image/heif':'.heif', 'image/avif':'.avif'}
    (args.directory / 'answers.json').write_text(json.dumps({'id':record['id'], 'created_at':record['created_at'], 'answers':json.loads(record['answers_json'])}, ensure_ascii=False, indent=2), encoding='utf-8')
    if record['college_picture']: (args.directory / ('college-picture' + suffixes[record['college_type']])).write_bytes(record['college_picture'])
    if record['shared_picture']: (args.directory / ('shared-picture' + suffixes[record['shared_type']])).write_bytes(record['shared_picture'])
    if record['shirt_signature']: (args.directory / 'shirt-signature.png').write_bytes(record['shirt_signature'])
    (args.directory / 'response.html').write_bytes(record['response_html'])
    print(f'Exported to {args.directory.resolve()}')
