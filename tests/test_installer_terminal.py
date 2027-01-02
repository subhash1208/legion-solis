"""The installer's closing with --terminal-line: the block and its wording, when it is not shown, and the helpers in
installer/terminal.py. Temp folders only; os is faked on the terminal module, never globally."""
import io, ntpath, os, posixpath, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from ps1_support import TERM_LINE  # noqa: E402
from test_installer_core import fake, run_main  # noqa: E402
from installer import main, terminal  # noqa: E402
from installer.steps import Status  # noqa: E402

RULE = '=' * 60
FISH = 'fish_add_path ~/.local/share/mise/shims ~/.local/bin'
CLOSING = 'Next: open a new terminal window, type claude and press Enter. Sign in if it asks, then say hi.'
UNIX_BLOCK = '\n'.join([
    RULE, "One more step: this terminal can't find all the new tools yet.", '', 'Run this line here:', '',
    '    . ~/.zprofile', '', 'If your install command ended with "; . ~/.zprofile", it runs by itself now.', '',
    'Then type claude and press Enter. Sign in if it asks, then say hi.',
    "If a new terminal window can't find them either, run the line there too.", RULE])
WIN_BLOCK = '\n'.join([
    RULE, "One more step: this terminal can't find all the new tools yet.", '',
    'In PowerShell, run this line here (in Command Prompt, open a new window instead):', '',
    f'    {TERM_LINE}', '', 'Then type claude and press Enter. Sign in if it asks, then say hi.',
    "New terminal windows don't need the line.", RULE])
WINDOWS = SimpleNamespace(name='nt', path=posixpath)
POSIX = SimpleNamespace(name='posix', path=posixpath)  # the module's os, faked: posixpath on every OS, so tests agree


class ClosingBlockTest(unittest.TestCase):
    def test_closing_block_for_a_profile_line_is_exact(self):
        with mock.patch.object(terminal, 'os', POSIX):
            self.assertEqual(terminal.closing('. ~/.zprofile'), UNIX_BLOCK)

    def test_fish_block_has_no_runs_by_itself_sentence_and_the_once_sentence(self):
        with mock.patch.object(terminal, 'os', POSIX):
            text = terminal.closing(FISH)
        self.assertIn(f'    {FISH}\n', text)
        self.assertNotIn('runs by itself', text)
        self.assertNotIn("New terminal windows don't need the line.", text)
        self.assertIn('You only need to do this once: new terminal windows then find them too.', text)
        self.assertEqual(text.splitlines()[-1], RULE)

    def test_profile_line_block_has_the_runs_by_itself_and_new_window_sentences(self):
        with mock.patch.object(terminal, 'os', POSIX):
            text = terminal.closing('. ~/.profile')
        self.assertIn('runs by itself now.', text)
        self.assertIn("If a new terminal window can't find them either, run the line there too.", text)
        self.assertNotIn('You only need to do this once', text)

    def test_windows_block_uses_powershell_wording_and_no_sentence_after(self):
        with mock.patch.object(terminal, 'os', WINDOWS):
            text = terminal.closing(TERM_LINE)
        self.assertEqual(text, WIN_BLOCK)
        self.assertNotIn('runs by itself', text)
        self.assertNotIn('Run this line here:', text)


class MainClosingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patch = mock.patch.object(terminal, 'os', POSIX)  # the Unix wording, on every OS; Windows tests nest their own
        patch.start()
        self.addCleanup(patch.stop)

    def env(self, **extra):
        e = {'SOLIS_HOME': str(self.home / 'solis'), 'CLAUDE_CONFIG_DIR': str(self.home / 'claude'),
             'SOLIS_BIN': str(self.home / 'bin')}
        return {**e, **extra}

    def run_with(self, argv, status=Status.DONE, mandatory=True, env=None):
        return run_main([fake('a', status, mandatory=mandatory)], argv, env=env or self.env())

    def test_inside_claude_the_closing_stays_even_with_the_line(self):
        for marker in ('CLAUDECODE', 'CLAUDE_CODE_CHILD_SESSION'):
            with self.subTest(marker=marker):
                code, out = self.run_with(['--terminal-line', '. ~/.zprofile'], env=self.env(**{marker: '1'}))
                self.assertEqual(code, 0)
                self.assertTrue(out.rstrip().endswith(CLOSING), out)
                self.assertNotIn('One more step', out)

    def test_line_makes_the_last_message_the_block(self):
        code, out = self.run_with(['--terminal-line', '. ~/.zprofile'])
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith(UNIX_BLOCK), out)
        self.assertNotIn(CLOSING, out)

    def test_no_line_keeps_the_closing_unchanged(self):
        code, out = self.run_with([])
        self.assertEqual(code, 0)
        self.assertTrue(out.rstrip().endswith(CLOSING), out)
        self.assertNotIn('One more step', out)

    def test_dry_run_and_cloud_show_neither_closing_nor_block(self):
        for argv in (['--dry-run'], ['--cloud']):
            with self.subTest(argv=argv):
                code, out = self.run_with(['--terminal-line', '. ~/.zprofile', *argv])
                self.assertEqual(code, 0)
                self.assertNotIn('One more step', out)
                self.assertNotIn(CLOSING, out)

    def test_failed_install_shows_no_block_and_no_closing(self):
        code, out = self.run_with(['--terminal-line', '. ~/.zprofile'], status=Status.FAILED)
        self.assertEqual(code, 1)
        self.assertNotIn('One more step', out)
        self.assertNotIn(CLOSING, out)

    def test_windows_closing_uses_powershell_wording_through_main(self):
        with mock.patch.object(terminal, 'os', WINDOWS):
            code, out = self.run_with(['--terminal-line', TERM_LINE])
        self.assertEqual(code, 0)
        self.assertIn('In PowerShell, run this line here (in Command Prompt, open a new window instead):', out)
        self.assertIn(f'    {TERM_LINE}', out)
        self.assertNotIn('runs by itself', out)
        self.assertNotIn(CLOSING, out)

    def test_parse_reads_the_line_and_defaults_to_none(self):
        self.assertEqual(main.parse(['--terminal-line', '. ~/.profile']).terminal_line, '. ~/.profile')
        self.assertIsNone(main.parse([]).terminal_line)

    def test_help_does_not_mention_the_terminal_line(self):
        buf = io.StringIO()
        with redirect_stdout(buf), self.assertRaises(SystemExit):
            main.parse(['--help'])
        self.assertNotIn('--terminal-line', buf.getvalue())


class LineForShellTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_line_per_shell(self):
        cases = (('/bin/zsh', '. ~/.zprofile'), ('/bin/bash', '. ~/.profile'), ('/bin/sh', '. ~/.profile'),
                 ('/usr/bin/tcsh', '. ~/.profile'), (None, '. ~/.profile'), ('/usr/bin/fish', FISH))
        for shell, want in cases:
            with self.subTest(shell=shell):
                self.assertEqual(terminal.terminal_line(shell, self.home), want)

    def test_bash_uses_bash_profile_only_when_it_exists(self):
        (self.home / '.bash_profile').write_text('# mine\n', encoding='utf-8')
        self.assertEqual(terminal.terminal_line('/bin/bash', self.home), '. ~/.bash_profile')
        self.assertEqual(terminal.profile_file('/bin/bash', self.home), self.home / '.bash_profile')

    def test_has_block_needs_a_start_line_and_takes_the_old_mark(self):
        prof = self.home / 'p'
        for text, want in (('# solis: mise shims\n', True), ('  # legion: mise shims  \n', True),
                           ('# solis: end mise shims\n', False), ('echo "# solis: mise shims"\n', False), ('', False)):
            with self.subTest(text=text):
                prof.write_text(text, encoding='utf-8')
                self.assertIs(terminal.has_block(prof), want)

    def test_has_block_on_a_missing_or_unreadable_file_is_false(self):
        self.assertFalse(terminal.has_block(self.home / 'missing'))
        self.assertFalse(terminal.has_block(self.home))  # a folder cannot be read as a file


class DocsTest(unittest.TestCase):
    def test_macos_and_linux_commands_end_with_the_profile_line(self):
        for name in ('README.md', 'docs/install.md'):
            with self.subTest(name=name):
                text = (ROOT / name).read_text(encoding='utf-8')
                self.assertIn('sh install.sh; . ~/.zprofile', text)
                self.assertIn('sh install.sh; . ~/.profile', text)

    def test_install_doc_says_the_installer_shows_the_box(self):
        text = (ROOT / 'docs' / 'install.md').read_text(encoding='utf-8')
        self.assertIn('box', text)
        self.assertIn('cannot find all the new tools yet', text)


