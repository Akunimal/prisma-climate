"""Capture SMN open-data payloads and archive them under ``observations/smn/``.

Used by ``.github/workflows/observations.yml`` (network captures) and by the
observations leg of ``.github/workflows/hf-backfill.yml`` (a capture retrieved
once, published through a GitHub Release and mirrored from those assets). The
Hugging Face write token stays an Actions secret: every upload happens in CI,
this script is never run with the token locally, and neither workflow commits to
``main`` — a run's identity travels in the manifest it writes to Hugging Face
instead of in a heartbeat commit.

Keying rules, identical for all three payloads:

- the target day is read from the payload's ``FECHA`` (an 8-digit local calendar
  date, DDMMYYYY) and never from the runner clock, so a re-run resolves to the
  same target instead of minting a duplicate;
- an existing target is skipped only when BOTH ``<dato>.zip`` and
  ``manifest.json`` are present, and the two files are always uploaded in ONE
  commit, so a failed second upload can never leave a folder that a later run
  mistakes for a finished capture (a half-written folder is completed, not
  hidden); the first capture of a day is still canonical and frozen;
- targets live under ``observations/smn/<dato>/<date>/`` and never under
  ``forecasts/``, which stays reserved for issue-dated forecasts;
- ``regtemp`` serves a rolling 365-day window, so its key is the window's LAST
  FECHA read from the payload; ``retrieved_at`` lives in ``manifest.json``,
  never in the path.

``--release-assets`` publishes one already-captured ZIP instead of fetching it:
the ZIP and the staged ``manifest.json`` come from a GitHub Release, the sha256
of the ZIP and of its text member are re-checked against the pinned values, the
retrieval instant is read from the Release manifest, and the manifest written to
Hugging Face is regenerated here (never hand-edited) with ``retrieval`` and
``publication`` blocks recording the local origin and the Release channel.

Requests: only ``ssl.smn.gob.ar``, a plain HTTP client (default headers), at
most three per run (``regtemp``, ``datohorario``, ``observaciones``). Licence of
the payloads: CC BY 2.5 AR with attribution to the Servicio Meteorológico
Nacional — the dataset-level cc-by-4.0 tag covers ``forecasts/`` only.

Failure diagnostics: when a payload yields no parseable FECHA, the run log
receives the HTTP status, content type, byte size, sha256, the ZIP member
names and the first 5 lines of each member BEFORE the outcome is decided —
printed to the log only, never written to Actions artifacts. A DAILY payload
with no data rows yet (an empty or header-only member: the served file can
exist before the local day's rows are written) is reported distinctly as
``not available yet`` and does not fail the run: it is not a lost day —
``scripts/check_observation_gaps.py`` flags those — and a later slot simply
retries.

    uv run --project backend --with huggingface_hub \\
        python scripts/capture_observations.py --payloads datohorario observaciones --upload
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

SMN_HOST = "ssl.smn.gob.ar"
BASE_URL = f"https://{SMN_HOST}/dpd/zipopendata.php?dato="
TIMEOUT = 60
RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
DEFAULT_MAX_ATTEMPTS = 4
DEFAULT_RETRY_DELAY = 2.0

DAILY_DATOS = ("datohorario", "observaciones")
ALL_DATOS = ("regtemp", "datohorario", "observaciones")

PREFIX = "observations/smn"

ATTRIBUTION = "Servicio Meteorológico Nacional (SMN Argentina)"
LICENCE = "CC BY 2.5 AR"
LICENCE_URL = "https://creativecommons.org/licenses/by/2.5/ar/legalcode"
LICENCE_SOURCES = [
    (
        "PAD_legales.pdf, Terminos y Condiciones de Uso, Propiedad Intelectual: "
        "'El SMN licencia todos sus contenidos bajo la licencia Creative Commons "
        "Atribucion 2.5 Argentina'"
    ),
    (
        "Infoleg disp25.pdf, Politica de Datos del SMN, section 4.A: web-accessible "
        "SMN data are Datos Abiertos under CC BY 2.5 AR with attribution to the SMN"
    ),
]

# The regtemp capture the published discrepancy results were computed from. Its
# window is the only one a later rolling-window snapshot cannot reproduce.
PRIOR_CAPTURE = {
    "target": f"{PREFIX}/regtemp/2026-11-10/",
    "retrieved_at": "2026-11-12T01:41:32Z",
    "window": {"first": "2025-11-11", "last": "2026-11-10", "distinct_days": 365},
    "data_rows": 42953,
    "sha256_zip": "28b166d87e618df127cb2e7bb932e4b6c813b0ab4e489e860cc542bf5902af98",
    "note": (
        "captured locally 2026-11-12T01:41:32Z and published to the Hugging Face "
        "dataset through the GitHub Release mirror (tag observations-regtemp-"
        "2026-11-10); it is the file the published discrepancy results and the "
        "frozen climatology adjustment were computed from and it cannot be "
        "re-fetched, because the endpoint serves a rolling 365-day window"
    ),
}

_FECHA_RE = re.compile(r"^[ \t]*(\d{8})(?!\d)")


def url_for(dato: str) -> str:
    """Endpoint URL for an allowed payload name (ssl.smn.gob.ar only)."""
    if dato not in ALL_DATOS:
        raise ValueError(f"unknown payload {dato!r}; allowed: {', '.join(ALL_DATOS)}")
    return BASE_URL + dato


def fetch_payload(
    dato: str,
    *,
    get: Callable[..., requests.Response] = requests.get,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    retry_delay: float = DEFAULT_RETRY_DELAY,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[bytes, dict[str, str]]:
    """Plain GET with default headers against ssl.smn.gob.ar only.

    Retries transient HTTP 429/5xx and connection/timeout errors with
    exponential backoff. Returns the body plus response metadata for failure
    diagnostics.
    """
    url = url_for(dato)
    if urlsplit(url).hostname != SMN_HOST:
        raise ValueError(f"refusing to fetch {url}: only {SMN_HOST} is allowed")
    for attempt in range(1, max_attempts + 1):
        try:
            response = get(url, timeout=TIMEOUT)
            response.raise_for_status()
            meta = {
                "http_status": str(response.status_code),
                "content_type": response.headers.get("Content-Type", ""),
            }
            return response.content, meta
        except requests.RequestException as exc:
            is_http = isinstance(exc, requests.HTTPError)
            status = exc.response.status_code if is_http and exc.response is not None else None
            if (is_http and status not in RETRYABLE_STATUS_CODES) or attempt == max_attempts:
                raise
            wait = retry_delay * (2 ** (attempt - 1))
            print(
                f"{dato}: attempt {attempt}/{max_attempts} failed ({exc}); retrying in {wait:.1f}s",
                file=sys.stderr,
            )
            sleep(wait)
    raise AssertionError("unreachable")


def read_member(payload: bytes) -> tuple[str, str]:
    """Return (member name, latin-1 text) of the single file inside the ZIP."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.namelist()
        if len(members) != 1:
            raise ValueError(f"expected exactly one member in the payload, found {len(members)}")
        return members[0], archive.read(members[0]).decode("latin-1")


