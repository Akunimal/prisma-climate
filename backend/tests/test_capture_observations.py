"""Tests for scripts/capture_observations.py: date keying, skip-if-exists, manifest."""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import io
import json
import sys
import types
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "capture_observations.py"

DATOHORARIO_TEXT = (
    "FECHA     HORA  TEMP   HUM   PNM    DD    FF     NOMBRE\n"
    "          [HOA]  [ºC]   [%]  [hPa]  [gr] [km/hr]\n"
    " 12112026     0  23.6   75  1015.4   40   11     AEROPARQUE AERO\n"
    " 12112026     1  23.0   76  1015.2   30   13     AEROPARQUE AERO\n"
)
OBSERVACIONES_TEXT = (
    " FECHA    TMAX  TMIN  NOMBRE\n"
    " -------- ----- ----- ---\n"
    " 10112026  25.1  16.8 AEROPARQUE AERO\n"
    " 10112026  24.7  13.1 AZUL AERO\n"
)
REGTEMP_TEXT = (
    "\nFECHA    TMAX  TMIN  NOMBRE\n"
    "-------- ----- ----- ---\n"
    "10112026  25.1  16.8 AEROPARQUE AERO\n"
    "10112026  24.7  13.1 AZUL AERO\n"
    "09112026  22.0  12.0 AZUL AERO\n"
)


def make_zip(member: str, text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member, text)
    return buffer.getvalue()


