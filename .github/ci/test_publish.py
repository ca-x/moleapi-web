import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import recover
from check_upload import verify


class PublishTest(unittest.TestCase):
    def test_only_verified_publish_failures(self):
        run = dict(display_title='publish v0.3.2', event='workflow_dispatch',
                   path='.github/workflows/build.yml', head_branch='main',
                   head_repository={'full_name': recover.REPO}, conclusion='failure')
        job = dict(id=4, name='publish', conclusion='failure', steps=[
            dict(name='Verify all nine archives and checksums', conclusion='success')])
        sha = 'a' * 40
        with patch.object(recover, 'api', side_effect=[run, {'jobs': [job]}]), \
                patch.object(recover.subprocess, 'check_output', return_value=f'2026-12-26T07:31:38Z   REVISION: {sha}\n'):
            self.assertEqual(recover.recover('42'), ('v0.3.2', sha))
        for kwargs in [dict(head_branch='fork'), dict(display_title='check v0.3.2'),
                       dict(head_repository={'full_name': 'other/repo'}), dict(conclusion='success')]:
            with patch.object(recover, 'api', return_value=run | kwargs), self.assertRaises(ValueError):
                recover.recover('42')
        for jobs in [[job | dict(steps=[])], [job | dict(name='server')], [job, job]]:
            with patch.object(recover, 'api', side_effect=[run, {'jobs': jobs}]), self.assertRaises(ValueError):
                recover.recover('42')

    def test_verify_remote_digests(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            files = []
            for i in range(10):
                data = str(i).encode()
                (folder / str(i)).write_bytes(data)
                files.append(dict(name=str(i), state='uploaded', digest='sha256:' + hashlib.sha256(data).hexdigest()))
            draft = dict(draft=True, assets=files)
            verify(draft, folder)
            for change in [dict(draft=False), dict(assets=files[:-1]), dict(assets=[files[0]] * 10)]:
                with self.assertRaises(ValueError):
                    verify(draft | change, folder)
            (folder / '1').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify(draft, folder)


if __name__ == '__main__':
    unittest.main()
