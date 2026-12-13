#!/usr/bin/env python3
"""Build full-completion Where's My Water? 2 profile copies without writing them to the phone."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
from pathlib import Path


PACKAGE = "com.disney.wheresmywater2_goo"
APP_DATA = f"/data/user/0/{PACKAGE}"
PROFILE_PATH = f"{APP_DATA}/MIGS/profile.json"
LEVEL_DB_PATH = f"{APP_DATA}/levelinfo.db"
PERRY_DB_PATH = f"{APP_DATA}/perry.db"


def adb_exec_out(remote_path: str) -> bytes:
    adb = shutil.which("adb")
    if not adb:
        raise RuntimeError("adb was not found in PATH")
    return subprocess.check_output(
        [adb, "exec-out", "su", "-c", f"cat {remote_path}"],
        stderr=subprocess.PIPE,
    )


def read_database(data: bytes) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.deserialize(data)
    return connection


def location_number(location: str) -> int:
    if location.startswith("location") and location[8:].isdigit():
        return int(location[8:])
    return 10_000


def ensure_object(profile: dict, key: str) -> dict:
    value = profile.get(key)
    if not isinstance(value, dict):
        value = {}
        profile[key] = value
    return value


def mark_level(
    profile: dict,
    level_id: str,
    ducks: int,
    *,
    mystery: bool = False,
) -> None:
    record = ensure_object(profile, f"LevelInfo__{level_id}")
    record["Completed"] = "1"
    record["ID"] = level_id
    record["Unlocked"] = "1"

    if mystery:
        record["DucksCollected"] = str(ducks)
        record["PlayTime"] = ""
        record["TimesFinished"] = "1"
        return

    record["Displayed"] = "1"
    record["DucksAnimated"] = str(ducks)
    record["DucksCollected"] = str(ducks)
    record["HasPlayedVideo"] = "1"
    record["PlayTime"] = ""
    record["TimesFinished"] = "1"


def set_event(profile: dict, key: str, event_name: str, string_value: str, int_value: int) -> None:
    record = ensure_object(profile, key)
    record["EventName"] = event_name
    record["EventStringValue"] = string_value
    record["EventValue"] = str(int_value)


def build_variant(
    original: dict,
    rows: list[tuple],
    gate_rows: list[tuple],
    *,
    include_derived: bool,
) -> tuple[dict, dict]:
    profile = copy.deepcopy(original)
    direct = [row for row in rows if row[1] != "locationrewards"]
    direct_ids = {row[0] for row in direct}

    mystery_ducks: dict[str, int] = {}
    expert_ducks: dict[str, int] = {}
    for level_id, location, level_type, ducks, gate_id, order, mystery_id, expert_id, login_duck in direct:
        if mystery_id not in ("", "-1"):
            mystery_ducks[mystery_id] = max(mystery_ducks.get(mystery_id, 0), ducks)
        if expert_id not in ("", "-1"):
            expert_ducks[expert_id] = max(expert_ducks.get(expert_id, 0), ducks)

    for level_id, location, level_type, ducks, gate_id, order, mystery_id, expert_id, login_duck in direct:
        mark_level(profile, level_id, ducks)

    if include_derived:
        for level_id, ducks in mystery_ducks.items():
            mark_level(profile, level_id, ducks, mystery=True)
        for level_id, ducks in expert_ducks.items():
            mark_level(profile, level_id, ducks)

    story_rows = [
        row for row in direct
        if row[2] in ("normal", "duckrush")
    ]
    story_rows.sort(key=lambda row: (location_number(row[1]), row[5], row[0]))
    final_story = story_rows[-1]
    final_story_id = final_story[0]
    final_story_order = len(story_rows)
    final_local_order = final_story[5]

    base_duck_total = sum(row[3] for row in direct)
    set_event(
        profile,
        "PlayerData__HighestLevelID",
        "HighestLevelID",
        final_story_id,
        final_story_order,
    )
    set_event(
        profile,
        "PlayerData__FurtherestNormalLevel",
        "FurtherestNormalLevel",
        final_story_id,
        final_story_order,
    )
    set_event(
        profile,
        "PlayerData__FurtherestNormalLevelOrder",
        "FurtherestNormalLevelOrder",
        "null",
        final_story_order,
    )
    set_event(
        profile,
        "PlayerData__LastPlayedNormalLevel",
        "LastPlayedNormalLevel",
        final_story_id,
        final_local_order,
    )
    set_event(
        profile,
        "PlayerData__NumDucksCollected",
        "NumDucksCollected",
        "null",
        base_duck_total,
    )

    for gate_id, ia_gate, location, duck_count, ticket_count, order, iap_id, construction in gate_rows:
        gate = ensure_object(profile, f"GateInfo__{gate_id}")
        gate["ID"] = str(gate_id)
        gate["Shown"] = "1"
        gate.setdefault("HasPaidToUnlock", "")

    summary = {
        "direct_levels": len(direct),
        "derived_mystery_levels": len(mystery_ducks),
        "derived_expert_levels": len(set(expert_ducks) - direct_ids),
        "total_level_records": sum(
            1 for key in profile if key.startswith("LevelInfo__")
        ),
        "base_duck_total": base_duck_total,
        "final_story_level": final_story_id,
        "final_story_order": final_story_order,
        "final_local_order": final_local_order,
    }
    return profile, summary


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Output directory",
    )
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    profile_bytes = adb_exec_out(PROFILE_PATH)
    original = json.loads(profile_bytes.decode("utf-8"))
    level_db_bytes = adb_exec_out(LEVEL_DB_PATH)
    perry_db_bytes = adb_exec_out(PERRY_DB_PATH)

    level_db = read_database(level_db_bytes)
    perry_db = read_database(perry_db_bytes)
    rows = level_db.execute(
        """
        select ID, Location, LevelType, DucksPossible, GateID, LevelOrder,
               MysteryLevelID, ExpertModeLevelID, HasLoginDuck
        from LevelInfo
        order by Location, LevelOrder, ID
        """
    ).fetchall()
    gate_rows = perry_db.execute(
        """
        select ID, IsMiniGate, Location, DuckCount, TicketCount,
               LevelOrder, IAPInternalID, IsConstructionGate
        from GateInfo
        order by ID
        """
    ).fetchall()

    core, core_summary = build_variant(
        original,
        rows,
        gate_rows,
        include_derived=False,
    )
    full, full_summary = build_variant(
        original,
        rows,
        gate_rows,
        include_derived=True,
    )

    outputs = {
        "profile.full_ducks.core.json": core,
        "profile.full_ducks.json": full,
    }
    original_path = args.out / "profile.original.json"
    original_path.write_bytes(profile_bytes)
    written = {
        original_path.name: {
            "bytes": len(profile_bytes),
            "sha256": sha256(profile_bytes),
        }
    }
    for filename, value in outputs.items():
        data = (
            json.dumps(value, ensure_ascii=False, indent=2, sort_keys=False)
            + "\n"
        ).encode("utf-8")
        path = args.out / filename
        path.write_bytes(data)
        written[filename] = {
            "bytes": len(data),
            "sha256": sha256(data),
        }

    report = {
        "device_profile_sha256": sha256(profile_bytes),
        "core": core_summary,
        "full": full_summary,
        "outputs": written,
        "phone_modified": False,
    }
    report_path = args.out / "full_progress_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
