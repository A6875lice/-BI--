"""Подсчёт логических строк кода (требование ИЗ: не менее 2000).

Считает файлы .py/.html/.css/.js в src/, исключая пустые строки и строки,
состоящие только из комментариев или управляющих символов.
"""
import pathlib
import re
import collections

BLOCK_START = re.compile(r'^\s*("""|\'\'\')')

total = collections.Counter()
files = 0
for path in sorted(pathlib.Path("src").rglob("*")):
    if not path.is_file() or path.suffix not in (".py", ".html", ".css", ".js"):
        continue
    if "__pycache__" in path.parts or ".venv" in path.parts:
        continue
    lines = 0
    in_block = False
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = raw.strip()
        if not s:
            continue
        if BLOCK_START.match(s):
            in_block = not in_block
            continue
        if in_block:
            continue
        if s.startswith("#") or s.startswith("//") or s.startswith("<!--"):
            continue
        if re.fullmatch(r"[{}()\[\];,+\-*/=.:]+", s):
            continue
        lines += 1
    total[path.suffix] += lines
    files += 1

print("файлов:", files)
for k, v in sorted(total.items()):
    print(f"  {k}: {v}")
print("ИТОГО логических строк:", sum(total.values()))
