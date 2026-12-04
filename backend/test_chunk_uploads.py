import unittest
from unittest.mock import Mock
from uuid import uuid4
import chunk_uploads as u

class ChunkUploadsTests(unittest.TestCase):
    def setUp(self):
        self.url='https://www.googleapis.com/upload/drive/v3/files?upload_id=example'
        self.ticket=u.make_ticket('test secret',str(uuid4()),'college_picture',self.url,u.CHUNK_SIZE+3,now=100)
    def test_ticket_is_scoped_and_expires(self):
        self.assertEqual(u.read_ticket('test secret',self.ticket,now=101)['kind'],'college_picture')
        with self.assertRaises(ValueError): u.read_ticket('wrong',self.ticket,now=101)
        with self.assertRaises(ValueError): u.read_ticket('test secret',self.ticket,now=3700)
        with self.assertRaises(ValueError): u.make_ticket('secret',str(uuid4()),'college_picture','https://evil.example/upload/drive/v3/files',1)
    def test_chunk_ranges_and_resume(self):
        payload=u.read_ticket('test secret',self.ticket,now=101)
        data=b'x'*u.CHUNK_SIZE
        self.assertEqual(u.validate_chunk(payload,0,data),f'bytes 0-{u.CHUNK_SIZE-1}/{u.CHUNK_SIZE+3}')
        self.assertEqual(u.validate_chunk(payload,u.CHUNK_SIZE,b'end'),f'bytes {u.CHUNK_SIZE}-{u.CHUNK_SIZE+2}/{u.CHUNK_SIZE+3}')
        with self.assertRaises(ValueError): u.validate_chunk(payload,0,b'x')
        response=Mock(status_code=308,headers={'Range':f'bytes=0-{u.CHUNK_SIZE-1}'})
        session=Mock(); session.put.return_value=response
        self.assertEqual(u.send_chunk(session,payload,0,data),{'complete':False,'next_offset':u.CHUNK_SIZE})
        self.assertFalse(session.put.call_args.kwargs['allow_redirects'])
