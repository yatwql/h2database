#!/usr/bin/env python3
"""Name the narrow tiers a mixed push blends into one p1 run.

`--mode auto` picks one tier for the whole pushed range. When that range carries commits
from several domains, the widest tier is the only one that judges all of them, and the
narrow tiers already paid at commit time cannot be shared out. This hint does not change
the classification: it asks `check_runner.domain_of` for each pushed path and prints the
splittable domains and their narrow tiers only when at least two of them are present.
A single-domain push, infrastructure, or an unreadable range says nothing. `pre-push`
runs this before `check_runner --mode auto`; the runner still decides the tier.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from lib._changes import pushed_files

# Domain -> (label, the narrow tier `auto_mode()` picks for it). The tier column is pinned
# to the runner by a test: the hint names tiers without executing them.
DOMAIN_TIERS = {
    "docs": ("工具链文档", "docs"),
    "manuscript": ("书籍", "manuscript"),
    "config": ("工具链配置", "config"),
    "tests": ("工具链测试", "tests"),
    "code": ("工具链代码", "p0"),
}
# Narrower and cheaper domains first, the source tree last: the order the manual tells a
# person to push in.
DOMAIN_ORDER = ("docs", "manuscript", "config", "tests", "code")


def grouped(paths: list[str], domain_of) -> dict[str, list[str]]:
    """The pushed paths per splittable domain; infrastructure and unknown paths are left out."""
    found: dict[str, list[str]] = {}
    for path in paths:
        domain = domain_of(path)
        if domain in DOMAIN_TIERS:
            found.setdefault(domain, []).append(path)
    return found


def hint(paths: list[str], domain_of) -> str:
    """The hint text, or an empty string when the push is single-domain or unsplittable."""
    found = grouped(paths, domain_of)
    if len(found) < 2:
        return ""
    names = "、".join(DOMAIN_TIERS[domain][0] for domain in DOMAIN_ORDER if domain in found)
    lines = [
        f"pre-push: 这次推送跨了 {len(found)} 个域（{names}），整段会按 p1 跑；"
        "按域拆成多次推送可各跑窄档："
    ]
    for domain in DOMAIN_ORDER:
        if domain in found:
            label, mode = DOMAIN_TIERS[domain]
            lines.append(f"  {label}（{domain}）→ --mode {mode}")
    lines.append(
        "  顺序：同一分支按提交顺序逐段推；先推窄域，再推工具链代码。"
        "各档实测耗时用 check_runner.py --estimate 查。"
    )
    return "\n".join(lines)


def runner():
    """The runner module whose `domain_of` classifies the pushed paths."""
    import check_runner  # noqa: PLC0415 - deferred so the hint stays cheap to import in tests

    return check_runner


def main() -> int:
    paths = pushed_files()
    if not paths:
        return 0
    text = hint(paths, runner().domain_of)
    if text:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
