"""Google Drive storage for a single-process deployment.

Drive does not provide the distributed lease required by serverless workers.
Do not enable this adapter in a multi-instance production environment.
"""
import json
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession

BINARY = {'college_picture': 'college-photo', 'shared_picture': 'shared-photo',
          'shirt_signature': 'signature.png', 'response_html': 'response.html'}
EXTENSIONS = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp',
              'image/heic': '.heic', 'image/heif': '.heif', 'image/avif': '.avif'}

class DriveStore:
    def __init__(self, token_file):
        data = json.loads(Path(token_file).read_text(encoding='utf-8-sig'))
        self.parent = data['folder_id']
        self.session = AuthorizedSession(Credentials.from_authorized_user_info(data, scopes=['https://www.googleapis.com/auth/drive.file']))
        self.lock = Lock()

    def _list(self, query):
        results = []
        params = {'q': query + ' and trashed = false', 'fields': 'nextPageToken,files(id,name,appProperties)', 'pageSize': 100}
        while True:
            response = self.session.get('https://www.googleapis.com/drive/v3/files', params=params, timeout=30)
            response.raise_for_status()
            page = response.json()
            results.extend(page.get('files', []))
            if not page.get('nextPageToken'): return results
            params['pageToken'] = page['nextPageToken']

    def _folder(self, response_id):
        matches = self._list("'%s' in parents and appProperties has { key='submission_id' and value='%s' }" % (self.parent, response_id))
        if len(matches) > 1: raise RuntimeError('Duplicate response folders require manual review.')
        return matches[0]['id'] if matches else None

    def _create_folder(self, response_id, name):
        safe = re.sub(r'[\\/\x00-\x1f]+', ' ', name).strip()[:100] or 'Friend'
        stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H-%M-%S UTC')
        response = self.session.post('https://www.googleapis.com/drive/v3/files', params={'fields':'id'}, json={
            'name': f'{safe} - {stamp} - {response_id[:8]}',
            'mimeType':'application/vnd.google-apps.folder', 'parents':[self.parent],
            'appProperties':{'submission_id':response_id}}, timeout=30)
        response.raise_for_status()
        return response.json()['id']

    def _files(self, folder):
        return {item['name']: item['id'] for item in self._list("'%s' in parents" % folder)}

    def _write(self, folder, name, data, mime, files):
        # Multipart is used here only for the local backend; Vercel needs direct or chunked uploads.
        from uuid import uuid4
        metadata = {'name': name}
        file_id = files.get(name)
        if not file_id: metadata['parents'] = [folder]
        url = 'https://www.googleapis.com/upload/drive/v3/files' + ('/' + file_id if file_id else '')
        boundary = uuid4().hex
        multipart = (f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode() +
                     json.dumps(metadata).encode() + f'\r\n--{boundary}\r\nContent-Type: {mime}\r\n\r\n'.encode() +
                     data + f'\r\n--{boundary}--\r\n'.encode())
        method = self.session.patch if file_id else self.session.post
        response = method(url, params={'uploadType':'multipart','fields':'id'}, data=multipart, headers={'Content-Type': 'multipart/related; boundary=' + boundary}, timeout=120)
        response.raise_for_status()
        files[name] = response.json()['id']

    def _read(self, file_id):
        response = self.session.get('https://www.googleapis.com/drive/v3/files/' + file_id,
                                    params={'alt':'media'}, timeout=120)
        response.raise_for_status()
        return response.content

    def create_or_get(self, response_id, record):
        with self.lock:
            folder = self._folder(response_id) or self._create_folder(response_id, json.loads(record['answers_json'])['full_name'])
            files = self._files(folder)
            if 'response.json' in files:
                existing = self._load(folder, files)
                return existing
            # Write the answer JSON last: it is the completion marker for the other files.
            for key, name in BINARY.items():
                if key in ('college_picture','shared_picture'):
                    name += EXTENSIONS.get(record[key.replace('picture','type')], '.bin')
                mime = record.get(key.replace('picture','type'), 'application/octet-stream') if key.endswith('picture') else ('image/png' if key == 'shirt_signature' else 'text/html')
                self._write(folder, name, record[key], mime, files)
            metadata = {k:v for k,v in record.items() if k not in BINARY}
            metadata['answers'] = json.loads(metadata.pop('answers_json'))
            metadata['files'] = {key: (name + EXTENSIONS.get(record[key.replace('picture','type')], '.bin') if key.endswith('picture') else name) for key,name in BINARY.items()}
            self._write(folder, 'response.json', json.dumps(metadata, ensure_ascii=False, indent=2).encode(), 'application/json', files)
            return record

    def _load(self, folder, files):
        metadata = json.loads(self._read(files['response.json']))
        names = metadata.pop('files')
        metadata['answers_json'] = json.dumps(metadata.pop('answers'), ensure_ascii=False)
        for key, name in names.items(): metadata[key] = self._read(files[name])
        return metadata

    @contextmanager
    def locked_response(self, response_id):
        with self.lock:
            folder = self._folder(response_id)
            if not folder: raise RuntimeError('Response not found')
            files = self._files(folder)
            record = self._load(folder, files)
            def mark(recipient, omitted):
                if recipient not in ('owner', 'guest'): raise ValueError('Invalid recipient')
                record[recipient + '_sent'] = 1
                record[recipient + '_photo_omitted'] = int(omitted)
                metadata = {k:v for k,v in record.items() if k not in BINARY}
                metadata['answers'] = json.loads(metadata.pop('answers_json'))
                metadata['files'] = {key: (name + EXTENSIONS.get(record[key.replace('picture','type')], '.bin') if key.endswith('picture') else name) for key,name in BINARY.items()}
                self._write(folder, 'response.json', json.dumps(metadata, ensure_ascii=False, indent=2).encode(), 'application/json', files)
            yield record, mark
