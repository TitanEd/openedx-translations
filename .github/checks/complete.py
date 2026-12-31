"""Every text of the parts we use has a Hindi, an Arabic and a Spanish translation that fits it."""

import json
from pathlib import PurePath

from checks.core import CheckError, Problem
from checks.translations import (
    LANGUAGES,
    is_translated,
    message_misfits,
    misfits,
    read_catalog,
    read_messages,
    shorten,
    without_translation,
)

TITLE = "New text translated"


def check(repo):
    """Texts without a translation, and translations with other placeholders, tags or links than their text."""
    unused = set(repo.settings.of("complete", "unused", []))
    for path in repo.files("translations/*/**/transifex_input.json", "translations/**/en/LC_MESSAGES/*.po"):
        if PurePath(path).parts[1] not in unused:
            yield from (_messages if path.endswith(".json") else _catalog)(repo, path)


def _messages(repo, path):
    folder = PurePath(path).parent / "messages"
    texts = {name: _text(message) for name, message in json.loads(repo.read(path)).items()}
    texts = {name: text for name, text in texts.items() if text.strip()}
    lines = _lines(repo, path)
    known = {}
    for language, title in LANGUAGES.items():
        try:
            known[title] = read_messages(repo.root / folder, language)
        except CheckError:
            known[title] = {}
    for name, text in texts.items():
        if missing := [title for title, messages in known.items() if not messages.get(name)]:
            yield without_translation(path, lines.get(name, 1), text, missing, f"Add {name} to the files in {folder}.")
    for title, messages in known.items():
        pairs = [(name, texts[name], messages[name]) for name in texts if messages.get(name)]
        for (name, text, _), wrong in zip(pairs, message_misfits([pair[1:] for pair in pairs])):
            if wrong:
                said = f"{title}: the translation of “{shorten(text)}” {wrong}."
                yield Problem(path, lines.get(name, 1), "translation-does-not-fit", said, f"Correct {name}.", key=said)


def _text(message):
    return message if isinstance(message, str) else message.get("defaultMessage") or message.get("string") or ""


def _lines(repo, path):
    """The line of each message of a JSON file."""
    found = {}
    for number, line in enumerate(repo.read(path).splitlines(), 1):
        if line.lstrip().startswith('"'):
            name, _ = json.JSONDecoder().raw_decode(line.lstrip())
            found.setdefault(name, number)
    return found


def _catalog(repo, path):
    known = {}
    for language, title in LANGUAGES.items():
        file = path.replace("/en/LC_MESSAGES/", f"/{language}/LC_MESSAGES/")
        known[title] = read_catalog(repo, file) if (repo.root / file).is_file() else {}
        yield from misfits(file, known[title].values(), title)
    for mark, entry in read_catalog(repo, path).items():
        if missing := [title for title, entries in known.items() if not is_translated(entries.get(mark))]:
            fix = f"Add it to {path.replace('/en/', '/<language>/')}."
            yield without_translation(path, entry.linenum, entry.msgid, missing, fix)
