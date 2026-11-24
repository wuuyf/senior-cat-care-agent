"""Create SIMULATED demo records (not real data) for the two cats in config.json.

Cat 1: stable.  Cat 2: during the last ~10 days, weight slowly drops, drinks more,
eats less and vomits more — so check_alerts has something to find in the demo.

Run:  python seed_demo_data.py            # writes data/records.csv (overwrites)
"""
import csv
import os
import random
from datetime import timedelta

import tools


def seed(data_dir=None, days=45, rnd_seed=0):
    rnd = random.Random(rnd_seed)
    if data_dir:
        os.environ["DATA_DIR"] = data_dir
    out = os.path.join(tools._data_dir(), "records.csv")
    c1, c2 = tools._cat_names()[:2]
    t = tools.today()
    rows = []
    for i in range(days, 0, -1):
        d = (t - timedelta(days=i)).isoformat()          # up to yesterday
        late = i <= 10                                     # last 10 days: cat 2 changes
        for cat, w0 in [(c1, 4.20), (c2, 3.90)]:
            worse = cat == c2 and late
            for meal in ("早餐", "晚餐"):
                food = rnd.gauss(45 if worse else 85, 8)
                rows.append([d, cat, "food", round(max(10, min(100, food))), "%", meal])
            water = rnd.gauss(190 if worse else 110, 12)
            rows.append([d, cat, "water", round(water), "ml", ""])
            rows.append([d, cat, "urine", rnd.choice([3, 4]) if worse else rnd.choice([2, 3]), "次", ""])
            if rnd.random() < 0.8:
                rows.append([d, cat, "stool", 1, "次", ""])
            if rnd.random() < (0.45 if worse else 0.05):
                rows.append([d, cat, "vomit", 1, "次", ""])
            if i % 7 == 0 or (worse and i % 3 == 1):          # weighed weekly (more often when worse)
                w = w0 + rnd.gauss(0, 0.01)
                if worse:                                      # cat 2: about -0.03 kg per day in the last 10 days
                    w = w0 - (11 - i) * 0.03 + rnd.gauss(0, 0.01)
                rows.append([d, cat, "weight", round(w, 2), "kg", ""])
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(tools.FIELDS)
        for r in rows:
            w.writerow(r[:5] + [r[5] + "（模擬資料）" if r[5] else "模擬資料"])
    rem = os.path.join(tools._data_dir(), "reminders.csv")
    if os.path.exists(rem):
        os.remove(rem)
    return out, len(rows)


if __name__ == "__main__":
    path, n = seed()
    print(f"已產生 {n} 筆模擬紀錄 → {path}")
    for cat in tools._cat_names()[:2]:
        print(cat, tools.check_alerts(cat)["alerts"])
