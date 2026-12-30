"""Desk clock preferences and awake-time scheduling. No catch-up after sleep."""
import json
import os
import time
from collections import deque

# Zero always means disabled. Times are local to the handheld.
INTERVALS = (0, 5, 15, 30, 60)
WINDOWS = ((8,22), (9,18), (18,23), (0,24))


class Settings:
    def __init__(self, path):
        self.path = path
        self.minutes = self.hourly = self.window = 0
        try:
            obj = json.loads(path.read_bytes())
            if not isinstance(obj, dict):
                return
            for key, options in self.options().items():
                value = obj.get(key)
                if type(value) is not int or value not in options:
                    return
            self.minutes, self.hourly, self.window = (obj[k] for k in self.options())
        except (ValueError, OSError):
            pass

    @staticmethod
    def options():
        return {'minutes': INTERVALS, 'hourly': range(2), 'window': range(len(WINDOWS))}

    def save(self, field, value):
        fields = self.options()
        if field not in fields or type(value) is not int or value not in fields[field]:
            raise ValueError('desk setting')
        state = {key:getattr(self,key) for key in fields}
        state[field] = value
        tmp = self.path.with_suffix('.new')
        try:
            with tmp.open('w') as f:
                json.dump(state,f)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)
        setattr(self,field,value)

    def allowed(self, hour):
        start, end = WINDOWS[self.window]
        return start <= hour < end


def stamp():
    # CLOCK_BOOTTIME includes system suspend. Monotonic excludes it.
    return (time.time(), time.monotonic(), time.clock_gettime(time.CLOCK_BOOTTIME))


def jumped(previous, now):
    wall, awake, boot = (n-p for n,p in zip(now,previous))
    return abs(boot-awake) > .4 or abs(wall-boot) > .4


class Schedule:
    def __init__(self):
        self.announced = deque(maxlen=24)
        self.reset()

    def reset(self):
        self.last = self.last_local = self.due = None

    def poll(self, cfg, now, online):
        wall, awake, _ = now
        local = time.localtime(wall)
        before = self.last_local
        fresh = (self.last is None or jumped(self.last,now) or
                 awake-self.last[1] > 4 or local.tm_isdst != before.tm_isdst)
        self.last, self.last_local = now, local
        if not online or not cfg.allowed(local.tm_hour):
            self.due = None
            return
        interval = cfg.minutes*60
        if not interval:
            self.due = None
        elif self.due is None or fresh:
            self.due = awake + interval
        if fresh:
            return
        # Observe the actual boundary, never fire just because a clock was opened.
        hour = local[:4]
        if (cfg.hourly and local.tm_min == 0 and local.tm_sec < 4 and
                before.tm_min == 59 and hour not in self.announced):
            self.announced.append(hour)
            if self.due is not None:
                self.due = max(self.due,awake+60)
            return 'hourly'
        if self.due is not None and awake >= self.due:
            self.due = awake + interval
            if cfg.hourly and (local.tm_min == 59 or local.tm_min == 58 and local.tm_sec >= 40):
                return
            return 'talk'


def request(event, local, language):
    if event == 'hourly':
        return (f'Announce the current local time {time.strftime("%H:%M",local)} in {language}. '
                'Say only the time in one short natural phrase. No formatting or emoji.')
    return (f'In {language}, start a friendly conversation with me at my desk. '
            'Say one fresh playful observation or question as a companion. '
            'One short sentence under 45 characters. Vary the topic. No formatting or emoji.')
