"""The one line that makes a terminal find the tools the installer added, the closing block that shows it, and the session notice for a terminal that still lacks them."""
from __future__ import annotations
import os, shutil
from pathlib import Path
from typing import Mapping

from .uninstall_local import MARKS

FISH_LINE = 'fish_add_path ~/.local/share/mise/shims ~/.local/bin'  # the install.sh line may also name Homebrew's git folder
RULE = '=' * 60


def profile_file(shell: str | None, home: Path) -> Path:
    """The shell profile install.sh writes the shims block to."""
    if (shell or '').endswith('/zsh'): return home / '.zprofile'
    if (shell or '').endswith('/bash') and (home / '.bash_profile').is_file(): return home / '.bash_profile'
    return home / '.profile'


def terminal_line(shell: str | None, home: Path) -> str:
    """The line to run in this terminal: the fish PATH line for fish, else `. ~/<profile>`."""
    if (shell or '').endswith('/fish'): return FISH_LINE
    return f'. ~/{profile_file(shell, home).name}'


def has_block(profile: Path) -> bool:
    try: text = profile.read_text(encoding='utf-8', errors='replace')
    except OSError: return False
    return any(line.strip() == mark for line in text.splitlines() for mark, _ in MARKS)


def closing(line: str) -> str:
    """The last message when this terminal still lacks the tools: one line to run in it."""
    win = os.name == 'nt'
    intro = ('In PowerShell, run this line here (in Command Prompt, open a new window instead):' if win
             else 'Run this line here:')
    fish = line.startswith('fish_add_path')
    out = [RULE, "One more step: this terminal can't find all the new tools yet.", '', intro, '', f'    {line}']
    if not win and not fish:
        out += ['', f'If your install command ended with "; {line}", it runs by itself now.']
    out += ['', 'Then type claude and press Enter. Sign in if it asks, then say hi.']
    if fish: out.append('You only need to do this once: new terminal windows then find them too.')
    elif win: out.append("New terminal windows don't need the line.")
    else: out.append("If a new terminal window can't find them either, run the line there too.")
    out.append(RULE)
    return '\n'.join(out)


def user_path_entries() -> list[str]:
    """The user's Path entries as the registry holds them; empty when they cannot be read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
            value, _ = winreg.QueryValueEx(key, 'Path')
    except (ImportError, OSError, ValueError):
        return []
    return str(value).split(';')


def entry_key(entry: str) -> str:
    """A Path entry as a comparable folder: variables filled in, no quotes, no trailing slash, any case."""
    return os.path.expandvars(entry).strip().strip('"').rstrip('\\').lower()


def node_notice(env: Mapping[str, str]) -> str | None:
    """The session line when node is missing from PATH but mise's shims folder holds it, else None."""
    if shutil.which('node', path=env.get('PATH')): return None
    if os.name == 'nt':
        local = env.get('LOCALAPPDATA')
        shims = Path(local) / 'mise' / 'shims' if local else None
        if shims is None or not any((shims / name).is_file() for name in ('node.exe', 'node.cmd')): return None
        if entry_key(str(shims)) not in {entry_key(p) for p in user_path_entries()}: return None
        step = 'open a new terminal window'
        last = 'If Claude runs in an app or an editor, close that fully and open it again.'
    else:
        home = Path(env.get('HOME') or Path.home())
        if not (home / '.local' / 'share' / 'mise' / 'shims' / 'node').is_file(): return None
        if not has_block(profile_file(env.get('SHELL'), home)): return None
        step = f'run `{terminal_line(env.get("SHELL"), home)}` in the same terminal'
        last = ('If Claude runs in an app or an editor, close that fully and open it again; '
                'if that does not help, log out and in once.')
    return ('Node is installed, but this terminal\'s PATH does not include it, so some helper plugins fail with '
            f'"node: not found". To fix it: close Claude, {step}, and start Claude again with '
            f'`claude --continue` to keep this chat. {last}')
