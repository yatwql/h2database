"""Editorial profile audit: does the manuscript actually carry the agreed elements?

Seven elements are measurable without judging the prose, so each one is measured:

    learning_goals   list items under the chapter's goals block
    key_points       list items across the chapter's recap sections
    pitfalls         entries across the chapter's pitfalls sections
    code_listings    fenced blocks that show source
    term_pairs       distinct terms that carry their English original
    callouts         note / tip / warning blocks
    table_density    markdown tables per 1000 lines of the chapter

The shapes, and what a shape cannot see:

    code_listings  a fenced block whose info string names one of `[sources].languages`,
                   or whose body carries a `file:line` coordinate — an excerpt quotes its
                   source even when it is fenced as `text`, and the coordinate is the only
                   evidence of that. A diagram fenced as `text` with no coordinate is not
                   a listing; a snippet in a language the book does not analyse (a SQL
                   statement shown to explain a query) counts only when it cites one.
                   Numbering and cross-references are not judged here: a listing is
                   numbered by the renderer, so a profile can only floor the count.
    term_pairs     a term is 2-10 Chinese characters followed by a parenthesised Latin
                   name, or a `glossary.toml [aliases]` entry whose Chinese key and English
                   value both appear in the chapter. The count is of distinct English
                   originals: the Chinese run may carry a conjunction, and two terms filed
                   under one original are one original. Only the shape is counted, so
                   whether the Latin name is the term's accepted translation is a
                   reviewer's call — except for the aliases, where the book has said so.
                   Both sides are read from prose: a name used only inside a code block is
                   not a definition.
    callouts       a blockquote block, or a line introduced by a bold label, whose label
                   starts with one of the rule's `markers` (`注意` / `提示` / `警告` by
                   default). One blockquote counts once however many lines it spans; a
                   marker inside running prose, or inside a code block, is not a callout.
    table_density  a header row followed by a separator row is one table; the rows under
                   it are not counted separately, and a table inside a fenced block is
                   code. The ratio is computed over the file's lines, so a long code block
                   dilutes it — the ratchet below watches the count for that reason.

The profile comes from the book (`data/book/book.toml [editing]`); the shape of an
element comes from `lib/_editorial.PRESETS`. Two verdicts are possible:

    ENABLED    the element is part of the profile, so the measured count is compared with
               the configured minimum
    OFF        the profile does not ask for it; the count is reported and never judged

Because a book that has just adopted a profile is short everywhere, the shortfall is
recorded once in `data/baselines/editorial.json` and the gate then fails only when a count
*drops* — the same ratchet the other per-file baselines use. Raising the profile is a
configuration change, and the baseline is re-recorded deliberately when the content lands.

Exit codes:
    0  every enabled element meets its minimum, or nothing fell below the recorded baseline
    1  an enabled element is short, or a chapter fell below its recorded count
"""

import json
import os
import os as _os
import re
import sys
import sys as _sys
import tomllib

_sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))

from typing import Any, cast

from lib import _baseline, _config, _editorial, _errors, _fsutil, _mdutil

_fsutil.pin_stdout_utf8()

BASELINE_KEY = 'editorial'
LIST_ITEM_RE = re.compile(r'(?m)^\s*(?:[-*+]|\d+\.)\s+\S')
TABLE_ROW_RE = re.compile(r'(?m)^\s*\|.*\|\s*$')
HEADING_RE = re.compile(r'(?m)^(#{2,4})\s+(.+?)\s*$')
# A fence line carries its info string (`java`, `text`), which `_mdutil.fence_mask`
# cannot report: the mask answers "code or prose", not "code in which language".
FENCE_RE = re.compile(r'^\s*```(\w*)')
BOLD_LEAD_RE = re.compile(r'^\*\*([^*]{1,12})\*\*')
# A Chinese term and its Latin name, the shape a first mention takes in this manuscript
# language: `写时复制（Copy-on-Write）`. The Latin part must start uppercase, or every
# parenthetical citation (`（A.1）`, `（v1.0）`) would read as a translation.
TERM_PAIR_RE = re.compile(
    r'([\u4e00-\u9fff]{2,10})\s*[（(]\s*([A-Z][A-Za-z0-9 .\-/+]{1,30}?)\s*[）)]'
)

# One row per element: the profile key, the measured field the ratchet watches, the field
# the floor compares (a ratio for `table_density`), and the unit that floor speaks in.
ELEMENTS: tuple[dict[str, str], ...] = (
    {'name': 'learning_goals', 'label': '学习目标', 'field': 'learning_goals',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'key_points', 'label': '要点回顾', 'field': 'key_points',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'pitfalls', 'label': '常见误区', 'field': 'pitfalls',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'code_listings', 'label': '代码清单', 'field': 'code_listings',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'term_pairs', 'label': '术语对照', 'field': 'term_pairs',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'callouts', 'label': '提示区块', 'field': 'callouts',
     'floor': 'min_items', 'kind': 'count'},
    {'name': 'table_density', 'label': '表格密度', 'field': 'tables',
     'floor_field': 'table_density', 'floor': 'min_per_1000_lines', 'kind': 'ratio'},
)


