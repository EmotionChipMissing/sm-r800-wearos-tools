"""Reproduce the published SM-R800 comparisons offline. Python 3.11+, standard library."""
import csv
from decimal import Decimal
from pathlib import Path
from statistics import mean, median

DATA = Path(__file__).resolve().parent / "data"
CAPACITY = 472  # mAh, the original rating. Actual usable capacity is unknown.


def read(name):
    with (DATA / f"{name}.csv").open(encoding="ascii", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def step_index(pct):
    """Invert the driver's integer conversion to hundredths of one percent."""
    hundredths = Decimal(pct) * 100
    index = (int(hundredths) * 4096 + 9999) // 10000
    require(0 <= index <= 4096 and index * 10000 // 4096 == hundredths,
            f"Invalid raw percentage {pct}")
    return index


def charge(windows):
    events = {r["event"]: r for r in read("suspend")}
    times = [int(e["elapsed_ms"]) for e in events.values()]
    require(times == sorted(times) and len(times) == 7, "Check event order")
    dark = times[5] - times[2]
    awake = int(events["clock_after"]["awake_ms"]) - int(events["clock_before"]["awake_ms"])
    sleep = dark - awake
    bracket = times[3] - times[0]
    require(sleep == 321595 and bracket == 322948, "Check clock pairs")
    print(f"Suspend {sleep/1000:.3f} s, {100*sleep/dark:.2f}% of dark clock pair, "
          f"{100*sleep/bracket:.2f}% of charge interval")
    manual = [r for r in windows if r["window"] == "manual_off"]
    observations = read("charge")
    require(len(observations) == 3, "Missing charge interval")
    for row, n, expected in zip(observations, [18, 24, None], [8, 11, 14]):
        if n:
            start, end = manual[0], manual[n - 1]
            seconds = float(end["seconds"]) - float(start["seconds"])
        else:
            start, end = events["gauge_before"], events["gauge_after"]
            seconds = bracket / 1000
        require(abs(seconds - float(row["seconds"])) < 0.001 and
                row["start_pct"] == start["raw_pct"] and row["end_pct"] == end["raw_pct"],
                f"Check endpoints for {row['condition']}")
        steps = step_index(row["start_pct"]) - step_index(row["end_pct"])
        require(steps == expected, "Unexpected gauge delta")
        scale = 3600 / (4096 * seconds)
        print(f"{row['condition']}: {steps} steps, {steps*scale*100:.3f} pp/h, "
              f"{steps*scale*CAPACITY:.2f} mA equivalent, {scale*CAPACITY:.2f} mA per step")


def report(label, rows):
    currents = [int(r["mA"]) for r in rows]
    loss = Decimal(rows[0]["raw_pct"]) - Decimal(rows[-1]["raw_pct"])
    print(f"{label} ({len(rows)} samples): mean {mean(currents):.2f}, "
          f"median {median(currents):.2f}, peak {max(currents)} mA, loss {loss:.2f} pp")


def job_charge(rows):
    """Integrate only the scheduler interval, interpolating both boundaries."""
    start, end = 70.487, 131.597
    points = [(float(r["seconds"]), int(r["mA"])) for r in rows]
    require(points[7][0] < start < points[8][0] and points[13][0] < end < points[14][0],
            "Check job timing")
    total = 0.0
    for (t0, a), (t1, b) in zip(points, points[1:]):
        lo, hi = max(t0, start), min(t1, end)
        if hi > lo:
            midpoint = (lo + hi) / 2
            current = a + (b - a) * (midpoint - t0) / (t1 - t0)
            total += current * (hi - lo) / 3600
    extra = [total - mean(v for t, v in block) * (end - start) / 3600
             for block in (points[:8], points[14:])]
    print(f"Jobs: {total:.3f} mAh total, excess {min(extra):.3f} to {max(extra):.3f} mAh")


def radio():
    wifi = read("wifi")
    pairs = []
    for state in ("off", "on"):
        group = [r for r in wifi if r["wifi"] == state]
        times = [float(r["seconds_after_dark"]) for r in group]
        require(len(times) == 18 and times == sorted(times) and 0 <= times[0] < times[-1] < 180,
                "Invalid Wi-Fi window")
        pairs.append(times)
        for r in group:
            require(Decimal(group[0]["raw_pct"]) - Decimal(r["raw_pct"]) ==
                    Decimal(r["charge_drop_pp"]), "Check Wi-Fi gauge drops")
        report(f"Wi-Fi {state}", group)
        report(f"Wi-Fi {state} after 60 s", [r for r, t in zip(group, times) if t >= 60])
    skew = max(abs(a - b) for a, b in zip(*pairs))
    print(f"Maximum time difference between paired samples {skew:.3f} s")
    adb = read("adb")
    for connected in (True, False):
        group = [r for r in adb if (r["link"] in ("with1", "with2", "attached")) == connected]
        require(len(group) == 3 and all(float(r["seconds"]) == 47 for r in group), "ADB windows")
        current, traffic, irqs = (mean(float(r[key]) for r in group)
                                  for key in ("mean_mA", "radio_bytes", "sdio_irq"))
        print(f"PC attached {connected}: {current:.1f} mA, "
              f"{traffic:.0f} bytes, {irqs:.1f} SDIO interrupts")


def standby():
    """Compare equivalent currents from the same raw gauge on all three phases."""
    phases = read('standby')
    samples = [{key: int(v) for key, v in r.items()} for r in read('standby-samples')]
    events = {q['event']: int(q['from_dark_ms']) for q in read('standby-events')}
    require(list(events) == ['dark', 'idle1', 'release', 'alarm', 'idle2', 'complete'],
            'Unexpected phase order')
    seconds = (events['alarm'] - events['release']) / 1000
    pairs = list(zip(samples, samples[1:]))
    require(all(b['from_dark_ms'] > a['from_dark_ms'] and b['awake_ms'] > a['awake_ms']
                for a, b in pairs), 'Clock order')
    require(all(s['wifi_irqs'] == s['wifi_bus_irqs'] == 0 for s in samples), 'Radio activity')
    gaps = [(a,b) for a,b in pairs if b['from_dark_ms'] - a['from_dark_ms'] > 5000]
    require(len(gaps) == 1, 'Expected one suspend gap')
    left,right = gaps[0]
    asleep = ((right['from_dark_ms'] - left['from_dark_ms']) -
              (right['awake_ms'] - left['awake_ms'])) / 1000
    require(abs(asleep - 178.729) < .003 and left['from_dark_ms'] <= events['release']
            and right['from_dark_ms'] <= events['alarm'], 'Review suspend timing')
    print(f'\nFull suspend {asleep:.3f} s of {seconds:.3f} s, {100*asleep/seconds:.1f}%')
    require(len(phases)==8, 'Missing standby rows')
    unit = CAPACITY * 3600 / 4096
    three = {}
    for q in phases:
        n = step_index(q['raw_start_pct']) - step_index(q['raw_end_pct'])
        d = float(q['elapsed_s'])
        require(d > 0 and n >= 0 and 0 <= float(q['suspended_s']) <= d, 'Invalid interval')
        draw = n * unit / d
        print(f"{q['trial']:9} {q['phase']:11} {n:3} ticks, {draw:5.2f} mA")
        if q['trial'] != 'three':
            continue
        a, b = float(q['start_ms']), float(q['end_ms'])
        require(abs((b-a)/1000 - d) < 0.001, 'Gauge window length')
        three[q['phase']] = (a,b,draw,unit/d)
        if q['phase'] == 'full_sleep':
            require(abs(float(q['suspended_s']) - asleep) < .003, 'Unexpected sleep duration')
        if q['phase'] not in ('idle1','idle2'):
            continue
        series = [r for r in samples if a <= r['from_dark_ms'] <= b]
        start, end = series[0], series[-1]
        span = end['from_dark_ms'] - start['from_dark_ms']
        require(len(series)>45 and span > b-a-6500, 'Short idle coverage')
        mean_ma = sum((x['draw_mA'] + y['draw_mA']) * (y['from_dark_ms'] - x['from_dark_ms'])
                      for x,y in zip(series,series[1:])) / (2*span)
        require(abs(mean_ma - float(q['direct_mA'])) < .01, 'Direct current mean')
        busy = 100*(end['busy_ticks']-start['busy_ticks'])/(end['total_ticks']-start['total_ticks'])
        print(f'    Direct mean {mean_ma:.2f} mA, CPU {busy:.2f}%')
    pre, sleep, recovery, post = (three[label] for label in ('idle1','full_sleep','recovery','idle2'))
    require(pre[1]==sleep[0] and sleep[1]==recovery[0] and recovery[1]==post[0], 'Gaps in brackets')
    require(all(a['raw_end_pct']==b['raw_start_pct'] for a,b in zip(phases[4:],phases[5:])),
            'Discontinuous charge values')
    wake = [s for s in samples if events['alarm'] <= s['from_dark_ms'] < events['idle2']]
    mib = (wake[-1]['storage_bytes'] - wake[0]['storage_bytes']) / 2**20
    print(f"Post-wake peak {max(r['draw_mA'] for r in wake)} mA, {mib:.2f} MiB storage traffic")
    for label,end in [('Sleep',sleep),('With recovery',recovery)]:
        w = (sleep[0]+end[1]-pre[0]-pre[1])/(post[0]+post[1]-pre[0]-pre[1])
        reference = pre[2]*(1-w) + post[2]*w
        n = step_index(phases[5]['raw_start_pct']) - step_index(
            phases[5 if end==sleep else 6]['raw_end_pct'])
        scale = unit*1000/(end[1]-sleep[0])
        delta = reference - n*scale
        sensitivity = scale + pre[3]*(1-w) + post[3]*w
        print(f'{label} {n*scale:.2f} vs interpolated {reference:.2f} mA, '
              f'difference {delta:.2f} mA, one-step sensitivity {sensitivity:.2f} mA')
    dock = read('charger')
    require(len(dock) == 25 and all(int(q['charger_setting_mA'])==175 for q in dock), 'Dock settings')
    changes = [float(b['elapsed_s']) for a,b in zip(dock,dock[1:])
               if a['signed_gauge_mA']!=b['signed_gauge_mA']]
    print('Docked gaps between displayed changes (s)', [round(b-a,2) for a,b in zip(changes,changes[1:])])


def main():
    windows = read("windows")
    charge(windows)
    radio()
    standby()
    for name in ("early", "middle", "late", "jobs", "manual_off"):
        rows = [r for r in windows if r["window"] == name]
        require(len(rows) == {"jobs": 20, "manual_off": 24}.get(name, 38), name)
        report(name, rows)
        if name == "jobs":
            for label, block in (("before", rows[:8]), ("during", rows[8:14]), ("after", rows[14:])):
                report(label, block)
            job_charge(rows)
    rails = read("regulators")
    different = [r["rail"] for r in rails if r["matched"] == "0"]
    unused = sum(r["docked_state"] == "enabled" and r["listed_users"] == "0" for r in rails)
    require(len(rails) == 34 and different == ["LDO29"] and unused == 14, "Regulator comparison")
    print(f"34 rails, differing configuration {different}, {unused} enabled with no listed users")


if __name__ == "__main__":
    main()
