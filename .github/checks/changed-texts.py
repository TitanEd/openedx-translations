"""What a changed translation may not bring: links and scripts its text does not have, and the old name of the product."""

import json
import re
from pathlib import PurePath

from checks.core import Problem
from checks.translations import foreign, read_catalog, shorten

TITLE = "Links, scripts and names in changed texts"
OF_CHANGES = True
OLD_NAME = re.compile(r"\bTELS\b")
MANY = 50


def check(repo, changes):
    """Problems in the lines the pull request adds. The name of the product and removed texts only give a remark."""
    for path, numbers in changes.added.items():
        if not path.startswith("translations/"):
            continue
        for lines, text, translation in _texts(repo, path):
            if numbers.isdisjoint(lines):
                continue
            if found := foreign(text, translation):
                said = f"The translation of “{shorten(text)}” brings “{shorten(found)}”, which the text does not have."
                yield Problem(path, lines[0], "foreign-link-or-script", said, "Translate the text only.", key=said)
            if OLD_NAME.search(translation):
                said, fix = f"“{shorten(translation)}” says TELS.", "The product is called TitanEd Orbit."
                yield Problem(path, lines[0], "old-name", said, fix, key=said, hint=True)
    yield from _removed(repo, changes)


def _texts(repo, path):
    """(lines, text, translation) of a file with translations. A file with the English texts is its own translation."""
    if path.endswith(".po"):
        entries = sorted(read_catalog(repo, path).values(), key=lambda entry: entry.linenum)
        written = repo.read(path).splitlines()
        ends = [entry.linenum for entry in entries[1:]] + [len(written) + 1]
        for entry, end in zip(entries, ends):
            places = _places(written, entry.linenum, end)
            text = f"{entry.msgid} {entry.msgid_plural}".strip()
            forms = {f"msgstr[{number}]": form for number, form in entry.msgstr_plural.items()}
            for name, form in (forms or {"msgstr": entry.msgstr}).items():
                yield places.get(name, []) + places["msgid"], text, form or text
    elif path.endswith(".json"):
        source = PurePath(path).parent.parent / "transifex_input.json"
        texts = json.loads(repo.read(str(source))) if (repo.root / source).is_file() else {}
        for number, line in enumerate(repo.read(path).splitlines(), 1):
            if found := re.fullmatch(r'\s*("(?:[^"\\]|\\.)*"\s*:\s*"(?:[^"\\]|\\.)*"),?\s*', line):
                ((name, translation),) = json.loads("{" + found[1] + "}").items()
                text = texts.get(name, translation)
                yield range(number, number + 1), text if isinstance(text, str) else translation, translation


def _places(written, start, end):
    """The lines of the English text ("msgid") and of each form of its translation, such as "msgstr[1]"."""
    places, name = {}, None
    for number in range(start, end):
        line = written[number - 1]
        if found := re.match(r"(msg\w+(?:\[\d+\])?)\s", line):
            name = found[1] if found[1].startswith("msgstr") else "msgid"
        elif not line.startswith('"'):
            name = None
        if name:
            places.setdefault(name, []).append(number)
    return places


def _removed(repo, changes):
    """Files that lose many texts: often a tool wrote them again without what people had added."""
    pairs = [(old, path) for path, old in changes.files.items() if old] + [(path, None) for path in changes.deleted]
    for old, path in pairs:
        if old.startswith("translations/") and old.endswith((".po", ".json")):
            before, now = _count(changes.before.read(old)), _count(repo.read(path)) if path else 0
            if before - now >= MANY:
                said = f"{before - now} of {before} texts are gone."
                fix = "Is this meant? Look at what the pull request removes."
                yield Problem(path or old, 1, "texts-removed", said, fix, key=old, hint=True)


def _count(source):
    return len(re.findall(r'^msgid "|^\s+"[^"]+"\s*: "', source, re.MULTILINE))