def member_sha256(payload: bytes) -> str:
    """sha256 of the ZIP's single member, byte for byte (no decode round-trip)."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = archive.namelist()
        if len(members) != 1:
            raise ValueError(f"expected exactly one member in the payload, found {len(members)}")
        return hashlib.sha256(archive.read(members[0])).hexdigest()


def read_release_manifest(path: Path) -> dict:
    """The staged manifest shipped as a Release asset (provenance of a capture)."""
    body = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise TypeError(f"{path} does not hold a JSON object")
    return body


def parse_fechas(text: str) -> list[date]:
    """Every ``FECHA`` (DDMMYYYY, local calendar day) in payload order.

    The value must sit at the start of the line (after optional blanks) and must
    be a real calendar date, so headers, unit rows and separator rows are
    ignored instead of guessed at.
    """
    dates: list[date] = []
    for line in text.splitlines():
        match = _FECHA_RE.match(line)
        if match is None:
            continue
        try:
            dates.append(datetime.strptime(match.group(1), "%d%m%Y").date())
        except ValueError:
            continue
    return dates


def fields_of(text: str) -> list[str]:
    """Column names from the payload's own header line (the one holding FECHA)."""
    for line in text.splitlines():
        if "FECHA" in line:
            return line.split()
    raise ValueError("no header line with FECHA found in the payload")


def has_no_data_rows(text: str) -> bool:
    """Empty member, or an SMN skeleton: header present, data rows not written yet.

    Only meaningful once ``parse_fechas`` has found nothing — then either the
    member is blank or it holds the FECHA header with zero rows, which is the
    shape of a payload served before the local day's rows exist.
    """
    return not text.strip() or "FECHA" in text


