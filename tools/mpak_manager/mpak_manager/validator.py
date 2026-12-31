"""Full MPAK v1 validator: JSON Schema + spec rules + archive integrity & security checks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from jsonschema import Draft202012Validator

from .schema_utils import ANCHOR_BY_FORMAT, SchemaRegistry

if TYPE_CHECKING:
    from .archive import MpakPackage

_ARCHIVE_PATH_RE = re.compile(r"^(?!/)(?!.*(^|/)\.\.(/|$))(?!.*//)(?!.*\\)[^\x00-\x1f]+$")


@dataclass
class ValidationIssue:
    """A single validation error or warning tied to a logical path in the pack."""

    severity: str  # "error" | "warning"
    location: str  # e.g. "manifest/scores/0", "sync/mix.json", "archive"
    message: str


def check_entry_name(name: str) -> str | None:
    """Validate an archive entry name per SPEC section 3 & 12. Returns error or None."""
    if not name or not _ARCHIVE_PATH_RE.match(name):
        return f"Invalid archive entry path: {name!r}"
    return None


def schema_errors(validator: Draft202012Validator, doc: Any, prefix: str) -> list[ValidationIssue]:
    """Run Draft 2020-12 JSON Schema validation and return structured issues."""
    issues: list[ValidationIssue] = []
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.path)):
        path = "/".join(map(str, err.path))
        loc = f"{prefix}/{path}" if path else prefix
        issues.append(ValidationIssue("error", loc, err.message))
    return issues


def rule_errors_manifest(m: dict[str, Any]) -> list[ValidationIssue]:
    """Check manifest rules that JSON Schema cannot express (mirrors tools/check.py)."""
    issues: list[ValidationIssue] = []
    recs = m.get("recordings", []) if isinstance(m.get("recordings"), list) else []
    scores = m.get("scores", []) if isinstance(m.get("scores"), list) else []
    sids = [t.get("id") for t in scores if isinstance(t, dict)]

    all_ids: list[tuple[Any, str]] = []
    for i, t in enumerate(scores):
        if not isinstance(t, dict):
            continue
        loc_base = f"manifest/scores/{i}"
        parts: list[tuple[dict[str, Any], str, str]] = [(t, f"score {t.get('id')}", loc_base)]
        for j, a in enumerate(t.get("alternates", [])):
            if isinstance(a, dict):
                parts.append((a, f"alternate {a.get('id')}", f"{loc_base}/alternates/{j}"))
        for x, name, loc in parts:
            all_ids.append((x.get("id"), loc))
            if "startPage" in x and "endPage" in x and isinstance(x["endPage"], int) and isinstance(x["startPage"], int):
                if x["endPage"] < x["startPage"]:
                    issues.append(ValidationIssue("error", loc, f"{name}: endPage must be >= startPage"))
            if "pages" in x and "startPage" in x and isinstance(x["pages"], int) and isinstance(x["startPage"], int):
                if x["startPage"] > x["pages"]:
                    issues.append(ValidationIssue("error", loc, f"{name}: startPage exceeds pages"))
            if "pages" in x and "endPage" in x and isinstance(x["pages"], int) and isinstance(x["endPage"], int):
                if x["endPage"] > x["pages"]:
                    issues.append(ValidationIssue("error", loc, f"{name}: endPage exceeds pages"))
            if x is not t and ANCHOR_BY_FORMAT.get(x.get("format")) != ANCHOR_BY_FORMAT.get(t.get("format")):
                issues.append(
                    ValidationIssue(
                        "error",
                        loc,
                        f"{name}: anchor type of {x.get('format')} differs from its parent score {t.get('id')}",
                    )
                )

    seen_sids: set[Any] = set()
    for sid, loc in all_ids:
        if sid in seen_sids:
            issues.append(ValidationIssue("error", loc, f"duplicate score or alternate id: {sid}"))
        seen_sids.add(sid)

    for i, t in enumerate(scores):
        if not isinstance(t, dict):
            continue
        alts = t.get("alternates") if isinstance(t.get("alternates"), list) else []
        for x, loc in [(t, f"manifest/scores/{i}")] + [(a, f"manifest/scores/{i}/alternates/{j}") for j, a in enumerate(alts)]:
            changes = x.get("toneChanges") if isinstance(x, dict) else None
            bars = [c["bar"] for c in changes if isinstance(c, dict) and isinstance(c.get("bar"), int)] if isinstance(changes, list) else []
            if any(b <= a for a, b in zip(bars, bars[1:])):
                issues.append(
                    ValidationIssue("error", f"{loc}/toneChanges", f"{x.get('id')}.toneChanges: bars must be in ascending order, each once")
                )

    seen_gids: set[Any] = set()
    for i, g in enumerate(m.get("rigs", []) if isinstance(m.get("rigs"), list) else []):
        if not isinstance(g, dict) or not isinstance(g.get("id"), str):
            continue
        if g["id"] in seen_gids:
            issues.append(ValidationIssue("error", f"manifest/rigs/{i}", f"duplicate rig id: {g['id']}"))
        seen_gids.add(g["id"])

    rec_ids = [r.get("id") for r in recs if isinstance(r, dict)]
    stem_ids = {
        s.get("id")
        for r in recs
        if isinstance(r, dict) and isinstance(r.get("stems"), list)
        for s in r["stems"]
        if isinstance(s, dict)
    }
    seen_rids: set[Any] = set()
    seen_stem_ids: set[Any] = set()
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            continue
        loc = f"manifest/recordings/{i}"
        rid = r.get("id")
        if rid in seen_rids:
            issues.append(ValidationIssue("error", loc, f"duplicate recording id: {rid}"))
        seen_rids.add(rid)

        if "syncFrom" in r and r["syncFrom"] not in rec_ids:
            issues.append(ValidationIssue("error", loc, f"{rid}.syncFrom names unknown recording {r['syncFrom']}"))
        for st in r.get("stems", []) if isinstance(r.get("stems"), list) else []:
            if not isinstance(st, dict):
                continue
            if st.get("id") in rec_ids:
                issues.append(ValidationIssue("error", loc, f"stem id {st.get('id')} is also a recording id"))
            elif st.get("id") in seen_stem_ids:
                issues.append(ValidationIssue("error", loc, f"duplicate stem id: {st.get('id')}"))
            seen_stem_ids.add(st.get("id"))
        for k in r.get("sync", {}) if isinstance(r.get("sync"), dict) else {}:
            if k not in sids:
                issues.append(ValidationIssue("error", f"{loc}/sync", f"{rid}.sync names unknown score {k}"))
        for k, v in (r.get("scoreTracks", {}) if isinstance(r.get("scoreTracks"), dict) else {}).items():
            if k not in sids:
                issues.append(ValidationIssue("error", f"{loc}/scoreTracks", f"{rid}.scoreTracks names unknown score {k}"))
            if isinstance(v, dict):
                lst = v.get("omits", v.get("only"))
                if "names" in v and isinstance(v["names"], list) and isinstance(lst, list) and len(v["names"]) != len(lst):
                    issues.append(
                        ValidationIssue(
                            "error",
                            f"{loc}/scoreTracks/{k}",
                            f"{rid}.scoreTracks.{k}: names must have one name for each index",
                        )
                    )
        for w in r.get("without", []) if isinstance(r.get("without"), list) else []:
            t = next((x for x in recs if isinstance(x, dict) and x.get("id") == w), None)
            nested = w in stem_ids
            if t is None and not nested:
                issues.append(ValidationIssue("error", loc, f"{rid}.without names unknown recording {w}"))
            elif t is None and any(isinstance(x, dict) and x.get("id") == w for x in (r.get("stems") if isinstance(r.get("stems"), list) else [])):
                issues.append(ValidationIssue("error", loc, f"{rid}.without names {w}, a stem of itself"))
            elif t is not None and t.get("role") != "stem":
                issues.append(ValidationIssue("error", loc, f"{rid}.without names {w}, which is not a stem"))

        sids_src = [s.get("id") for s in r.get("sources", []) if isinstance(s, dict) and "id" in s]
        for j, s in enumerate(r.get("sources", []) if isinstance(r.get("sources"), list) else []):
            if not isinstance(s, dict):
                continue
            sloc = f"{loc}/sources/{j}"
            if "derivedFrom" in s and s["derivedFrom"] not in sids_src:
                issues.append(ValidationIssue("error", sloc, f"{rid}: derivedFrom names unknown source {s['derivedFrom']}"))
            if s.get("type") == "embedded" and "score" in s and s["score"] not in sids:
                issues.append(ValidationIssue("error", sloc, f"{rid}: source names unknown score {s['score']}"))
            if s.get("type") == "url" and isinstance(s.get("url"), str) and s["url"].startswith("http://"):
                issues.append(
                    ValidationIssue("warning", sloc, f"{rid}: unencrypted http:// URL source (SPEC §12 recommends https)")
                )
    return issues


def rule_errors_sync(s: dict[str, Any], loc: str, score_format: str | None = None) -> list[ValidationIssue]:
    """Check sync file rules (strictly increasing timeMs, matching anchorType)."""
    issues: list[ValidationIssue] = []
    pts = s.get("points", [])
    if isinstance(pts, list):
        # Version 2 sync files hold bare numbers (seconds); version 1 holds objects with timeMs.
        times = [
            p if isinstance(p, (int, float)) else p["timeMs"]
            for p in pts
            if isinstance(p, (int, float)) or (isinstance(p, dict) and isinstance(p.get("timeMs"), (int, float)))
        ]
        if any(b <= a for a, b in zip(times, times[1:])):
            issues.append(ValidationIssue("error", loc, "times not strictly increasing"))
    if score_format and ANCHOR_BY_FORMAT.get(score_format) != s.get("anchorType"):
        issues.append(
            ValidationIssue(
                "error",
                loc,
                f"anchorType {s.get('anchorType')} does not match score format {score_format}",
            )
        )
    return issues


def rule_errors_beats(b: dict[str, Any], loc: str) -> list[ValidationIssue]:
    """Check beats file rules (strictly increasing timeMs for beats & sections)."""
    issues: list[ValidationIssue] = []
    for k in ("beats", "sections"):
        arr = b.get(k, [])
        if isinstance(arr, list):
            times = [x["timeMs"] for x in arr if isinstance(x, dict) and isinstance(x.get("timeMs"), (int, float))]
            if any(y <= x for x, y in zip(times, times[1:])):
                issues.append(ValidationIssue("error", loc, f"{k}: timeMs not strictly increasing"))
    return issues


def validate_package(pkg: MpakPackage, schemas: SchemaRegistry, verify_hashes: bool = True) -> list[ValidationIssue]:
    """Run complete schema, rule, and archive validation on an MpakPackage."""
    issues: list[ValidationIssue] = []
    manifest_v = Draft202012Validator(schemas.manifest)
    sync_v = Draft202012Validator(schemas.sync)
    beats_v = Draft202012Validator(schemas.beats)

    # Archive entry name checks
    seen_lower: set[str] = set()
    for entry in pkg.list_entries():
        if entry == "mimetype":
            issues.append(ValidationIssue("error", "archive", "Archive MUST NOT contain a 'mimetype' entry (SPEC §3)"))
        err = check_entry_name(entry)
        if err:
            issues.append(ValidationIssue("error", "archive", err))
        low = entry.lower()
        if low in seen_lower:
            issues.append(ValidationIssue("error", "archive", f"Case-insensitive duplicate archive entry: {entry}"))
        seen_lower.add(low)

    # Manifest
    m = pkg.manifest
    issues.extend(schema_errors(manifest_v, m, "manifest"))
    issues.extend(rule_errors_manifest(m))

    scores = m.get("scores", []) if isinstance(m.get("scores"), list) else []
    fmt_by_id = {t["id"]: t.get("format") for t in scores if isinstance(t, dict) and "id" in t}

    # Check score files & hashes
    for i, score in enumerate(scores):
        if not isinstance(score, dict):
            continue
        for j_or_none, item, loc in [(None, score, f"manifest/scores/{i}")] + [
            (j, alt, f"manifest/scores/{i}/alternates/{j}")
            for j, alt in enumerate(score.get("alternates", []) if isinstance(score.get("alternates"), list) else [])
            if isinstance(alt, dict)
        ]:
            path = item.get("path")
            if isinstance(path, str):
                if not pkg.has_entry(path):
                    issues.append(ValidationIssue("error", loc, f"Missing score file in archive: {path}"))
                elif verify_hashes and isinstance(item.get("sha256"), str):
                    actual = pkg.entry_sha256(path)
                    if actual and actual != item["sha256"]:
                        issues.append(
                            ValidationIssue(
                                "warning",
                                loc,
                                f"Score sha256 mismatch for {path} (expected {item['sha256'][:12]}…, got {actual[:12]}…)",
                            )
                        )

    # Amplifier captures and cabinet responses of the rigs (SPEC section 15.2)
    for i, g in enumerate(m.get("rigs", []) if isinstance(m.get("rigs"), list) else []):
        for j, tone in enumerate(g.get("tones", []) if isinstance(g, dict) and isinstance(g.get("tones"), list) else []):
            for key, what in (("amp", "Capture"), ("cab", "Cabinet response")):
                item = tone.get(key) if isinstance(tone, dict) else None
                path = item.get("path") if isinstance(item, dict) else None
                if not isinstance(path, str):
                    continue
                loc = f"manifest/rigs/{i}/tones/{j}/{key}"
                if not pkg.has_entry(path):
                    issues.append(ValidationIssue("error", loc, f"Missing {what.lower()} file in archive: {path}"))
                    continue
                if isinstance(item.get("size"), int) and pkg.entry_size(path) != item["size"]:
                    issues.append(ValidationIssue("warning", loc, f"{what} size differs from the manifest: {path}"))
                elif verify_hashes and isinstance(item.get("sha256"), str):
                    actual = pkg.entry_sha256(path)
                    if actual and actual != item["sha256"]:
                        issues.append(ValidationIssue("warning", loc, f"{what} sha256 differs from the manifest: {path}"))

    # Sizes and hashes the manifest states for scores, audio files, and sync and beat files (SPEC section 4, "Integrity").
    # A mismatch is a warning, as for a score's sha256.
    for i, score in enumerate(scores):
        if not isinstance(score, dict):
            continue
        for item, loc in [(score, f"manifest/scores/{i}")] + [
            (alt, f"manifest/scores/{i}/alternates/{j}")
            for j, alt in enumerate(score.get("alternates", []) if isinstance(score.get("alternates"), list) else [])
            if isinstance(alt, dict)
        ]:
            path = item.get("path")
            if isinstance(path, str) and isinstance(item.get("size"), int) and pkg.has_entry(path):
                if pkg.entry_size(path) != item["size"]:
                    issues.append(ValidationIssue("warning", loc, f"Score size differs from the manifest: {path}"))
    for k, rec in enumerate(m.get("recordings", []) if isinstance(m.get("recordings"), list) else []):
        for n, src in enumerate(rec.get("sources", []) if isinstance(rec, dict) and isinstance(rec.get("sources"), list) else []):
            path = src.get("path") if isinstance(src, dict) and src.get("type") == "file" else None
            if isinstance(path, str) and isinstance(src.get("size"), int) and pkg.has_entry(path) and pkg.entry_size(path) != src["size"]:
                issues.append(ValidationIssue("warning", f"manifest/recordings/{k}/sources/{n}", f"Audio size differs from the manifest: {path}"))
    entries = m.get("entries")
    for path, info in (entries.items() if isinstance(entries, dict) else []):
        if not isinstance(info, dict) or not pkg.has_entry(path):
            continue
        if isinstance(info.get("size"), int) and pkg.entry_size(path) != info["size"]:
            issues.append(ValidationIssue("warning", f"manifest/entries/{path}", f"Size differs from the manifest: {path}"))
        elif verify_hashes and isinstance(info.get("sha256"), str):
            actual = pkg.entry_sha256(path)
            if actual and actual != info["sha256"]:
                issues.append(ValidationIssue("warning", f"manifest/entries/{path}", f"sha256 differs from the manifest: {path}"))

    # Check recordings -> sync, beats, file sources
    recs = m.get("recordings", []) if isinstance(m.get("recordings"), list) else []
    for i, r in enumerate(recs):
        if not isinstance(r, dict):
            continue
        rid = r.get("id", f"#{i}")
        rloc = f"manifest/recordings/{i}"

        # Sync files
        sync_map = r.get("sync", {})
        if isinstance(sync_map, dict):
            for sid, rel in sync_map.items():
                sloc = f"sync/{rel}"
                if rel not in pkg.sync_files:
                    issues.append(ValidationIssue("error", f"{rloc}/sync", f"{rid}: missing sync file {rel}"))
                    continue
                sdoc = pkg.sync_files[rel]
                issues.extend(schema_errors(sync_v, sdoc, sloc))
                issues.extend(rule_errors_sync(sdoc, sloc, fmt_by_id.get(sid)))
                if sdoc.get("recording") != r.get("id"):
                    issues.append(ValidationIssue("error", sloc, f"{rel}: recording id mismatch ({sdoc.get('recording')} != {r.get('id')})"))
                if sdoc.get("score") != sid:
                    issues.append(ValidationIssue("error", sloc, f"{rel}: score id mismatch ({sdoc.get('score')} != {sid})"))

        # Beats file
        if "beats" in r and isinstance(r["beats"], str):
            rel = r["beats"]
            bloc = f"beats/{rel}"
            if rel not in pkg.beats_files:
                issues.append(ValidationIssue("error", rloc, f"{rid}: missing beats file {rel}"))
            else:
                bdoc = pkg.beats_files[rel]
                issues.extend(schema_errors(beats_v, bdoc, bloc))
                issues.extend(rule_errors_beats(bdoc, bloc))
                if bdoc.get("recording") != r.get("id"):
                    issues.append(ValidationIssue("error", bloc, f"{rel}: recording id mismatch ({bdoc.get('recording')} != {r.get('id')})"))

        # File sources
        for j, src in enumerate(r.get("sources", []) if isinstance(r.get("sources"), list) else []):
            if not isinstance(src, dict) or src.get("type") != "file":
                continue
            path = src.get("path")
            if isinstance(path, str) and not pkg.has_entry(path):
                issues.append(ValidationIssue("error", f"{rloc}/sources/{j}", f"{rid}: missing audio file {path}"))

    return issues
