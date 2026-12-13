"""Attach the independent display to the existing signed transaction engine."""
from pathlib import Path
import sys

here = Path(__file__).parent
target = Path(sys.argv[1])
s = target.read_text()
if 'def close_display():' in s:
    sys.exit(0)
s = s[:s.index('def show_progress(')] + (here / 'display.py').read_text() + '\n\n' + s[s.index('def now('):]


def replace(old, new):
    global s
    if s.count(old) != 1:
        raise ValueError(old)
    s = s.replace(old, new)


replace('for relative, entry in entries.items():', '''for index, (relative, entry) in enumerate(entries.items()):
            show_progress("update_extract", index, len(entries))''')
replace('    fsync_directory(destination)', '''    show_progress("update_extract", len(entries), len(entries))
    fsync_directory(destination)''')
replace('    extract_payload(package, manifest, staging)', '''    show_progress("update_extract", 0, len(manifest["files"]))
    extract_payload(package, manifest, staging)
    show_progress("update_prepare")''')
replace('for operation in journal_operations:', '''for index, operation in enumerate(journal_operations):
            show_progress("update_runtime", index, len(journal_operations))''')
replace('    journal["status"] = "pending_health"', '''    show_progress("update_runtime", len(journal_operations), len(journal_operations))
    journal["status"] = "pending_health"''')
replace('def rollback_runtime(reason: str) -> None:\n    show_progress("update_rollback")',
        '''def rollback_runtime(reason: str, *, handoff=False) -> None:
    if not handoff:
        show_progress("update_rollback")''')
replace('    atomic_json(LAST_RESULT, {"result": "rolled_back", "reason": reason, "time": now()})',
        '''    if not handoff:
        atomic_json(LAST_RESULT, {"result": "rolled_back", "reason": reason, "time": now()})''')
compile(s, str(target), 'exec')
target.write_text(s)
