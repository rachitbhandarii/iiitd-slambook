"""Private local owner tool: list or export entries from the configured database."""
import argparse
import json
from pathlib import Path
from main import connect, init_db

parser = argparse.ArgumentParser(description='List or export stored slam book responses.')
subparsers = parser.add_subparsers(dest='command', required=True)
subparsers.add_parser('list', help='List response IDs and delivery status.')
export = subparsers.add_parser('export', help='Export one response to a new directory.')
export.add_argument('id', help='Response ID from the list command')
export.add_argument('directory', type=Path, help='New directory to create for the exported files')
args = parser.parse_args()
init_db()
with connect() as db:
    if args.command == 'list':
        for row in db.execute('SELECT id, created_at, owner_sent, guest_sent FROM responses ORDER BY created_at DESC'):
            print(f"{row['id']}  {row['created_at']}  owner={bool(row['owner_sent'])} guest={bool(row['guest_sent'])}")
    else:
        row = db.execute('SELECT * FROM responses WHERE id = ?', (args.id,)).fetchone()
        if row is None:
            parser.error('Response ID not found.')
        args.directory.mkdir(parents=True, exist_ok=False)
        suffixes = {'image/jpeg':'.jpg', 'image/png':'.png', 'image/webp':'.webp', 'image/heic':'.heic', 'image/heif':'.heif', 'image/avif':'.avif'}
        (args.directory / 'answers.json').write_text(json.dumps({'id':row['id'], 'created_at':row['created_at'], 'answers':json.loads(row['answers_json'])}, ensure_ascii=False, indent=2), encoding='utf-8')
        (args.directory / ('college-picture' + suffixes[row['college_type']])).write_bytes(row['college_picture'])
        (args.directory / ('shared-picture' + suffixes[row['shared_type']])).write_bytes(row['shared_picture'])
        (args.directory / 'shirt-signature.png').write_bytes(row['shirt_signature'])
        (args.directory / 'response.html').write_bytes(row['response_html'])
        print(f'Exported to {args.directory.resolve()}')