@pytest.fixture(scope="module")
def capture():
    spec = importlib.util.spec_from_file_location("capture_observations", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["capture_observations"] = module
    spec.loader.exec_module(module)
    return module


def test_daily_key_is_read_from_the_payload_not_the_clock(capture) -> None:
    """The key comes from FECHA; the keying function takes no clock at all."""
    assert set(inspect.signature(capture.key_for).parameters) == {"dato", "dates"}
    key = capture.key_for("datohorario", capture.parse_fechas(DATOHORARIO_TEXT))
    assert key == "2026-11-12"
    assert key != datetime.now(UTC).strftime("%Y-%m-%d")


def test_observaciones_key_is_the_served_local_day(capture) -> None:
    key = capture.key_for("observaciones", capture.parse_fechas(OBSERVACIONES_TEXT))
    assert key == "2026-11-10"


def test_regtemp_key_is_the_last_fecha_of_the_window(capture) -> None:
    dates = capture.parse_fechas(REGTEMP_TEXT)
    assert capture.key_for("regtemp", dates) == "2026-11-10"
    assert capture.parse_fechas(REGTEMP_TEXT)[0].isoformat() == "2026-11-10"
    assert min(dates).isoformat() == "2026-11-09"


def test_regtemp_ignores_the_earlier_days_of_the_window(capture) -> None:
    dates = capture.parse_fechas(REGTEMP_TEXT)
    assert capture.key_for("regtemp", dates) != "2026-11-09"


def test_daily_payload_spanning_two_days_is_rejected(capture) -> None:
    text = OBSERVACIONES_TEXT + " 11112026  20.0  10.0 AZUL AERO\n"
    with pytest.raises(ValueError, match="distinct FECHA"):
        capture.key_for("observaciones", capture.parse_fechas(text))


def test_payload_without_fecha_is_rejected(capture) -> None:
    with pytest.raises(ValueError, match="no parseable FECHA"):
        capture.key_for("regtemp", capture.parse_fechas("FECHA TMAX TMIN NOMBRE\n"))


def test_targets_live_under_observations_never_forecasts(capture) -> None:
    for dato, key in (
        ("regtemp", "2026-11-10"),
        ("datohorario", "2026-11-12"),
        ("observaciones", "2026-11-10"),
    ):
        target = capture.target_dir(dato, key)
        assert target.startswith("observations/smn/")
        assert "forecasts" not in target


def test_malformed_capture_date_is_refused(capture) -> None:
    with pytest.raises(ValueError, match="malformed"):
        capture.target_dir("regtemp", "12-11-2026")


def test_plan_uploads_skips_an_existing_capture(capture) -> None:
    planned, skipped = capture.plan_uploads("regtemp", "2026-11-10", lambda _target: True)
    assert planned == []
    assert skipped == [
        "observations/smn/regtemp/2026-11-10/regtemp.zip",
        "observations/smn/regtemp/2026-11-10/manifest.json",
    ]


def test_plan_uploads_lists_payload_and_manifest_for_a_new_capture(capture) -> None:
    planned, skipped = capture.plan_uploads("datohorario", "2026-11-12", lambda _target: False)
    assert planned == [
        "observations/smn/datohorario/2026-11-12/datohorario.zip",
        "observations/smn/datohorario/2026-11-12/manifest.json",
    ]
    assert skipped == []


def test_plan_uploads_never_skips_a_folder_with_only_the_payload(capture) -> None:
    """A failed second upload left payload-only folders; skip must not hide them."""
    payload = "observations/smn/datohorario/2026-11-12/datohorario.zip"
    planned, skipped = capture.plan_uploads(
        "datohorario", "2026-11-12", lambda target: target == payload
    )
    assert planned == [
        payload,
        "observations/smn/datohorario/2026-11-12/manifest.json",
    ]
    assert skipped == []


def test_plan_uploads_never_skips_a_folder_with_only_the_manifest(capture) -> None:
    manifest = "observations/smn/observaciones/2026-11-10/manifest.json"
    planned, skipped = capture.plan_uploads(
        "observaciones", "2026-11-10", lambda target: target == manifest
    )
    assert planned == [
        "observations/smn/observaciones/2026-11-10/observaciones.zip",
        manifest,
    ]
    assert skipped == []


def _manifest(capture, *, dato: str, member: str, text: str, retrieved_at: str):
    payload = make_zip(member, text)
    dates = capture.parse_fechas(text)
    return capture.build_manifest(
        dato=dato,
        member=member,
        key=capture.key_for(dato, dates),
        dates=dates,
        fields=capture.fields_of(text),
        payload=payload,
        retrieved_at=datetime.strptime(retrieved_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC),
        upload_status="staged",
        requests_used=1,
        env={},
    )


def test_manifest_holds_every_required_field(capture) -> None:
    text = REGTEMP_TEXT
    manifest = _manifest(
        capture,
        dato="regtemp",
        member="registro_temperatura365d_smn.txt",
        text=text,
        retrieved_at="2026-11-12T01:41:32Z",
    )
    assert manifest["retrieved_at"] == "2026-11-12T01:41:32Z"
    assert manifest["endpoint"].endswith("dato=regtemp")
    assert manifest["served_window"] == {
        "first": "2026-11-09",
        "last": "2026-11-10",
        "distinct_days": 2,
    }
    assert manifest["data_rows"] == 3
    expected_sha = hashlib.sha256(make_zip("registro_temperatura365d_smn.txt", text)).hexdigest()
    assert manifest["sha256_zip"] == expected_sha
    assert manifest["fields"] == ["FECHA", "TMAX", "TMIN", "NOMBRE"]
    assert manifest["day_convention"] == "local_calendar"
    assert "DDMMYYYY" in manifest["day_convention_evidence"]
    assert manifest["attribution"] == "Servicio Meteorológico Nacional (SMN Argentina)"
    assert manifest["licence"] == "CC BY 2.5 AR"
    assert manifest["licence_url"] == (
        "https://creativecommons.org/licenses/by/2.5/ar/legalcode"
    )
    assert manifest["hf_target"] == "observations/smn/regtemp/2026-11-10/"
    assert manifest["hf_upload"] == "staged"
    assert manifest["capture_key"] == "2026-11-10"
    assert "payload_member" in manifest
    json.dumps(manifest)  # must be serialisable as written to disk


def test_manifest_of_the_prior_capture_records_the_later_window_start(capture) -> None:
    manifest = _manifest(
        capture,
        dato="regtemp",
        member="registro_temperatura365d_smn.txt",
        text=REGTEMP_TEXT,
        retrieved_at="2026-11-17T04:34:00Z",
    )
    prior = manifest["prior_capture"]
    assert prior["window_starts_later"] is True
    assert prior["gap_days"] == 363  # 2026-11-09 vs the capture window's 2025-11-11
    assert "later than the 2026-11-12 capture" in prior["note"]
    assert prior["target"] == "observations/smn/regtemp/2026-11-10/"


def test_the_prior_capture_itself_is_not_compared_with_itself(
    capture, monkeypatch
) -> None:
    payload = make_zip("registro_temperatura365d_smn.txt", REGTEMP_TEXT)
    monkeypatch.setitem(capture.PRIOR_CAPTURE, "sha256_zip", hashlib.sha256(payload).hexdigest())
    dates = capture.parse_fechas(REGTEMP_TEXT)
    manifest = capture.build_manifest(
        dato="regtemp",
        member="registro_temperatura365d_smn.txt",
        key=capture.key_for("regtemp", dates),
        dates=dates,
        fields=capture.fields_of(REGTEMP_TEXT),
        payload=payload,
        retrieved_at=datetime(2026, 11, 12, 1, 41, 32, tzinfo=UTC),
        upload_status="staged",
        env={},
    )
    assert "prior_capture" not in manifest


def test_daily_manifest_carries_no_prior_capture_block(capture) -> None:
    manifest = _manifest(
        capture,
        dato="datohorario",
        member="datohorario20261112.txt",
        text=DATOHORARIO_TEXT,
        retrieved_at="2026-11-13T07:17:00Z",
    )
    assert "prior_capture" not in manifest
    assert manifest["served_window"]["first"] == "2026-11-12"
    assert manifest["fields"][0] == "FECHA"


def test_manifest_records_the_actions_run_that_wrote_it(capture) -> None:
    manifest = _manifest(
        capture,
        dato="observaciones",
        member="observaciones20261110.txt",
        text=OBSERVACIONES_TEXT,
        retrieved_at="2026-11-13T07:17:00Z",
    )
    assert "github_run" not in manifest
    run = capture.run_block_from_env(
        {
            "GITHUB_RUN_ID": "43470000001",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_EVENT_NAME": "schedule",
            "SCHEDULED_CRON": "17 7 * * *",
            "GITHUB_SHA": "c954fbf000000000000000000000000000000000",
            "GITHUB_REPOSITORY": "Akunimal/prisma-climate",
            "GITHUB_WORKFLOW": "Observation archive (SMN)",
        }
    )
    assert run is not None
    assert run["run_id"] == "43470000001"
    assert run["event"] == "schedule"
    assert run["scheduled_cron"] == "17 7 * * *"
    assert run["run_url"].endswith("/actions/runs/43470000001")
    assert capture.run_block_from_env({}) is None


def test_endpoints_are_ssl_smn_only(capture) -> None:
    for dato in capture.ALL_DATOS:
        assert capture.url_for(dato).startswith("https://ssl.smn.gob.ar/dpd/zipopendata.php?dato=")
    with pytest.raises(ValueError, match="unknown payload"):
        capture.url_for("estaciones")
    with pytest.raises(ValueError, match="unknown payload"):
        capture.url_for("precipitacion")


def test_fetch_is_one_plain_request_to_ssl_smn(capture) -> None:
    calls: list[str] = []

    class FakeResponse:
        content = make_zip("observaciones20261110.txt", OBSERVACIONES_TEXT)
        status_code = 200
        headers = {"Content-Type": "application/zip"}

        def raise_for_status(self) -> None:
            return None

    def fake_get(url: str, timeout: int) -> FakeResponse:
        calls.append(url)
        assert timeout == 60
        return FakeResponse()

    payload, meta = capture.fetch_payload("observaciones", get=fake_get)
    assert calls == ["https://ssl.smn.gob.ar/dpd/zipopendata.php?dato=observaciones"]
    assert payload == FakeResponse.content
    assert meta == {"http_status": "200", "content_type": "application/zip"}


def test_main_requires_the_actions_secret_to_upload(tmp_path: Path, monkeypatch, capture) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HF_DATASET_REPO", raising=False)
    zip_path = tmp_path / "regtemp.zip"
    zip_path.write_bytes(make_zip("registro_temperatura365d_smn.txt", REGTEMP_TEXT))
    code = capture.main(
        ["--payloads", "regtemp", "--local-zip", str(zip_path), "--out", str(tmp_path), "--upload"]
    )
    assert code == 2


def test_main_stages_locally_without_touching_hugging_face(
    tmp_path: Path, monkeypatch, capture
) -> None:
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HF_DATASET_REPO", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    zip_path = tmp_path / "src.zip"
    zip_path.write_bytes(make_zip("datohorario20261112.txt", DATOHORARIO_TEXT))
    out = tmp_path / "staged"
    code = capture.main(
        [
            "--payloads",
            "datohorario",
            "--local-zip",
            str(zip_path),
            "--out",
            str(out),
            "--retrieved-at",
            "2026-11-13T07:17:00Z",
        ]
    )
    assert code == 0
    payload = out / "datohorario" / "2026-11-12" / "datohorario.zip"
    manifest = out / "datohorario" / "2026-11-12" / "manifest.json"
    assert payload.is_file() and manifest.is_file()
    body = json.loads(manifest.read_text(encoding="utf-8"))
    assert body["capture_key"] == "2026-11-12"
    assert body["retrieved_at"] == "2026-11-13T07:17:00Z"
    assert body["hf_upload"] == "staged"
    assert body["requests_used"] == 0
    assert "github_run" not in body
    assert payload.read_bytes() == zip_path.read_bytes()


def test_main_uploads_once_and_repeats_are_a_noop(
    tmp_path: Path, monkeypatch, capture
) -> None:
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setenv("HF_DATASET_REPO", "Akunimal/prisma-climate")
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    zip_path = tmp_path / "src.zip"
    zip_path.write_bytes(make_zip("observaciones20261110.txt", OBSERVACIONES_TEXT))
    out = tmp_path / "staged"

    class FakeHfApi:
        present: set[str] = set()
        commits: list[list[str]] = []

        def __init__(self, token: str | None = None) -> None:
            self.token = token

        def create_repo(self, repo: str, repo_type: str | None = None, exist_ok: bool = False):
            return None

        def file_exists(self, repo: str, target: str, repo_type: str | None = None) -> bool:
            return target in self.present

        def upload_folder(
            self, folder_path: str, path_in_repo: str, **_kwargs
        ) -> None:
            files = sorted(p.name for p in Path(folder_path).iterdir())
            self.commits.append([f"{path_in_repo}/{name}" for name in files])
            self.present.update(f"{path_in_repo}/{name}" for name in files)

    FakeHfApi.present.clear()
    FakeHfApi.commits.clear()
    fake_hub = types.ModuleType("huggingface_hub")
    fake_hub.HfApi = FakeHfApi  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hub)

    argv = [
        "--payloads",
        "observaciones",
        "--local-zip",
        str(zip_path),
        "--out",
        str(out),
        "--upload",
    ]
    assert capture.main(argv) == 0
    assert FakeHfApi.commits == [
        [
            "observations/smn/observaciones/2026-11-10/manifest.json",
            "observations/smn/observaciones/2026-11-10/observaciones.zip",
        ]
    ], "payload and manifest must leave in one commit"
    assert capture.main(argv) == 0
    assert len(FakeHfApi.commits) == 1, "a repeat must not commit the canonical capture again"
    assert all(path.startswith("observations/smn/") for c in FakeHfApi.commits for path in c)
    assert all("forecasts" not in path for c in FakeHfApi.commits for path in c)
    body = json.loads(
        (out / "observaciones" / "2026-11-10" / "manifest.json").read_text(encoding="utf-8")
    )
    assert body["hf_upload"] == "uploaded"
    assert body["requests_used"] == 0


