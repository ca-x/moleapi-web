"""Do not publish partial uploads or files with different contents."""
import hashlib
import json
import sys
from pathlib import Path


def verify(draft, folder):
    assets = draft['assets']
    if not draft['draft'] or len(assets) != 10 or any(a['state'] != 'uploaded' for a in assets):
        raise ValueError('Incomplete draft')
    actual = {a['name']: a['digest'] for a in assets}
    expected = {}
    for file in folder.iterdir():
        with file.open('rb') as stream:
            expected[file.name] = 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()
    if len(actual) != len(assets) or actual != expected:
        raise ValueError('Uploaded archives differ from verified archives')
    print('GitHub confirmed all 10 SHA-256 digests')


if __name__ == '__main__':
    verify(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]))
