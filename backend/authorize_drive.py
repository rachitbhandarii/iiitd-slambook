"""Authorize the owner and create an app-owned private Drive folder.

Run locally only. Never deploy the OAuth client file or resulting token file.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import AuthorizedSession

BASE = Path(__file__).resolve().parent
CLIENT = BASE / 'google-oauth-client.json'
TOKEN = BASE / 'google-drive-token.json'
SCOPE = 'https://www.googleapis.com/auth/drive.file'


def main():
    if not CLIENT.is_file():
        raise SystemExit('Save the Desktop OAuth client JSON as backend/google-oauth-client.json first.')
    if TOKEN.exists():
        raise SystemExit('A token file already exists. Keep it safe; remove it only if you intend to authorize again.')
    credentials = InstalledAppFlow.from_client_secrets_file(str(CLIENT), [SCOPE]).run_local_server(
        port=0, access_type='offline', prompt='consent'
    )
    if not credentials.refresh_token:
        raise SystemExit('Google did not provide a refresh token. Revoke the app access and authorize again.')
    session = AuthorizedSession(credentials)
    response = session.post('https://www.googleapis.com/drive/v3/files',
        params={'fields': 'id,name'}, json={'name': 'Slam Book Responses',
        'mimeType': 'application/vnd.google-apps.folder'}, timeout=30)
    response.raise_for_status()
    folder = response.json()
    payload = json.loads(credentials.to_json())
    payload['folder_id'] = folder['id']
    # O_EXCL avoids silently replacing existing credentials.
    with TOKEN.open('x', encoding='utf-8') as out:
        json.dump(payload, out)
    print('Private Drive folder created: ' + folder['name'])
    print('Authorization saved locally. Keep backend/google-drive-token.json private.')


if __name__ == '__main__':
    main()
