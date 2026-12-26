"""Resolve only immutable MoleAPI release refs. Never check out a supplied branch or raw SHA."""
import json
import os
import re
import subprocess
from pathlib import Path

PATTERN = re.compile(r'v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', re.ASCII)
FLOOR = (0, 2, 2)  # last release built in the source repository


def resolve(lines):
    tags = {}
    for line in lines:
        sha, ref = line.split()
        tag = ref.removeprefix('refs/tags/').removesuffix('^{}')
        if ref.startswith('refs/tags/') and PATTERN.fullmatch(tag) and re.fullmatch('[0-9a-f]{40}', sha):
            if ref.endswith('^{}') or tag not in tags:
                tags[tag] = sha
    return tags


def version(tag):
    return tuple(map(int, PATTERN.fullmatch(tag).groups()))


def main():
    tags = resolve((Path(os.environ['RUNNER_TEMP']) / 'tags').read_text().splitlines())
    if os.environ.get('WATCH') == 'yes':
        # Include failed runs: recovery is explicit, not an endless scheduled rebuild.
        runs = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
            'repos/ca-x/moleapi-web/actions/workflows/build.yml/runs?event=workflow_dispatch&per_page=100']))
        seen = {r['display_title'] for page in runs for r in page['workflow_runs']}
        # Actions history expires. Release tags persist.
        refs = json.loads(subprocess.check_output(['gh', 'api', '--paginate', '--slurp',
            'repos/ca-x/moleapi-web/tags?per_page=100']))
        for page in refs:
            for ref in page:
                name = ref['name']
                seen.add(f'publish {name}')
        for tag in sorted(tags, key=version):
            if version(tag) > FLOOR and f'publish {tag}' not in seen:
                subprocess.run(['gh', 'workflow', 'run', 'build.yml', '--repo', 'ca-x/moleapi-web',
                    '--ref', 'main', '-f', f'tag={tag}', '-f', 'mode=publish', '-f', f'revision={tags[tag]}'],check=True)
        return
    tag = os.environ['TAG']
    if tag not in tags or (os.getenv('EXPECTED') and tags[tag] != os.environ['EXPECTED']):
        raise SystemExit('Unknown tag or changed source revision')
    if os.environ['MODE'] == 'publish' and version(tag) <= FLOOR:
        raise SystemExit('Historical tags are check-only')
    number = tag[1:]
    with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
        print(f'revision={tags[tag]}\nversion={number}',file=out)


if __name__ == '__main__':
    main()
