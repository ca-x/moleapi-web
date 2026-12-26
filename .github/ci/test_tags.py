"""Contract for private release discovery, including annotated tags."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tags


class ReleaseRefs(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.sha = 'a' * 40
        self.output = Path(scratch.name) / 'out'
        (Path(scratch.name) / 'tags').write_text('\n'.join([
            f'{self.sha} refs/tags/v0.2.2',
            f'{"b" * 40} refs/tags/v0.3.0',
            f'{self.sha} refs/tags/v0.3.0^{{}}',
            f'{self.sha} refs/tags/v0.3.1-beta',
            f'{self.sha} refs/heads/v0.4.0',
            f'{self.sha} refs/tags/v0.03.1',
        ]))
        env = patch.dict(os.environ, RUNNER_TEMP=scratch.name, GITHUB_OUTPUT=str(self.output),
                         TAG='v0.3.0', EXPECTED=self.sha, MODE='publish', WATCH='no')
        env.start()
        self.addCleanup(env.stop)

    def test_annotated_tag_resolves_to_commit(self):
        tags.main()
        self.assertEqual(self.output.read_text(), f'revision={self.sha}\nversion=0.3.0\n')

    def test_only_new_immutable_stable_tags(self):
        for tag in ['v0.2.2', 'v0.3.1-beta', 'v0.4.0', 'v0.03.1', 'main', self.sha]:
            with self.subTest(tag=tag), patch.dict(os.environ, TAG=tag), self.assertRaises(SystemExit):
                tags.main()
        with patch.dict(os.environ, EXPECTED='c' * 40), self.assertRaises(SystemExit):
            tags.main()
        self.assertFalse(self.output.exists())

    def test_watcher_skips_unfinished_runs_and_existing_releases(self):
        for runs, refs, count in [('[]', '[]', 1),
                ('[{"workflow_runs":[{"display_title":"publish v0.3.0"}]}]', '[]', 0),
                ('[]', '[[{"name":"v0.3.0"}]]', 0)]:
            with patch.dict(os.environ, WATCH='yes'), patch.object(tags.subprocess, 'check_output', side_effect=[runs, refs]), patch.object(tags.subprocess, 'run') as dispatch:
                tags.main()
                self.assertEqual(dispatch.call_count, count)
                if count:
                    self.assertIn('tag=v0.3.0', dispatch.call_args.args[0])
                    self.assertIn('revision=' + self.sha, dispatch.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
