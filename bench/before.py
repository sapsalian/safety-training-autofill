"""옛 코드(v2)를 세 상황에서 실행하고 사이트에 남은 결과를 센다.

    python bench/before.py normal --speed 1   실제 속도로 측정(10분 이상)
    python bench/before.py fail               저장 10번 중 1번 실패
    python bench/before.py stop               20건 뒤 끊기고 처음부터 재실행
"""

import argparse
import json
import subprocess
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parents[1]
PORTS = {"normal": 5081, "fail": 5082, "stop": 5083}
HOLIDAY = "2022/08/15"


def expected() -> set:
    """2022년 8월에서 일요일과 광복절을 뺀 날의 교육 2종."""
    from datetime import date
    days = [date(2022, 8, d) for d in range(1, 32)]
    return {
        (f"{d:%Y/%m/%d}", title) for d in days if d.weekday() != 6 and f"{d:%Y/%m/%d}" != HOLIDAY
        for title in ("일일 위험성 평가 회의", "MSDS 교육")
    }


def summarize(plans: list) -> dict:
    counts = Counter((p["start_date"], p["title"]) for p in plans)
    want = expected()
    return {
        "needed": len(want),
        "registered": len(plans),
        "missing": len(want - set(counts)),
        "duplicated": sum(n - 1 for n in counts.values()),
        "on_holiday": counts[(HOLIDAY, "일일 위험성 평가 회의")] + counts[(HOLIDAY, "MSDS 교육")],
    }


def start_site(port: int, *extra: str) -> subprocess.Popen:
    site = subprocess.Popen(
        [sys.executable, ROOT / "mock_site/app.py", "--port", str(port), "--latency", "0.05", *extra],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
    )
    site.stdout.readline()
    return site


def read_state(port: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/_test/state") as response:
        return json.load(response)


def run_v2(port: int, speed: float, *extra: str) -> dict:
    done = subprocess.run(
        [sys.executable, ROOT / "bench/run_v2.py", "--url", f"http://127.0.0.1:{port}",
         "--month", "8", "--speed", str(speed), *extra],
        capture_output=True, text=True, check=True,
    )
    return json.loads(done.stdout.strip().splitlines()[-1])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=PORTS)
    parser.add_argument("--speed", type=float, default=20)
    args = parser.parse_args()
    port = PORTS[args.scenario]
    site = start_site(port, *(["--fail-every", "10"] if args.scenario == "fail" else []))
    try:
        seconds = 0.0
        if args.scenario == "stop":
            seconds += run_v2(port, args.speed, "--stop-after", "20")["original_time"]
        seconds += run_v2(port, args.speed)["original_time"]
        result = {"version": "v2", "scenario": args.scenario, "speed": args.speed,
                  "seconds": round(seconds, 1), **summarize(read_state(port)["plans"])}
    finally:
        site.kill()
    out = ROOT / "bench/results"
    out.mkdir(exist_ok=True)
    (out / f"v2-{args.scenario}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
