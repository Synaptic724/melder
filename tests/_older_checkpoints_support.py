"""
Make the checkpoint files that Melder 0.2.8355 and older wrote, out of those of today (0.2.8356, GitHub #512).

Until 0.2.8355, a checkpoint held only what had changed since the one before it, and a load needed all of them. Such
files still have to load. No real ones are kept here, because they carry the paths of the machine that made them.
"""
import gzip
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

Payloads = Dict[str, Dict[str, Dict[str, object]]]


def removal_kinds() -> Dict[str, str]:
    """Name the entry that an older version wrote when a unit of a kind had gone."""
    return {
        "frame": "frame_removed",
        "spellbook": "spellbook_removed",
        "conduit": "conduit_removed",
        "spell_index": "spell_index_removed",
        "spell_crystal": "spell_removed",
        "contract": "contract_removed",
        "cluster": "cluster_removed",
    }


def changes_between(before: Payloads, after: Payloads) -> Tuple[List[Tuple[str, str]], Payloads]:
    """
    Work out what an older version would have captured between two saves.

    Args:
        before: What the world held at the save before. Empty for the first one.
        after: What it holds now.

    Returns:
        Tuple[List[Tuple[str, str]], Payloads]: The entries by kind and key, removals first, and their payloads.
    """
    entries: List[Tuple[str, str]] = []
    payloads: Payloads = {}
    for kind, removal in removal_kinds().items():
        for key in before.get(kind, {}):
            if key not in after.get(kind, {}):
                entries.append((removal, key))
                payloads.setdefault(removal, {})[key] = {"removed": True}
    for kind, units in after.items():
        for key, payload in units.items():
            # The recorder's own policy stood in every checkpoint, changed or not.
            if kind == "crystallizer" or before.get(kind, {}).get(key) != payload:
                entries.append((kind, key))
                payloads.setdefault(kind, {})[key] = payload
    return entries, payloads


def as_an_older_version_wrote_them(
        items: List[Dict[str, object]],
        version: str = "5.2.0",
        line_id: Optional[str] = "01OLDERLINEOFSAVES00000000",
) -> List[Dict[str, object]]:
    """
    Turn the whole checkpoints of one run into the parts that an older version would have saved.

    Args:
        items: The cached items of one run, oldest first.
        version: The record version that wrote them. 5.1.0 knew no lines of saves.
        line_id: The line that they belong to, or None for a version that knew none.

    Returns:
        List[Dict[str, object]]: The same ids and times. Each holds only what has changed since the one before.
    """
    parts: List[Dict[str, object]] = []
    before: Payloads = {}
    sequence = 0
    for number, item in enumerate(items, start=1):
        after = item["captured_payloads"]
        entries, payloads = changes_between(before, after)
        first = sequence + 1
        journal = []
        for kind, key in entries:
            sequence += 1
            journal.append([sequence, kind, key])
        part = {
            "record_version": version,
            "checkpoint_id": item["checkpoint_id"],
            "profile_name": item["profile_name"],
            "checkpoint_number": number,
            "created_at": item["created_at"],
            "description": item["description"],
            "sequence_range": [first, sequence],
            "journal_segment": journal,
            "captured_payloads": payloads,
        }
        if line_id is not None:
            part["line_id"] = line_id
        parts.append(part)
        before = after
    return parts


def read_saved(folder: Path) -> List[Dict[str, object]]:
    """Read the packed checkpoints of a profile's folder, oldest first."""
    return [json.loads(gzip.decompress(path.read_bytes())) for path in sorted(folder.glob("*.json.gz"))]


def make_the_files_older(
        folder: Path,
        version: str = "5.2.0",
        line_id: Optional[str] = "01OLDERLINEOFSAVES00000000",
) -> List[str]:
    """
    Replace the files of a profile's folder by those that an older version would have written.

    Args:
        folder: The profile's folder, with the checkpoints of one run.
        version: The record version that wrote them.
        line_id: The line that they belong to, or None.

    Returns:
        List[str]: The ids, oldest first.
    """
    parts = as_an_older_version_wrote_them(read_saved(folder), version, line_id)
    for part in parts:
        packed = folder / "{0}.json.gz".format(part["checkpoint_id"])
        packed.unlink()
        packed.with_suffix("").write_text(json.dumps(part, sort_keys=True), encoding="utf-8")
    return [str(part["checkpoint_id"]) for part in parts]