def print_payload_diagnostics(
    dato: str, payload: bytes, meta: Mapping[str, str], member: str, text: str
) -> None:
    """Log everything needed to judge an unparseable payload, before the outcome.

    Run log only: nothing here is written to Actions artifacts, and the raw
    payload itself is never printed — only its size, checksum and leading lines.
    """
    lines = text.splitlines()
    out = [
        f"{dato}: payload diagnostics:",
        f"  http_status: {meta.get('http_status', 'n/a')}",
        f"  content_type: {meta.get('content_type', 'n/a')}",
        f"  byte_size: {len(payload)}",
        f"  sha256: {hashlib.sha256(payload).hexdigest()}",
        f"  zip_members: {member}",
        f"  member {member}: {len(lines)} line(s); first 5 lines:",
    ]
    if not lines:
        out.append("    (no lines)")
    out.extend(f"    line{i}: {line!r}" for i, line in enumerate(lines[:5], start=1))
    print("\n".join(out), file=sys.stderr)


def target_dir(dato: str, key: str) -> str:
    """HF directory of one capture — observations/ only, never forecasts/."""
    if dato not in ALL_DATOS:
        raise ValueError(f"unknown payload {dato!r}; allowed: {', '.join(ALL_DATOS)}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", key):
        raise ValueError(f"refusing malformed capture date {key!r}")
    return f"{PREFIX}/{dato}/{key}"


def key_for(dato: str, dates: Sequence[date]) -> str:
    """Capture date from the payload's FECHA values, never from the clock.

    Daily payloads must hold exactly one distinct local day (the endpoint serves
    the latest completed day and ignores ``fecha``), otherwise the payload is
    not the single day it claims to be. ``regtemp`` is keyed by the last FECHA of
    the served window.
    """
    if not dates:
        raise ValueError(f"{dato} payload carries no parseable FECHA value")
    distinct = sorted(set(dates))
    if dato in DAILY_DATOS:
        if len(distinct) != 1:
            raise ValueError(
                f"{dato} payload carries {len(distinct)} distinct FECHA values "
                f"({', '.join(d.isoformat() for d in distinct)}); one capture must be one local day"
            )
        return distinct[0].isoformat()
    if dato == "regtemp":
        return distinct[-1].isoformat()
    raise ValueError(f"unknown payload {dato!r}; allowed: {', '.join(ALL_DATOS)}")


def day_convention_evidence(dato: str, member: str, key: str) -> str:
    if dato in DAILY_DATOS:
        return (
            f"FECHA is an 8-digit local calendar date DDMMYYYY with no hour column; "
            f"{member} carries exactly one distinct value ({key}) covering hours of "
            "that local calendar day, so a day is the local calendar day"
        )
    return (
        "FECHA is an 8-digit local calendar date DDMMYYYY with no hour column and "
        "one row per station-day, so the served window spans local calendar days"
    )


def prior_capture_block(dato: str, window_first: str, sha256_zip: str) -> dict | None:
    """Relation of a regtemp window to the 2026-11-12 capture it cannot repeat.

    Returns ``None`` when the manifest being written IS that capture, so the
    folder uploaded by the owner does not compare itself with itself.
    """
    if dato != "regtemp" or sha256_zip == PRIOR_CAPTURE["sha256_zip"]:
        return None
    first = date.fromisoformat(window_first)
    prior_first = date.fromisoformat(PRIOR_CAPTURE["window"]["first"])
    gap_days = (first - prior_first).days
    if gap_days > 0:
        note = (
            f"window starts {gap_days} day(s) later than the 2026-11-12 capture "
            f"(window {PRIOR_CAPTURE['window']['first']} to "
            f"{PRIOR_CAPTURE['window']['last']}): the earlier days have rolled off "
            "the rolling 365-day window, so this snapshot does not repeat them and "
            "the two are not a day-for-day superset"
        )
    elif gap_days == 0:
        note = "window starts on the same day as the 2026-11-12 capture"
    else:
        note = (
            "window starts earlier than the 2026-11-12 capture; unexpected for a "
            "rolling 365-day window — verify before relying on either snapshot"
        )
    return {
        "target": PRIOR_CAPTURE["target"],
        "retrieved_at": PRIOR_CAPTURE["retrieved_at"],
        "window": dict(PRIOR_CAPTURE["window"]),
        "data_rows": PRIOR_CAPTURE["data_rows"],
        "sha256_zip": PRIOR_CAPTURE["sha256_zip"],
        "window_starts_later": gap_days > 0,
        "gap_days": gap_days,
        "note": note,
        "source_note": PRIOR_CAPTURE["note"],
    }


