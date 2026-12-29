"""Turn just the two published GNU/Linux packages into a verified BuildKit context."""

import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from tags import PATTERN

REPO = 'ca-x/moleapi-web'
TARGETS = {'amd64': 'x86_64-unknown-linux-gnu', 'arm64': 'aarch64-unknown-linux-gnu'}
MACHINES = {'x86_64': 62, 'aarch64': 183}  # ELF e_machine
ARCHIVES = {arch: f'moleapi-server-{target}.tar.gz' for arch, target in TARGETS.items()}


def release_tag(version):
    tag = f'v{version}'
    if len(version) > 128 or not PATTERN.fullmatch(tag):
        raise ValueError('Expected a plain X.Y.Z version, for example 0.3.3')
    return tag


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_release(source, version):
    release = json.loads((source / 'release.json').read_bytes())
    if (release['tag_name'] != release_tag(version) or release['draft'] is not False
            or release['prerelease'] is not False or not release['published_at']):
        raise ValueError('Expected a published stable release of the requested version')
    revisions = re.findall(r'^Source commit: ([0-9a-f]{40})$', release['body'], re.MULTILINE)
    if len(revisions) != 1:
        raise ValueError('Missing or ambiguous binary source revision')

    # Verify SHA256SUMS itself against GitHub, then require both sources to agree.
    digests = {}
    for name in ('SHA256SUMS', *ARCHIVES.values()):
        matches = [a for a in release['assets'] if a['name'] == name]
        path = source / name
        if (len(matches) != 1 or matches[0]['state'] != 'uploaded'
                or not path.stat().st_size or path.stat().st_size != matches[0]['size']):
            raise ValueError(f'Invalid release asset: {name}')
        digests[name] = sha256(path)
        if matches[0]['digest'] != 'sha256:' + digests[name]:
            raise ValueError(f'GitHub digest mismatch: {name}')
    sums = {}
    for line in (source / 'SHA256SUMS').read_text().splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9._-]+)', line)
        if not match or match[2] in sums:
            raise ValueError('Invalid or duplicate SHA256SUMS entry')
        sums[match[2]] = match[1]
    for name in ARCHIVES.values():
        if sums.get(name) != digests[name]:
            raise ValueError(f'SHA256SUMS mismatch: {name}')
    return revisions[0]


def extract(archive, root):
    root.mkdir()
    seen = set()
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            path = Path(member.name)
            if (path in seen or '..' in path.parts or path.is_absolute()
                    or not (member.isdir() or member.isfile())
                    or not (path == Path('moleapi-server') or path.is_relative_to('runtime/java')
                            or path.is_relative_to('runtime/dubbo')
                            or (member.isdir() and path in (Path('.'), Path('runtime'))))):
                raise ValueError('Unexpected member in Linux release archive')
            seen.add(path)
            tar.extract(member, root, filter='data')


def verify_runtime(root, target):
    java = root / 'runtime/java'
    dubbo = root / 'runtime/dubbo'
    cpu = target.split('-')[0]
    for exe in (root / 'moleapi-server', java / 'payload/bin/java'):
        with exe.open('rb') as stream:
            header = stream.read(20)
        if (not header.startswith(b'\x7fELF\x02\x01') or not exe.stat().st_mode & 0o001
                or int.from_bytes(header[18:20], 'little') != MACHINES[cpu]):
            raise ValueError(f'Expected an executable {cpu} ELF64 {exe.name}')

    runtime = json.loads((java / 'moleapi-java-runtime.json').read_bytes())
    properties = (java / 'payload/release').read_text().splitlines()
    if (runtime['format'] != 'moleapi-java-runtime-v1' or runtime['target'] != target
            or not {'LIBC="gnu"', 'OS_NAME="Linux"', f'OS_ARCH="{cpu}"'}.issubset(properties)):
        raise ValueError('Incompatible Java runtime')
    payload = {str(p.relative_to(java)): sha256(p) for p in (java / 'payload').rglob('*') if p.is_file()}
    if payload != json.loads((java / 'files.sha256.json').read_bytes()):
        raise ValueError('Java payload differs from files.sha256.json')

    worker = json.loads((dubbo / 'moleapi-dubbo-worker.json').read_bytes())
    jar = dubbo / 'engine.jar'
    if (worker['format'] != 'moleapi-dubbo-worker-v1' or not worker['worker_bytes']
            or worker['worker_bytes'] != jar.stat().st_size or worker['worker_sha256'] != sha256(jar)):
        raise ValueError('Invalid Dubbo worker')


def stage(source, version, context):
    revision = verify_release(source, version)
    context.mkdir()
    for arch, name in ARCHIVES.items():
        extract(source / name, context / arch)
        verify_runtime(context / arch, TARGETS[arch])
    return revision


def download(version, source):
    tag = release_tag(version)
    urls = {'release.json': f'https://api.github.com/repos/{REPO}/releases/tags/{tag}'}
    for name in ('SHA256SUMS', *ARCHIVES.values()):
        urls[name] = f'https://github.com/{REPO}/releases/download/{tag}/{name}'
    for name, url in urls.items():
        subprocess.run(['curl', '-fsSL', '--proto', '=https', '--retry', '3', '--connect-timeout',
                        '15', '--output', source / name, url], check=True)


if __name__ == '__main__':
    version, output = sys.argv[1:]
    with tempfile.TemporaryDirectory() as directory:
        download(version, Path(directory))
        print('revision=' + stage(Path(directory), version, Path(output)))
