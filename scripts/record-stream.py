import json, os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
now=datetime.now(ZoneInfo('America/Los_Angeles'))
date=now.date().isoformat()
if date<'2026-12-01': raise SystemExit()
p=Path('data/stream-history.json')
data=json.loads(p.read_text()); records=data['records']
override=json.loads(Path('override.json').read_text())
value=int(override.get('override',0))
# An undated or stale active override is ambiguous; never carry it into another day.
if value and override.get('date') != date: raise SystemExit()
if value not in (0,1,2,3): raise ValueError('Invalid override')
old=records.get(date,{})
if old.get('locked') or old.get('source')=='manual': raise SystemExit()
scheduled=now.weekday()<3
# Snapshot during the normal stream window; finalize normal status only after it ends.
if value==3: status='bonus'
elif not scheduled: raise SystemExit()
elif value==1: status='canceled'
elif value==2: status='unknown'
elif now.hour>=19: status='streamed'
else: raise SystemExit()
# Preserve observed bonus/cancellation if override is later cleared; manual edits resolve ambiguity.
if old.get('status') in ('bonus','canceled') and value==0: raise SystemExit()
if old.get('status')=='bonus' and value!=3: raise SystemExit()
record={'status':status,'source':'automatic','notes':str(override.get('message','')) if value else '', 'locked':False}
if old!=record:
 records[date]=record
 p.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
