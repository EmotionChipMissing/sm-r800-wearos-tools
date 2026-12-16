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


def main():
    windows = read("windows")
    charge(windows)
    radio()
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
