"""Load field profiles and employer lists from YAML."""

from dataclasses import fields as dc_fields
from pathlib import Path

import yaml

import re

from .models import BOARD_KINDS, BOARD_REGIONS, ORIGINS, REGIONS, Board, ConfigError, Employer, Field

_FIELD_REQUIRED = {"name", "include", "exclude", "require_any", "weight", "sources"}
_FIELD_OPTIONAL = {"employers", "feeds"}
_WEIGHT_KEYS = {"job", "opp", "news"}
_EMPLOYER_REQUIRED = ("name", "type", "system", "slug", "careers_url", "region")
_EMPLOYER_STRINGS = _EMPLOYER_REQUIRED + ("why", "verified", "verified_result")
_EMPLOYER_TYPES = ("university", "research_institute", "hospital_research", "company")
_EMPLOYER_SYSTEMS = ("greenhouse", "lever", "ashby", "workday", "link_only")


def _read_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, OSError, UnicodeDecodeError) as e:
        raise ConfigError(f"{path.name}: cannot read: {e}") from e


def _str_list(name: str, value, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ConfigError(f"{where}: '{name}' must be a list of strings")
    return tuple(value)


def _dict_list(name: str, value, where: str) -> tuple[dict, ...]:
    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
        raise ConfigError(f"{where}: '{name}' must be a list of mappings")
    return tuple(value)


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _parse_field(path: Path) -> Field:
    where = path.name
    data = _read_yaml(path)
    if not isinstance(data, dict):
        raise ConfigError(f"{where}: expected a mapping at the top level")
    unknown = set(data) - _FIELD_REQUIRED - _FIELD_OPTIONAL
    if unknown:
        raise ConfigError(f"{where}: unknown key(s) {sorted(map(str, unknown))}")
    missing = _FIELD_REQUIRED - set(data)
    if missing:
        raise ConfigError(f"{where}: missing key(s) {sorted(missing)}")
    if not isinstance(data["name"], str) or not data["name"]:
        raise ConfigError(f"{where}: 'name' must be a non-empty string")
    if not isinstance(data["require_any"], list):
        raise ConfigError(f"{where}: 'require_any' must be a list of lists of strings")
    groups = tuple(_str_list("require_any group", g, where) for g in data["require_any"])
    weight = data["weight"]
    if (
        not isinstance(weight, dict)
        or set(weight) != _WEIGHT_KEYS
        or not all(_is_number(v) for v in weight.values())
    ):
        raise ConfigError(f"{where}: 'weight' must map job/opp/news to numbers")
    sources = data["sources"]
    if sources != "all":
        sources = _str_list("sources", sources, where)
    include = _str_list("include", data["include"], where)
    exclude = _str_list("exclude", data["exclude"], where)
    for pattern in (*include, *exclude, *(p for group in groups for p in group)):
        if pattern.startswith("re:"):  # a bad pattern stops the run here, naming the file
            try:
                re.compile(pattern[3:], re.IGNORECASE)
            except re.error as err:
                raise ConfigError(f"{where}: invalid regular expression {pattern!r}: {err}") from err
    return Field(
        slug=path.stem,
        name=data["name"],
        include=include,
        exclude=exclude,
        require_any=groups,
        weight=dict(weight),
        sources=sources,
        employers=_dict_list("employers", data.get("employers", []), where),
        feeds=_dict_list("feeds", data.get("feeds", []), where),
    )


def load_fields(root: Path) -> list[Field]:
    """fields/*.yaml, slug = file stem, sorted by slug."""
    paths = sorted(Path(root, "fields").glob("*.yaml"), key=lambda p: p.stem)
    return [_parse_field(p) for p in paths]


def _parse_employer(entry, where: str, owner: tuple[str, ...] = ()) -> Employer:
    if not isinstance(entry, dict):
        raise ConfigError(f"{where}: each employer must be a mapping")
    allowed = {f.name for f in dc_fields(Employer)}
    unknown = set(entry) - allowed
    if unknown:
        raise ConfigError(f"{where}: employer has unknown key(s) {sorted(map(str, unknown))}")
    missing = [k for k in _EMPLOYER_REQUIRED if k not in entry]
    if missing:
        raise ConfigError(f"{where}: employer is missing {missing}")
    for k in _EMPLOYER_STRINGS:
        if k in entry and not isinstance(entry[k], str):
            raise ConfigError(f"{where}: employer '{k}' must be a string")
    if entry["type"] not in _EMPLOYER_TYPES:
        raise ConfigError(f"{where}: employer type must be one of {_EMPLOYER_TYPES}")
    if entry["system"] not in _EMPLOYER_SYSTEMS:
        raise ConfigError(f"{where}: employer system must be one of {_EMPLOYER_SYSTEMS}")
    if entry["region"] not in REGIONS:
        raise ConfigError(f"{where}: employer region must be one of {REGIONS}")
    if "h1b_lottery_exempt" in entry and not isinstance(entry["h1b_lottery_exempt"], bool):
        raise ConfigError(f"{where}: employer 'h1b_lottery_exempt' must be true or false")
    values = dict(entry)
    listed = _str_list("fields", values["fields"], where) if "fields" in values else ()
    values["fields"] = tuple(dict.fromkeys(listed + owner))
    return Employer(**values)


def load_employers(root: Path, fields: list[Field]) -> list[Employer]:
    """config/employers.yaml plus field-carried entries; duplicate (system, slug) kept once."""
    path = Path(root, "config", "employers.yaml")
    entries: list[tuple[object, str, tuple[str, ...]]] = []
    if path.exists():
        data = _read_yaml(path)
        if data is None:
            data = []
        if not isinstance(data, list):
            raise ConfigError(f"{path.name}: expected a list of employers")
        entries += [(e, path.name, ()) for e in data]
    for f in fields:
        entries += [(e, f"{f.slug}.yaml", (f.slug,)) for e in f.employers]
    seen: dict[tuple[str, str], Employer] = {}
    for entry, where, owner in entries:
        emp = _parse_employer(entry, where, owner)
        key = (emp.system, emp.slug)
        if key in seen:
            merged = tuple(dict.fromkeys(seen[key].fields + emp.fields))
            seen[key] = Employer(**{**seen[key].__dict__, "fields": merged})
        else:
            seen[key] = emp
    return list(seen.values())


_BOARD_KEYS = {f.name for f in dc_fields(Board)}
_BOARD_REQUIRED = ("id", "name", "kind", "origin")
_BOARD_STRINGS = ("id", "name", "kind", "url", "origin", "org", "why", "verified", "verified_result", "reason")
_BOARD_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def _parse_board(entry, where: str) -> Board:
    if not isinstance(entry, dict):
        raise ConfigError(f"{where}: each board must be a mapping")
    name = entry.get("id") if isinstance(entry.get("id"), str) else "?"
    where = f"{where}, board {name!r}"
    unknown = set(entry) - _BOARD_KEYS
    if unknown:
        raise ConfigError(f"{where}: unknown key(s) {sorted(map(str, unknown))}")
    missing = [k for k in _BOARD_REQUIRED if k not in entry]
    if missing:
        raise ConfigError(f"{where}: missing {missing}")
    for k in _BOARD_STRINGS:
        if k in entry and not isinstance(entry[k], str):
            raise ConfigError(f"{where}: '{k}' must be a string")
    if not _BOARD_ID.fullmatch(entry["id"]):
        raise ConfigError(f"{where}: 'id' must be lower-case words joined by hyphens")
    if not entry["name"].strip():
        raise ConfigError(f"{where}: 'name' must not be empty")
    if not isinstance(entry.get("excerpts", False), bool):
        raise ConfigError(f"{where}: 'excerpts' must be true or false")
    if entry["kind"] not in BOARD_KINDS:
        raise ConfigError(f"{where}: 'kind' must be one of {BOARD_KINDS}")
    if not entry.get("url", "").startswith(("http://", "https://")):
        raise ConfigError(f"{where}: a {entry['kind']} needs a 'url' starting with http:// or https://")
    if entry["origin"] not in ORIGINS:
        raise ConfigError(f"{where}: 'origin' must be one of {ORIGINS}")
    if entry["kind"] == "link":
        if entry["origin"] != "board":
            raise ConfigError(f"{where}: a link is a board the page does not read, so its 'origin' must be board")
        if not entry.get("reason", "").strip():
            raise ConfigError(f"{where}: a link needs a 'reason' saying why the board is not read")
    elif "reason" in entry:
        raise ConfigError(f"{where}: 'reason' is only for a link; a {entry['kind']} is read")
    org, region = entry.get("org", ""), entry.get("region")
    if entry["origin"] == "direct":
        if not org.strip():
            raise ConfigError(f"{where}: a direct feed needs a non-empty 'org'")
        if region is not None and region not in BOARD_REGIONS:
            raise ConfigError(f"{where}: 'region' must be one of {BOARD_REGIONS}")
    else:
        if org:
            raise ConfigError(f"{where}: a board's 'org' must be empty; its postings name their own employers")
        if region is not None:
            raise ConfigError(f"{where}: a board has no 'region'; its postings name their own places")
    return Board(**{"url": "", "org": "", "region": None, **entry})


def load_boards(root: Path) -> list[Board]:
    """config/boards.yaml: a list of boards; an empty file or list means none. A missing file is an error."""
    path = Path(root, "config", "boards.yaml")
    if not path.exists():
        raise ConfigError(f"{path.name}: file not found")
    data = _read_yaml(path)
    if data is None:
        data = []
    if not isinstance(data, list):
        raise ConfigError(f"{path.name}: expected a list of boards")
    boards: list[Board] = []
    for entry in data:
        board = _parse_board(entry, path.name)
        if any(b.id == board.id for b in boards):
            raise ConfigError(f"{path.name}, board {board.id!r}: duplicate id")
        boards.append(board)
    return boards
