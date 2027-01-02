"""The documented command, `sh install.sh; . ~/.profile`, run in one sh process with the terminal's old PATH: node is found
after it, whether the Python installer returns 0 or 1. Fakes on temp folders only; nothing touches the real home or PATH."""
import os, subprocess, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brew_support import SCRIPT, SH, BrewSandbox, posix, sh_path  # noqa: E402

# python3: --version passes the check; otherwise each argument goes to a file, one per line, then exit STUB_RC.
ARGS_PY = ('#!/bin/sh\ncase $1 in --version) echo "Python 3.13.1"; exit 0;; esac\n'
           'for a in "$@"; do echo "$a"; done > "{args}"\nexit ${{STUB_RC:-0}}\n')
# mise: `which` and `current` report nothing ready, so `use` runs and puts a fake node in the shims folder.
MISE_NODE = ('#!/bin/sh\necho "mise $*" >> "$STUB_LOG"\ncase $* in which*|*current*) exit 1;; esac\n'
             'mkdir -p "$HOME/.local/share/mise/shims"\n'
             'printf "#!/bin/sh\\necho v26.0.0\\n" > "$HOME/.local/share/mise/shims/node"\n'
             'chmod +x "$HOME/.local/share/mise/shims/node"\n')


@unittest.skipUnless(SH and os.name != 'nt', "needs sh and a POSIX profile flow")
class DocumentedCommandEndToEnd(BrewSandbox):
    def documented_run(self, rc):
        self.present("git", "claude")
        args = self.tmp / "args.txt"
        self.put(self.stubs / "python3", ARGS_PY.format(args=sh_path(args)))
        self.put(self.stubs / "mise", MISE_NODE)
        os.symlink(SH, self.stubs / "sh")  # the documented command calls `sh` by name
        env = self.env(os_name="Linux", shell="/bin/bash", STUB_RC=str(rc))
        script = f'command -v node || echo MISSING\nsh "{posix(SCRIPT)}" --yes; . ~/.profile\ncommand -v node\n'
        r = subprocess.run([SH, "-c", script], env=env, capture_output=True, text=True, timeout=120, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        found = r.stdout.splitlines()
        self.assertEqual(found[0], "MISSING", r.stdout)
        self.assertTrue(found[-1].endswith("/.local/share/mise/shims/node"), r.stdout + r.stderr)
        passed = args.read_text().splitlines()
        self.assertEqual(passed[passed.index("--terminal-line") + 1], ". ~/.profile")

    def test_node_is_found_after_the_documented_command_when_the_installer_returns_0(self):
        self.documented_run(0)

    def test_node_is_found_after_the_documented_command_when_the_installer_returns_1(self):
        self.documented_run(1)


if __name__ == "__main__":
    unittest.main()
