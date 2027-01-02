"""install.ps1 --terminal-line: passed only when the starting Path lacks the shims folder or Claude's folder, never in
-DryRun. Same stubs as test_bootstrap_ps1.py, so nothing is installed or registered. Windows only."""
import json, os, sys, unittest

import test_bootstrap_ps1 as tbp
from ps1_support import TERM_LINE

SHIMS = r'%LOCALAPPDATA%\mise\shims'
CLAUDE = r'%USERPROFILE%\.local\bin'


@unittest.skipUnless(tbp.PS and os.name == 'nt', 'install.ps1 is the Windows installer')
class TerminalLinePs1(tbp.BootstrapPs1):
    # reuse the stub harness only: drop the inherited tests so they do not run twice
    locals().update({n: None for n in dir(tbp.BootstrapPs1) if n.startswith('test_')})

    def shims(self):
        return str(self.tmp / 'local' / 'mise' / 'shims')

    def claude_dir(self):
        return self.tmp / '.local' / 'bin'

    def test_folder_missing_from_starting_path_passes_the_line_when_nothing_added(self):
        r = self.copy_run([], ready=True, user=SHIMS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.installer_args(), '-m installer --terminal-line ' + TERM_LINE)

    def test_shims_added_to_user_path_with_shims_on_the_starting_path_pass_no_line(self):
        r = self.copy_run([], ready=True, user='', entry=self.shims())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.installer_args(), '-m installer --path-added ' + SHIMS)

    def test_mise_tools_installed_with_shims_on_the_starting_path_pass_no_line(self):
        r = self.copy_run([], ready=False, user=SHIMS, entry=self.shims())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.installer_args(), '-m installer --installed mise_tools=yes')

    def test_shims_entry_with_quotes_or_trailing_backslash_counts_as_present(self):
        for entry in ('"' + self.shims() + '"', self.shims() + '\\'):
            with self.subTest(entry=entry):
                r = self.copy_run([], ready=True, user=SHIMS, entry=entry)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.installer_args(), '-m installer')

    def test_claude_folder_missing_from_starting_path_passes_the_line(self):
        self.claude_dir().mkdir(parents=True)
        (self.claude_dir() / 'claude.exe').write_bytes(b'')
        r = self.copy_run([], ready=True, user=SHIMS, entry=self.shims())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.installer_args(), '-m installer --path-added ' + CLAUDE + ' --terminal-line ' + TERM_LINE)

    def test_claude_added_with_its_folder_on_the_starting_path_passes_no_line(self):
        self.claude_dir().mkdir(parents=True)
        (self.claude_dir() / 'claude.exe').write_bytes(b'')
        entry = self.shims() + ';"' + str(self.claude_dir()) + '"'
        r = self.copy_run([], ready=True, user=SHIMS, entry=entry)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.installer_args(), '-m installer --path-added ' + CLAUDE)

    def test_dry_run_never_passes_the_terminal_line(self):
        r = self.copy_run(['-DryRun'], ready=False, user='')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn('terminal-line', r.stdout)
        self.assertEqual(self.installer_args(), '')  # the Python installer never ran

    def test_real_python_receives_the_line_unchanged(self):
        """A real python gets the line as one argument, through PowerShell 5.1 and the copy of install.ps1."""
        run = self.tmp / 'run'
        (run / 'installer').mkdir(parents=True)
        (run / 'installer' / '__init__.py').write_text('', encoding='ascii')
        argv = self.tmp / 'argv.json'
        (run / 'installer' / '__main__.py').write_text(
            "import json, sys\nopen(r'%s', 'w').write(json.dumps(sys.argv[1:]))\n" % argv, encoding='ascii')
        stubs = tbp.STUBS.format(ready='$true', user='', py=sys.executable, log=str(self.tmp / 'mise.log'))
        copy = run / 'install.ps1'
        copy.write_bytes(tbp.SCRIPT.read_bytes().replace(tbp.MARKER, stubs.encode('ascii') + b'\n' + tbp.MARKER))
        env = {'USERPROFILE': str(self.tmp), 'LOCALAPPDATA': str(self.tmp / 'local'), 'SOLIS_FAKE_MISSING': 'none',
               **self.isolated()}
        r = tbp.ps(['-File', str(copy)], env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = json.loads(argv.read_text(encoding='utf-8'))
        self.assertEqual(got[-2:], ['--terminal-line', TERM_LINE])


if __name__ == '__main__':
    unittest.main()
