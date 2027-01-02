"""install.sh's terminal line: which shell gets which line, and when the line is passed to the installer at all.
Fake commands on temp folders only (brew_support.py): nothing touches the real home or PATH."""
import re, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from brew_support import SH, BrewSandbox, sh_path  # noqa: E402

FISH = "fish_add_path ~/.local/share/mise/shims ~/.local/bin"


@unittest.skipUnless(SH, "needs sh")
class TerminalLineRules(BrewSandbox):
    def handover(self, log):
        """The one line that started the Python installer."""
        lines = [l for l in log if l.startswith("python3 -m installer")]
        self.assertEqual(len(lines), 1, log)
        return lines[0]

    def terminal_value(self, log):
        """What --terminal-line carries, or None when the installer was not given one."""
        line = self.handover(log)
        m = re.search(r"--terminal-line (.*?)(?= --|$)", line)
        return m.group(1) if m else None

    def shims(self):
        return f"{sh_path(self.home)}/.local/share/mise/shims"

    def bin_folder(self):
        return f"{sh_path(self.home)}/.local/bin"

    def test_zsh_on_linux_gets_the_zprofile_line(self):
        self.present("python3", "claude", "git", "mise")
        rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/bin/zsh")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.terminal_value(log), ". ~/.zprofile")

    def test_bash_on_linux_gets_the_profile_line(self):
        self.present("python3", "claude", "git", "mise")
        rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/bin/bash")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.terminal_value(log), ". ~/.profile")

    def test_bash_with_a_bash_profile_gets_that_file(self):
        self.present("python3", "claude", "git", "mise")
        (self.home / ".bash_profile").write_text("# mine\n")
        rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/bin/bash")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.terminal_value(log), ". ~/.bash_profile")

    def test_macos_zsh_gets_the_zprofile_line(self):
        self.present("python3", "claude", "git", "mise")
        self.apple_tools_present()
        rc, out, log = self.run_sh("--yes", shell="/bin/zsh")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.terminal_value(log), ". ~/.zprofile")

    def test_fish_on_linux_gets_the_fish_line_and_the_script_prints_nothing_about_it(self):
        self.present("python3", "claude", "git", "mise")
        rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/usr/bin/fish")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.terminal_value(log), FISH)
        self.assertNotIn("fish_add_path", out)
        self.assertNotIn("Fish does not read", out)

    def test_start_path_with_both_folders_passes_no_line(self):
        for shell in ("/bin/zsh", "/usr/bin/fish"):
            with self.subTest(shell=shell):
                self.reset()
                self.present("python3", "claude", "git", "mise")
                path = f"{self.shims()}:{self.bin_folder()}:{sh_path(self.stubs)}"
                rc, out, log = self.run_sh("--yes", os_name="Linux", shell=shell, PATH=path)
                self.assertEqual(rc, 0, out)
                self.assertNotIn("--terminal-line", self.handover(log))

    def test_start_path_missing_only_one_folder_passes_the_line(self):
        cases = ((f"{self.shims()}:{sh_path(self.stubs)}", "only the shims folder"),
                 (f"{self.bin_folder()}:{sh_path(self.stubs)}", "only the .local/bin folder"))
        for path, why in cases:
            with self.subTest(why=why):
                self.reset()
                self.present("python3", "claude", "git", "mise")
                rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/bin/bash", PATH=path)
                self.assertEqual(rc, 0, out)
                self.assertEqual(self.terminal_value(log), ". ~/.profile")

    def test_folder_counts_only_as_a_whole_entry(self):
        self.present("python3", "claude", "git", "mise")
        home = sh_path(self.home)
        path = f"{home}/.local/share/mise/shims2:{home}/.local/binx:{sh_path(self.stubs)}"
        rc, out, log = self.run_sh("--yes", os_name="Linux", shell="/bin/bash", PATH=path)
        self.assertEqual(self.terminal_value(log), ". ~/.profile")

    def test_dry_run_passes_no_line_and_prints_none(self):
        for shell in ("/bin/zsh", "/usr/bin/fish"):
            with self.subTest(shell=shell):
                self.reset()
                self.present("python3", "claude", "git", "mise")
                rc, out, log = self.run_sh("--dry-run", os_name="Linux", shell=shell)
                self.assertEqual(rc, 0, out)
                self.assertNotIn("--terminal-line", self.handover(log))
                self.assertNotIn("fish_add_path", out)
                self.assertNotIn(". ~/", out)

    def test_cloud_passes_no_line_for_zsh_or_fish(self):
        for shell in ("/bin/zsh", "/usr/bin/fish"):
            with self.subTest(shell=shell):
                self.reset()
                self.present("python3")
                rc, out, log = self.run_sh("--cloud", os_name="Linux", shell=shell)
                self.assertEqual(rc, 0, out)
                self.assertEqual(log, ["python3 -m installer --cloud"])


if __name__ == "__main__":
    unittest.main()
