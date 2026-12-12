"""Run the actual workflow shell with stubbed network, Git, clocks and publisher."""
from pathlib import Path
import subprocess
import textwrap
import unittest


source = Path('.github/workflows/catalog.yml').read_text()
fetch, commit = [textwrap.dedent(s.split('\n      - name:')[0])
                 for s in source.split('        run: |\n')[1:]]


class WorkflowTest(unittest.TestCase):
    def run_script(self, script, fail):
        stubs = """
        set -e
        SB_URL=fixture SB_KEY=fixture
        curl() { echo fetch; [[ "$fail" != curl ]]; }
        python3() { echo render; [[ "$fail" != render ]]; }
        sleep() { :; }
        git() {
          case "$1 $2" in
            'diff --cached') [[ "$fail" == unchanged ]];;
            'diff --quiet') [[ "$fail" != concurrent ]];;
            'push origin') echo push; [[ "$fail" == success ]];;
            *) return 0;;
          esac
        }
        """
        return subprocess.run(['bash','-c','fail=$1\n'+stubs+'\n'+script,'test',fail],
                              text=True, capture_output=True)

    def test_fail_closed(self):
        r = self.run_script(fetch, 'curl')
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn('render', r.stdout)
        self.assertNotEqual(self.run_script(fetch, 'render').returncode, 0)
        self.assertEqual(self.run_script(fetch, 'success').returncode, 0)

    def test_retry_limits(self):
        for condition, pushes, ok in [('success', 1, True), ('concurrent', 1, False),
                                      ('unchanged', 0, True), ('exhausted', 3, False)]:
            r = self.run_script(commit, condition)
            self.assertEqual(r.returncode == 0, ok)
            self.assertEqual(r.stdout.count('push'), pushes)
