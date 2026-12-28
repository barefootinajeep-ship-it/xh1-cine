"""Recheck the distributed emulator sessions. No connection to a camera."""
import json
from pathlib import Path
import sys

import panels
from release_check import ROOT, PINS, UPDATE, verify_release, require
from verify import verify

# Four bytes from each of two native movie setting banks after leaving the menu.
FHD = [2, 5, 1, 0]
UHD30 = [0, 3, 1, 0]
UHD24 = [0, 0, 1, 1]
DCI_50 = [1, 1, 2, 1]
DCI_100 = [1, 1, 1, 1]

TESTS = {
    "dci": ("movie", "uo", DCI_50),
    "uhd30": ("movie", "do", UHD30),
    "uhd24": ("movie", "ddo", UHD24),
    "cancel": ("other", "ub", DCI_100),
    "pages": ("pages", "db", FHD),
    "review": ("review", "do,do,do,do", FHD),
    "zh-hans": ("zh-hans", "ddo", UHD24),
    "stills": ("stills", "b", FHD),
    "highspeed": ("highspeed", "b", FHD),
    "high-select": ("high-select", "o", [2, 8, 0, 0]),
}


def one(log, key):
    items = [row for row in log if key in row]
    require(len(items) == 1, "Expected one log entry with " + key)
    return items[0]


def check(folder, test):
    scenario, keys, bank = TESTS[test]
    log = [json.loads(line) for line in (folder / "stock.log").read_text().splitlines()
           if line.startswith("{")]
    app = one(log, "application_startup")
    require(app["application_startup"] and app["emulator_only"] and app["rom_boot"] is False
            and app["menu_preload_tick"] == 0, "Startup evidence does not match")
    require(not any("mode_data" in row for row in log), "Unexpected experimental mode")
    expected = {name: spec[1] for name, spec in PINS.items()}
    files = {r["virtual_file"]: r["sha256"] for r in log if r.get("readback") is True}
    require(files == expected, "Virtual startup files do not match the distributed pair")
    require(one(log, "update_sha256")["update_sha256"] == UPDATE, "Wrong stock image")
    stages = ["startup", "before menu", "movie tab", "exit menu", "movie drive"]
    if test == "dci":
        stages.append("after recording")
        require({r["unchanged_after_recording"]: r["sha256"] for r in log
                 if "unchanged_after_recording" in r} == expected, "Card image changed")
        report = verify(folder)
        require(json.loads(json.dumps(report)) == json.loads((folder / "report.json").read_text()),
                "Recording verification differs from the saved report")
        decoded = json.loads((folder / "decoded.json").read_text())
        require(decoded["decoded"] == 48 and decoded["monotonic"] and not decoded["reader_error"],
                "Incomplete external decode")
    else:
        require(one(log, "menu_only")["menu_only"] and not list(folder.glob("*.MOV")),
                "Unexpected movie in a menu test")
    require([r["page_verified"] for r in log if "page_verified" in r] == stages,
            "Missing resource retention check")
    state = one(log, "active_banks")
    require(state["native_presets"] and state["scenario"] == scenario and state["keys"] == keys
            and state["active_banks"] == [bank, bank], "Unexpected setting after " + test)
    lcd = panels.check(folder)
    require(one(log, "panel_count")["panel_count"] == len(lcd), "Missing screen")
    if test == "pages":
        require(lcd["00-page"] == lcd["08-page"], "Did not return to the original Movie Mode row")
        require(lcd["09-page"] == lcd["12-back"], "Back changed the selected format")
    if test == "cancel":
        require(lcd["03-page"] == lcd["06-back"], "Unlisted mode was not preserved")
    if test == "highspeed":
        require(lcd["02-page"] == lcd["06-confirmed"], "High speed did not return to Off")
    if test == "high-select":
        require(lcd["05-page"] == lcd["06-choices"] == lcd["07-confirmed"],
                "Unexpected selection while high speed was active")
    print(f"PASS  {test:<8} {len(lcd):2} LCD captures, matching active settings")
    return lcd


def main():
    verify_release()
    if len(sys.argv) == 3:
        check(Path(sys.argv[2]), sys.argv[1])
        return
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python3 -B tools/check_evidence.py [test-name run-folder]")
    screens = {test: check(ROOT / "verification" / test, test) for test in TESTS}
    guide = screens["review"]
    # Guard against a repeated row key silently navigating to another tab.
    for index, direct, image in ((4, "uhd30", "04-confirmed"), (10, "uhd24", "05-confirmed"),
                                 (16, "dci", "04-confirmed"), (22, "dci", "01-page")):
        require(guide[f"{index:02d}-confirmed"] == screens[direct][image],
                "Preset display did not match direct activation")
        require(guide[f"{index+3:02d}-page"] == guide[f"{index:02d}-confirmed"],
                "Returning from the original mode screen changed the result")
    print("PASS  Direct settings and the four-choice menu tour agree.")


if __name__ == "__main__":
    main()
