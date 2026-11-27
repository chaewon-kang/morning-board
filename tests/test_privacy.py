import re
import subprocess

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def git_ls_files():
    out = subprocess.run(
        ["git", "ls-files", "-z"], capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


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
            if not address.endswith(allowed):
                found.append((path, address))
    return found


def test_no_personal_files_tracked():
    tracked = git_ls_files()
    assert not [p for p in tracked if p.lower().endswith((".docx", ".doc", ".pdf", ".hwp"))]
    assert not [p for p in tracked if p.startswith("private/") or p == ".env"]


def test_tracked_text_has_no_stray_email_addresses():
    # every e-mail address in tracked files outside tests/fixtures/ must end with an allowed domain
    allowed = ("users.noreply.github.com", "noreply@anthropic.com", "example.com")
    assert stray_emails(git_ls_files(), allowed, skip_prefix="tests/fixtures/") == []


def test_stray_email_detector_catches_a_real_looking_address(tmp_path, monkeypatch):
    at = "@"  # built in pieces so this file holds no literal address itself
    stray = "someone" + at + "corp.org"
    (tmp_path / "a.txt").write_text(f"write to {stray} or x{at}example.com", encoding="utf-8")
    (tmp_path / "b.bin").write_bytes(b"\xff\xfe\x00 not utf-8 y" + at.encode() + b"corp.org")
    monkeypatch.chdir(tmp_path)
    assert stray_emails(["a.txt", "b.bin"], ("example.com",), "tests/fixtures/") == [("a.txt", stray)]
