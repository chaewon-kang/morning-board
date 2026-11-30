import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from verify_employers import write_directory  # noqa: E402


def test_directory_is_written_with_lf_only(tmp_path):
    path = tmp_path / "employers.yaml"
    write_directory(path, [{"name": "A", "why": "x\ny"}, {"name": "B", "why": "z"}])
    data = path.read_bytes()
    assert b"\r" not in data and b"\n" in data
    assert not (tmp_path / "employers.yaml.tmp").exists()
