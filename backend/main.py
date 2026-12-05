import asyncio
import base64
import hashlib
import io
import json
import logging
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import urllib.error
import urllib.parse
import urllib.request
from contextlib import asynccontextmanager, contextmanager
from collections import defaultdict, deque
from time import monotonic
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from threading import Lock
from uuid import uuid4

from bs4 import BeautifulSoup
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from starlette.datastructures import Headers
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pillow_heif import register_heif_opener

register_heif_opener()
from email_render import render_response_email
from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, field_validator

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')
DATA_DIR = Path(os.environ.get('DATA_DIR', './data')).expanduser()
if not DATA_DIR.is_absolute():
    DATA_DIR = BASE_DIR / DATA_DIR
DB_PATH = DATA_DIR / 'responses.sqlite3'
IMAGE_LIMIT = int(os.environ.get('MAX_IMAGE_MB', '0')) * 1024 * 1024
HTML_LIMIT = int(os.environ.get('MAX_HTML_MB', '0')) * 1024 * 1024
ORIGINS = [v.strip() for v in os.environ.get('ALLOWED_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if v.strip()]
logger = logging.getLogger('slambook')
SEND_LOCK = Lock()
RATE_LOCK = Lock()
REQUESTS = defaultdict(deque)
APP_ENV = 'production' if os.environ.get('WEBSITE_SITE_NAME') else os.environ.get('APP_ENV', 'development').strip().lower()
STORAGE_BACKEND = os.environ.get('STORAGE_BACKEND', 'sqlite').strip().lower()
BLOB_STORE = None
RATE_LIMIT_PER_HOUR = int(os.environ.get('RATE_LIMIT_PER_HOUR', '100' if APP_ENV == 'production' else '20'))

REQUIRED_FIELDS = (
    'full_name', 'nickname', 'birthday', 'instagram', 'song', 'movie', 'snack',
    'three_words_1', 'three_words_2', 'three_words_3',
    'hobbies_1', 'hobbies_2', 'hobbies_3', 'happy_things_1', 'happy_things_2', 'happy_things_3',
    'unknown_fact', 'relive_day', 'campus_place', 'college_song', 'college_movie',
    'first_year_self', 'five_years', 'successful', 'disappear', 'married', 'partying',
    'politician', 'therapist', 'reunion', 'role', 'memory',
)

class Answers(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, str_max_length=10000)
    email: EmailStr
    full_name: str = Field(min_length=1)
    nickname: str = ''
    birthday: str = ''
    instagram: str = ''
    song: str = ''
    movie: str = ''
    snack: str = ''
    three_words_1: str = ''
    three_words_2: str = ''
    three_words_3: str = ''
    hobbies_1: str = ''
    hobbies_2: str = ''
    hobbies_3: str = ''
    happy_things_1: str = ''
    happy_things_2: str = ''
    happy_things_3: str = ''
    unknown_fact: str = ''
    relive_day: str = ''
    campus_place: str = ''
    college_song: str = ''
    college_movie: str = ''
    first_year_self: str = ''
    five_years: str = ''
    successful: str = ''
    disappear: str = ''
    married: str = ''
    partying: str = ''
    politician: str = ''
    therapist: str = ''
    reunion: str = ''
    role: str = ''
    memory: str = ''

    @field_validator('birthday')
    @classmethod
    def valid_birthday(cls, value):
        from datetime import date
        if value:
            date.fromisoformat(value)
        return value

@contextmanager
def connect():
    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()

def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS responses (
            id TEXT PRIMARY KEY, created_at TEXT NOT NULL, answers_json TEXT NOT NULL,
            college_picture BLOB NOT NULL, college_type TEXT NOT NULL,
            shared_picture BLOB NOT NULL, shared_type TEXT NOT NULL,
            shirt_signature BLOB NOT NULL, response_html BLOB NOT NULL,
            owner_sent INTEGER NOT NULL DEFAULT 0, guest_sent INTEGER NOT NULL DEFAULT 0,
            owner_photo_omitted INTEGER NOT NULL DEFAULT 0, guest_photo_omitted INTEGER NOT NULL DEFAULT 0
        )''')
        columns = {row['name'] for row in db.execute('PRAGMA table_info(responses)')}
        for column in ('owner_photo_omitted', 'guest_photo_omitted'):
            if column not in columns:
                db.execute(f'ALTER TABLE responses ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0')

def safe_html(raw):
    try:
        html = raw.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(422, 'The HTML must be UTF-8.')
    soup = BeautifulSoup(html, 'html.parser')
    for tag in soup.find_all(['script', 'iframe', 'object', 'embed', 'form', 'base', 'meta', 'link', 'foreignobject']):
        # Keep harmless viewport/charset metadata.
        if tag.name == 'meta' and (tag.has_attr('charset') or tag.get('name') == 'viewport'):
            continue
        if tag.name == 'form':
            tag.unwrap()
        else:
            tag.decompose()
    # Remove external resources from an untrusted email attachment.
    for style in soup.find_all('style'):
        css = style.string or style.get_text()
        css = re.sub(r'@import\s+[^;]+;', '', css, flags=re.IGNORECASE)
        css = re.sub(r'url\s*\([^)]*\)', 'none', css, flags=re.IGNORECASE)
        style.clear()
        style.append(css)
    for tag in soup.find_all(True):
        if tag.name == 'img':
            src = str(tag.get('src', ''))
            if not re.match(r'^data:image/(png|jpeg|webp);base64,', src, re.IGNORECASE):
                tag.attrs.pop('src', None)
        for name in list(tag.attrs):
            if name.lower().startswith('on') or name.lower() in ('srcdoc', 'formaction'):
                del tag.attrs[name]
        for name in ('href', 'src', 'xlink:href'):
            value = str(tag.get(name, '')).strip().lower()
            if value.startswith(('javascript:', 'vbscript:', 'file:')):
                del tag.attrs[name]
    return str(soup).encode('utf-8')

async def read_limited(upload, limit, label):
    chunks, size = [], 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if limit > 0 and size > limit:
            raise HTTPException(413, f'{label} is too large.')
        chunks.append(chunk)
    if not size:
        raise HTTPException(422, f'{label} is empty.')
    return b''.join(chunks)

def validate_image(data, label, require_png=False):
    try:
        with Image.open(io.BytesIO(data)) as image:
            fmt = image.format
            if fmt not in ('JPEG', 'MPO', 'PNG', 'WEBP', 'HEIF', 'AVIF') or (require_png and fmt != 'PNG'):
                logger.warning('Unsupported image format for %s: %s', label, fmt or 'unknown')
                raise HTTPException(422, f'{label} must be a JPEG, PNG, WebP, HEIC, HEIF, or AVIF image.' if not require_png else 'Signature must be PNG.')
            image.verify()
        if fmt == 'HEIF':
            return 'image/heic' if data[8:12] in (b'heic', b'heix', b'hevc', b'hevx') else 'image/heif'
        return {'JPEG':'image/jpeg','MPO':'image/jpeg','PNG':'image/png','WEBP':'image/webp','AVIF':'image/avif'}[fmt]
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, f'{label} is not a valid image.')

def get_smtp_config():
    username = os.environ.get('SMTP_USERNAME', '').strip()
    password = os.environ.get('SMTP_PASSWORD', '').strip()
    owner = os.environ.get('OWNER_EMAIL', '').strip()
    if not username or not password or not owner:
        raise RuntimeError('SMTP_USERNAME, SMTP_PASSWORD and OWNER_EMAIL must be configured')
    return username, password, owner

def email_photo(data):
    """Resize for email only; keep the original upload unchanged in SQLite."""
    with Image.open(io.BytesIO(data)) as original:
        photo = ImageOps.exif_transpose(original)
        photo.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        if photo.mode in ('RGBA', 'LA') or (photo.mode == 'P' and 'transparency' in photo.info):
            rgba = photo.convert('RGBA')
            photo = Image.new('RGB', rgba.size, 'white')
            photo.paste(rgba, mask=rgba.getchannel('A'))
        else:
            photo = photo.convert('RGB')
        quality = 80
        while True:
            result = io.BytesIO()
            photo.save(result, format='JPEG', quality=quality, optimize=True)
            if result.tell() <= 500_000 or quality <= 45:
                return result.getvalue()
            quality -= 10

def prepare_email_html(raw_html):
    """Replace embedded image data with MIME inline images for email clients."""
    soup = BeautifulSoup(raw_html.decode('utf-8'), 'html.parser')
    images = {}
    for image in soup.find_all('img'):
        src = image.get('src', '')
        match = re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=\s]+)', src, re.IGNORECASE)
        if not match:
            image.attrs.pop('src', None)
            continue
        try:
            data = base64.b64decode(match.group(2), validate=True)
        except (ValueError, TypeError):
            image.attrs.pop('src', None)
            continue
        digest = hashlib.sha256(data).hexdigest()
        cid = f'{digest}@slambook.local'
        images[cid] = (match.group(1).lower(), data)
        image['src'] = f'cid:{cid}'
    return str(soup), images

class MailPayloadTooLarge(Exception):
    pass

def send_one(to, subject, html, attachments):
    username, password, _ = get_smtp_config()
    msg = EmailMessage()
    msg['From'] = username
    msg['To'] = to
    msg['Subject'] = subject
    email_html, inline_images = prepare_email_html(html)
    msg.set_content(email_html, subtype='html', charset='utf-8')
    for cid, (subtype, data) in inline_images.items():
        msg.add_related(data, maintype='image', subtype=subtype, cid=f'<{cid}>', disposition='inline')
    for filename, data, subtype in attachments:
        msg.add_attachment(data, maintype='application', subtype=subtype, filename=filename)
    if len(msg.as_bytes()) > 20 * 1024 * 1024:
        raise MailPayloadTooLarge('The email is too large to send with photos.')
    with smtplib.SMTP(os.environ.get('SMTP_HOST', 'smtp.gmail.com'), int(os.environ.get('SMTP_PORT', '587')), timeout=30) as smtp:
        smtp.ehlo()
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        smtp.login(username, password)
        smtp.send_message(msg)

def send_with_photo_fallback(to, subject, full_html, fallback_html):
    if full_html is None:
        send_one(to, subject, fallback_html, [])
        return True
    try:
        send_one(to, subject, full_html, [])
        return False
    except (MailPayloadTooLarge, smtplib.SMTPDataError) as exc:
        # An explicit rejection is safe to retry; a timeout is ambiguous and
        # could have delivered the first email, so do not send a duplicate.
        logger.warning('Email with photos rejected: %s (SMTP status %s); trying without photos', type(exc).__name__, getattr(exc, 'smtp_code', 'n/a'))
        send_one(to, subject, fallback_html, [])
        return True

@contextmanager
def locked_response(response_id):
    if STORAGE_BACKEND in ('azure_blob', 'google_drive'):
        with BLOB_STORE.locked_response(response_id) as result:
            yield result
        return
    with connect() as db:
        row = db.execute('SELECT * FROM responses WHERE id = ?', (response_id,)).fetchone()
        if row is None:
            raise RuntimeError('Response not found')
        record = dict(row)
        def mark(recipient, omitted):
            if recipient not in ('owner', 'guest'):
                raise ValueError('Invalid recipient')
            db.execute(f'UPDATE responses SET {recipient}_sent = 1, {recipient}_photo_omitted = ? WHERE id = ?', (int(omitted), response_id))
            db.commit()
            record[recipient + '_sent'] = 1
            record[recipient + '_photo_omitted'] = int(omitted)
        yield record, mark

def persist_response(response_id, values, college, college_type, shared, shared_type, signature, html):
    record = {'id': response_id, 'created_at': datetime.now(timezone.utc).isoformat(), 'answers_json': values.model_dump_json(),
              'college_picture': college, 'college_type': college_type, 'shared_picture': shared, 'shared_type': shared_type,
              'shirt_signature': signature, 'response_html': html, 'owner_sent': 0, 'guest_sent': 0,
              'owner_photo_omitted': 0, 'guest_photo_omitted': 0}
    if STORAGE_BACKEND in ('azure_blob', 'google_drive'):
        existing = BLOB_STORE.create_or_get(response_id, record)
    else:
        with connect() as db:
            db.execute('INSERT OR IGNORE INTO responses (id, created_at, answers_json, college_picture, college_type, shared_picture, shared_type, shirt_signature, response_html) VALUES (?,?,?,?,?,?,?,?,?)', (response_id, record['created_at'], record['answers_json'], college, college_type, shared, shared_type, signature, html))
            db.commit()
            existing = db.execute('SELECT * FROM responses WHERE id = ?', (response_id,)).fetchone()
    if (json.loads(existing['answers_json']) != values.model_dump(mode='json') or existing['college_picture'] != college or existing['shared_picture'] != shared or existing['shirt_signature'] != signature):
        raise HTTPException(409, 'This submission ID was already used with different answers.')

def process_delivery(response_id):
    with SEND_LOCK:
        with locked_response(response_id) as (row, mark):
            values = json.loads(row['answers_json'])
            _, _, owner = get_smtp_config()
            fallback_html = render_response_email(values, row['college_picture'] or None, row['college_type'], row['shared_picture'] or None, row['shared_type'], row['shirt_signature'], include_photos=False)
            try:
                college_email = email_photo(row['college_picture']) if row['college_picture'] else None
                shared_email = email_photo(row['shared_picture']) if row['shared_picture'] else None
            except Exception as exc:
                logger.warning('Email photo preparation failed: %s; trying without photos', type(exc).__name__)
                full_html = None
            else:
                full_html = render_response_email(values, college_email, 'image/jpeg', shared_email, 'image/jpeg', row['shirt_signature'])
            # Each explicit submission attempt sends both messages again, including
            # retries. The response itself remains stored under its original ID.
            omitted = send_with_photo_fallback(owner, f"{' '.join(values['full_name'].split())[:120]} | New slam book response", full_html, fallback_html)
            mark('owner', omitted)
            omitted = send_with_photo_fallback(values['email'], "Your response to chandigarhdalaunda's slam book", full_html, fallback_html)
            mark('guest', omitted)
            return {'owner_photos_included': not bool(row['owner_photo_omitted']), 'respondent_photos_included': not bool(row['guest_photo_omitted'])}

@asynccontextmanager
async def lifespan(app):
    if APP_ENV == 'production':
        get_smtp_config()
        if not ORIGINS or '*' in ORIGINS or any(not origin.startswith('https://') for origin in ORIGINS):
            raise RuntimeError('Production requires explicit HTTPS frontend origins.')
        if STORAGE_BACKEND != 'azure_blob' and not (STORAGE_BACKEND == 'sqlite' and os.environ.get('ALLOW_VM_SQLITE') == 'true' and not os.environ.get('WEBSITE_SITE_NAME')):
            raise RuntimeError('Production requires private Azure Blob Storage, or explicitly enabled SQLite on a single VM.')
    if STORAGE_BACKEND == 'azure_blob':
        global BLOB_STORE
        from blob_store import AzureBlobStore
        connection = os.environ.get('AZURE_STORAGE_CONNECTION_STRING', '').strip()
        account_url = os.environ.get('AZURE_STORAGE_ACCOUNT_URL', '').strip()
        container = os.environ.get('AZURE_BLOB_CONTAINER', '').strip()
        if not container or not (connection or account_url):
            raise RuntimeError('Azure Blob storage configuration is missing.')
        BLOB_STORE = AzureBlobStore(container, account_url=account_url, connection_string=connection)
        BLOB_STORE.verify()
    elif STORAGE_BACKEND == 'google_drive':
        from drive_store import DriveStore
        BLOB_STORE = DriveStore(os.environ.get('GOOGLE_DRIVE_TOKEN_FILE', str(BASE_DIR / 'google-drive-token.json')))
    elif STORAGE_BACKEND == 'sqlite':
        init_db()
    else:
        raise RuntimeError('Unknown storage backend.')
    yield

app = FastAPI(title='Slam book backend', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=['POST', 'PUT'], allow_headers=['Content-Type', 'Idempotency-Key', 'X-Upload-Ticket', 'X-Upload-Offset'])

@app.exception_handler(RequestValidationError)
async def request_validation_error(request, exc):
    allowed = {'answers', 'idempotency_key', 'college_picture', 'shared_picture', 'shirt_signature', 'response_html'}
    fields = [str(error['loc'][-1]) for error in exc.errors() if error.get('loc') and str(error['loc'][-1]) in allowed]
    logger.warning('Invalid multipart submission: %s', ', '.join(fields) or 'request format')
    return JSONResponse(status_code=422, content={'detail': 'Please check the required submission fields: ' + ', '.join(fields) if fields else 'The request format is invalid. Please refresh and try again.'})

@app.exception_handler(HTTPException)
async def application_http_error(request, exc):
    if exc.status_code == 422:
        logger.warning('Submission rejected: %s', exc.detail)
    return await http_exception_handler(request, exc)


@app.get('/healthz', include_in_schema=False)
async def health_check():
    return {'status': 'ok'}

@app.post('/api/responses', status_code=201)
async def create_response(request: Request, answers: str = Form(...), response_html: UploadFile = File(...), idempotency_key: str = Form(...), college_picture: UploadFile | None = File(None), shared_picture: UploadFile | None = File(None), shirt_signature: UploadFile | None = File(None)):
    # Basic per-process limit; use a trusted reverse proxy/WAF for production abuse protection.
    now = monotonic()
    client = request.client.host if request.client else 'unknown'
    with RATE_LOCK:
        recent = REQUESTS[client]
        while recent and recent[0] < now - 3600:
            recent.popleft()
        if RATE_LIMIT_PER_HOUR > 0 and len(recent) >= RATE_LIMIT_PER_HOUR:
            raise HTTPException(429, 'Too many requests. Please try again later.')
        recent.append(now)
    # The frontend supplies a random ID as a multipart field for safe retries.
    if not idempotency_key or not re.fullmatch(r'[a-fA-F0-9-]{36}', idempotency_key):
        raise HTTPException(422, 'A valid idempotency key is required.')
    try:
        values = Answers.model_validate_json(answers)
    except ValidationError as exc:
        known = set(Answers.model_fields)
        fields = sorted({str(error['loc'][0]) for error in exc.errors() if error.get('loc') and str(error['loc'][0]) in known})
        logger.warning('Invalid answer fields: %s', ', '.join(fields) or 'unrecognised field')
        message = 'Please check these answers: ' + ', '.join(field.replace('_', ' ') for field in fields) if fields else 'Please check your answers and email address.'
        raise HTTPException(422, message)
    if len(answers.encode('utf-8')) > 350_000:
        raise HTTPException(413, 'Answers are too large.')
    college = await read_limited(college_picture, IMAGE_LIMIT, 'College picture') if college_picture else b''
    shared = await read_limited(shared_picture, IMAGE_LIMIT, 'Shared picture') if shared_picture else b''
    signature = await read_limited(shirt_signature, 1024 * 1024, 'Signature') if shirt_signature else b''
    html = safe_html(await read_limited(response_html, HTML_LIMIT, 'HTML'))
    college_type = validate_image(college, 'College picture') if college else ''
    shared_type = validate_image(shared, 'Shared picture') if shared else ''
    if signature: validate_image(signature, 'Signature', True)
    try:
        get_smtp_config()
    except RuntimeError:
        raise HTTPException(503, 'Email delivery is not configured.')
    try:
        await asyncio.to_thread(persist_response, idempotency_key, values, college, college_type, shared, shared_type, signature, html)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning('Response storage failed: %s', type(exc).__name__)
        raise HTTPException(503, 'The response could not be stored. Please retry.')
    try:
        delivery = await asyncio.to_thread(process_delivery, idempotency_key)
    except Exception as exc:
        # Log only the error class and SMTP status, never credentials or response content.
        logger.warning('Email delivery incomplete: %s (SMTP status %s)', type(exc).__name__, getattr(exc, 'smtp_code', 'n/a'))
        raise HTTPException(503, 'The response is stored but email delivery is incomplete. Retry the same submission.')
    return {'id': idempotency_key, 'message': 'Response stored and both emails accepted for delivery.', 'delivery': delivery}


# Chunked uploads are currently available only on the local single-process
# Drive backend. Production remains gated until shared retry locking is added.
class UploadStart(BaseModel):
    idempotency_key: str
    full_name: str = Field(min_length=1, max_length=200)
    kind: str
    size: int = Field(gt=0)

class UploadFinish(BaseModel):
    idempotency_key: str
    answers: dict

UPLOAD_SECRET = os.environ.get('UPLOAD_SIGNING_SECRET', '') or secrets.token_urlsafe(32)

@app.post('/api/uploads/start')
async def start_upload(data: UploadStart):
    from chunk_uploads import make_ticket
    if STORAGE_BACKEND != 'google_drive' or BLOB_STORE is None:
        raise HTTPException(503, 'Chunked Drive uploads are not configured.')
    if not re.fullmatch(r'[a-fA-F0-9-]{36}', data.idempotency_key) or data.kind not in ('college_picture','shared_picture','shirt_signature','response_html'):
        raise HTTPException(422, 'Invalid upload request.')
    def start():
        with BLOB_STORE.lock:
            folder = BLOB_STORE._folder(data.idempotency_key) or BLOB_STORE._create_folder(data.idempotency_key, data.full_name)
            files = BLOB_STORE._files(folder)
            filename = '.upload-' + data.kind
            file_id = files.get(filename)
            metadata = {'name': filename}
            if not file_id: metadata['parents'] = [folder]
            url = 'https://www.googleapis.com/upload/drive/v3/files' + ('/' + file_id if file_id else '')
            response = (BLOB_STORE.session.patch if file_id else BLOB_STORE.session.post)(url, params={'uploadType':'resumable'}, json=metadata, headers={'X-Upload-Content-Type':'application/octet-stream','X-Upload-Content-Length':str(data.size)}, timeout=30)
            response.raise_for_status()
            return make_ticket(UPLOAD_SECRET, data.idempotency_key, data.kind, response.headers['Location'], data.size)
    try: return {'ticket': await asyncio.to_thread(start)}
    except Exception as exc:
        logger.warning('Upload session creation failed: %s', type(exc).__name__)
        raise HTTPException(503, 'Could not start the upload. Please retry.')

@app.put('/api/uploads/chunk')
async def upload_chunk(request: Request):
    from chunk_uploads import CHUNK_SIZE, read_ticket, send_chunk
    if STORAGE_BACKEND != 'google_drive' or BLOB_STORE is None: raise HTTPException(503, 'Chunked Drive uploads are not configured.')
    try:
        ticket = read_ticket(UPLOAD_SECRET, request.headers.get('x-upload-ticket', ''))
        offset = int(request.headers.get('x-upload-offset', '-1'))
        data = bytearray()
        async for part in request.stream():
            data.extend(part)
            if len(data) > CHUNK_SIZE: raise HTTPException(413, 'Upload chunk is too large.')
        return await asyncio.to_thread(send_chunk, BLOB_STORE.session, ticket, offset, bytes(data))
    except HTTPException: raise
    except (ValueError, TypeError): raise HTTPException(422, 'The upload ticket or chunk is invalid.')
    except Exception as exc:
        logger.warning('Chunk upload failed: %s', type(exc).__name__)
        raise HTTPException(503, 'The upload could not be completed. Please retry.')

@app.post('/api/uploads/finish', status_code=201)
async def finish_upload(data: UploadFinish, request: Request):
    if STORAGE_BACKEND != 'google_drive' or BLOB_STORE is None: raise HTTPException(503, 'Chunked Drive uploads are not configured.')
    if not re.fullmatch(r'[a-fA-F0-9-]{36}', data.idempotency_key): raise HTTPException(422, 'Invalid submission ID.')
    def read_uploads():
        folder = BLOB_STORE._folder(data.idempotency_key)
        if not folder: raise ValueError('Folder missing')
        files = BLOB_STORE._files(folder)
        return {kind:BLOB_STORE._read(files['.upload-' + kind]) for kind in ('college_picture','shared_picture','shirt_signature','response_html') if '.upload-' + kind in files}
    try: uploads = await asyncio.to_thread(read_uploads)
    except Exception: raise HTTPException(422, 'One or more uploads are missing. Please retry.')
    def upload(kind):
        return UploadFile(file=io.BytesIO(uploads[kind]), filename=kind, headers=Headers({'content-type':'application/octet-stream'})) if kind in uploads else None
    if 'response_html' not in uploads: raise HTTPException(422, 'The response HTML is missing.')
    result = await create_response(request=request, answers=json.dumps(data.answers), response_html=upload('response_html'), idempotency_key=data.idempotency_key, college_picture=upload('college_picture'), shared_picture=upload('shared_picture'), shirt_signature=upload('shirt_signature'))
    return result
