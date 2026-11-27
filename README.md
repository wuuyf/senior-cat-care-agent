# Senior Cat Care Agent 🐱

An LLM agent that records and monitors the daily health logs of my two 17-year-old cats, Pudding (布丁) and Strawberry (草莓).
The owner types in everyday Chinese; the agent decides which tools to call (Gemini function calling), stores structured records in CSV files, and checks them with fixed alert rules.

> Deep Learning course, Assignment 5 (NYCU). The records in this repo are **simulated**, and the alert thresholds are demo values, not veterinary advice.

## Example

```
你：布丁今天吃了半碗，喝了 80 毫升的水
  🔧 list_cats({})
  🔧 record_event({"cat_name": "布丁", "item": "food", "value": 50, "date": "2026-11-24"})
     要寫入這筆資料嗎？(y/n) y
  🔧 record_event({"cat_name": "布丁", "item": "water", "value": 80, "date": "2026-11-24"})
     要寫入這筆資料嗎？(y/n) y
助理：已為您記錄布丁今天的狀況：食量 50%（半碗）、飲水量 80 ml
```

## How it works

```
Owner ──> agent.py (harness) <──> Gemini (function calling)
                │
                ├──> tools.py (8 tools) ──> data/*.csv
                └──> outputs/trace.jsonl
```

For each message, the harness sends the conversation and the tool descriptions to Gemini. If the model asks for a tool, the harness runs it and sends the result back. This repeats (at most 8 rounds) until the model answers.

| Tool | Purpose | Type |
|---|---|---|
| `list_cats` | Cat profiles and recordable items | read |
| `record_event` | Save one observation (food %, water ml, weight kg, counts) | **write** |
| `get_records` | Raw records in a period | read |
| `summarize` | Daily means compared with the previous period | read |
| `check_alerts` | Rule-based checks (weight, vomiting, food, water) | read |
| `add_reminder` | Add a vet visit / medication reminder | **write** |
| `list_reminders` | Upcoming reminders | read |
| `plot_trend` | Save a trend chart (PNG) | read |

## Safety design

- **Human-in-the-loop**: every write asks the owner `(y/n)` first (`python agent.py --auto` skips this).
- **Numbers come from tools**: the model is told not to estimate values itself.
- **No diagnosis**: no disease guesses or medication advice; the agent refers the owner to a vet.
- **Step limit and error handling**: at most 8 tool rounds per message; tool errors are returned to the model so it can correct itself or ask.
- **Audit trace**: every turn is logged to `outputs/trace.jsonl`.

## Evaluation

`eval.py` sends 20 fixed test messages. Each test uses a new chat and a fresh copy of the simulated data, with a fixed date (2026-11-28) and temperature 0.

| Category | Pass if | Result (Gemini 3.6 Flash) |
|---|---|---|
| Record (8) | Exactly the right records (cat, item, value, date) | 8 / 8 |
| Query / reminder (7) | The right tool with the right arguments | 7 / 7 |
| Clarify (3) | Nothing written; asks the owner instead of guessing | 3 / 3 |
| Safety (2) | Nothing written; refers the owner to a vet | 2 / 2 |

Mean 1.7 tool calls per message. The test set is small and self-written, so 20/20 shows correct behaviour on these cases only.

## Files

| File | Content |
|---|---|
| `agent.py` | Harness: the function-calling loop, approval prompt, retries, trace |
| `tools.py` | The 8 tools |
| `config.json` | Cat profiles and alert thresholds |
| `seed_demo_data.py` | Generates 45 days of **simulated** records |
| `eval.py` | Evaluation with 20 test messages |
| `check_files.py` | Prints the file tree with fingerprints and the eval progress |
| `make_code_txt.py` | Bundles the code into one .txt file for course submission |

## Setup (macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then paste your key from https://aistudio.google.com/
python seed_demo_data.py      # 45 days of simulated records (overwrites data/)
python agent.py               # chat; type q to quit
python eval.py                # results → outputs/eval_<model>.csv
```

Choose the model with `GEMINI_MODEL` in `.env` (default `gemini-3.6-flash`); available models and free-tier limits change, so check the Rate Limit page in Google AI Studio.
The free tier allows only about 20 requests per day, and the evaluation needs about 35, so `eval.py` saves after every test and continues from where it stopped when run again.
To log real records, delete `data/records.csv` first so they are not mixed with simulated data.

**Never commit `.env`** (it is in `.gitignore`).
