"""Resolve the *original* inputs of a publish-only failure. Never run archive contents."""
import json
import os
import re
import subprocess
from pathlib import Path

from tags import PATTERN

REPO = 'ca-x/moleapi-web'


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', f'repos/{REPO}/actions/{path}']))


def recover(number):
    if not re.fullmatch(r'[1-9][0-9]+', number):
        raise ValueError('Invalid build ID')
    run = api(f'runs/{number}')
    tag = run['display_title'].removeprefix('publish ')
    if not (run['event'] == 'workflow_dispatch' and run['path'] == '.github/workflows/build.yml'
            and run['head_branch'] == 'main' and run['head_repository']['full_name'] == REPO
            and run['conclusion'] == 'failure' and run['display_title'] == f'publish {tag}'
            and PATTERN.fullmatch(tag)):
        raise ValueError('Not a failed main release build')
    jobs = api(f'runs/{number}/jobs?per_page=100')['jobs']
    failed = [j for j in jobs if j['conclusion'] != 'success']
    if len(failed) != 1 or failed[0]['name'].split(' / ')[-1] != 'publish' or not any(
        s['name'] == 'Verify all nine archives and checksums' and s['conclusion'] == 'success'
        for s in failed[0]['steps']
    ):
        raise ValueError('Recovery requires a verified matrix and only a publish failure')
    # Obtain only the pinned SHA from the trusted release step, never from a user input or binary.
    job = failed[0]['id']
    cmd = ['gh', 'api']
    if '--allow-escape-sequences' in subprocess.check_output([*cmd, '--help'], text=True):
        cmd.append('--allow-escape-sequences')
    log = subprocess.check_output([*cmd, f'repos/{REPO}/actions/jobs/{job}/logs'], text=True)
    revisions = re.findall(r'^\S+Z +REVISION: ([a-f0-9]{40})$', log, re.M)
    if len(revisions) != 1:
        raise ValueError('Unable to verify source revision')
    return tag, revisions[0]


if __name__ == '__main__':
    tag, revision = recover(os.environ['BUILD_RUN'])
    with Path(os.environ['GITHUB_ENV']).open('a') as env:
        print(f'TAG={tag}\nREVISION={revision}', file=env)
