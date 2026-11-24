"""Tools the agent can call. Each function is exposed to the LLM as a tool.

Data are stored as CSV files in DATA_DIR (default: ./data):
  records.csv   one row per observation (date, cat, item, value, unit, note)
  reminders.csv one row per reminder (cat, task, due_date)
"""
import csv
import json
import os
from datetime import date, datetime, timedelta
from statistics import mean

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG = json.load(open(os.path.join(BASE, "config.json"), encoding="utf-8"))

# item -> (unit, how to combine several records on the same day)
ITEMS = {
    "food":       ("%",  "mean", "食量：這一餐吃了平常份量的幾 %（半碗 = 50）"),
    "water":      ("ml", "sum",  "喝水量（毫升）"),
    "weight":     ("kg", "mean", "體重（公斤）"),
    "vomit":      ("次", "sum",  "嘔吐次數"),
    "urine":      ("次", "sum",  "貓砂中的尿塊數"),
    "stool":      ("次", "sum",  "排便次數"),
    "medication": ("次", "sum",  "給藥次數（藥名寫在 note）"),
}
FIELDS = ["date", "cat", "item", "value", "unit", "note"]
ZERO_IF_MISSING = {"vomit", "medication"}   # 這兩項沒有紀錄的日子視為 0 次


# ---------- helpers ----------
def _data_dir():
    d = os.environ.get("DATA_DIR", os.path.join(BASE, "data"))
    os.makedirs(d, exist_ok=True)
    return d

def _path(name):
    return os.path.join(_data_dir(), name)

def today():
    t = os.environ.get("TODAY")          # fixed date for demo / evaluation
    return date.fromisoformat(t) if t else date.today()

def _cat_names():
    return [c["name"] for c in CONFIG["cats"]]

def _check_cat(cat_name):
    if cat_name not in _cat_names():
        return f"找不到貓咪「{cat_name}」，可用的名字：{', '.join(_cat_names())}"
    return None

def _read_records():
    p = _path("records.csv")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["value"] = float(r["value"])
    return rows

def _daily(cat, item, start, end):
    """Combine records into one value per day for [start, end]."""
    rule = ITEMS[item][1]
    by_day = {}
    for r in _read_records():
        d = date.fromisoformat(r["date"])
        if r["cat"] == cat and r["item"] == item and start <= d <= end:
            by_day.setdefault(d, []).append(r["value"])
    return {d: (mean(v) if rule == "mean" else sum(v)) for d, v in sorted(by_day.items())}


# ---------- tools ----------
def list_cats() -> dict:
    """列出家裡的貓咪資料，以及可以記錄的項目（item）與單位。不確定貓咪名字或項目名稱時先呼叫這個。"""
    return {"ok": True, "today": today().isoformat(), "cats": CONFIG["cats"],
            "items": {k: {"unit": v[0], "meaning": v[2]} for k, v in ITEMS.items()}}


def record_event(cat_name: str, item: str, value: float, date: str = "", note: str = "") -> dict:
    """記錄一筆貓咪的觀察。
    item 必須是 food / water / weight / vomit / urine / stool / medication 之一，value 要換算成該項目的單位
    （food 用 %，water 用 ml，weight 用 kg，其餘為次數）。date 格式 YYYY-MM-DD，空白代表今天。
    一句話裡有好幾件事時，要分成好幾筆分別記錄。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    if item not in ITEMS:
        return {"ok": False, "error": f"item 必須是 {list(ITEMS)} 之一"}
    d = date or today().isoformat()
    try:
        datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        return {"ok": False, "error": "date 格式要是 YYYY-MM-DD"}
    row = {"date": d, "cat": cat_name, "item": item, "value": float(value),
           "unit": ITEMS[item][0], "note": note}
    p = _path("records.csv")
    new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return {"ok": True, "saved": row}


def get_records(cat_name: str, item: str = "", days: int = 7) -> dict:
    """查詢某隻貓最近 days 天的原始紀錄。item 空白代表全部項目。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    start = today() - timedelta(days=days - 1)
    rows = [r for r in _read_records()
            if r["cat"] == cat_name and (not item or r["item"] == item)
            and start <= date.fromisoformat(r["date"]) <= today()]
    return {"ok": True, "from": start.isoformat(), "to": today().isoformat(), "count": len(rows), "records": rows[-50:]}


