"""Assign a new version to an already uploaded, untagged multi-platform index."""

import base64
import hashlib
import http.client
import json
import os
import re
import sys

from prepare_image import TARGETS, release_tag

REPOSITORY = 'ca-x/moleapi'
MANIFESTS = f'/v2/{REPOSITORY}/manifests/'
INDEX_TYPES = ('application/vnd.oci.image.index.v1+json',
               'application/vnd.docker.distribution.manifest.list.v2+json')
IMAGE_TYPES = ('application/vnd.oci.image.manifest.v1+json',
               'application/vnd.docker.distribution.manifest.v2+json')
ACCEPT = ', '.join(INDEX_TYPES + IMAGE_TYPES)
DIGEST = re.compile(r'sha256:[0-9a-f]{64}')


def request(method, path, auth, body=None, **headers):
    # No redirects, persistent credentials or logging of registry responses.
    conn = http.client.HTTPSConnection('ghcr.io', timeout=30)
    try:
        conn.request(method, path, body, {'Authorization': auth, **headers})
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def authorization():
    credentials = f"{os.environ['GITHUB_ACTOR']}:{os.environ['GH_TOKEN']}".encode()
    path = f'/token?service=ghcr.io&scope=repository:{REPOSITORY}:pull,push'
    status, body = request('GET', path, 'Basic ' + base64.b64encode(credentials).decode())
    if status != 200 or not (token := json.loads(body).get('token')):
        raise ValueError(f'Unable to authenticate with GHCR (HTTP {status})')
    return 'Bearer ' + token


def ensure_missing(version, auth):
    status, body = request('GET', MANIFESTS + version, auth, Accept=ACCEPT)
    if status == 200:
        raise ValueError('Refusing to replace an existing MoleAPI version')
    # A failed login, rate limit, proxy 404 or temporary outage is not absence.
    if status == 404:
        codes = {e['code'] for e in json.loads(body)['errors']}
        if codes and codes <= {'MANIFEST_UNKNOWN', 'NAME_UNKNOWN'}:
            return
    raise ValueError(f'Cannot confirm GHCR tag is absent (HTTP {status})')


def verify_index(body, digest):
    if 'sha256:' + hashlib.sha256(body).hexdigest() != digest:
        raise ValueError('Registry index does not match the BuildKit digest')
    index = json.loads(body)
    manifests = index['manifests']
    if (index['schemaVersion'] != 2 or index['mediaType'] not in INDEX_TYPES
            or len(manifests) != len(TARGETS)
            or {m['platform']['architecture'] for m in manifests} != set(TARGETS)
            or len({m['digest'] for m in manifests}) != len(TARGETS)
            or any(m['platform']['os'] != 'linux' or m['mediaType'] not in IMAGE_TYPES
                   or not DIGEST.fullmatch(m['digest']) for m in manifests)):
        raise ValueError('Expected exactly linux/amd64 and linux/arm64 images')
    return index['mediaType']


def publish(version, digest, auth):
    if not DIGEST.fullmatch(digest):
        raise ValueError('Missing or invalid build digest')
    status, body = request('GET', MANIFESTS + digest, auth, Accept=ACCEPT)
    if status != 200:
        raise ValueError(f'Cannot read built index (HTTP {status})')
    media_type = verify_index(body, digest)
    # Serialize publishers in Actions and check again immediately before the only tag write.
    ensure_missing(version, auth)
    status, _ = request('PUT', MANIFESTS + version, auth, body,
                        **{'Content-Type': media_type, 'If-None-Match': '*'})
    if status != 201:
        raise ValueError(f'GHCR rejected the new version (HTTP {status})')
    print(f'Published ghcr.io/{REPOSITORY}:{version} ({digest})')


if __name__ == '__main__':
    operation, version, *args = sys.argv[1:]
    release_tag(version)  # Validate before any registry request.
    if operation == 'check' and not args:
        ensure_missing(version, authorization())
    elif operation == 'publish' and len(args) == 1:
        publish(version, args[0], authorization())
    else:
        raise SystemExit('usage: ghcr.py check VERSION | publish VERSION DIGEST')
