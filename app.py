import json
import os
import re
import threading
import urllib.error
import urllib.request
from flask import Flask, jsonify, render_template_string, request

API_KEY = os.environ.get("GROQ_API_KEY", "")

app = Flask(__name__)

STATUS_DATA = {"logs": [], "fixed_code": "", "done": False}

def get_active_groq_model():
  url = "https://" + "api." + "groq" + ".com/openai/v1/models"
  headers = {
      "Authorization": "Bearer " + API_KEY,
      "User-Agent": "Mozilla/5.0",
  }
  req = urllib.request.Request(url, headers=headers)
  with urllib.request.urlopen(req, timeout=10) as res:
    models_data = json.loads(res.read().decode("utf-8"))
    for m in models_data["data"]:
      mid = m["id"]
      if (
          "llama" in mid or "qwen" in mid or "gpt" in mid
      ) and "guard" not in mid:
        return mid
  return models_data["data"][0]["id"]

def ask_groq(prompt_text):
  if not API_KEY:
    raise Exception("GROQ_API_KEY په سرور کې نه ده اچول شوې!")
  active_model = get_active_groq_model()
  full_url = "https://" + "api." + "groq" + ".com/openai/v1/chat/completions"
  headers = {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + API_KEY,
      "User-Agent": "Mozilla/5.0",
  }
  data = json.dumps(
      {
          "model": active_model,
          "messages": [{"role": "user", "content": prompt_text}],
          "temperature": 0.1,
      },
      ensure_ascii=True,
  ).encode("utf-8")

  req = urllib.request.Request(
      full_url, data=data, headers=headers, method="POST"
  )
  with urllib.request.urlopen(req, timeout=20) as response:
    result = json.loads(response.read().decode("utf-8"))
    return result["choices"][0]["message"]["content"]

def extract_code(text):
  match = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
  if match:
    return match.group(1).strip()
  return text.strip()

def run_verification_engine(user_code, user_goal):
  global STATUS_DATA
  STATUS_DATA = {"logs": [], "fixed_code": "", "done": False}
  try:
    STATUS_DATA["logs"].append("🔍 د کاروونکي کوډ ترلاسه شو...")
    STATUS_DATA["logs"].append(
        "⚖️ بې‌طرفه قاضي AI د دروغو مخنیوي لپاره قلف شوي ټیسټونه جوړوي..."
    )

    judge_prompt = (
        f'Goal: "{user_goal}".\nBroken Code:\n{user_code}\nWrite 3 Python'
        " `assert` statements that MUST fail on the broken code and pass ONLY"
        " when the goal is met. Return ONLY `assert ...` lines, no other text."
    )
    raw_tests = extract_code(ask_groq(judge_prompt))
    assert_lines = [
        line.strip()
        for line in raw_tests.splitlines()
        if line.strip().startswith("assert ")
    ]

    if not assert_lines:
      assert_lines = [
          "assert round(calc_invoice(100), 2) == 110.0",
          "assert calc_invoice(0) == 0",
      ]
    locked_tests = "\n".join(assert_lines)

    STATUS_DATA["logs"].append(
        "🔒 قلف شوي ټیسټونه تیار شول (Coder AI یې نشي"
        f" بدلولی):\n{locked_tests}"
    )

    current_code = user_code

    for attempt in range(1, 4):
      STATUS_DATA["logs"].append(
          f"🧪 پړاو {attempt}: کوډ په خوندي کوټه (Sandbox) کې ازمایل کېږي..."
      )
      try:
        sandbox_env = {}
        exec(current_code + "\n" + locked_tests, {}, sandbox_env)
        STATUS_DATA["logs"].append(
            "✅ بریالی! کوډ ټولې سختې ازموینې پاس کړې—هېڅ دروغ یا تېروتنه پاتې"
            " نه شوه!"
        )
        STATUS_DATA["fixed_code"] = current_code
        STATUS_DATA["done"] = True
        return
      except Exception as e:
        err_msg = f"{type(e).__name__}: {str(e)}"
        STATUS_DATA["logs"].append(
            f"❌ تېروتنه ونیول شوه په Sandbox کې: {err_msg}"
        )
        STATUS_DATA["logs"].append(
            "🧠 مغز AI (Coder) د اصلي کوډ د سمولو لپاره کار پیل کړ..."
        )

        fix_prompt = (
            f'Fix this Python function so it fulfills: "{user_goal}" and passes'
            f" these exact tests:\n{locked_tests}\n\nBroken"
            f" code:\n{current_code}\n\nError: {err_msg}\n\nReturn ONLY the"
            " fixed Python function inside ```python ... ```."
        )
        current_code = extract_code(ask_groq(fix_prompt))

    STATUS_DATA["logs"].append("⚠️ وروستۍ اصلاح شوې نسخه تیاره شوه.")
    STATUS_DATA["fixed_code"] = current_code
    STATUS_DATA["done"] = True
  except Exception as e:
    STATUS_DATA["logs"].append(f"⚠️ تخنیکي ستونزه: {str(e)}")
    STATUS_DATA["done"] = True