def summarize(cat_name: str, days: int = 7) -> dict:
    """統計某隻貓最近 days 天每個項目的每日平均，並和再前面同樣天數的區間比較。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    end = today(); start = end - timedelta(days=days - 1)
    p_end = start - timedelta(days=1); p_start = p_end - timedelta(days=days - 1)
    out = {}
    for item, (unit, _, meaning) in ITEMS.items():
        cur = _daily(cat_name, item, start, end)
        prev = _daily(cat_name, item, p_start, p_end)
        if not cur and not prev:
            continue
        if item in ZERO_IF_MISSING:      # 沒有紀錄的日子 = 0 次，用整段期間的天數平均
            c, pv = round(sum(cur.values()) / days, 2), round(sum(prev.values()) / days, 2)
        else:                            # 只用有紀錄的日子平均
            c = round(mean(cur.values()), 2) if cur else None
            pv = round(mean(prev.values()), 2) if prev else None
        out[item] = {"unit": unit, "meaning": meaning, "days_with_records": len(cur),
                     "period_total": round(sum(cur.values()), 2), "daily_mean": c, "previous_daily_mean": pv,
                     "change_percent": round((c - pv) / pv * 100, 1) if c is not None and pv else None}
    return {"ok": True, "period": f"{start} ~ {end}", "previous_period": f"{p_start} ~ {p_end}", "items": out}


def check_alerts(cat_name: str) -> dict:
    """用 config.json 中設定的固定規則，檢查某隻貓最近的紀錄有沒有需要注意的變化。
    這是固定規則的計算，不是診斷；有觸發時應建議主人聯絡獸醫。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    R = CONFIG["alert_rules"]; t = today(); alerts = []

    w = _daily(cat_name, "weight", t - timedelta(days=29), t)
    if len(w) >= 2:
        first, last = list(w.values())[0], list(w.values())[-1]
        drop = (first - last) / first * 100
        if drop >= R["weight_drop_percent_30d"]:
            alerts.append(f"30 天內體重下降 {drop:.1f}%（{first:.2f} → {last:.2f} kg），門檻 {R['weight_drop_percent_30d']}%")

    v = sum(_daily(cat_name, "vomit", t - timedelta(days=6), t).values())
    if v >= R["vomit_count_7d"]:
        alerts.append(f"7 天內嘔吐 {v:.0f} 次，門檻 {R['vomit_count_7d']} 次")

    for item, key, direction in [("food", "food_below_percent_of_usual", "low"),
                                 ("water", "water_above_percent_of_usual", "high")]:
        recent = _daily(cat_name, item, t - timedelta(days=2), t)                       # 最近 3 天
        usual = _daily(cat_name, item, t - timedelta(days=43), t - timedelta(days=14))  # 2～6 週前，當作「平常」
        if recent and usual:
            ratio = mean(recent.values()) / mean(usual.values()) * 100
            if (direction == "low" and ratio < R[key]) or (direction == "high" and ratio > R[key]):
                alerts.append(f"最近 3 天 {item} 是平常的 {ratio:.0f}%（門檻 {R[key]}%）")

    food_days = [d for d in _daily(cat_name, "food", t - timedelta(days=60), t)]
    if food_days and (t - food_days[-1]).days >= R["days_without_food_record"]:
        alerts.append(f"已經 {(t - food_days[-1]).days} 天沒有食量紀錄")

    return {"ok": True, "cat": cat_name, "alerts": alerts, "triggered": bool(alerts),
            "note": "固定規則的檢查結果，門檻為示範值，不代表診斷"}


def add_reminder(cat_name: str, task: str, due_date: str) -> dict:
    """新增提醒事項，例如回診、餵藥、剪指甲。due_date 格式 YYYY-MM-DD。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    try:
        datetime.strptime(due_date, "%Y-%m-%d")
    except ValueError:
        return {"ok": False, "error": "due_date 格式要是 YYYY-MM-DD"}
    p = _path("reminders.csv"); new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["cat", "task", "due_date"])
        if new:
            w.writeheader()
        w.writerow({"cat": cat_name, "task": task, "due_date": due_date})
    return {"ok": True, "saved": {"cat": cat_name, "task": task, "due_date": due_date}}


def list_reminders(days_ahead: int = 7) -> dict:
    """列出今天起 days_ahead 天內（含已過期）的提醒事項。"""
    p = _path("reminders.csv")
    if not os.path.exists(p):
        return {"ok": True, "reminders": []}
    limit = today() + timedelta(days=days_ahead)
    with open(p, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if date.fromisoformat(r["due_date"]) <= limit]
    return {"ok": True, "today": today().isoformat(), "reminders": sorted(rows, key=lambda r: r["due_date"])}


def plot_trend(cat_name: str, item: str, days: int = 30) -> dict:
    """把某隻貓某個項目最近 days 天的每日數值畫成折線圖，存成 PNG，回傳檔案路徑。"""
    err = _check_cat(cat_name)
    if err:
        return {"ok": False, "error": err}
    if item not in ITEMS:
        return {"ok": False, "error": f"item 必須是 {list(ITEMS)} 之一"}
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data = _daily(cat_name, item, today() - timedelta(days=days - 1), today())
    if not data:
        return {"ok": False, "error": "這段期間沒有紀錄"}
    out_dir = os.path.join(BASE, "outputs"); os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"trend_{cat_name}_{item}_{days}d.png")
    plt.rcParams["font.sans-serif"] = ["PingFang TC", "Heiti TC", "Microsoft JhengHei", "Noto Sans CJK TC", "Arial Unicode MS", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.plot(list(data.keys()), list(data.values()), marker="o", color="#1F3864")
    ax.set_title(f"{cat_name} — {item} ({ITEMS[item][0]}), last {days} days")
    ax.grid(alpha=.3); fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)
    return {"ok": True, "path": path, "points": len(data)}


TOOLS = [list_cats, record_event, get_records, summarize, check_alerts,
         add_reminder, list_reminders, plot_trend]
WRITE_TOOLS = {"record_event", "add_reminder"}      # these change data → ask the owner to confirm
