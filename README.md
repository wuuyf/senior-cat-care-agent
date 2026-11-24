# 高齡貓咪照護 Agent

用口語告訴 agent 貓咪今天的狀況，它會自己決定要呼叫哪些工具：記錄、查詢、統計、畫趨勢圖、檢查異常、設定提醒。

```
你：小橘今天吐了兩次，晚餐只吃了三分之一
  🔧 record_event({"cat_name": "小橘", "item": "vomit", "value": 2})
  🔧 record_event({"cat_name": "小橘", "item": "food", "value": 33.3, "note": "晚餐"})
助理：已記錄小橘今天嘔吐 2 次、晚餐食量 33%。
```

## 檔案

| 檔案 | 內容 |
|---|---|
| `agent.py` | Agent 主程式（harness）：把訊息傳給 Gemini、執行它要求的工具、把結果傳回去，重複到得出答案 |
| `tools.py` | Agent 可以使用的 8 個工具 |
| `config.json` | 貓咪的名字、提醒規則的門檻 |
| `seed_demo_data.py` | 產生 45 天的**模擬**資料（示範與評估用） |
| `eval.py` | 用 20 則固定的測試訊息評估 agent |
| `make_code_txt.py` | 把程式碼合併成繳交用的 `11501_DP_5_315112004.txt` |

## 第一次執行（Mac + VS Code）

**1. 確認有 Python 3.10 以上**
打開「終端機」，輸入 `python3 --version`。沒有的話，從 https://www.python.org/downloads/ 下載安裝。

**2. 用 VS Code 開啟這個資料夾**
「檔案 → 開啟資料夾」，選擇 `cat_care_agent`。左側「延伸模組」搜尋並安裝 **Python**（Microsoft 出的）。

**3. 建立虛擬環境並安裝套件**
在 VS Code 上方選「終端機 → 新增終端機」，依序輸入：
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
之後每次打開新的終端機，都要先執行 `source .venv/bin/activate`。

**4. 申請 Gemini API key**
到 https://aistudio.google.com/ 用 Google 帳號登入，點「Get API key」建立一組 key。
把 `.env.example` 複製一份並改名為 `.env`，把 key 貼在 `GEMINI_API_KEY=` 後面。
（免費額度和可用的模型名稱會變動，以 Google AI Studio 網站上的說明為準。）

**5. 改成你家貓咪的名字**
打開 `config.json`，把 `咪咪`、`小橘` 改成你家貓咪的名字。

**6. 產生模擬資料並開始使用**
```bash
python seed_demo_data.py     # 產生到昨天為止的 45 天模擬資料（會覆蓋 data/ 裡的紀錄）
python agent.py              # 開始對話，輸入 q 離開
```
要記錄真實資料時，先刪除 `data/records.csv` 再開始使用，就不會和模擬資料混在一起。

**7. 執行評估**
```bash
python eval.py               # 結果存在 outputs/eval_<模型名稱>.csv
```
免費版每個模型每天只有約 20 次請求、每分鐘 5 次（以 AI Studio 的 Rate Limit 頁面為準），20 則測試大約需要 50～60 次請求，所以要分 3 天左右跑完。程式每次呼叫之間會自動間隔 13 秒；每日額度用完時會自動停下並存檔，隔天再執行同一個指令就會從中斷的那一題接著跑。

**8. 產生繳交用的程式碼檔**
```bash
python make_code_txt.py
```

## 安全設計

- **寫入前需要主人確認**：新增紀錄或提醒前，會先詢問 `(y/n)`。用 `python agent.py --auto` 可以跳過確認。
- **不做診斷**：遇到疾病、用藥相關問題，agent 會說明無法判斷，並建議詢問獸醫。
- **提醒規則是固定的門檻**，數值在 `config.json`，只是示範值，請依獸醫的建議調整。
- **每次對話都記錄**在 `outputs/trace.jsonl`（使用者訊息、呼叫了哪些工具、回答）。