def test_main_completes_a_half_written_folder_in_one_commit(
    tmp_path: Path, monkeypatch, capture
) -> None:
    """payload already on HF, manifest missing: the next run must repair it."""
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setenv("HF_DATASET_REPO", "Akunimal/prisma-climate")
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    zip_path = tmp_path / "src.zip"
    zip_path.write_bytes(make_zip("observaciones20261110.txt", OBSERVACIONES_TEXT))
    out = tmp_path / "staged"

    class HalfWrittenApi:
        present: set[str] = {"observations/smn/observaciones/2026-11-10/observaciones.zip"}
        commits: list[list[str]] = []

        def __init__(self, token: str | None = None) -> None:
            self.token = token

        def create_repo(self, repo: str, repo_type: str | None = None, exist_ok: bool = False):
            return None

        def file_exists(self, repo: str, target: str, repo_type: str | None = None) -> bool:
            return target in self.present

        def upload_folder(
            self, folder_path: str, path_in_repo: str, **_kwargs
        ) -> None:
            files = sorted(p.name for p in Path(folder_path).iterdir())
            self.commits.append([f"{path_in_repo}/{name}" for name in files])
            self.present.update(f"{path_in_repo}/{name}" for name in files)

    HalfWrittenApi.present = {
        "observations/smn/observaciones/2026-11-10/observaciones.zip"
    }
    HalfWrittenApi.commits = []
    fake_hub = types.ModuleType("huggingface_hub")
    fake_hub.HfApi = HalfWrittenApi  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hub)

    argv = [
        "--payloads",
        "observaciones",
        "--local-zip",
        str(zip_path),
        "--out",
        str(out),
        "--upload",
    ]
    assert capture.main(argv) == 0
    assert len(HalfWrittenApi.commits) == 1, "the repair must be exactly one commit"
    manifest_target = "observations/smn/observaciones/2026-11-10/manifest.json"
    assert manifest_target in HalfWrittenApi.present, "the half-written folder must be completed"
    # A repeat now sees both files and must be a no-op.
    assert capture.main(argv) == 0
    assert len(HalfWrittenApi.commits) == 1


