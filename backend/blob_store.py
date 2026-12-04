"""Private Azure Blob persistence with a renewable per-response delivery lease."""
import base64
import json
import threading
from contextlib import contextmanager

from azure.core.exceptions import ResourceExistsError
from azure.storage.blob import BlobServiceClient, ContentSettings
from azure.identity import ManagedIdentityCredential

BINARY_FIELDS = ('college_picture', 'shared_picture', 'shirt_signature', 'response_html')

class AzureBlobStore:
    def __init__(self, container_name, account_url='', connection_string=''):
        if connection_string:
            self.service = BlobServiceClient.from_connection_string(connection_string)
        else:
            self.service = BlobServiceClient(account_url=account_url, credential=ManagedIdentityCredential())
        self.container = self.service.get_container_client(container_name)

    def verify(self):
        properties = self.container.get_container_properties()
        if getattr(properties, 'public_access', None) not in (None, 'None', 'none'):
            raise RuntimeError('The Azure Blob container must be private.')

    def _blob(self, response_id):
        return self.container.get_blob_client(f'responses/{response_id}.json')

    @staticmethod
    def encode(record):
        result = dict(record)
        for field in BINARY_FIELDS:
            result[field] = base64.b64encode(result[field]).decode('ascii')
        return json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode('utf-8')

    @staticmethod
    def decode(data):
        record = json.loads(data)
        for field in BINARY_FIELDS:
            record[field] = base64.b64decode(record[field], validate=True)
        return record

    def list_ids(self):
        for blob in self.container.list_blobs(name_starts_with='responses/'):
            name = blob.name
            if name.endswith('.json'):
                yield name[len('responses/'):-len('.json')]

    def get(self, response_id):
        return self.decode(self._blob(response_id).download_blob().readall())

    def create_or_get(self, response_id, record):
        blob = self._blob(response_id)
        try:
            blob.upload_blob(self.encode(record), overwrite=False, content_settings=ContentSettings(content_type='application/json'))
            return record
        except ResourceExistsError:
            return self.decode(blob.download_blob().readall())

    @contextmanager
    def locked_response(self, response_id):
        blob = self._blob(response_id)
        lease = blob.acquire_lease(lease_duration=60)
        stop = threading.Event()
        lost = threading.Event()
        def renew():
            while not stop.wait(20):
                try:
                    lease.renew()
                except Exception:
                    lost.set()
                    return
        thread = threading.Thread(target=renew, daemon=True)
        thread.start()
        try:
            record = self.decode(blob.download_blob(lease=lease).readall())
            def mark(recipient, omitted):
                if lost.is_set():
                    raise RuntimeError('Storage lease was lost; retry this submission.')
                record[recipient + '_sent'] = 1
                record[recipient + '_photo_omitted'] = int(omitted)
                blob.upload_blob(self.encode(record), overwrite=True, lease=lease, content_settings=ContentSettings(content_type='application/json'))
            yield record, mark
        finally:
            stop.set()
            thread.join(timeout=5)
            try:
                lease.release()
            except Exception:
                pass
