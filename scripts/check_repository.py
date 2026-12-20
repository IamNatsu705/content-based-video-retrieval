"""Check publishable files and local Markdown file links without private data.

Includes tracked and non-ignored untracked files, excludes working-tree deletions.
Checks the working tree, not staged file contents. Requires Git. --history-ref
additionally checks historical filenames against current ignore rules, not contents.
External URLs and heading anchors are deliberately not fetched/validated.
"""

from __future__ import annotations

import argparse
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]+)\)")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
TEXT_SUFFIXES = {'.py', '.md', '.sql', '.json', '.js', '.css', '.html', '.svg', '.yml', '.yaml', '.txt'}
SENSITIVE_TEXT = {
    'private-key header': re.compile('-----BEGIN ' + r'(?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'AWS access-key shape': re.compile(r'AKIA[0-9A-Z]{16}'),
    'GitHub token shape': re.compile(r'gh[pousr]_[A-Za-z0-9]{30,}'),
    'absolute Windows user path': re.compile(r'[A-Za-z]:\\Users\\[^\\\s]+', re.IGNORECASE),
    'absolute Unix home path': re.compile('/' + r'home/[^/\s]+/'),
}


class HtmlTargets(HTMLParser):
    """Collect inline HTML links and images used in Markdown reports."""

    def __init__(self):
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag, attrs):
        attribute = {'a': 'href', 'img': 'src'}.get(tag)
        if attribute:
            self.targets.extend(value for key, value in attrs
                                if key == attribute and value)


def ignored_history_files(ref: str) -> set[str]:
    """Check filenames in a ref's ancestry without reading historical secrets."""
    result = subprocess.run(
        ['git', 'log', ref, '--format=', '--name-only', '-z', '--'],
        cwd=ROOT, check=True, stdout=subprocess.PIPE,
    )
    names = {name.strip('\n') for name in result.stdout.decode('utf-8').split('\0')
             if name.strip('\n')}
    if not names:
        return set()
    ignored = subprocess.run(
        ['git', 'check-ignore', '--no-index', '--stdin', '-z'], cwd=ROOT,
        input=('\0'.join(sorted(names)) + '\0').encode('utf-8'),
        stdout=subprocess.PIPE, check=False,
    )
    if ignored.returncode not in (0, 1):
        raise RuntimeError('git check-ignore failed')
    return {name for name in ignored.stdout.decode('utf-8').split('\0') if name}


def publication_files() -> set[str]:
    result = subprocess.run(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
        cwd=ROOT, check=True, stdout=subprocess.PIPE,
    )
    return {name for name in result.stdout.decode('utf-8').split('\0')
            if name and (ROOT / name).is_file()}


def local_targets(markdown: str):
    """Read inline links outside fenced code; optional link titles are ignored."""
    fence = None
    for number, line in enumerate(markdown.splitlines(), 1):
        marker = FENCE.match(line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is not None:
            continue
        targets = []
        for match in LINK.finditer(line):
            target = match.group(1).strip()
            if target.startswith('<'):
                target = target[1:].split('>', 1)[0]
            else:
                target = target.split(' ', 1)[0]
            targets.append(target)
        html = HtmlTargets()
        html.feed(line)
        targets.extend(html.targets)
        for target in targets:
            parts = urlsplit(target)
            if not parts.scheme and not parts.netloc and parts.path:
                yield number, unquote(parts.path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history-ref', metavar='REF',
                        help='Also detect historically committed files excluded by current ignore rules')
    args = parser.parse_args()
    files = publication_files()
    errors: list[str] = []
    if args.history_ref:
        for name in sorted(ignored_history_files(args.history_ref)):
            errors.append(f'{name}: present in history of {args.history_ref} despite current ignore rules')
    ignored = subprocess.run(
        ['git', 'check-ignore', '--no-index', '--stdin', '-z'], cwd=ROOT,
        input=('\0'.join(sorted(files)) + '\0').encode('utf-8'),
        stdout=subprocess.PIPE, check=False,
    )
    if ignored.returncode not in (0, 1):
        raise RuntimeError('git check-ignore failed')
    for name in ignored.stdout.decode('utf-8').split('\0'):
        if name:
            errors.append(f'{name}: tracked despite ignore rules; inspect before sharing')
    directories = {str(parent) for name in files for parent in PurePosixPath(name).parents}
    links = 0
    for name in sorted(files):
        path = ROOT / name
        if path.stat().st_size > 5 * 1024 * 1024:
            errors.append(f'{name}: file exceeds 5 MiB; keep large artifacts outside Git')
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            content = path.read_text(encoding='utf-8')
        except UnicodeDecodeError:
            errors.append(f'{name}: text is not valid UTF-8')
            continue
        for description, pattern in SENSITIVE_TEXT.items():
            if pattern.search(content):
                errors.append(f'{name}: contains {description}; inspect before sharing')
        if path.suffix.lower() != '.md':
            continue
        for number, target in local_targets(content):
            links += 1
            resolved = (ROOT / target.lstrip('/') if target.startswith('/')
                        else path.parent / target).resolve()
            try:
                relative = resolved.relative_to(ROOT).as_posix()
            except ValueError:
                errors.append(f'{name}:{number}: link escapes repository: {target}')
                continue
            if relative not in files and relative not in directories:
                errors.append(f'{name}:{number}: link is absent from shared files: {target}')
    for error in errors:
        print(f'ERROR {error}')
    print(f'Checked {len(files)} publishable files and {links} local Markdown links; '
          f'{len(errors)} error(s).')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