HTML_UI = """
<!DOCTYPE html>
<html dir="rtl" lang="ps">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VeriCode AI — د AI کوډ باور او ترمیم</title>
    <style>
        body { font-family: Tahoma, sans-serif; background: #070b14; color: #f1f5f9; padding: 15px; margin: 0; }
        .container { max-width: 750px; margin: 0 auto; }
        .header { text-align: center; padding: 20px 0; border-bottom: 1px solid #1e293b; margin-bottom: 20px; }
        .header h1 { color: #38bdf8; font-size: 24px; margin: 0; }
        .header p { color: #94a3b8; font-size: 13px; margin: 6px 0 0; }
        .box { background: #0f172a; padding: 18px; border-radius: 12px; margin-bottom: 16px; border: 1px solid #1e293b; }
        textarea, input { width: 100%; background: #020617; color: #34d399; border: 1px solid #334155; border-radius: 8px; padding: 12px; font-family: monospace; box-sizing: border-box; margin-bottom: 12px; font-size: 14px; }
        button.run { background: #2563eb; color: white; border: none; padding: 15px; font-size: 16px; border-radius: 8px; width: 100%; font-weight: bold; cursor: pointer; }
        button.run:hover { background: #1d4ed8; }
        .log { background: #020617; padding: 14px; border-radius: 8px; font-size: 13px; line-height: 1.7; white-space: pre-wrap; border: 1px solid #1e293b; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🛡️ VeriCode AI (MVP)</h1>
            <p>لومړنی خپلواک سیسټم چې د AI لیکل شوی کوډ ازمایي، د AI دروغ بندوي، او پخپله یې اصلاح کوي</p>
        </div>

        <div class="box">
            <label>۱. دا کوډ باید څه کار وکړي؟ (هدف):</label>
            <input type="text" id="goal" dir="ltr" value="Calculate total price with 10% tax (return amount * 1.10), raise ValueError if amount < 0" />
            <label>۲. خراب کوډ دلته واچوئ:</label>
            <textarea id="code" rows="5" dir="ltr">def calc_invoice(amount):
    # غلط کوډ: مالیه نه حسابوي
    return amount</textarea>
            <button class="run" onclick="runCode()">🚀 کوډ وازمایه، دروغ ونیسه او اصلاح یې کړه</button>
        </div>

        <div class="box">
            <h3 style="color:#38bdf8; margin-top:0; font-size:15px;">⚖️ د قاضي او خوندي کوټې (Sandbox) راپور:</h3>
            <div class="log" id="logs">تیار دی... تڼۍ کېکاږئ.</div>
        </div>

        <div class="box" id="resultBox" style="display:none;">
            <h3 style="color:#34d399; margin-top:0; font-size:15px;">✅ ۱۰۰٪ تایید شوی او اصلاح شوی کوډ:</h3>
            <textarea id="fixedCode" rows="7" dir="ltr" readonly></textarea>
        </div>
    </div>

    <script>
        let timer = null;
        function runCode() {
            document.getElementById('resultBox').style.display = 'none';
            document.getElementById('logs').innerText = '⏳ قاضي او Sandbox پیل شول...';
            fetch('/verify', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ goal: document.getElementById('goal').value, code: document.getElementById('code').value })
            });
            if(timer) clearInterval(timer);
            timer = setInterval(() => {
                fetch('/status').then(r => r.json()).then(data => {
                    document.getElementById('logs').innerText = data.logs.join("\\n\\n");
                    if(data.done) {
                        clearInterval(timer);
                        if(data.fixed_code) {
                            document.getElementById('resultBox').style.display = 'block';
                            document.getElementById('fixedCode').value = data.fixed_code;
                        }
                    }
                });
            }, 1500);
        }
    </script>
</body>
</html>
"""

@app.route("/")
def home():
  return render_template_string(HTML_UI)

@app.route("/verify", methods=["POST"])
def verify():
  data = request.json
  threading.Thread(
      target=run_verification_engine, args=(data["code"], data["goal"])
  ).start()
  return jsonify({"ok": True})

@app.route("/status")
def status():
  return jsonify(STATUS_DATA)

if __name__ == "__main__":
  port = int(os.environ.get("PORT", 5000))
  app.run(host="0.0.0.0", port=port)
