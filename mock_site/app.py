"""옛 코드를 실행할 수 있는 모의 안전관리 사이트. 화면 요소의 이름은 모두 지어낸 것이다.

저장 실패(--fail-every)와 응답 지연(--latency, --hang-every)을 일부러 일으킬 수 있다.
"""

from __future__ import annotations

import argparse
import re
import threading
import time

from flask import Flask, abort, jsonify, redirect, render_template, request, session

FIELDS = (
    "title", "kind", "trainer", "start_date", "end_date",
    "start_time", "end_time", "place", "trainee", "detail", "executed",
)


def normalize_date(text: str) -> str:
    """2022/7/1처럼 0이 빠진 날짜도 받아 2022/07/01로 맞춘다."""
    match = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", text.strip())
    if not match:
        raise ValueError(f"날짜 형식이 올바르지 않습니다: {text}")
    year, month, day = map(int, match.groups())
    return f"{year:04}/{month:02}/{day:02}"


def create_app(
    menu: str = "left", latency: float = 0.2, fail_every: int = 0,
    hang_every: int = 0, hang_seconds: float = 8.0,
) -> Flask:
    app = Flask(__name__)
    app.secret_key = "mock-site-only"
    plans: list[dict] = []
    attempts = {"save": 0}
    lock = threading.Lock()

    def require_login() -> None:
        if "user" not in session:
            abort(401)

    @app.get("/")
    def root():
        return redirect("/login")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = ""
        if request.method == "POST":
            if (request.form["id"], request.form["pw"]) == ("demo", "demo1234"):
                session["user"] = "demo"
                return redirect("/main")
            error = "아이디 또는 비밀번호가 올바르지 않습니다."
        return render_template("login.html", error=error)

    @app.get("/main")
    def main():
        if "user" not in session:
            return redirect("/login")
        return render_template("main.html", menu=menu)

    @app.get("/plan/list")
    def plan_list():
        require_login()
        month = request.args.get("month") or time.strftime("%Y-%m")
        prefix = month.replace("-", "/")
        with lock:
            rows = [p for p in plans if p["start_date"].startswith(prefix)]
        rows.sort(key=lambda p: (p["start_date"], p["start_time"], p["id"]))
        return render_template("list.html", rows=rows, month=month)

    @app.get("/plan/editor")
    def editor():
        require_login()
        return render_template("editor.html")

    @app.post("/api/plans")
    def save():
        require_login()
        body = request.get_json()
        with lock:
            attempts["save"] += 1
            count = attempts["save"]
        time.sleep(latency)
        if fail_every and count % fail_every == 0:
            return jsonify(error="일시적인 오류로 저장하지 못했습니다."), 503
        try:
            plan = {name: str(body.get(name, "")).strip() for name in FIELDS}
            if not plan["title"]:
                raise ValueError("제목을 입력하세요.")
            plan["start_date"] = normalize_date(plan["start_date"])
            plan["end_date"] = normalize_date(plan["end_date"])
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        with lock:
            plan["id"] = len(plans) + 1
            plans.append(plan)
        if hang_every and count % hang_every == 0:
            time.sleep(hang_seconds)  # 저장은 됐지만 응답만 늦는 상황
        return jsonify(id=plan["id"])

    @app.get("/_test/state")
    def state():
        with lock:
            return jsonify(plans=plans, save_attempts=attempts["save"])

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5050)
    parser.add_argument("--menu", choices=("left", "topbar"), default="left", help="topbar는 v1 시절 메뉴")
    parser.add_argument("--latency", type=float, default=0.2)
    parser.add_argument("--fail-every", type=int, default=0, help="N번째 저장마다 실패")
    parser.add_argument("--hang-every", type=int, default=0, help="N번째 저장마다 응답 지연")
    args = parser.parse_args()
    app = create_app(args.menu, args.latency, args.fail_every, args.hang_every)
    print(f"http://127.0.0.1:{args.port}  (아이디 demo / 비밀번호 demo1234)", flush=True)
    app.run("127.0.0.1", args.port, threaded=True)


if __name__ == "__main__":
    main()
