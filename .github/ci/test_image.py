import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ghcr
import prepare_image as image


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(path, target):
    cpu = target.split('-')[0]
    elf = b'\x7fELF\x02\x01' + bytes(12) + image.MACHINES[cpu].to_bytes(2, 'little')
    payload = {'payload/bin/java': elf, 'payload/release': f'OS_NAME="Linux"\nLIBC="gnu"\nOS_ARCH="{cpu}"'.encode()}
    worker = dict(format='moleapi-dubbo-worker-v1', worker_sha256=sha(b'jar'), worker_bytes=3)
    files = {
        'moleapi-server': elf,
        'runtime/java/moleapi-java-runtime.json': json.dumps(dict(format='moleapi-java-runtime-v1', target=target)).encode(),
        'runtime/java/files.sha256.json': json.dumps({k: sha(v) for k, v in payload.items()}).encode(),
        'runtime/dubbo/moleapi-dubbo-worker.json': json.dumps(worker).encode(),
        'runtime/dubbo/engine.jar': b'jar',
        **{'runtime/java/' + key: data for key, data in payload.items()},
    }
    with tarfile.open(path, 'w:gz') as tar:
        for name, data in files.items():
            entry = tarfile.TarInfo('./' + name)
            entry.mode = 0o755 if data == elf else 0o644
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))


class ImageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.context = self.folder / 'context'
        self.sums = self.folder / 'SHA256SUMS'
        lines = []
        for arch, name in image.ARCHIVES.items():
            archive(self.folder / name, image.TARGETS[arch])
            lines.append(f'{image.sha256(self.folder / name)}  {name}\n')
        self.sums.write_text(''.join(lines))
        self.release = dict(tag_name='v0.3.3', draft=False, prerelease=False, published_at='2026-12-28',
                            body='Source commit: ' + 'a' * 40)
        self.describe()

    def describe(self):
        self.release['assets'] = [dict(name=p.name, state='uploaded', size=p.stat().st_size,
                                       digest='sha256:' + image.sha256(p))
                                  for p in [self.sums, *(self.folder / n for n in image.ARCHIVES.values())]]
        (self.folder / 'release.json').write_text(json.dumps(self.release))

    def test_only_verified_context(self):
        self.assertEqual(image.stage(self.folder, '0.3.3', self.context), 'a' * 40)
        self.assertEqual({d.name for d in self.context.iterdir()}, {'amd64', 'arm64'})
        for folder in self.context.iterdir():
            self.assertEqual({p.name for p in folder.iterdir()}, {'runtime', 'moleapi-server'})
            self.assertTrue((folder / 'runtime/java/payload/bin/java').stat().st_mode & 0o001)

    def test_invalid_versions_before_download(self):
        with patch.object(image.subprocess, 'run') as run:
            for value in ['', 'v0.3.3', '00.3.3', '0.3.3+build', '1.2.3\n', '../1.2.3', 'latest']:
                with self.subTest(value=value), self.assertRaises(ValueError):
                    image.download(value, self.folder)
            run.assert_not_called()

    def test_unpublished_and_changed_metadata(self):
        assets = self.release['assets']
        for overrides in [dict(draft=True), dict(prerelease=True), dict(tag_name='v0.3.4'),
                          dict(published_at=None), dict(body='unknown'), dict(assets=assets[1:]),
                          dict(assets=assets * 2), dict(assets=[assets[0] | dict(state='new'), *assets[1:]])]:
            (self.folder / 'release.json').write_text(json.dumps(self.release | overrides))
            with self.assertRaises(ValueError):
                image.verify_release(self.folder, '0.3.3')

    def test_both_checksum_sources_required(self):
        lines = self.sums.read_text().splitlines(True)
        self.sums.write_text('1' * 64 + lines[0][64:] + lines[1])
        with self.assertRaisesRegex(ValueError, 'GitHub digest'):
            image.verify_release(self.folder, '0.3.3')
        for data in [self.sums.read_text(), lines[1], lines[0] * 2 + lines[1]]:
            self.sums.write_text(data)
            self.describe()
            with self.assertRaisesRegex(ValueError, 'SHA256SUMS'):
                image.verify_release(self.folder, '0.3.3')

    def test_wrong_target_or_corrupt_runtime(self):
        image.stage(self.folder, '0.3.3', self.context)
        folder = self.context / 'amd64'
        with self.assertRaisesRegex(ValueError, 'aarch64'):
            image.verify_runtime(folder, image.TARGETS['arm64'])
        for name in ['dubbo/engine.jar', 'java/payload/bin/java', 'java/moleapi-java-runtime.json']:
            path = folder / 'runtime' / name
            data = path.read_bytes()
            path.write_bytes(data.replace(b'x86_64', b'aarch64') if name.endswith('.json') else data + b'!')
            with self.assertRaises(ValueError):
                image.verify_runtime(folder, image.TARGETS['amd64'])
            path.write_bytes(data)

    def test_forbid_unsafe_members(self):
        for i, name in enumerate(['/tmp/out', 'runtime/java/../../../out', 'runtime/java/link', '.dockerignore']):
            path = self.folder / 'bad.tar.gz'
            with tarfile.open(path, 'w:gz') as tar:
                info = tarfile.TarInfo(name)
                if name.endswith('/link'):
                    info.type = tarfile.SYMTYPE
                    info.linkname = '../../out'
                tar.addfile(info)
            with self.assertRaises(ValueError):
                image.extract(path, self.folder / str(i))


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.manifests = [dict(mediaType=ghcr.IMAGE_TYPES[0], platform=dict(os='linux', architecture=arch),
                               digest='sha256:' + sha(arch.encode())) for arch in image.TARGETS]
        self.index = dict(schemaVersion=2, mediaType=ghcr.INDEX_TYPES[0], manifests=self.manifests)
        self.body = json.dumps(self.index).encode()
        self.digest = 'sha256:' + sha(self.body)
        self.absent = (404, b'{"errors":[{"code":"MANIFEST_UNKNOWN"}]}')

    def test_never_replace_or_assume_absent(self):
        for status, data in [(200, self.body), (401, b''), (403, b''), (429, b''), (503, b''),
                             (404, b'not found'), (404, b'{"errors":[{"code":"DENIED"}]}')]:
            with patch.object(ghcr, 'request', side_effect=[(200, self.body), (status, data)]) as request:
                with self.assertRaises(ValueError):
                    ghcr.publish('0.3.3', self.digest, 'mock')
                self.assertTrue(all(c.args[0] == 'GET' for c in request.call_args_list))

    def test_only_two_matching_platforms(self):
        first, second = self.manifests
        for manifests in [[first], [first, first], [first, second, first],
                          [first, second | dict(platform=dict(os='windows', architecture='arm64'))]]:
            raw = json.dumps(self.index | dict(manifests=manifests)).encode()
            with self.assertRaises(ValueError):
                ghcr.verify_index(raw, 'sha256:' + sha(raw))
        with self.assertRaises(ValueError):
            ghcr.verify_index(self.body + b' ', self.digest)

    def test_publish_unchanged_index_only_if_absent(self):
        with patch.object(ghcr, 'request', side_effect=[(200, self.body), self.absent, (201, b'')]) as request, \
                patch('builtins.print'):
            ghcr.publish('0.3.3', self.digest, 'mock')
            self.assertEqual(request.call_args.args, ('PUT', ghcr.MANIFESTS + '0.3.3', 'mock', self.body))
            self.assertEqual(request.call_args.kwargs['If-None-Match'], '*')
        with patch.object(ghcr, 'request', side_effect=[(200, self.body), self.absent, (412, b'')]), \
                self.assertRaises(ValueError):
            ghcr.publish('0.3.3', self.digest, 'mock')