class NodeNoticeTest(unittest.TestCase):
    BASH_TEXT = 'run `. ~/.profile` in the same terminal'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.empty, self.local = Path(tmp.name) / 'home', Path(tmp.name) / 'empty', Path(tmp.name) / 'local'
        for d in (self.home, self.empty):
            d.mkdir()
        patch = mock.patch.object(terminal, 'os', POSIX)  # Unix rules on every OS; the Windows tests nest their own
        patch.start()
        self.addCleanup(patch.stop)

    def env(self, shell='/bin/bash', **extra):
        return {'HOME': str(self.home), 'SHELL': shell, 'PATH': str(self.empty), **extra}

    def shim(self, name='node'):
        d = self.home / '.local' / 'share' / 'mise' / 'shims'
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text('#!/bin/sh\n', encoding='utf-8')

    def block(self, name='.profile', text='# solis: mise shims\n'):
        (self.home / name).write_text(text, encoding='utf-8')

    def test_bash_with_the_block_and_a_shim_gives_the_profile_line(self):
        self.shim()
        self.block()
        text = terminal.node_notice(self.env())
        self.assertIn("Node is installed, but this terminal's PATH does not include it", text)
        self.assertIn('fail with "node: not found".', text)
        self.assertIn(self.BASH_TEXT, text)
        self.assertIn('`claude --continue`', text)
        self.assertIn('close that fully and open it again; if that does not help, log out and in once.', text)

    def test_old_legion_block_counts(self):
        self.shim()
        self.block(text='# legion: mise shims\n')
        self.assertIn(self.BASH_TEXT, terminal.node_notice(self.env()))

    def test_zsh_reads_only_zprofile(self):
        self.shim()
        self.block()  # .profile has it, zsh does not read it
        self.assertIsNone(terminal.node_notice(self.env('/bin/zsh')))
        self.block('.zprofile')
        self.assertIn('run `. ~/.zprofile` in the same terminal', terminal.node_notice(self.env('/bin/zsh')))

    def test_bash_with_bash_profile_reads_that_file(self):
        self.shim()
        self.block('.bash_profile')
        self.assertIn('run `. ~/.bash_profile` in the same terminal', terminal.node_notice(self.env()))

    def test_fish_gets_the_fish_line(self):
        self.shim()
        self.block()
        self.assertIn('run `fish_add_path ~/.local/share/mise/shims ~/.local/bin` in the same terminal',
                      terminal.node_notice(self.env('/usr/bin/fish')))

    def test_silent_without_shim_block_or_when_node_is_on_path(self):
        self.block()
        self.assertIsNone(terminal.node_notice(self.env()))  # no node file
        self.shim()
        (self.home / '.profile').unlink()
        self.assertIsNone(terminal.node_notice(self.env()))  # no block
        self.block()
        node = self.empty / ('node.exe' if os.name == 'nt' else 'node')  # Windows finds only PATHEXT names
        node.write_text('#!/bin/sh\n', encoding='utf-8')
        node.chmod(0o755)
        self.assertIsNone(terminal.node_notice(self.env()))  # node is found, so nothing to say

    def win_shims(self):
        os.makedirs(self.local / 'mise' / 'shims', exist_ok=True)
        return self.local / 'mise' / 'shims'

    def test_windows_shim_in_user_path_gives_the_new_window_fix(self):
        (self.win_shims() / 'node.cmd').write_text('@echo off\n', encoding='utf-8')
        with mock.patch.object(terminal, 'os', WINDOWS), \
                mock.patch.object(terminal, 'user_path_entries', return_value=[str(self.win_shims())]):
            text = terminal.node_notice(self.env(LOCALAPPDATA=str(self.local)))
        self.assertIn('close Claude, open a new terminal window, and start Claude again with `claude --continue`', text)
        self.assertNotIn('in the same terminal', text)

    def test_windows_silent_without_a_shim_or_when_node_is_found(self):
        with mock.patch.object(terminal, 'os', WINDOWS), \
                mock.patch.object(terminal, 'user_path_entries', return_value=[str(self.local / 'mise' / 'shims')]):
            self.assertIsNone(terminal.node_notice(self.env(LOCALAPPDATA=str(self.local))))  # no shim folder
            self.win_shims()
            self.assertIsNone(terminal.node_notice(self.env(LOCALAPPDATA=str(self.local))))  # folder but no node
            (self.local / 'mise' / 'shims' / 'node.exe').write_text('', encoding='utf-8')
            self.assertIsNotNone(terminal.node_notice(self.env(LOCALAPPDATA=str(self.local))))
            self.assertIsNone(terminal.node_notice(self.env(LOCALAPPDATA='')))  # no LOCALAPPDATA at all

    def test_windows_silent_when_the_shims_folder_is_not_in_the_user_path(self):
        (self.win_shims() / 'node.exe').write_text('', encoding='utf-8')
        for entries in ([], [r'C:\Other']):
            with self.subTest(entries=entries), mock.patch.object(terminal, 'os', WINDOWS), \
                    mock.patch.object(terminal, 'user_path_entries', return_value=entries):
                self.assertIsNone(terminal.node_notice(self.env(LOCALAPPDATA=str(self.local))))

    def test_windows_entry_matches_with_quotes_trailing_slash_or_case(self):
        shims = str(self.win_shims())
        for entry in ('"' + shims + '"', shims + '\\', shims.upper(), '  ' + shims + ' '):
            with self.subTest(entry=entry):
                self.assertEqual(terminal.entry_key(entry), terminal.entry_key(shims))
                self.assertNotEqual(terminal.entry_key(entry + 'x'), terminal.entry_key(shims))

    def test_registry_entry_with_a_variable_matches_under_ntpath_rules(self):
        with mock.patch.dict(os.environ, {'LOCALAPPDATA': str(self.local)}), \
                mock.patch.object(terminal, 'os', SimpleNamespace(name='nt', path=ntpath)):
            want = terminal.entry_key(ntpath.join(str(self.local), 'mise', 'shims'))
            self.assertEqual(terminal.entry_key(r'%LOCALAPPDATA%\mise\shims'), want)

    def test_unreadable_user_path_means_no_notice(self):
        with mock.patch.dict(sys.modules, {'winreg': None}):  # import fails: the registry cannot be read
            self.assertEqual(terminal.user_path_entries(), [])
        (self.win_shims() / 'node.exe').write_text('', encoding='utf-8')
        with mock.patch.object(terminal, 'os', WINDOWS), mock.patch.object(terminal, 'user_path_entries', return_value=[]):
            self.assertIsNone(terminal.node_notice(self.env(LOCALAPPDATA=str(self.local))))


if __name__ == '__main__':
    unittest.main()