def baseline_path() -> str:
    """The recorded counts, resolved when the audit runs (never at import time)."""
    return _baseline.path_for(BASELINE_KEY)


def element_field(spec: dict[str, str]) -> str:
    """The field the floor compares: the count itself, or the ratio derived from it."""
    return str(spec.get('floor_field') or spec['field'])


def section_items(text: str, heading: str) -> int:
    """Number of list items across every section naming `heading`.

    The label is searched inside the heading rather than compared to it: a real heading
    carries its number ("## 7.7 本章小结"), and the number is the chapter's business. A
    file may hold several chapters, so every matching section adds up.
    """
    total = 0
    for match in HEADING_RE.finditer(text):
        if heading not in match.group(2):
            continue
        rest = text[match.end() :]
        following = HEADING_RE.search(rest)
        # a following heading opens its own section, not this one
        total += len(LIST_ITEM_RE.findall(rest[: following.start()] if following else rest))
    return total


def blockquote_items(text: str, marker: str) -> int:
    """Bullet items in the blockquote block introduced by `marker`.

    Learning goals are a blockquote in this book's manuscript convention
    (`> **章节要点**:` followed by `> - …` lines), not a heading section, so they are
    counted where they actually live rather than demanding a second, duplicate section.
    """
    lines = text.splitlines()
    total = 0
    for index, line in enumerate(lines):
        if marker not in line:
            continue
        # a file may hold several chapters, each with its own goals block: sum them all,
        # the same way `section_items` sums every matching section
        for following in lines[index + 1:]:
            stripped = following.lstrip()
            if not stripped.startswith('>'):
                break
            if re.match(r'>\s*[-*]\s+\S', stripped):
                total += 1
    return total


def table_count(text: str) -> int:
    """Markdown tables: a header row followed by a separator row."""
    lines = text.splitlines()
    tables = 0
    for index, line in enumerate(lines[:-1]):
        if '|' in line and re.match(r'^\s*\|?[\s:|-]+\|[\s:|-]*$', lines[index + 1]):
            tables += 1
    return tables


def table_density(text: str) -> float:
    """Markdown tables per 1000 lines.

    The density is reported; the ratchet watches the count, because adding prose lowers
    the ratio without removing a single table, and that is not a regression.
    """
    return round(table_count(text) * 1000 / max(len(text.splitlines()), 1), 2)


def fenced_blocks(text: str) -> list[tuple[str, list[str]]]:
    """(info string, body lines) for every fenced block, in document order.

    The fence rule is the shared one (`_mdutil.fence_mask`): a line starting with three
    backticks opens and closes. The info string is read here because the mask answers
    only "code or prose".
    """
    blocks: list[tuple[str, list[str]]] = []
    language, body, inside = '', [], False
    for line in text.splitlines():
        match = FENCE_RE.match(line)
        if match:
            if inside:
                blocks.append((language, body))
                language, body, inside = '', [], False
            else:
                language, body, inside = match.group(1).lower(), [], True
            continue
        if inside:
            body.append(line)
    return blocks


def listing_blocks(text: str, languages: tuple[str, ...], suffixes: tuple[str, ...]) -> int:
    """Fenced blocks that show source: a source-language tag, or a cited coordinate.

    `languages` is `[sources].languages`; `suffixes` builds the coordinate shape, so an
    excerpt fenced as plain text still counts — it names its file and line.
    """
    reference = _mdutil.source_ref_re(suffixes)
    return sum(
        1
        for language, body in fenced_blocks(text)
        if language in languages or any(reference.search(line) for line in body)
    )


def prose_lines(text: str) -> list[str]:
    """The lines outside fenced blocks: a term or a marker is only read from prose."""
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    return [line for line, fenced in zip(lines, mask, strict=True) if not fenced]


def term_pairs(text: str, aliases: dict[str, str]) -> int:
    """Distinct English originals carried by this chapter's terms.

    Keyed on the English side, because that is the side with a definition: the Chinese
    run before a parenthesis may carry a conjunction (`与写放大（Write Amplification）`),
    and two terms a book files under one original then count once — the element counts
    originals, not translations.
    """
    prose = '\n'.join(prose_lines(text))
    terms = {match.group(2) for match in TERM_PAIR_RE.finditer(prose)}
    terms |= {
        english
        for chinese, english in aliases.items()
        if chinese in prose and english in prose
    }
    return len(terms)


