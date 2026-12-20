#!/usr/bin/python3 -I
import fcntl
import json
import sqlite3
import time
from statistics import median
from pathlib import Path

POWER = Path("/sys/class/power_supply")
CHARGER = POWER / "bq25890-charger-0"
STATE = Path("/var/lib/latte-power")


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def gauge():
    bat = next((p for p in POWER.iterdir() if read(p / "type") == "Battery"
                and read(p / "scope") != "Device" and (p / "capacity").exists()), None)
    if bat:
        temp = read(bat / "temp")
        full = read(bat / "charge_full")
        return (int(read(bat / "capacity")), int(read(bat / "voltage_now")) / 1000,
                int(read(bat / "current_now")) / 1000, int(temp)/10 if temp else None,
                int(full)//1000 if full else None)
    dev = Path("/sys/bus/i2c/devices/i2c-TXN27520:00").resolve(strict=True)
    if (dev / "driver").exists():
        raise OSError("Power supply not ready")
    with open("/dev/" + dev.parent.name, "r+b", buffering=0) as bus:
        fcntl.ioctl(bus, 0x703, 0x55)

        def word(register):
            bus.write(bytes([register]))
            data = bus.read(2)
            if len(data) != 2:
                raise OSError("short read")
            return int.from_bytes(data, "little", signed=True)

        return word(32), word(8), word(20), round(word(6)/10-273.15, 1), word(18)


def usb_input():
    # Read only the status and VBUS ADC rows, skipping the fault register.
    with open("/sys/kernel/debug/regmap/i2c-bq25890/registers", "rb", buffering=0) as f:
        def reg(index):
            f.seek(index*7)
            line=f.read(7)
            if not line.startswith(f"{index:02x}: ".encode()):
                raise ValueError()
            return int(line[4:],16)
        status, adc, dpm, control = reg(11), reg(17), reg(19), reg(2)
        ports = ["USB", "USB SDP", "USB CDP", "USB DCP", "MaxCharge", "USB", "USB", "OTG"]
        return dict(port=ports[status >> 5],
                    vbus=(26+(adc & 127))/10 if adc & 128 else None,
                    ico_limit=100+(dpm & 63)*50 if control & 16 else None,
                    current_limited=bool(dpm & 64), voltage_limited=bool(dpm & 128))


def sample():
    online = read(CHARGER / "online")
    limit = read(CHARGER / "input_current_limit")
    port = read(CHARGER / "usb_type")
    if "[" in port:
        port = port.split("[")[1].split("]")[0]
    s = dict(t=int(time.time()), online=online, status=read(CHARGER / "status"),
             limit=int(limit)//1000 if limit.isdigit() else None,
             port=port or "USB · тип не определён", pct=None, mv=None, ma=None)
    if online == "1":
        try:
            s.update(usb_input())
        except (OSError, ValueError):
            pass
    try:
        pct, mv, ma, temp, fcc = gauge()
        if 0 <= pct <= 100 and 2000 < mv < 5000 and abs(ma) < 10000:
            s.update(pct=pct, mv=mv, ma=ma, temp=temp, fcc=fcc, phase=read(CHARGER / "charge_type"))
    except (OSError, ValueError, StopIteration):
        pass
    return s


def integrate(rows):
    used = gained = seconds = 0
    for (t, ma, *boot), (end, current, *other) in zip(rows, rows[1:]):
        dt = end - t
        if boot == other and 0 < dt <= 25 and ma is not None and current is not None:
            seconds += dt
            used += (max(-ma, 0) + max(-current, 0)) * dt / 7200
            gained += (max(ma, 0) + max(current, 0)) * dt / 7200
    return round(used), round(gained), seconds


def estimate(db, s, boot):
    # Learn usable delivery from a topped-up pack to a reserve, never
    # extrapolate the gauge's unreliable full-charge capacity.
    prev = db.execute("SELECT state FROM model WHERE id=1").fetchone()
    m = json.loads(prev[0]) if prev else {}
    dt = s["t"] - m.get("t",0)
    valid = s["ma"] is not None and s["online"] in ("0","1")
    if not valid or not 0 < dt <= 25 or m.get("boot") != boot:
        m = {}
    if valid:
        if s["online"] == "1":
            top = (s["mv"] >= 4150 and -30 <= s["ma"] <= 200 and
                   s["status"] == "Full" and s["pct"] >= 95)
            m = {"top":m.get("top",0)+dt if top and m.get("topped") else 0, "topped":top}
        else:
            if m.get("online")=="1":
                m={"qualified":m.get("top",0)>=120}
            if m.get("online")=="0":
                m["used"]=m.get("used",0)+max(0,-(s["ma"]+m["ma"]))*dt/7200
                m["low"]=m.get("low",0)+dt if s["pct"]<=15 or s["mv"]<=3500 else 0
                if m.get("qualified") and m["low"]>=30:
                    if m["used"]>0:
                        db.execute("INSERT INTO runs VALUES (?,?)",(s["t"],m["used"]))
                    m["qualified"]=False
                    m["finished"]=True
        m.update(t=s["t"],boot=boot,ma=s["ma"],online=s["online"])
    db.execute("INSERT OR REPLACE INTO model VALUES (1,?)",(json.dumps(m),))
    runs=[r[0] for r in db.execute("SELECT mah FROM runs ORDER BY t DESC LIMIT 5")]
    s.update(ready=m.get("top",0)>=120, stable=m.get("top",0), finished=m.get("finished",False),
             runs=len(runs), usable=round(median(runs)) if runs else None,
             used=round(m.get("used",0)), qualified=m.get("qualified",False))
    if runs and s["qualified"] and s["mv"]>3500 and s["pct"]>15:
        recent=db.execute("SELECT t,ma,boot,online FROM samples WHERE t>=? AND t<=? ORDER BY t",
                          (s["t"]-300,s["t"])).fetchall()
        spent,_,seconds=integrate(recent)
        if seconds>=120 and spent>0 and all(r[3]=="0" and r[2]==boot for r in recent):
            s["minutes"]=round(max(0,s["usable"]-s["used"])*seconds/(60*spent))


def publish(name, value):
    target = Path("/run") / name
    tmp = target.with_suffix(".new")
    tmp.write_text(value)
    tmp.chmod(0o644)
    tmp.replace(target)


def main():
    STATE.mkdir(exist_ok=True)
    db = sqlite3.connect(STATE / "history.db")
    db.execute("CREATE TABLE IF NOT EXISTS model(id INTEGER PRIMARY KEY,state TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS runs(t INTEGER PRIMARY KEY, mah REAL)")
    db.execute("CREATE TABLE IF NOT EXISTS samples(t INTEGER PRIMARY KEY, ma REAL, mv REAL, pct INTEGER, online TEXT, boot TEXT, temp REAL, fcc INTEGER)")
    boot = read(Path("/proc/sys/kernel/random/boot_id"))
    count = 0
    while True:
        s = sample()
        db.execute("INSERT OR REPLACE INTO samples VALUES (?,?,?,?,?,?,?,?)", (s["t"],s["ma"],s["mv"],s["pct"],s["online"],boot,s.get("temp"),s.get("fcc")))
        if count % 6 == 0:
            db.execute("DELETE FROM samples WHERE t < ?", (s["t"] - 7*86400,))
        estimate(db,s,boot)
        db.commit()
        for hours in (1, 24):
            rows = db.execute("SELECT t,ma,boot FROM samples WHERE t BETWEEN ? AND ? ORDER BY t",
                              (s["t"] - hours*3600, s["t"])).fetchall()
            s[str(hours)] = integrate(rows)
            points = []
            stride = max(1, len(rows)//250)
            for i, (t, current, session) in enumerate(rows):
                if i and (session != rows[i-1][2] or t-rows[i-1][0]>25):
                    points.append(None)
                if current is None:
                    if points and points[-1] is not None:
                        points.append(None)
                elif i % stride == 0 or i == len(rows)-1:
                    points.append([t,current])
            s["plot"+str(hours)] = points
        publish("latte-power.json", json.dumps(s))
        publish("latte-battery", str(s["pct"] if s["pct"] is not None else "--") + "%\n")
        count += 1
        time.sleep(10)


if __name__ == "__main__":
    main()
