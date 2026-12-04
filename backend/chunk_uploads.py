"""Helpers for scoped Google Drive resumable uploads through a serverless API.

A signed ticket gives a visitor access to one upload session without disclosing
Google OAuth credentials. The API must verify the upload belongs to the
submission before saving answers or sending email.
"""
import base64
import hashlib
import hmac
import json
import re
import time
from urllib.parse import urlsplit

CHUNK_SIZE = 3 * 1024 * 1024  # multiple of Google's 256 KiB requirement, below Vercel's 4.5 MB limit
MAX_TICKET_AGE = 3600


def _encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def _decode(data):
    return base64.urlsafe_b64decode(data + '=' * (-len(data) % 4))


def make_ticket(secret, submission_id, kind, session_url, total_size, now=None):
    if not secret or not re.fullmatch(r'[a-fA-F0-9-]{36}', submission_id):
        raise ValueError('Invalid submission or signing secret')
    if kind not in ('college_picture', 'shared_picture', 'shirt_signature', 'response_html') or not isinstance(total_size, int) or total_size <= 0:
        raise ValueError('Invalid upload')
    url = urlsplit(session_url)
    if url.scheme != 'https' or url.netloc != 'www.googleapis.com' or url.path != '/upload/drive/v3/files':
        raise ValueError('Invalid Drive upload session')
    payload = {'id': submission_id, 'kind': kind, 'url': session_url, 'size': total_size, 'exp': int(now or time.time()) + MAX_TICKET_AGE}
    encoded = _encode(json.dumps(payload, separators=(',', ':')).encode())
    signature = _encode(hmac.new(secret.encode(), encoded.encode(), hashlib.sha256).digest())
    return encoded + '.' + signature


def read_ticket(secret, ticket, now=None):
    try:
        encoded, signature = ticket.split('.')
        expected = _encode(hmac.new(secret.encode(), encoded.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(expected, signature): raise ValueError('Invalid signature')
        payload = json.loads(_decode(encoded))
        if payload['exp'] <= int(now or time.time()): raise ValueError('Expired upload session')
        # Repeat input validation even for a correctly signed ticket.
        make_ticket(secret, payload['id'], payload['kind'], payload['url'], payload['size'], now=1)
        return payload
    except (ValueError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Invalid or expired upload ticket') from exc


def validate_chunk(payload, offset, data):
    if not isinstance(offset, int) or offset < 0 or not data or len(data) > CHUNK_SIZE:
        raise ValueError('Invalid upload chunk')
    end = offset + len(data)
    if end > payload['size'] or offset % (256 * 1024) or (end < payload['size'] and len(data) % (256 * 1024)):
        raise ValueError('Invalid chunk range')
    return f"bytes {offset}-{end - 1}/{payload['size']}"


def send_chunk(session, ticket, offset, data):
    content_range = validate_chunk(ticket, offset, data)
    # No redirects: a signed ticket must never permit forwarding data to another host.
    response = session.put(ticket['url'], data=data, headers={'Content-Type':'application/octet-stream', 'Content-Range':content_range}, allow_redirects=False, timeout=60)
    if response.status_code == 308:
        received = response.headers.get('Range', '')
        match = re.fullmatch(r'bytes=0-(\d+)', received)
        return {'complete':False, 'next_offset':int(match.group(1)) + 1 if match else 0}
    if response.status_code in (200, 201):
        return {'complete':True, 'file_id':response.json().get('id')}
    raise RuntimeError(f'Drive upload failed ({response.status_code})')
