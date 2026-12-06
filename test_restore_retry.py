"""Private restore retries transient GitHub gateway errors only."""
import io
import os
import unittest
import urllib.error
from unittest import mock

from operations import restore_private


class Retry(unittest.TestCase):
    def run_main(self, outcomes):
        calls = []

        class Opener:
            def open(self, req, timeout):
                calls.append(req.full_url)
                out = outcomes[len(calls) - 1]
                if isinstance(out, Exception):
                    raise out
                return io.BytesIO(out)
        env = dict(V6_ARCHIVE_URL='https://example.org/archive.zip', V6_ARCHIVE_TOKEN='')
        with mock.patch.dict(os.environ, env), mock.patch.object(restore_private.urllib.request, 'build_opener', return_value=Opener()), \
                mock.patch.object(restore_private, 'restore', return_value=3), mock.patch('time.sleep'):
            restore_private.main()
        return calls

    def err(self, code):
        return urllib.error.HTTPError('u', code, 'x', {}, None)

    def test_retries_502_then_succeeds(self):
        self.assertEqual(len(self.run_main([self.err(502), self.err(503), b'zip'])), 3)

    def test_does_not_retry_404(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_main([self.err(404), b'zip'])


if __name__ == '__main__':
    unittest.main()
