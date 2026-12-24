import os, time, threading
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder="static")
ADMIN_PIN = os.environ.get("ADMIN_PIN", "2027")
LOCK = threading.Lock()
state = {"participants": [], "answers": {}, "started": False, "index": 0,
         "phase": "lobby", "deadline": 0}

def public_state():
    return {**state}

def require_admin(data):
    return str(data.get("pin", "")) == ADMIN_PIN

@app.get("/")
def home():
    return send_from_directory("static", "index.html")

@app.get("/api/state")
def get_state():
    with LOCK:
        if state["phase"] == "question" and time.time() * 1000 >= state["deadline"]:
            state["phase"] = "results"
        return jsonify(public_state())

@app.post("/api/join")
def join():
    name = str((request.json or {}).get("name", "")).strip()[:30]
    if not name:
        return jsonify(error="צריך להזין שם"), 400
    with LOCK:
        if state["phase"] != "lobby":
            return jsonify(error="המשחק כבר התחיל"), 400
        if any(n.casefold() == name.casefold() for n in state["participants"]):
            return jsonify(error="השם הזה כבר הצטרף"), 400
        state["participants"].append(name)
        return jsonify(ok=True)

@app.post("/api/admin")
def admin():
    if not require_admin(request.json or {}):
        return jsonify(error="קוד מנהלת שגוי"), 403
    return jsonify(ok=True)

@app.post("/api/start")
def start():
    data = request.json or {}
    if not require_admin(data): return jsonify(error="קוד מנהלת שגוי"), 403
    with LOCK:
        if not state["participants"]: return jsonify(error="עדיין לא הצטרפו בנות"), 400
        state.update(started=True, index=0, phase="question", deadline=time.time()*1000+25000)
        return jsonify(ok=True)

@app.post("/api/answer")
def answer():
    data = request.json or {}
    name, choice = str(data.get("name","")).strip(), data.get("choice")
    with LOCK:
        if state["phase"] != "question" or time.time()*1000 >= state["deadline"]:
            state["phase"] = "results"
            return jsonify(error="הזמן הסתיים"), 400
        if name not in state["participants"]: return jsonify(error="השם לא נמצא בחדר"), 403
        if not isinstance(choice, int) or choice not in range(4): return jsonify(error="תשובה לא תקינה"), 400
        answers = state["answers"].setdefault(str(state["index"]), {})
        if name in answers: return jsonify(error="כבר ענית"), 400
        answers[name] = choice
        return jsonify(ok=True)

@app.post("/api/end")
def end():
    if not require_admin(request.json or {}): return jsonify(error="קוד מנהלת שגוי"), 403
    with LOCK:
        if state["phase"] == "question": state["phase"] = "results"
    return jsonify(ok=True)

@app.post("/api/timeout")
def timeout():
    with LOCK:
        if state["phase"] == "question" and time.time()*1000 >= state["deadline"]:
            state["phase"] = "results"
    return jsonify(ok=True)

@app.post("/api/next")
def next_question():
    if not require_admin(request.json or {}): return jsonify(error="קוד מנהלת שגוי"), 403
    with LOCK:
        if state["index"] >= 6:
            state["phase"] = "finished"
        else:
            state["index"] += 1
            state["phase"] = "question"
            state["deadline"] = time.time()*1000+25000
    return jsonify(ok=True)

@app.post("/api/reset")
def reset():
    if not require_admin(request.json or {}): return jsonify(error="קוד מנהלת שגוי"), 403
    with LOCK:
        state.update(participants=[], answers={}, started=False, index=0, phase="lobby", deadline=0)
    return jsonify(ok=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
