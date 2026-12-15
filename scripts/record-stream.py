import json, subprocess
from pathlib import Path
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo('America/Los_Angeles')
now = datetime.now(TZ)
p = Path('data/stream-history.json')
data = json.loads(p.read_text())
records = data['records']
# Read actual override changes from Git history, oldest first.
def git(*args):
    return subprocess.check_output(['git', *args], text=True)

events = []
for line in git('log', '--first-parent', '--reverse', '--format=%H %cI', '--', 'override.json').splitlines():
    sha, stamp = line.split(' ', 1)
    try:
        obj = json.loads(git('show', f'{sha}:override.json'))
        value = int(obj['override'])
        if value not in range(4): raise ValueError('Invalid override')
        when = datetime.fromisoformat(stamp).astimezone(TZ)
        events.append((when, obj, value))
    except (ValueError, KeyError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f'Cannot reconstruct override at {sha}') from exc

events.sort(key=lambda e: e[0])
changed = False
for offset in range(6, -1, -1):
    day = now.date() - timedelta(days=offset)
    key = day.isoformat()
    if key < max('2026-12-01', data.get('trackingStarted', '2026-12-01')): continue
    old = records.get(key, {})
    if old.get('locked') or old.get('source') == 'manual' or old.get('status') in ('streamed','canceled','bonus'):
        print(key, 'preserved'); continue
    start = datetime.combine(day, time.min, TZ)
    end = datetime.combine(day, time(18,30), TZ)
    cutoff = min(now, datetime.combine(day + timedelta(days=1), time.min, TZ))
    prior = [e for e in events if e[0] < start]
    daily = [e for e in events if start <= e[0] < cutoff]
    active = (prior + daily)[-1] if prior or daily else None
    # A dated override applies only to its own date; stale nonzero values remain ambiguous.
    explicit = [e for e in daily if e[1].get('date') == key and e[2] != 0]
    status = None
    if any(e[2] == 3 for e in explicit): status = 'bonus'
    elif day.weekday() >= 3: continue
    elif any(e[2] == 1 for e in explicit): status = 'canceled'
    elif now < end: continue
    elif active and active[2] == 0: status = 'streamed'
    else: status = 'unknown'
    record = {'status': status, 'source': 'automatic', 'locked': False,
              'notes': 'Schedule-based; reconstructed from override history.' if status == 'streamed' else ''}
    if old != record:
        records[key] = record; changed = True
    print(key, status)
if changed: p.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
