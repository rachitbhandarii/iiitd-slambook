import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image
import main


def image_bytes():
    out = io.BytesIO()
    Image.new('RGB', (8, 8), 'white').save(out, format='PNG')
    return out.getvalue()

class SubmissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        main.DATA_DIR = Path(self.tmp.name)
        main.DB_PATH = main.DATA_DIR / 'test.sqlite3'
        main.REQUESTS.clear()
        self.env = patch.dict(os.environ, {'SMTP_USERNAME':'sender@example.com','SMTP_PASSWORD':'test','OWNER_EMAIL':'owner@example.com'})
        self.env.start()
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.values = {key: 'Example answer' for key in main.REQUIRED_FIELDS}
        self.values.update(email='friend@example.com', birthday='2005-05-15')

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.tmp.cleanup()

    def submit(self, key, values=None):
        img = image_bytes()
        return self.client.post('/api/responses', data={'answers':json.dumps(values or self.values),'idempotency_key':key}, files={
            'college_picture':('college.png', img, 'image/png'), 'shared_picture':('shared.png', img, 'image/png'),
            'shirt_signature':('signature.png', img, 'image/png'), 'response_html':('response.html', b'<html><body>hello<script>alert(1)</script></body></html>', 'text/html')})

    def test_success_and_retry_resend_both(self):
        key = str(uuid4())
        with patch.object(main, 'send_one') as send:
            self.assertEqual(self.submit(key).status_code, 201)
            self.assertEqual(self.submit(key).status_code, 201)
            self.assertEqual(send.call_count, 4)
            self.assertEqual(send.call_args_list[0].args[1], 'Example answer | New slam book response')
            self.assertEqual(send.call_args_list[1].args[1], "Your response to chandigarhdalaunda's slam book")
            self.assertEqual(send.call_args_list[0].args[3], [])
            self.assertEqual(send.call_args_list[1].args[3], [])
        with main.connect() as db:
            row = db.execute('SELECT * FROM responses WHERE id=?', (key,)).fetchone()
            self.assertEqual((row['owner_sent'], row['guest_sent']), (1, 1))
            self.assertNotIn(b'<script', row['response_html'])

    def test_failed_guest_email_retries_resend_both(self):
        key = str(uuid4())
        with patch.object(main, 'send_one', side_effect=[None, OSError('mail failed')]) as send:
            self.assertEqual(self.submit(key).status_code, 503)
            self.assertEqual(send.call_count, 2)
        with patch.object(main, 'send_one') as send:
            self.assertEqual(self.submit(key).status_code, 201)
            self.assertEqual(send.call_count, 2)
            self.assertEqual(send.call_args_list[0].args[0], 'owner@example.com')
            self.assertEqual(send.call_args_list[1].args[0], 'friend@example.com')

    def test_html_email_embeds_images_without_attachments(self):
        import base64
        img = image_bytes()
        html = ('<html><body><img src="data:image/png;base64,' + base64.b64encode(img).decode('ascii') + '"><p>Hello</p></body></html>').encode()
        with patch('main.smtplib.SMTP') as smtp:
            main.send_one('owner@example.com', 'Subject', html, [])
            message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
        html_part = message.get_body(preferencelist=('html',))
        self.assertIn('<p>Hello</p>', html_part.get_content())
        self.assertIn('src="cid:', html_part.get_content())
        self.assertIsNone(message.get_body(preferencelist=('plain',)))
        self.assertEqual([part for part in message.walk() if part.get_content_disposition() == 'attachment'], [])
        self.assertTrue(any(part.get_content_disposition() == 'inline' for part in message.walk()))

    def test_photo_rejection_falls_back_and_retains_originals(self):
        import smtplib
        key = str(uuid4())
        with patch.object(main, 'send_one', side_effect=[smtplib.SMTPDataError(552, b'too large'), None, None]) as send:
            result = self.submit(key)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(send.call_count, 3)
        self.assertIn(b'Photo omitted from this email', send.call_args_list[1].args[2])
        self.assertNotIn(b'Photo omitted from this email', send.call_args_list[2].args[2])
        self.assertEqual(result.json()['delivery'], {'owner_photos_included': False, 'respondent_photos_included': True})
        with main.connect() as db:
            row = db.execute('SELECT * FROM responses WHERE id=?', (key,)).fetchone()
            self.assertEqual(row['college_picture'], image_bytes())
            self.assertEqual(row['shared_picture'], image_bytes())
            self.assertEqual((row['owner_photo_omitted'],row['guest_photo_omitted']), (1,0))
        with patch.object(main, 'send_one') as retry:
            self.assertEqual(self.submit(key).json()['delivery']['owner_photos_included'], True)
            self.assertEqual(retry.call_count, 2)

    def test_email_is_styled_compact_and_escapes_answers(self):
        values = {**self.values, 'full_name':'<script>bad</script>'}
        img = image_bytes()
        rendered = main.render_response_email(values, img, 'image/png', img, 'image/png', img)
        clean, images = main.prepare_email_html(rendered)
        self.assertIn('background:#211e32', clean)
        self.assertIn('content="light only"', clean)
        self.assertIn('&lt;script&gt;bad&lt;/script&gt;', clean)
        self.assertNotIn('<script>bad</script>', clean)
        self.assertIn('CHAPTER 06', clean)
        self.assertLess(len(clean.encode('utf-8')), 102400)
        self.assertEqual(len(images), 1)

    def test_email_photo_is_resized_without_changing_original(self):
        source = io.BytesIO()
        Image.new('RGB', (2400, 1200), 'blue').save(source, format='PNG')
        original = source.getvalue()
        optimized = main.email_photo(original)
        with Image.open(io.BytesIO(optimized)) as photo:
            self.assertEqual(photo.format, 'JPEG')
            self.assertEqual(photo.size, (1600, 800))
        with Image.open(io.BytesIO(original)) as photo:
            self.assertEqual(photo.size, (2400, 1200))

    def test_heif_and_webp_uploads_are_accepted_and_preserved(self):
        heif = io.BytesIO()
        Image.new('RGB', (32, 24), 'blue').save(heif, format='HEIF')
        webp = io.BytesIO()
        Image.new('RGB', (32, 24), 'red').save(webp, format='WEBP')
        key = str(uuid4())
        with patch.object(main, 'send_one') as send:
            result = self.client.post('/api/responses', data={'answers':json.dumps(self.values),'idempotency_key':key}, files={
                'college_picture':('iphone.heic', heif.getvalue(), 'image/heic'),
                'shared_picture':('picture.webp', webp.getvalue(), 'image/webp'),
                'shirt_signature':('signature.png', image_bytes(), 'image/png'),
                'response_html':('response.html', b'<html><body>hello</body></html>', 'text/html')})
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(send.call_count, 2)
        with main.connect() as db:
            row = db.execute('SELECT college_picture, college_type, shared_picture, shared_type FROM responses WHERE id=?', (key,)).fetchone()
            self.assertEqual(row['college_picture'], heif.getvalue())
            self.assertIn(row['college_type'], ('image/heif', 'image/heic'))
            self.assertEqual(row['shared_picture'], webp.getvalue())
            self.assertEqual(row['shared_type'], 'image/webp')

    def test_network_failure_does_not_trigger_an_ambiguous_duplicate_send(self):
        key = str(uuid4())
        with patch.object(main, 'send_one', side_effect=OSError('connection lost')) as send:
            self.assertEqual(self.submit(key).status_code, 503)
            self.assertEqual(send.call_count, 1)

    def test_photo_preparation_failure_uses_fallback_for_both(self):
        key = str(uuid4())
        with patch.object(main, 'email_photo', side_effect=OSError('decode failed')):
            with patch.object(main, 'send_one') as send:
                result = self.submit(key)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json()['delivery'], {'owner_photos_included': False, 'respondent_photos_included': False})
        self.assertEqual(send.call_count, 2)

    def test_avif_image_is_accepted(self):
        source = io.BytesIO()
        Image.new('RGB', (32, 24), 'blue').save(source, format='AVIF')
        original = source.getvalue()
        self.assertEqual(main.validate_image(original, 'Test picture'), 'image/avif')
        with Image.open(io.BytesIO(main.email_photo(original))) as image:
            self.assertEqual(image.format, 'JPEG')
            self.assertEqual(image.size, (32, 24))

    def test_azure_blob_storage_preserves_data_and_retry_state(self):
        from azure.core.exceptions import ResourceExistsError
        from blob_store import AzureBlobStore
        class FakeLease:
            def renew(self): pass
            def release(self): pass
        class Download:
            def __init__(self, data): self.data=data
            def readall(self): return self.data
        class Blob:
            def __init__(self): self.data=None
            def upload_blob(self, data, overwrite=False, **kwargs):
                if self.data is not None and not overwrite: raise ResourceExistsError(message='exists')
                self.data=data
            def download_blob(self, **kwargs): return Download(self.data)
            def acquire_lease(self, **kwargs): return FakeLease()
        class Container:
            def __init__(self): self.blobs={}
            def get_blob_client(self, name): return self.blobs.setdefault(name, Blob())
        store=AzureBlobStore.__new__(AzureBlobStore)
        store.container=Container()
        key=str(uuid4())
        with patch.object(main,'STORAGE_BACKEND','azure_blob'), patch.object(main,'BLOB_STORE',store), patch.object(main,'send_one') as send:
            first=self.submit(key)
            retry=self.submit(key)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(retry.status_code, 201, retry.text)
        self.assertEqual(send.call_count, 4)
        record=store.decode(store._blob(key).data)
        self.assertEqual(record['college_picture'], image_bytes())
        self.assertEqual((record['owner_sent'],record['guest_sent']), (1,1))

    def test_public_azure_container_is_rejected(self):
        from types import SimpleNamespace
        from blob_store import AzureBlobStore
        store=AzureBlobStore.__new__(AzureBlobStore)
        store.container=SimpleNamespace(get_container_properties=lambda:SimpleNamespace(public_access='blob'))
        with self.assertRaises(RuntimeError): store.verify()

    def test_only_name_and_email_can_be_submitted(self):
        key = str(uuid4())
        data = {'answers': json.dumps({'full_name': 'Rachit', 'email': 'friend@example.com'}), 'idempotency_key': key}
        with patch.object(main, 'send_one') as send:
            result = self.client.post('/api/responses', data=data, files={'response_html': ('response.html', b'<html>hello</html>', 'text/html')})
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(send.call_count, 2)
        self.assertIn(b'Not provided.', send.call_args_list[0].args[2])
        with main.connect() as db:
            row = db.execute('SELECT * FROM responses WHERE id=?', (key,)).fetchone()
            self.assertEqual(row['college_picture'], b'')
            self.assertEqual(row['shared_picture'], b'')
            self.assertEqual(row['shirt_signature'], b'')
            self.assertEqual(json.loads(row['answers_json'])['nickname'], '')

    def test_one_optional_photo_is_included_in_email(self):
        data = {'answers': json.dumps({'full_name': 'Rachit', 'email': 'friend@example.com'}), 'idempotency_key': str(uuid4())}
        files = {'response_html': ('response.html', b'<html>hello</html>', 'text/html'), 'college_picture': ('photo.png', image_bytes(), 'image/png')}
        with patch.object(main, 'send_one') as send:
            result = self.client.post('/api/responses', data=data, files=files)
        self.assertEqual(result.status_code, 201, result.text)
        self.assertIn(b'alt="College-life photo"', send.call_args_list[0].args[2])
        self.assertIn(b'Not provided.', send.call_args_list[0].args[2])

    def test_name_and_email_remain_required(self):
        for answers in ({'email':'friend@example.com'}, {'full_name':'Rachit'}, {'full_name':' ', 'email':'friend@example.com'}):
            result=self.client.post('/api/responses', data={'answers':json.dumps(answers), 'idempotency_key':str(uuid4())}, files={'response_html':('response.html',b'hello','text/html')})
            self.assertEqual(result.status_code, 422)

    def test_reject_invalid_email(self):
        values = {**self.values, 'email':'invalid'}
        with patch.object(main, 'send_one') as send:
            self.assertEqual(self.submit(str(uuid4()), values).status_code, 422)
            send.assert_not_called()

if __name__ == '__main__':
    unittest.main()
