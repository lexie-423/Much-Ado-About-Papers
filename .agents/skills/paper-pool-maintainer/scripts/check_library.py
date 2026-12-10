#!/usr/bin/env python3
"""Read-only checks for the paper-pool Markdown library. Python 3.9+, stdlib only."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import unquote, urlsplit


LINK = re.compile(r'\[([^\]\n]*)\]\(((?:[^()\n]|\([^()\n]*\))*)\)')
SEPARATOR = re.compile(r'^:?-{3,}:?$')
EMPTY = {'', '—', '-', '待填', '未获取', '未收录'}
LIBRARY_DIRS = ('papers/', 'clusters/', 'Much-Ado-About-Something/')


def inline_links(text):
    for match in LINK.finditer(text):
        raw = match.group(2).strip()
        if raw.startswith('<'):
            target = raw[1:raw.find('>')] if '>' in raw else raw
        else:
            target = re.split(r'\s+["\']', raw, maxsplit=1)[0]
        yield match.group(1), target


def visible_lines(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r'^\s*(`{3,}|~{3,})', line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token[0]
            elif token[0] == fence:
                fence = None
            yield number, ''
        else:
            yield number, line if fence is None else ''


def split_row(line):
    return [c.strip() for c in re.split(r'(?<!\\)\|', line.strip().strip('|'))]


def repository_from_remote(root):
    try:
        result = subprocess.run(['git', '-C', str(root), 'remote', 'get-url', 'origin'],
                                capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    remote = result.stdout.strip()
    if re.match(r'^[^/@]+@[^:]+:', remote):
        path = remote.split(':', 1)[1]
    else:
        path = urlsplit(remote).path.lstrip('/')
    path = path.removesuffix('.git').rstrip('/')
    return path if re.fullmatch(r'[^/\s]+/[^/\s]+', path) else None


class Checker:
    def __init__(self, root, inventory, repo, allow_link_only):
        self.root = root
        self.repo = repo
        self.allow_link_only = allow_link_only
        self.errors = []
        self.warnings = []
        self.inventory = inventory
        self.known = set(inventory) if inventory is not None else {
            p.relative_to(root).as_posix() for p in root.rglob('*')
            if p.is_file() and '.git' not in p.relative_to(root).parts
        }
        self.titles = set()
        self.pdf_reads = 0
        self.pdf_checks_skipped = 0

    def error(self, where, message):
        self.errors.append(f'{where}: {message}')

    def warn(self, where, message):
        self.warnings.append(f'{where}: {message}')

    def local_target(self, source, target):
        uri = urlsplit(target)
        if uri.scheme or uri.netloc or not uri.path:
            return None
        path = (self.root / PurePosixPath(source).parent / unquote(uri.path)).resolve()
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return False

    def exists(self, rel):
        return (self.root / rel).exists() or rel in self.known or any(
            p.startswith(rel.rstrip('/') + '/') for p in self.known)

    def check_link(self, source, line_number, label, target):
        where = f'{source}:{line_number}'
        try:
            uri = urlsplit(target)
            rel = self.local_target(source, target)
        except ValueError:
            self.error(where, f'Invalid link: {target}')
            return
        if rel is False:
            self.error(where, f'Local link escapes repository: {target}')
        elif rel is not None and not self.exists(rel):
            self.error(where, f'Missing local target: {target}')
        if (self.repo and uri.netloc.lower() == 'github.com'
                and re.search(r'讨论|评论|discussion|comments?', label, re.I)):
            bits = uri.path.strip('/').split('/')
            if len(bits) >= 3 and bits[2] in {'issues', 'discussions'}:
                linked_repo = '/'.join(bits[:2])
                if linked_repo.casefold() != self.repo.casefold() and not re.search(r'上游|upstream', label, re.I):
                    self.error(where, f'Comment link points to {linked_repo}, expected {self.repo}; '
                               'create/verify the fork discussion or explicitly label it as upstream')
        if uri.path.lower().endswith('.pdf') and uri.fragment.startswith('page='):
            if not re.fullmatch(r'page=[1-9][0-9]*', uri.fragment):
                self.error(where, f'Invalid PDF page fragment: {target}')

    def check_tables(self, source, lines):
        if PurePosixPath(source).name == 'TEMPLATE.md':
            return
        i = 0
        while i + 1 < len(lines):
            n, line = lines[i]
            if not line.lstrip().startswith('|') or not lines[i + 1][1].lstrip().startswith('|'):
                i += 1
                continue
            headers, separator = split_row(line), split_row(lines[i + 1][1])
            if not separator or not all(SEPARATOR.fullmatch(c) for c in separator):
                i += 1
                continue
            if len(headers) != len(separator):
                self.error(f'{source}:{n}', 'Header and separator have different column counts')
            is_paper = 'PDF' in headers
            if is_paper:
                for field in ['年份', '附录']:
                    if field not in headers:
                        self.error(f'{source}:{n}', f'Missing paper column: {field}')
                if not any(h in headers for h in ['期刊', '期刊 / 会议']):
                    self.error(f'{source}:{n}', 'Missing journal/conference column')
            i += 2
            while i < len(lines) and lines[i][1].lstrip().startswith('|'):
                row_n, row = lines[i]
                cells = split_row(row)
                where = f'{source}:{row_n}'
                if len(cells) != len(headers):
                    self.error(where, f'Expected {len(headers)} columns, got {len(cells)}')
                elif is_paper:
                    record = dict(zip(headers, cells))
                    title = next((record[h] for h in ['文献 / 链接', '文献', '文章', '文献链接'] if h in record), '')
                    if title in EMPTY:
                        self.error(where, 'Missing paper title')
                    else:
                        names = list(inline_links(title))
                        plain = names[0][0] if names else title
                        self.titles.add(re.sub(r'\s+', ' ', plain).casefold())
                    if record.get('年份') in EMPTY:
                        self.warn(where, 'Year is unknown; verify the source rather than infer it from file dates')
                    venue = record.get('期刊', record.get('期刊 / 会议', ''))
                    if venue in EMPTY:
                        self.warn(where, 'Journal/conference or manuscript status is missing')
                    pdf_links = [(label, target) for label, target in inline_links(record['PDF'])
                                 if urlsplit(target).path.lower().endswith('.pdf')]
                    has_local_pdf = any(self.local_target(source, target) not in (None, False)
                                        for _, target in pdf_links)
                    if not has_local_pdf:
                        action = self.warn if self.allow_link_only else self.error
                        action(where, 'Paper has no repository PDF; use --allow-link-only only for a link-only collection')
                    appendix = record.get('附录', '')
                    if '正文内' in appendix and not any(re.search(r'#page=[1-9][0-9]*$', u)
                                                       for _, u in inline_links(appendix)):
                        self.error(where, 'Embedded appendix needs a PDF page link')
                i += 1

    def run(self):
        markdown = sorted(p for p in self.known if p.endswith('.md') and (
            p in {'README.md', 'METHODS.md'} or p.startswith(LIBRARY_DIRS)))
        for source in markdown:
            file = self.root / source
            if not file.is_file():
                self.error(source, 'Markdown content is missing from this checkout/snapshot')
                continue
            try:
                lines = list(visible_lines(file.read_text(encoding='utf-8-sig')))
            except (OSError, UnicodeError) as exc:
                self.error(source, f'Cannot read Markdown: {exc}')
                continue
            for n, line in lines:
                for label, target in inline_links(line):
                    self.check_link(source, n, label, target)
            self.check_tables(source, lines)
        fingerprints = {}
        for rel in sorted(p for p in self.known if p.lower().endswith('.pdf')):
            file = self.root / rel
            if file.is_file():
                with file.open('rb') as stream:
                    start = stream.read(1024)
                    if start.startswith(b'version https://git-lfs.github.com/spec/'):
                        self.warn(rel, 'Git LFS pointer only; fetch the PDF object before validating its content')
                        continue
                    if b'%PDF-' not in start:
                        self.error(rel, 'File does not have a PDF header')
                    stream.seek(0)
                    digest = hashlib.sha256()
                    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                        digest.update(chunk)
                    fingerprint = 'sha256:' + digest.hexdigest()
                self.pdf_reads += 1
            else:
                item = (self.inventory or {}).get(rel, {})
                fingerprint = 'git:' + item['sha'] if item.get('sha') else None
                self.pdf_checks_skipped += 1
            if fingerprint:
                if fingerprint in fingerprints:
                    self.warn(rel, f'Identical PDF also stored at {fingerprints[fingerprint]}')
                else:
                    fingerprints[fingerprint] = rel
        return len(markdown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, help='Repository root; defaults to the root containing this repository skill')
    parser.add_argument('--repo', help='Expected GitHub owner/repository; defaults to origin')
    parser.add_argument('--inventory', type=Path, help='Complete Git tree JSON from the same commit as downloaded Markdown')
    parser.add_argument('--allow-link-only', action='store_true', help='Permit paper rows without a repository PDF')
    args = parser.parse_args()
    root = (args.root or Path(__file__).resolve().parents[4]).resolve()
    if not (root / 'README.md').is_file() or not (root / 'METHODS.md').is_file():
        parser.error('--root must contain README.md and METHODS.md')
    repo = args.repo or repository_from_remote(root)
    if repo and not re.fullmatch(r'[^/\s]+/[^/\s]+', repo):
        parser.error('--repo must use owner/repository format')
    inventory = None
    if args.inventory:
        data = json.loads(args.inventory.read_text(encoding='utf-8-sig'))
        if data.get('truncated'):
            parser.error('Git tree inventory is truncated')
        if not isinstance(data.get('tree'), list):
            parser.error('Inventory must contain a Git tree array')
        inventory = {}
        for entry in data['tree']:
            if entry.get('type') != 'blob':
                continue
            p = PurePosixPath(entry['path'])
            if p.is_absolute() or '..' in p.parts or '\\' in entry['path']:
                parser.error('Inventory contains an unsafe path')
            inventory[p.as_posix()] = entry
    checker = Checker(root, inventory, repo, args.allow_link_only)
    if repo is None:
        checker.warn('repository', 'Cannot detect origin; pass --repo to check fork comment links')
    count = checker.run()
    for message in checker.errors:
        print('ERROR ' + message)
    for message in checker.warnings:
        print('WARN  ' + message)
    print(f'Checked {count} Markdown files, {len(checker.titles)} distinct paper titles; '
          f'{len(checker.errors)} errors, {len(checker.warnings)} warnings.')
    if checker.pdf_checks_skipped:
        print(f'Inventory mode: {checker.pdf_checks_skipped} PDF paths checked from Git tree only; '
              'PDF bytes, page counts, and online targets were not verified.')
    else:
        print(f'PDF headers and hashes checked for {checker.pdf_reads} files; '
              'page counts and online targets were not verified.')
    return 1 if checker.errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
