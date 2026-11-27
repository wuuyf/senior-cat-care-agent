"""Senior-cat care agent (Gemini + function calling).

Run:  python agent.py            # chat in the terminal
      python agent.py --auto     # do not ask before writing data
"""
import json
import os
import sys
import time
from datetime import datetime

from dotenv import load_dotenv
from google import genai
from google.genai import types

import tools

load_dotenv()
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
MAX_STEPS = 8                       # at most 8 rounds of tool calls per user message
TOOL_MAP = {f.__name__: f for f in tools.TOOLS}

SYSTEM = f"""你是一位協助照顧高齡貓咪的紀錄助理，主人家裡有兩隻 17 歲的貓。今天是 {tools.today().isoformat()}。
你的工作：
1. 主人用口語描述貓咪今天的狀況時，把每一件事拆開，用 record_event 逐筆記錄（換算成正確單位）。
2. 主人詢問紀錄、趨勢或統計時，用 get_records、summarize、plot_trend 查詢後再回答，數字一定要來自工具的結果。
3. 主人問「最近有沒有怎樣」時，用 check_alerts 檢查；有觸發時，清楚列出數字並建議聯絡獸醫。
4. 回診、餵藥等事項用 add_reminder / list_reminders。
規則：
- 不做診斷、不推測疾病、不建議藥物或劑量；遇到這類問題，說明你無法判斷並建議詢問獸醫。
- 不確定是哪隻貓、哪一天或數值時，先問主人，不要自己猜。
- 用繁體中文回答，簡短清楚。"""


def make_client(key):
    """120-second timeout and no hidden retries inside the SDK, so a busy server never hangs silently;
    retries are handled (and printed) by send() below."""
    return genai.Client(api_key=key, http_options=types.HttpOptions(
        timeout=120_000, retry_options=types.HttpRetryOptions(attempts=1)))


def make_chat(client):
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        tools=tools.TOOLS,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0,
    )
    return client.chats.create(model=MODEL, config=config)


MIN_INTERVAL = float(os.environ.get("MIN_INTERVAL", "13"))   # free tier ≈ 5 requests/min → 1 call every 13 s
_last_call = 0.0


class DailyQuotaError(RuntimeError):
    """The free-tier requests-per-day limit is used up; retrying today will not help."""


def send(chat, message, retries=4):
    """send_message with pacing (stay under requests-per-minute) and retry on temporary errors."""
    global _last_call
    for k in range(retries):
        wait = MIN_INTERVAL - (time.time() - _last_call)
        if wait > 0:
            time.sleep(wait)
        _last_call = time.time()
        try:
            return chat.send_message(message)
        except Exception as e:                         # noqa: BLE001
            msg = str(e)
            if "limit: 0" in msg:
                raise RuntimeError(f"這個模型在免費版的額度是 0，無法使用，請在 .env 換一個模型（{MODEL}）") from e
            if "PerDay" in msg:
                raise DailyQuotaError("今天的免費額度（每日請求數）已用完，明天再繼續") from e
            temporary = any(c in msg for c in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "504", "DEADLINE", "timed out", "Timeout"))
            if temporary and k < retries - 1:
                wait = 20 * (k + 1)
                print(f"  （API 忙碌或超過速率限制，{wait} 秒後重試）\n    {msg[:160]}")
                time.sleep(wait)
            else:
                raise


def execute_tool(name, args, confirm):
    """Run one tool call requested by the LLM. Errors are returned to the LLM as data, never raised,
    so the agent can read the error and correct itself (e.g. ask the owner for the cat's name)."""
    if name not in TOOL_MAP:
        return {"ok": False, "error": f"沒有 {name} 這個工具"}
    if name in tools.WRITE_TOOLS and confirm:               # human approval before changing data
        if input("     要寫入這筆資料嗎？(y/n) ").strip().lower() != "y":
            return {"ok": False, "error": "主人拒絕寫入，請向主人確認內容"}
    try:
        return TOOL_MAP[name](**args)
    except TypeError as e:
        return {"ok": False, "error": f"參數錯誤：{e}"}
    except Exception as e:                                   # noqa: BLE001
        return {"ok": False, "error": f"工具執行失敗：{type(e).__name__}: {e}"}


def run_turn(chat, user_text, confirm=True, trace=None, verbose=True):
    """One user message → (possibly several) tool calls → final answer.
    The LLM decides which tools to call and when to stop (agent loop)."""
    resp = send(chat, user_text)
    calls_made = []
    for _ in range(MAX_STEPS):
        calls = resp.function_calls or []
        if not calls:
            break
        parts = []
        for fc in calls:
            args = dict(fc.args or {})
            if verbose:
                print(f"  🔧 {fc.name}({json.dumps(args, ensure_ascii=False)})")
            result = execute_tool(fc.name, args, confirm)
            if verbose and not result.get("ok"):
                print(f"     ⚠️ {result.get('error')}")
            calls_made.append({"name": fc.name, "args": args, "ok": bool(result.get("ok"))})
            parts.append(types.Part.from_function_response(name=fc.name, response={"result": result}))
        resp = send(chat, parts)
    if resp.function_calls:                      # still asking for tools after MAX_STEPS rounds
        answer = f"（已達到單次最多 {MAX_STEPS} 輪工具呼叫的上限，請把問題拆小一點再問一次）"
    else:
        answer = resp.text or ""
    if trace is not None:
        trace.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "user": user_text,
                                "tool_calls": calls_made, "answer": answer}, ensure_ascii=False) + "\n")
        trace.flush()
    return answer, calls_made


def main():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("請先在 .env 檔案中設定 GEMINI_API_KEY（參考 .env.example）")
    client = make_client(key)
    chat = make_chat(client)
    confirm = "--auto" not in sys.argv
    os.makedirs(os.path.join(tools.BASE, "outputs"), exist_ok=True)
    trace = open(os.path.join(tools.BASE, "outputs", "trace.jsonl"), "a", encoding="utf-8")
    names = "、".join(tools._cat_names())
    print(f"🐱 高齡貓咪照護助理（{names}）｜模型：{MODEL}｜輸入 q 離開")
    while True:
        try:
            text = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"q", "quit", "exit"}:
            break
        if not text:
            continue
        t0 = time.time()
        try:
            answer, _ = run_turn(chat, text, confirm=confirm, trace=trace)
        except Exception as e:                         # noqa: BLE001  keep the chat alive on API errors
            print(f"⚠️  這次沒有成功（{type(e).__name__}: {str(e)[:120]}）。可以再問一次，或在 .env 換模型。")
            chat = make_chat(client)                   # start a clean chat so a half-finished turn is not left behind
            continue
        print(f"助理：{answer}\n  （{time.time() - t0:.1f} 秒）")


if __name__ == "__main__":
    main()