def run_block_from_env(env: Mapping[str, str]) -> dict | None:
    """Identity of the Actions run that produced this manifest.

    The observation workflow never commits to main, so this block is where its
    run status is recorded.
    """
    run_id = env.get("GITHUB_RUN_ID")
    if not run_id:
        return None
    server = env.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    repository = env.get("GITHUB_REPOSITORY", "")
    return {
        "workflow": env.get("GITHUB_WORKFLOW", ""),
        "workflow_file": env.get("GITHUB_WORKFLOW_REF", ""),
        "run_id": run_id,
        "run_attempt": env.get("GITHUB_RUN_ATTEMPT", ""),
        "event": env.get("GITHUB_EVENT_NAME", ""),
        "scheduled_cron": env.get("SCHEDULED_CRON") or None,
        "head_sha": env.get("GITHUB_SHA", ""),
        "run_url": f"{server}/{repository}/actions/runs/{run_id}" if repository else None,
    }


def build_manifest(
    *,
    dato: str,
    member: str,
    key: str,
    dates: Sequence[date],
    fields: Sequence[str],
    payload: bytes,
    retrieved_at: datetime,
    upload_status: str,
    requests_used: int = 1,
    env: Mapping[str, str] | None = None,
    retrieval: Mapping[str, object] | None = None,
    publication: Mapping[str, object] | None = None,
) -> dict:
    """Manifest of one capture: provenance, window, checksum, licence, run."""
    distinct = sorted(set(dates))
    window = {
        "first": distinct[0].isoformat(),
        "last": distinct[-1].isoformat(),
        "distinct_days": len(distinct),
    }
    manifest: dict = {
        "source_id": "smn-argentina",
        "dato": dato,
        "endpoint": url_for(dato),
        "payload_file": f"{dato}.zip",
        "payload_member": member,
        "retrieved_at": retrieved_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "capture_key": key,
        "capture_key_source": (
            "last FECHA of the served window, read from the payload"
            if dato == "regtemp"
            else "the payload's FECHA, read from the payload (the runner clock is never used)"
        ),
        "served_window": window,
        "data_rows": len(dates),
        "sha256_zip": hashlib.sha256(payload).hexdigest(),
        "fields": list(fields),
        "field_layout": (
            "whitespace-separated fixed columns; FECHA is an 8-digit DDMMYYYY local "
            "calendar date in the first column"
        ),
        "day_convention": "local_calendar",
        "day_convention_evidence": day_convention_evidence(dato, member, key),
        "attribution": ATTRIBUTION,
        "licence": LICENCE,
        "licence_url": LICENCE_URL,
        "licence_sources": list(LICENCE_SOURCES),
        "licence_scope": (
            "applies to this observations/smn/ prefix; the dataset-level cc-by-4.0 "
            "tag covers forecasts/ and is a different licence"
        ),
        "hf_target": f"{target_dir(dato, key)}/",
        "hf_upload": upload_status,
        "requests_used": requests_used,
    }
    if retrieval is not None:
        manifest["retrieval"] = dict(retrieval)
    if publication is not None:
        manifest["publication"] = dict(publication)
    prior = prior_capture_block(dato, window["first"], manifest["sha256_zip"])
    if prior is not None:
        manifest["prior_capture"] = prior
    run = run_block_from_env(env if env is not None else os.environ)
    if run is not None:
        manifest["github_run"] = run
    return manifest


def plan_uploads(
    dato: str,
    key: str,
    exists: Callable[[str], bool],
) -> tuple[list[str], list[str]]:
    """Split one capture into files to upload and an already-complete target.

    A capture counts as canonical only when payload AND manifest are both
    present: uploading them in separate commits used to leave a folder with a
    payload but no manifest, and a payload-only skip check then hid that
    half-written folder forever. Anything less than both files is re-uploaded
    (payload and manifest together, in one commit) so the folder is completed
    instead of silently preserved in its broken state.
    """
    directory = target_dir(dato, key)
    payload_target = f"{directory}/{dato}.zip"
    manifest_target = f"{directory}/manifest.json"
    if exists(payload_target) and exists(manifest_target):
        return [], [payload_target, manifest_target]
    return [payload_target, manifest_target], []


