import json
from urllib.error import URLError

import pytest

from medicare_quality.atomic import write_new
from medicare_quality import download_analysis_sample as downloader


def test_atomic_existing_target_and_cleanup(tmp_path):
    target = tmp_path / "sample"
    write_new(target, b"original")
    with pytest.raises(FileExistsError):
        write_new(target, b"replacement")
    assert target.read_bytes() == b"original"
    assert list(tmp_path.iterdir()) == [target]


def test_atomic_link_failure_cleans_temporary(tmp_path, monkeypatch):
    def fail(*args):
        raise OSError("synthetic failure")

    monkeypatch.setattr("medicare_quality.atomic.os.link", fail)
    with pytest.raises(OSError):
        write_new(tmp_path / "sample", b"content")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("payload", [{}, {"found_rows": "bad"}, {"found_rows": 1}])
def test_stats_failure_never_writes(tmp_path, monkeypatch, payload):
    monkeypatch.setattr(downloader, "OUTPUT_PATH", tmp_path / "sample.csv")
    monkeypatch.setattr(downloader, "fetch_json", lambda url: payload)
    assert downloader.main() == 1
    assert not list(tmp_path.iterdir())


def test_transport_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(downloader, "OUTPUT_PATH", tmp_path / "sample.csv")

    def fail(url):
        raise URLError("synthetic network failure")

    monkeypatch.setattr(downloader, "fetch_json", fail)
    assert downloader.main() == 1
    assert not list(tmp_path.iterdir())


def test_existing_file_prevents_requests(tmp_path, monkeypatch):
    target = tmp_path / "sample.csv"
    target.write_bytes(b"original")
    monkeypatch.setattr(downloader, "OUTPUT_PATH", target)
    monkeypatch.setattr(downloader, "fetch_json", lambda url: pytest.fail("network called"))
    assert downloader.main() == 1
    assert target.read_bytes() == b"original"


def test_manifest_success(tmp_path, monkeypatch):
    import hashlib

    target = tmp_path / "sample.csv"
    monkeypatch.setattr(downloader, "OUTPUT_PATH", target)
    row = dict.fromkeys(downloader.ALLOWED_FIELDS, "12")
    row.update(
        Rndrng_NPI="0000000000", Rndrng_Prvdr_State_Abrvtn="MD", Rndrng_Prvdr_Type="Synthetic"
    )
    monkeypatch.setattr(
        downloader,
        "fetch_json",
        lambda url: (
            {"found_rows": 228520} if "/stats?" in url else [row.copy() for _ in range(1000)]
        ),
    )
    assert downloader.main() == 0
    manifest = json.loads(target.with_suffix(".manifest.json").read_text())
    assert manifest["sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()
    assert manifest["selected_rows"] == 5000
    assert manifest["offsets"] == list(downloader.OFFSETS)
    assert len(manifest["requests"]) == 5
    assert len(manifest["schema"]) == 12


@pytest.mark.parametrize("payload", [[], ["invalid"], [{"unexpected": "field"}] * 1000])
def test_bad_blocks_never_publish(tmp_path, monkeypatch, payload):
    monkeypatch.setattr(downloader, "OUTPUT_PATH", tmp_path / "sample.csv")
    monkeypatch.setattr(
        downloader,
        "fetch_json",
        lambda url: {"found_rows": 228520} if "/stats?" in url else payload,
    )
    assert downloader.main() == 1
    assert not list(tmp_path.iterdir())


def test_manifest_publication_failure_never_publishes_csv(tmp_path, monkeypatch):
    target = tmp_path / "sample.csv"
    monkeypatch.setattr(downloader, "OUTPUT_PATH", target)
    row = dict.fromkeys(downloader.ALLOWED_FIELDS, "12")
    row.update(Rndrng_NPI="0000000000", Rndrng_Prvdr_State_Abrvtn="MD")
    monkeypatch.setattr(
        downloader,
        "fetch_json",
        lambda url: (
            {"found_rows": 228520} if "/stats?" in url else [row.copy() for _ in range(1000)]
        ),
    )

    def fail(*args):
        raise OSError("synthetic output failure")

    monkeypatch.setattr(downloader, "write_new", fail)
    assert downloader.main() == 1
    assert not list(tmp_path.iterdir())