def test_empty_daily_payload_is_reported_as_not_available_yet(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    """An empty member (payload served before the day's rows exist) is not a loss."""
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.delenv("HF_DATASET_REPO", raising=False)
    zip_path = tmp_path / "src.zip"
    zip_path.write_bytes(make_zip("datohorario20261113.txt", ""))
    out = tmp_path / "staged"
    code = capture.main(
        ["--payloads", "datohorario", "--local-zip", str(zip_path), "--out", str(out)]
    )
    assert code == 0, "no data rows yet must not fail the run"
    err = capsys.readouterr().err
    assert "datohorario: not available yet: payload carries no data rows" in err
    assert "not a lost day, a later slot will retry" in err
    assert "http_status: n/a (local zip)" in err
    assert f"byte_size: {len(zip_path.read_bytes())}" in err
    assert "sha256: " in err
    assert "zip_members: datohorario20261113.txt" in err
    assert not (out / "datohorario").exists(), "a not-available payload is never staged"


def test_no_fecha_logs_http_status_content_type_size_sha_and_members(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    """Header-only daily payload: full diagnostics before the distinct report."""
    payload = make_zip("datohorario20261113.txt", "FECHA HORA TEMP NOMBRE\n")
    monkeypatch.setattr(
        capture,
        "fetch_payload",
        lambda _dato, **_kwargs: (
            payload,
            {"http_status": "200", "content_type": "application/octet-stream"},
        ),
    )
    out = tmp_path / "staged"
    code = capture.main(["--payloads", "datohorario", "--out", str(out)])
    assert code == 0, "a header-only daily skeleton is not available yet, not a failure"
    err = capsys.readouterr().err
    assert "payload diagnostics:" in err
    assert "http_status: 200" in err
    assert "content_type: application/octet-stream" in err
    assert f"byte_size: {len(payload)}" in err
    assert f"sha256: {hashlib.sha256(payload).hexdigest()}" in err
    assert "zip_members: datohorario20261113.txt" in err
    assert "not available yet" in err


def test_unexpected_daily_payload_fails_with_diagnostics_and_five_lines(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    """Content that is neither empty nor an SMN skeleton stays a hard failure."""
    junk = "".join(f"line {i}\n" for i in range(1, 9))
    payload = make_zip("datohorario20261113.txt", junk)
    monkeypatch.setattr(
        capture,
        "fetch_payload",
        lambda _dato, **_kwargs: (
            payload,
            {"http_status": "200", "content_type": "text/plain"},
        ),
    )
    out = tmp_path / "staged"
    code = capture.main(["--payloads", "datohorario", "--out", str(out)])
    assert code == 1
    err = capsys.readouterr().err
    assert (
        "datohorario: capture failed: datohorario payload carries no parseable FECHA value"
        in err
    )
    assert "payload diagnostics:" in err
    assert "http_status: 200" in err
    assert "line5: 'line 5'" in err
    assert "line6:" not in err, "only the first 5 member lines are logged"
    assert "not available yet" not in err


def test_regtemp_without_data_rows_stays_a_failure(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    """regtemp is a rolling 365-day window with no same-day retry: empty fails."""
    payload = make_zip(
        "registro_temperatura365d_smn.txt", "FECHA TMAX TMIN NOMBRE\n"
    )
    monkeypatch.setattr(
        capture,
        "fetch_payload",
        lambda _dato, **_kwargs: (
            payload,
            {"http_status": "200", "content_type": "application/octet-stream"},
        ),
    )
    out = tmp_path / "staged"
    code = capture.main(["--payloads", "regtemp", "--out", str(out)])
    assert code == 1
    err = capsys.readouterr().err
    assert "regtemp: capture failed: regtemp payload carries no parseable FECHA value" in err
    assert "payload diagnostics:" in err


REGTEMP_MEMBER = "registro_temperatura365d_smn.txt"
RELEASE_TAG = "observations-regtemp-2026-11-10"


class _FakeHfApi:
    """Minimal HfApi double: records commits, remembers what is present."""

    present: set[str] = set()
    commits: list[list[str]] = []

    def __init__(self, token: str | None = None) -> None:
        self.token = token

    def create_repo(self, repo: str, repo_type: str | None = None, exist_ok: bool = False):
        return None

    def file_exists(self, repo: str, target: str, repo_type: str | None = None) -> bool:
        return target in self.present

    def upload_folder(self, folder_path: str, path_in_repo: str, **_kwargs) -> None:
        files = sorted(p.name for p in Path(folder_path).iterdir())
        self.commits.append([f"{path_in_repo}/{name}" for name in files])
        self.present.update(f"{path_in_repo}/{name}" for name in files)


def _install_fake_hub(monkeypatch, present: set[str] | None = None):
    cls = type("FakeHfApi", (_FakeHfApi,), {})
    cls.present = set(present or ())
    cls.commits = []
    fake_hub = types.ModuleType("huggingface_hub")
    fake_hub.HfApi = cls  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake_hub)
    return cls


def _release_dir(
    root: Path,
    payload: bytes,
    *,
    sha256_zip: str | None = None,
    retrieved_at: str = "2026-11-12T01:41:32Z",
) -> Path:
    release = root / "release"
    release.mkdir(parents=True, exist_ok=True)
    (release / "regtemp.zip").write_bytes(payload)
    body = {
        "sha256_zip": (
            sha256_zip if sha256_zip is not None else hashlib.sha256(payload).hexdigest()
        ),
        "retrieved_at": retrieved_at,
    }
    (release / "manifest.json").write_text(json.dumps(body), encoding="utf-8")
    return release


def _release_argv(release: Path, out: Path, payload: bytes, *, upload: bool) -> list[str]:
    argv = [
        "--payloads",
        "regtemp",
        "--release-assets",
        str(release),
        "--release-tag",
        RELEASE_TAG,
        "--expected-sha256",
        hashlib.sha256(payload).hexdigest(),
        "--out",
        str(out),
    ]
    if upload:
        argv.append("--upload")
    return argv


def test_member_sha256_hashes_the_member_bytes(capture) -> None:
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    assert capture.member_sha256(payload) == hashlib.sha256(
        REGTEMP_TEXT.encode("latin-1")
    ).hexdigest()


def test_release_mode_publishes_the_zip_and_a_regenerated_manifest(
    tmp_path: Path, monkeypatch, capture
) -> None:
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setenv("HF_DATASET_REPO", "Akunimal/prisma-climate")
    monkeypatch.setenv("GITHUB_REPOSITORY", "Akunimal/prisma-climate")
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload)
    api = _install_fake_hub(monkeypatch)
    out = tmp_path / "staged"

    argv = _release_argv(release, out, payload, upload=True)
    argv += ["--expected-member-sha256", capture.member_sha256(payload)]
    assert capture.main(argv) == 0

    assert api.commits == [
        [
            "observations/smn/regtemp/2026-11-10/manifest.json",
            "observations/smn/regtemp/2026-11-10/regtemp.zip",
        ]
    ], "payload and manifest must leave in one commit"
    body = json.loads(
        (out / "regtemp" / "2026-11-10" / "manifest.json").read_text(encoding="utf-8")
    )
    assert body["capture_key"] == "2026-11-10"
    assert body["sha256_zip"] == hashlib.sha256(payload).hexdigest()
    assert body["retrieved_at"] == "2026-11-12T01:41:32Z"
    assert body["requests_used"] == 0
    assert body["hf_upload"] == "uploaded"
    assert body["retrieval"]["mode"] == "local"
    assert body["retrieval"]["retrieved_at"] == "2026-11-12T01:41:32Z"
    assert body["publication"]["channel"] == "github_release_mirror"
    assert body["publication"]["release_tag"] == RELEASE_TAG
    assert body["publication"]["release_url"] == (
        f"https://github.com/Akunimal/prisma-climate/releases/tag/{RELEASE_TAG}"
    )
    assert body["publication"]["release_manifest_sha256"] == hashlib.sha256(
        (release / "manifest.json").read_bytes()
    ).hexdigest()
    assert body["publication"]["published_at"].endswith("Z")


def test_release_mode_refuses_a_zip_that_disagrees_with_its_manifest(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload, sha256_zip="0" * 64)
    api = _install_fake_hub(monkeypatch)

    code = capture.main(_release_argv(release, tmp_path / "staged", payload, upload=True))
    assert code == 1
    assert api.commits == []
    assert "does not match the sha256_zip recorded in its manifest" in capsys.readouterr().err


def test_release_mode_refuses_a_pinned_sha_mismatch(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload)
    api = _install_fake_hub(monkeypatch)
    argv = _release_argv(release, tmp_path / "staged", payload, upload=True)
    argv[argv.index("--expected-sha256") + 1] = "0" * 64

    assert capture.main(argv) == 1
    assert api.commits == []
    assert "does not match the pinned" in capsys.readouterr().err


def test_release_mode_refuses_a_member_sha_mismatch(
    tmp_path: Path, monkeypatch, capture, capsys
) -> None:
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload)
    out = tmp_path / "staged"
    argv = _release_argv(release, out, payload, upload=False)
    argv += ["--expected-member-sha256", "0" * 64]

    assert capture.main(argv) == 1
    assert "does not match the pinned" in capsys.readouterr().err
    assert not (out / "regtemp" / "2026-11-10").exists()


def test_release_mode_skips_a_capture_already_published(
    tmp_path: Path, monkeypatch, capture
) -> None:
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setenv("HF_DATASET_REPO", "Akunimal/prisma-climate")
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload)
    api = _install_fake_hub(
        monkeypatch,
        present={
            "observations/smn/regtemp/2026-11-10/regtemp.zip",
            "observations/smn/regtemp/2026-11-10/manifest.json",
        },
    )
    argv = _release_argv(release, tmp_path / "staged", payload, upload=True)
    argv += ["--expected-member-sha256", capture.member_sha256(payload)]

    assert capture.main(argv) == 0
    assert api.commits == [], "an already-published capture is never overwritten"