def stage_payload(out_root: Path, dato: str, key: str, payload: bytes) -> Path:
    """Write the payload as served under ``<out_root>/<dato>/<key>/``."""
    directory = out_root / dato / key
    directory.mkdir(parents=True, exist_ok=True)
    payload_path = directory / f"{dato}.zip"
    payload_path.write_bytes(payload)
    return payload_path


def stage_manifest(out_root: Path, dato: str, key: str, manifest: Mapping[str, object]) -> Path:
    """Write the manifest next to the payload it describes."""
    directory = out_root / dato / key
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--payloads",
        nargs="+",
        choices=ALL_DATOS,
        default=list(DAILY_DATOS),
        help="payloads to capture (default: the two daily ones)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/observations"),
        help="staging root; raw payloads written here are never committed",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="upload to the Hugging Face dataset (CI only; needs HF_TOKEN and HF_DATASET_REPO)",
    )
    parser.add_argument(
        "--local-zip",
        type=Path,
        default=None,
        help="read a locally captured ZIP instead of fetching (exactly one --payloads entry)",
    )
    parser.add_argument(
        "--retrieved-at",
        default=None,
        help="UTC retrieval instant to record for --local-zip (default: now)",
    )
    parser.add_argument(
        "--release-assets",
        type=Path,
        default=None,
        help=(
            "publish one already-captured ZIP from a GitHub Release asset directory "
            "(<dato>.zip plus manifest.json); exactly one --payloads entry"
        ),
    )
    parser.add_argument(
        "--release-tag",
        default=None,
        help="GitHub Release tag the assets came from (recorded in the published manifest)",
    )
    parser.add_argument(
        "--expected-sha256",
        default=None,
        help="pinned sha256 the Release ZIP must match before anything is uploaded",
    )
    parser.add_argument(
        "--expected-member-sha256",
        default=None,
        help="pinned sha256 the ZIP's text member must match (e.g. a frozen table's input)",
    )
    args = parser.parse_args(argv)

    if args.local_zip is not None and len(args.payloads) != 1:
        print("--local-zip requires exactly one --payloads entry", file=sys.stderr)
        return 1
    if args.local_zip is not None and not args.local_zip.is_file():
        print(f"local ZIP not found: {args.local_zip}", file=sys.stderr)
        return 1

    release_manifest: dict | None = None
    release_manifest_sha: str | None = None
    release_url: str | None = None
    if args.release_assets is not None:
        if len(args.payloads) != 1:
            print("--release-assets requires exactly one --payloads entry", file=sys.stderr)
            return 1
        if args.local_zip is not None:
            print("--release-assets and --local-zip are mutually exclusive", file=sys.stderr)
            return 1
        if not args.release_tag:
            print("--release-assets requires --release-tag", file=sys.stderr)
            return 1
        asset_zip = args.release_assets / f"{args.payloads[0]}.zip"
        asset_manifest = args.release_assets / "manifest.json"
        if not asset_zip.is_file() or not asset_manifest.is_file():
            print(
                f"release assets not found: expected {asset_zip.name} and "
                f"{asset_manifest.name} in {args.release_assets}",
                file=sys.stderr,
            )
            return 1
        release_manifest = read_release_manifest(asset_manifest)
        release_manifest_sha = hashlib.sha256(asset_manifest.read_bytes()).hexdigest()
        recorded = release_manifest.get("sha256_zip")
        actual = hashlib.sha256(asset_zip.read_bytes()).hexdigest()
        if recorded != actual:
            print(
                f"release asset sha256 {actual} does not match the sha256_zip recorded "
                f"in its manifest ({recorded}); refusing to publish",
                file=sys.stderr,
            )
            return 1
        if args.expected_sha256 is not None and actual != args.expected_sha256:
            print(
                f"release asset sha256 {actual} does not match the pinned "
                f"{args.expected_sha256}; refusing to publish",
                file=sys.stderr,
            )
            return 1
        args.local_zip = asset_zip
        if args.retrieved_at is None:
            args.retrieved_at = release_manifest.get("retrieved_at")
        repository = os.environ.get("GITHUB_REPOSITORY", "")
        if repository:
            release_url = (
                f"https://github.com/{repository}/releases/tag/{args.release_tag}"
            )

    token = os.environ.get("HF_TOKEN")
    repo = os.environ.get("HF_DATASET_REPO")
    api = None
    if args.upload:
        if not token or not repo:
            print(
                "HF_TOKEN / HF_DATASET_REPO not configured; observation captures are "
                "uploaded by the workflow in CI, never with a local token.",
                file=sys.stderr,
            )
            return 2
        from huggingface_hub import HfApi  # imported late: only needed when uploading

        api = HfApi(token=token)
        api.create_repo(repo, repo_type="dataset", exist_ok=True)

    failures = 0
    for dato in args.payloads:
        try:
            if args.local_zip is not None:
                payload = args.local_zip.read_bytes()
                meta = {"http_status": "n/a (local zip)", "content_type": "n/a (local zip)"}
            else:
                payload, meta = fetch_payload(dato)
            member, text = read_member(payload)
            if args.expected_member_sha256 is not None:
                actual_member = member_sha256(payload)
                if actual_member != args.expected_member_sha256:
                    print(
                        f"{dato}: member {member} sha256 {actual_member} does not match "
                        f"the pinned {args.expected_member_sha256}; refusing to publish",
                        file=sys.stderr,
                    )
                    failures += 1
                    continue
            dates = parse_fechas(text)
            if not dates:
                print_payload_diagnostics(dato, payload, meta, member, text)
                if dato in DAILY_DATOS and has_no_data_rows(text):
                    # Before the local day closes the served daily file can hold
                    # no rows yet; that is not a lost day (the gap report flags
                    # those), so it is reported distinctly and a later slot
                    # retries. regtemp is a rolling 365-day window with no
                    # same-day retry — an empty one stays a failure.
                    print(
                        f"{dato}: not available yet: payload carries no data rows "
                        f"({member}); not a lost day, a later slot will retry",
                        file=sys.stderr,
                    )
                    continue
                print(
                    f"{dato}: capture failed: "
                    f"{dato} payload carries no parseable FECHA value",
                    file=sys.stderr,
                )
                failures += 1
                continue
            key = key_for(dato, dates)
            fields = fields_of(text)

            if api is not None:
                planned, skipped = plan_uploads(
                    dato, key, lambda target: api.file_exists(repo, target, repo_type="dataset")
                )
                for target in skipped:
                    print(f"skip {target}: already present (first capture is canonical)")
                if not planned:
                    continue

            target = target_dir(dato, key)
            stage_payload(args.out, dato, key, payload)
            if args.retrieved_at is not None:
                retrieved_at = datetime.strptime(args.retrieved_at, "%Y-%m-%dT%H:%M:%SZ").replace(
                    tzinfo=UTC
                )
            else:
                retrieved_at = datetime.now(UTC)
            manifest = build_manifest(
                dato=dato,
                member=member,
                key=key,
                dates=dates,
                fields=fields,
                payload=payload,
                retrieved_at=retrieved_at,
                upload_status="uploaded" if api is not None else "staged",
                requests_used=0 if args.local_zip is not None else 1,
                retrieval=(
                    {
                        "mode": "local",
                        "retrieved_at": release_manifest.get("retrieved_at"),
                        "note": (
                            "retrieved once and kept on the owner's disk; it was not "
                            "uploaded at capture time because the write token never "
                            "leaves CI"
                        ),
                    }
                    if release_manifest is not None
                    else None
                ),
                publication=(
                    {
                        "channel": "github_release_mirror",
                        "release_tag": args.release_tag,
                        "release_url": release_url,
                        "release_manifest_sha256": release_manifest_sha,
                        "published_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "note": (
                            "manifest regenerated by scripts/capture_observations.py from "
                            "the Release assets; the ZIP and its text member were re-verified "
                            "against their sha256 before upload"
                        ),
                    }
                    if release_manifest is not None
                    else None
                ),
            )
            stage_manifest(args.out, dato, key, manifest)
            if api is not None:
                # One commit for the pair: a payload without its manifest must
                # never reach the dataset, not even transiently.
                api.upload_folder(
                    folder_path=str(args.out / dato / key),
                    path_in_repo=target,
                    repo_id=repo,
                    repo_type="dataset",
                    commit_message=f"observation capture {dato} {key} (payload + manifest)",
                )
            print(
                f"{dato}: {key} ({len(dates)} rows, {len(set(dates))} day(s)) -> "
                f"{target}/ [{'uploaded' if api else 'staged'}]"
            )
        except Exception as exc:  # noqa: BLE001 - one failed payload must not block the others
            failures += 1
            print(f"{dato}: capture failed: {exc}", file=sys.stderr)
    if failures:
        print(f"{failures} payload(s) failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
