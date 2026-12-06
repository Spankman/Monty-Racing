import hashlib, json, os, subprocess, tempfile, unittest
from unittest import mock
from operations import recovery_check


class Sink:
    def __init__(self, files): self.files = files
    def read(self, path): return self.files[path]


class RecoveryCheck(unittest.TestCase):
    def test_verifies_hashes_with_passphrase_key_and_prints_no_plaintext(self):
        d = tempfile.mkdtemp(); key, cert = d + '/k.pem', d + '/c.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-keyout', key, '-out', cert, '-days', '1',
                        '-subj', '/CN=t', '-passout', 'pass:secret phrase'], capture_output=True, check=True)
        plain = b'licensed board bytes'
        cipher = subprocess.run(['openssl', 'cms', '-encrypt', '-aes-256-cbc', '-binary', '-outform', 'DER', cert],
                                input=plain, capture_output=True, check=True).stdout
        manifest = dict(files=[dict(encrypted_path='a.cms', plaintext_sha256=hashlib.sha256(plain).hexdigest()),
                               dict(encrypted_path='b.cms', plaintext_sha256='0' * 64)])
        sink = Sink({'price-tape/PROTECTED_COPIES.json': json.dumps(manifest).encode(), 'a.cms': cipher, 'b.cms': cipher})
        env = dict(MONTY_RECOVERY_KEY=open(key).read(), MONTY_RECOVERY_PASSPHRASE='secret phrase')
        with mock.patch.dict(os.environ, env), mock.patch('builtins.print') as out:
            self.assertEqual(recovery_check.main(sink), 1)
        report = json.loads(out.call_args[0][0])
        self.assertEqual((report['matched'], report['failed']), (1, ['b.cms']))
        self.assertNotIn('licensed', out.call_args[0][0])

    def test_missing_secrets_block(self):
        with mock.patch.dict(os.environ, MONTY_RECOVERY_KEY='', MONTY_RECOVERY_PASSPHRASE=''):
            self.assertEqual(recovery_check.main(Sink({})), 1)


if __name__ == '__main__':
    unittest.main()
