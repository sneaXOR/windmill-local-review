import json
import os
import re
from pathlib import Path
here=Path(os.environ.get("WARM_EVIDENCE_DIR", Path(__file__).resolve().parent))
stock, patched = [
    [line.split()[0] for line in (here / f"{variant}.provenance").read_text().splitlines()]
    for variant in ("stock", "patched")
]
empty_diff = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
if not (stock[0] == patched[0] and stock[1] == empty_diff and patched[1] != empty_diff
        and stock[2] == patched[2] and stock[3] != patched[3]):
    raise SystemExit("Expected the same base and test with clean stock, patched code, and distinct binaries")
summary={}
for variant in ('stock','patched'):
    output=(here/f'{variant}.log').read_text()
    log=(here/f'{variant}.log.pg.log').read_text()
    rows=[json.loads(line.split('MEASURE ',1)[1]) for line in output.splitlines() if 'MEASURE ' in line]
    for row in rows:
        name=row['scenario']
        if name.startswith('held_new_hash'): continue
        start=log.index(f"SELECT 'BENCH_START_{name}'")
        end=log.index(f"SELECT 'BENCH_END_{name}'",start)
        section=log[start:end]
        row['individual_settings_insert_attempts']=len(re.findall(r'INSERT INTO debouncing_settings\s', section))
        row['settings_handle_insert_attempts']=len(re.findall(r'INSERT INTO runnable_settings\s', section))
        row['logged_statements']=len(re.findall(r'LOG:  (?:execute [^\n]*?:|statement:)',section))
    summary[variant]=rows
(here/'results.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
