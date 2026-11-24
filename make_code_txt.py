"""Combine all source files into one .txt for submission (11501_DP_5_<student id>.txt).

Run:  python make_code_txt.py
"""
import os

STUDENT_ID = "315112004"
FILES = ["agent.py", "tools.py", "seed_demo_data.py", "eval.py", "config.json", "requirements.txt"]

base = os.path.dirname(os.path.abspath(__file__))
out = os.path.join(base, f"11501_DP_5_{STUDENT_ID}.txt")
with open(out, "w", encoding="utf-8") as f:
    f.write(f"# 11501_DP_5_{STUDENT_ID} — Senior Cat Care Agent (Gemini function calling)\n")
    f.write("# Files: " + ", ".join(FILES) + "\n\n")
    for name in FILES:
        f.write("#" * 70 + f"\n# FILE: {name}\n" + "#" * 70 + "\n")
        with open(os.path.join(base, name), encoding="utf-8") as src:
            f.write(src.read().rstrip() + "\n\n")
print("saved →", out)
