"""The SessionStart node notice (hooks/session-rules.py): shown on startup and resume for a terminal whose PATH lacks the
node that mise installed, silent in every other case. HOME, PATH, SHELL and the Solis folders are temp folders."""
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / 'hooks' / 'session-rules.py'
CORE = (ROOT / 'rules' / 'core.md').read_text(encoding='utf-8')
CHECK = 'Tell the user once, in plain words: '
NOTICE = CHECK + "Node is installed, but this terminal's PATH does not include it"
BASH = 'run `. ~/.profile` in the same terminal'
MARKER = 'ran'


@unittest.skipIf(os.name == 'nt', 'the Unix branch of the hook; Windows wording is unit-tested in test_installer_terminal.py')
class NodeNoticeHook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.home, self.solis, self.claude = self.t / 'home', self.t / 'solis', self.t / 'claude'
        self.empty, self.bin = self.t / 'empty', self.t / 'bin'
        for d in (self.home, self.solis, self.claude, self.empty, self.bin):
            d.mkdir()

    def node_shim(self, body='#!/bin/sh\n'):
        d = self.home / '.local' / 'share' / 'mise' / 'shims'
        d.mkdir(parents=True, exist_ok=True)
        (d / 'node').write_text(body, encoding='utf-8')
        (d / 'node').chmod(0o755)

    def block(self, name='.profile', text='# solis: mise shims\n'):
        (self.home / name).write_text(text, encoding='utf-8')

    def run_hook(self, source='startup', shell='/bin/bash', path=None):
        env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CODE_REMOTE', 'CLAUDE_ENV_FILE')}
        env.update({'HOME': str(self.home), 'SHELL': shell, 'PATH': path or str(self.empty),
                    'SOLIS_HOME': str(self.solis), 'CLAUDE_CONFIG_DIR': str(self.claude), 'SOLIS_BIN': str(self.bin),
                    'CLAUDE_PROJECT_DIR': str(self.solis / 'project'), 'SOLIS_NO_UPDATE_CHECK': '1'})
        proc = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({'source': source}).encode('utf-8'),
                              capture_output=True, timeout=60, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)['hookSpecificOutput']['additionalContext']

    def test_startup_and_resume_show_the_profile_line(self):
        self.node_shim()
        self.block()
        for source in ('startup', 'resume'):
            with self.subTest(source=source):
                text = self.run_hook(source)
                self.assertIn(NOTICE, text)
                self.assertIn(BASH, text)
                self.assertIn('close Claude, run', text)
                self.assertIn('start Claude again with `claude --continue`', text)
                self.assertEqual(text.count('Node is installed'), 1)

    def test_clear_and_compact_stay_silent(self):
        self.node_shim()
        self.block()
        for source in ('clear', 'compact'):
            with self.subTest(source=source):
                text = self.run_hook(source)
                self.assertNotIn('Node is installed', text)
                self.assertTrue(text.startswith(CORE))

    def test_fish_gets_the_fish_path_line(self):
        self.node_shim()
        self.block()
        text = self.run_hook('startup', shell='/usr/bin/fish')
        self.assertIn('run `fish_add_path ~/.local/share/mise/shims ~/.local/bin` in the same terminal', text)
        self.assertNotIn('. ~/', text)

    def test_zsh_reads_only_zprofile(self):
        self.node_shim()
        self.block()  # .profile has the block, zsh does not read it
        self.assertNotIn('Node is installed', self.run_hook('startup', shell='/bin/zsh'))
        self.block('.zprofile')
        self.assertIn('run `. ~/.zprofile` in the same terminal', self.run_hook('startup', shell='/bin/zsh'))

    def test_bash_uses_bash_profile_when_it_exists(self):
        self.node_shim()
        self.block('.bash_profile', '# mine\n# solis: mise shims\n')
        self.assertIn('run `. ~/.bash_profile` in the same terminal', self.run_hook('startup', shell='/bin/bash'))

    def test_old_legion_block_still_counts(self):
        self.node_shim()
        self.block(text='# legion: mise shims\n')
        self.assertIn(BASH, self.run_hook('startup'))

    def test_silent_when_node_is_already_on_path(self):
        self.node_shim()
        self.block()
        (self.empty / 'node').write_text('#!/bin/sh\n', encoding='utf-8')
        (self.empty / 'node').chmod(0o755)
        self.assertNotIn('Node is installed', self.run_hook('startup'))

    def test_silent_without_a_shim_or_without_the_block(self):
        self.block()
        self.assertNotIn('Node is installed', self.run_hook('startup'))  # no node in the shims folder
        self.node_shim()
        (self.home / '.profile').unlink()
        self.assertNotIn('Node is installed', self.run_hook('startup'))  # the profile lacks Solis's block
        self.block(text='# something else\n')
        self.assertNotIn('Node is installed', self.run_hook('startup'))

    def test_notice_never_starts_node(self):
        marker = self.t / MARKER
        self.node_shim(f'#!/bin/sh\ntouch "{marker}"\n')
        self.block()
        self.assertIn('Node is installed', self.run_hook('startup'))
        self.assertFalse(marker.exists())

    def test_unreadable_profile_keeps_the_rules_and_exits_0(self):
        self.node_shim()
        (self.home / '.profile').mkdir()  # a folder where the profile should be: cannot be read
        text = self.run_hook('startup')
        self.assertTrue(text.startswith(CORE))
        self.assertNotIn('Node is installed', text)

    def test_notice_keeps_the_identity_lines(self):
        (self.solis / 'profile.json').write_text(json.dumps({'agent_name': 'Ada', 'address': 'boss'}), encoding='utf-8')
        self.node_shim()
        self.block()
        text = self.run_hook('startup')
        self.assertIn('Your name is Ada. Call the user boss.', text)
        self.assertIn(NOTICE, text)


if __name__ == '__main__':
    unittest.main()