def test_release_mode_requires_one_payload_and_a_tag(
    tmp_path: Path, capture, capsys
) -> None:
    payload = make_zip(REGTEMP_MEMBER, REGTEMP_TEXT)
    release = _release_dir(tmp_path, payload)
    two_payloads = capture.main(
        [
            "--payloads",
            "regtemp",
            "observaciones",
            "--release-assets",
            str(release),
            "--release-tag",
            RELEASE_TAG,
        ]
    )
    assert two_payloads == 1
    no_tag = capture.main(
        ["--payloads", "regtemp", "--release-assets", str(release)]
    )
    assert no_tag == 1
    err = capsys.readouterr().err
    assert "exactly one --payloads entry" in err
    assert "--release-assets requires --release-tag" in err

    assert "not available yet" not in err


def test_fetch_retries_transient_503_with_backoff(capture) -> None:
    import requests

    calls: list[str] = []
    sleeps: list[float] = []
    ok_bytes = make_zip("observaciones20261110.txt", OBSERVACIONES_TEXT)

    class Fail503Response:
        status_code = 503
        headers = {"Content-Type": "text/html"}
        content = b"Service Unavailable"

        def raise_for_status(self) -> None:
            raise requests.HTTPError("503 Server Error", response=self)  # type: ignore[arg-type]

    class OkResponse:
        status_code = 200
        headers = {"Content-Type": "application/zip"}
        content = ok_bytes

        def raise_for_status(self) -> None:
            return None

    def fake_get(url: str, timeout: int):
        calls.append(url)
        assert timeout == 60
        if len(calls) < 3:
            return Fail503Response()
        return OkResponse()

    payload, meta = capture.fetch_payload(
        "observaciones",
        get=fake_get,
        max_attempts=4,
        retry_delay=2.0,
        sleep=sleeps.append,
    )
    assert len(calls) == 3
    assert sleeps == [2.0, 4.0]
    assert payload == ok_bytes
    assert meta == {"http_status": "200", "content_type": "application/zip"}


