"""Synthetic byte fixtures exercise identity before any CSV processing."""

import hashlib
from pathlib import Path

import pytest

from medicare_quality import snapshot
from scripts import verify_snapshot as verifier

SYNTHETIC = b"value\n1\n2\n3\n"


def trust_fixture(monkeypatch):
    # This override is confined to tests and never changes the production trust anchor.
    monkeypatch.setattr(snapshot, "EXPECTED_SHA256", hashlib.sha256(SYNTHETIC).hexdigest())


def test_matching_checksum_returns_identical_bytes(tmp_path, monkeypatch):
    trust_fixture(monkeypatch)
    path = tmp_path / "synthetic.csv"
    path.write_bytes(SYNTHETIC)
    assert snapshot.read_verified_snapshot(path) == SYNTHETIC


@pytest.mark.parametrize(
    "content", [b"value\n999\n", b"value\n3\n2\n1\n", b"value\r\n1\r\n2\r\n3\r\n"]
)
def test_mismatch_fails_before_parsing_or_statistics(tmp_path, monkeypatch, capsys, content):
    trust_fixture(monkeypatch)
    path = tmp_path / "synthetic.csv"
    path.write_bytes(content)

    def forbidden(*args, **kwargs):
        pytest.fail("Processing started before identity was established")

    monkeypatch.setattr(verifier.pd, "read_csv", forbidden)
    monkeypatch.setattr(verifier, "provider_type_iqr", forbidden)
    assert verifier.main(path) == 1
    assert "SHA-256 mismatch" in capsys.readouterr().err


def test_missing_input_fails_before_processing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(verifier.pd, "read_csv", lambda *args, **kwargs: pytest.fail("parsed"))
    assert verifier.main(tmp_path / "missing.csv") == 1
    assert "Historical verification failed" in capsys.readouterr().err


def test_unreadable_input_fails_before_processing(tmp_path, monkeypatch, capsys):
    def denied(self):
        raise PermissionError("synthetic unreadable input")

    monkeypatch.setattr(Path, "read_bytes", denied)
    monkeypatch.setattr(verifier.pd, "read_csv", lambda *args, **kwargs: pytest.fail("parsed"))
    assert verifier.main(tmp_path / "synthetic.csv") == 1
    assert "synthetic unreadable input" in capsys.readouterr().err


def test_matching_bytes_reach_parser(tmp_path, monkeypatch):
    trust_fixture(monkeypatch)
    path = tmp_path / "synthetic.csv"
    path.write_bytes(SYNTHETIC)

    class ParserReached(Exception):
        pass

    def inspect(content, **kwargs):
        assert content.read() == SYNTHETIC
        raise ParserReached

    monkeypatch.setattr(verifier.pd, "read_csv", inspect)
    with pytest.raises(ParserReached):
        verifier.verify_snapshot(path)