def label_of(content: str) -> str:
    """The label a line opens with: its bold lead when it has one, else the line itself."""
    match = BOLD_LEAD_RE.match(content.strip())
    return match.group(1).strip() if match else content.strip()


def starts_with_marker(label: str, markers: tuple[str, ...]) -> bool:
    """Whether a label opens with one of the profile's callout markers."""
    return bool(markers) and label.startswith(tuple(markers))


def callout_blocks(text: str, markers: tuple[str, ...]) -> int:
    """Note / tip / warning blocks, in their two shapes.

    A blockquote counts once however many lines it spans, and only when one of its lines
    opens with a marker (`> 提示：…`, `> **注意**：…`); outside a quote the marker has to
    be the line's bold lead (`**警告**：…`), because a paragraph that merely begins with
    the word is running prose.
    """
    lines = text.splitlines()
    mask = _mdutil.fence_mask(lines)
    total = 0
    quoted = False      # inside a blockquote block
    counted = False     # this blockquote already contributed its one callout
    for line, fenced in zip(lines, mask, strict=True):
        stripped = line.strip()
        if fenced:
            continue
        if stripped.startswith('>'):
            if not quoted:
                quoted, counted = True, False
            if not counted and starts_with_marker(
                label_of(stripped.lstrip('>')), markers
            ):
                counted = True
                total += 1
            continue
        quoted = False
        if BOLD_LEAD_RE.match(stripped) and starts_with_marker(label_of(stripped), markers):
            total += 1
    return total


def load_aliases() -> dict[str, str]:
    """The book's `glossary.toml [aliases]`: Chinese term -> the English name it is filed
    under.

    A book whose terms do not take the `中文（English）` shape states the pairs here; the
    glossary already carries them, so nothing is declared twice.
    """
    try:
        with open(_config.book_path('glossary.toml'), 'rb') as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return {str(key): str(value) for key, value in (data.get('aliases') or {}).items()}


def measure_files(
    paths: list[str], rules: dict[str, dict[str, Any]],
    aliases: dict[str, str] | None = None,
) -> list[dict]:
    """Per chapter-file counts for the given files, under the given rules.

    Kept separate from `measure` so a case can count a fixture file without binding the
    active book: the profile, the file list and the term aliases are inputs, not ambient
    state. Only the source languages and their suffixes come from `[sources]`, because
    that table is where a book says what its source is.
    """
    languages = tuple(name.lower() for name in _config.source_languages())
    suffixes = tuple(_config.source_suffixes())
    terms = load_aliases() if aliases is None else aliases
    markers = tuple(rules['callouts'].get('markers') or ())
    rows: list[dict] = []
    for path in paths:
        text = _fsutil.read_text(path)
        rows.append(
            {
                'file': os.path.basename(path),
                'lines': len(text.splitlines()),
                'learning_goals': blockquote_items(
                    text, _editorial.label(rules['learning_goals'])
                ),
                'key_points': section_items(text, _editorial.label(rules['key_points'])),
                'pitfalls': section_items(text, _editorial.label(rules['pitfalls'])),
                'code_listings': listing_blocks(text, languages, suffixes),
                'term_pairs': term_pairs(text, terms),
                'callouts': callout_blocks(text, markers),
                'tables': table_count(text),
                'table_density': table_density(text),
            }
        )
    return rows


def measure() -> dict:
    """Per chapter-file counts, plus the profile that decides what is judged.

    Reference matter (appendices) is listed but not judged: a publisher asks a chapter for
    learning goals and a recap, not an appendix.
    """
    profile = _editorial.load_profile()
    rules = cast(dict[str, dict[str, Any]], profile['rules'])
    coverage = _config.chapter_coverage()
    paths = [path for path in _config.chapter_files(include_cover=False)
             if coverage.get(os.path.basename(path))]
    return {'profile': profile['profile'], 'rules': rules,
            'files': measure_files(paths, rules),
            'problems': list(cast(list[str], profile['problems']))}


def shortfalls(metrics: dict) -> list[str]:
    """Enabled elements whose counts are below the configured minimum.

    A rule the profile does not carry is not judged: every preset carries all of
    `ELEMENTS` (a case asserts it), so only a hand-built rule table can be partial.
    """
    rules = metrics['rules']
    problems: list[str] = []
    for row in metrics['files']:
        for spec in ELEMENTS:
            rule = cast(dict[str, Any], rules.get(spec['name']) or {})
            if not rule.get('enabled'):
                continue
            measured = row.get(element_field(spec), 0)
            floor = rule.get(spec['floor'], 0)
            if measured < floor:
                if spec['kind'] == 'ratio':
                    problems.append(
                        f"{row['file']}: {spec['name']} {measured} of {floor} per 1000 lines"
                    )
                else:
                    problems.append(
                        f"{row['file']}: {spec['name']} has {int(measured)} of {int(floor)}"
                    )
    return problems


