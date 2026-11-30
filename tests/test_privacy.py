import re
import subprocess

import pytest

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def git_ls_files(cwd=None):
    # tracked files plus new files that are not ignored, so a file is checked before its first commit
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, check=True, cwd=cwd,
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def is_allowed(address, allowed):
    domain = address.rsplit("@", 1)[1].lower()
    for entry in allowed:
        if "@" in entry:  # a full address: exact match only
            if address.lower() == entry.lower():
                return True
        elif domain == entry or domain.endswith("." + entry):
            return True
    return False


def personal_paths(tracked):
    bad = [p for p in tracked if p.lower().endswith((".docx", ".doc", ".pdf", ".hwp"))]
    bad += [p for p in tracked if "private" in p.split("/")[:-1] or p.split("/")[-1] == ".env"]
    return bad


def stray_emails(paths, allowed, skip_prefix):
    found = []
    for path in paths:
        if path.startswith(skip_prefix):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for address in EMAIL.findall(text):
            if not is_allowed(address, allowed):
                found.append((path, address))
    return found


def test_no_personal_files_tracked():
    assert personal_paths(git_ls_files()) == []


def test_tracked_text_has_no_stray_email_addresses():
    # every e-mail address in tracked files outside tests/fixtures/ must end with an allowed domain
    allowed = ("users.noreply.github.com", "noreply@anthropic.com", "example.com")
    assert stray_emails(git_ls_files(), allowed, skip_prefix="tests/fixtures/") == []


def test_commit_identity_is_a_noreply_address():
    # The repository is public: a commit made with a personal or work address
    # publishes that address for good. A hosted runner has no identity set.
    configured = subprocess.run(["git", "config", "user.email"], capture_output=True, text=True).stdout.strip()
    if not configured:
        pytest.skip("no commit identity is configured here")
    assert configured.endswith("@users.noreply.github.com"), "set a GitHub no-reply address before committing"


def test_stray_email_detector_catches_a_real_looking_address(tmp_path, monkeypatch):
    at = "@"  # built in pieces so this file holds no literal address itself
    stray = "someone" + at + "corp.org"
    (tmp_path / "a.txt").write_text(f"write to {stray} or x{at}example.com", encoding="utf-8")
    (tmp_path / "b.bin").write_bytes(b"\xff\xfe\x00 not utf-8 y" + at.encode() + b"corp.org")
    monkeypatch.chdir(tmp_path)
    assert stray_emails(["a.txt", "b.bin"], ("example.com",), "tests/fixtures/") == [("a.txt", stray)]


def test_look_alike_domains_are_caught_but_subdomains_pass(tmp_path, monkeypatch):
    at = "@"
    lookalike = "x" + at + "notexample.com"
    anthropic_lookalike = "evilnoreply" + at + "anthropic.com"
    fine = ["a" + at + "example.com", "b" + at + "mail.example.com", "noreply" + at + "anthropic.com"]
    (tmp_path / "t.txt").write_text(" ".join([lookalike, anthropic_lookalike] + fine), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    allowed = ("example.com", "noreply" + at + "anthropic.com")
    assert stray_emails(["t.txt"], allowed, "tests/fixtures/") == [
        ("t.txt", lookalike),
        ("t.txt", anthropic_lookalike),
    ]


def test_personal_path_check_sees_nested_private_directories():
    assert personal_paths(["private/notes.md"]) == ["private/notes.md"]
    assert personal_paths(["docs/private/a.txt"]) == ["docs/private/a.txt"]
    assert sorted(personal_paths(["a/b/.env", "cv.DOCX"])) == ["a/b/.env", "cv.DOCX"]
    assert personal_paths(["docs/privately.md", "src/private_api.py"]) == []


def test_listing_sees_untracked_files_and_skips_ignored_ones(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("private/\n",encoding="utf-8")
    (tmp_path / "new.txt").write_text("x", encoding="utf-8")
    (tmp_path / "private").mkdir()
    (tmp_path / "private" / "secret.txt").write_text("x", encoding="utf-8")
    listed = git_ls_files(cwd=tmp_path)
    assert "new.txt" in listed and "private/secret.txt" not in listed