def test_fetch_retries_connection_error_until_max_attempts(capture) -> None:
    import requests

    calls = 0
    sleeps: list[float] = []

    def fake_get(url: str, timeout: int):
        nonlocal calls
        calls += 1
        raise requests.ConnectionError("transient reset")

    with pytest.raises(requests.ConnectionError):
        capture.fetch_payload(
            "datohorario",
            get=fake_get,
            max_attempts=3,
            retry_delay=1.5,
            sleep=sleeps.append,
        )
    assert calls == 3
    assert sleeps == [1.5, 3.0]


def test_fetch_does_not_retry_non_retryable_404(capture) -> None:
    import requests

    calls = 0
    sleeps: list[float] = []

    class Fail404Response:
        status_code = 404
        headers = {"Content-Type": "text/plain"}
        content = b"Not Found"

        def raise_for_status(self) -> None:
            raise requests.HTTPError("404 Not Found", response=self)  # type: ignore[arg-type]

    def fake_get(url: str, timeout: int):
        nonlocal calls
        calls += 1
        return Fail404Response()

    with pytest.raises(requests.HTTPError):
        capture.fetch_payload(
            "regtemp",
            get=fake_get,
            max_attempts=3,
            retry_delay=1.0,
            sleep=sleeps.append,
        )
    assert calls == 1
    assert sleeps == []