def regressions(metrics: dict, baseline: dict) -> list[str]:
    """Chapters whose count fell below the recorded baseline."""
    recorded = {row['file']: row for row in baseline.get('files', [])}
    problems: list[str] = []
    rules = metrics.get('rules') or {}
    for row in metrics['files']:
        before = recorded.get(row['file'])
        if before is None:
            continue
        for spec in ELEMENTS:
            rule = cast(dict[str, Any], rules.get(spec['name']) or {})
            if not rule.get('enabled', True):
                continue  # an element the profile does not require is reported, not judged
            field = spec['field']
            was = before.get(field)
            if was is None:
                continue  # recorded before the element was measured: nothing to ratchet
            now = row.get(field, 0)
            if now < was:
                problems.append(f"{row['file']}: {field} fell from {was} to {now}")
    return problems


def render(metrics: dict) -> str:
    rules = metrics['rules']
    lines = [f"# 编辑要素度量（风格档：{metrics['profile']}）", '']
    lines.append('| 元素 | 状态 | 下限 |')
    lines.append('| --- | --- | --- |')
    for spec in ELEMENTS:
        rule = cast(dict[str, Any], rules.get(spec['name']) or {})
        state = '必选' if rule.get('enabled') else '本档未启用'
        if spec['kind'] == 'ratio':
            floor = f"{rule.get(spec['floor'], 0)} 张/千行"
        else:
            floor = f"{rule.get(spec['floor'], 1)} 条"
        lines.append(f"| {spec['label']} | {state} | {floor} |")
    lines.append('')
    columns = (('learning_goals', '学习目标'), ('key_points', '要点回顾'),
               ('pitfalls', '常见误区'), ('code_listings', '代码清单'),
               ('term_pairs', '术语对照'), ('callouts', '提示区块'),
               ('table_density', '表格密度'))
    lines.append('| 文件 | 行数 | ' + ' | '.join(label for _field, label in columns) + ' |')
    lines.append('| --- | --- | ' + ' | '.join('---' for _field in columns) + ' |')
    for row in metrics['files']:
        cells = ' | '.join(str(row.get(field, 0)) for field, _label in columns)
        lines.append(f"| `{row['file']}` | {row['lines']} | {cells} |")
    return '\n'.join(lines) + '\n'


def recorded_fields() -> tuple[str, ...]:
    """The row fields a baseline records: every measured element count, plus its ratio."""
    fields = ['file', 'lines']
    for spec in ELEMENTS:
        fields.append(spec['field'])
        if element_field(spec) != spec['field']:
            fields.append(element_field(spec))
    return tuple(fields)


def save_baseline(metrics: dict) -> None:
    fields = recorded_fields()
    payload = {
        'note': (
            'Recorded editorial element counts. A required element may rise, never fall; '
            'an element the profile does not require is reported only.'
        ),
        'profile': metrics['profile'],
        'files': [{key: row[key] for key in fields} for row in metrics['files']],
    }
    _fsutil.ensure_dir(baseline_path())
    try:
        with open(baseline_path(), 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.write('\n')
    except OSError as exc:
        raise SystemExit(f'error: cannot write {baseline_path()}: {exc}') from exc


def load_baseline() -> dict:
    try:
        with open(baseline_path(), encoding='utf-8') as fh:
            return json.load(fh)
    except FileNotFoundError:
        return {}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    metrics = measure()
    if '--json' in args:
        # the machine-readable view mirrors the human one: same verdict, same exit code
        baseline = load_baseline()
        short = shortfalls(metrics)
        regress = regressions(metrics, baseline)
        print(json.dumps({'profile': metrics['profile'], 'files': metrics['files'],
                          'problems': metrics['problems'], 'shortfalls': short,
                          'regressions': regress, 'has_baseline': bool(baseline)},
                         ensure_ascii=False, indent=2))
        return 1 if regress or (not baseline and short) else 0
    print(render(metrics))
    for problem in metrics['problems']:
        print(f'  configuration: {problem}')
    if '--update-baseline' in args:
        save_baseline(metrics)
        print(f'baseline written: {baseline_path()}')
        return 0
    baseline = load_baseline()
    regress = regressions(metrics, baseline)
    short = shortfalls(metrics)
    if not baseline:
        for problem in short:
            print(f'  FAIL {problem}')
        print('  (no baseline yet: record the current state with --update-baseline once)')
        return 1 if short else 0
    for problem in short:
        print(f'  TODO {problem}  (recorded as an accepted shortfall; a count may not fall)')
    if regress:
        for problem in regress:
            print(f'  FAIL {problem}')
        return 1
    print('OK: nothing fell below the baseline')
    return 0


if __name__ == '__main__':
    sys.exit(_errors.run(main, sys.argv[1:]))
