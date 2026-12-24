"""새 버전(v3)을 before.py와 같은 세 상황에서 실행한다. 대기 시간은 줄이지 않는다."""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "bench")]

from before import read_state, start_site, summarize  # noqa: E402

from safety_training_autofill.domain import Content, Template, expand  # noqa: E402
from safety_training_autofill.engine import sync  # noqa: E402
from safety_training_autofill.site import BrowserSite, load_profile  # noqa: E402

PORTS = {"normal": 5091, "fail": 5092, "stop": 5093}

# v2 코드에 적혀 있던 교육 2종
TEMPLATES = [
    Template(Content(
        "일일 위험성 평가 회의", "회의", "현장소장 및 안전관리자", "15:00", "16:00", "위험성 평가 회의실",
        "현장소장 및 협력업체 현장소장,안전관리자,보건관리자,관리감독자,협력업체 담당자",
        "위험성평가 회의를 통한 고위험 작업 선별\n선별 고위험 작업은 집중관리 실시\n기타 안전,보건에 관련된 사항 전달")),
    Template(Content(
        "MSDS 교육", "교육", "보건관리자", "08:00", "10:00", "간이 안전교육장", "MSDS 물질 취급하는 신규근로자",
        "취급 물질 MSDS 및 경고표지 교육\nMSDS 취급시 보호구 착용법 교육")),
]


def run(port: int, stop_after: int = 0) -> None:
    plans = [plan for template in TEMPLATES for plan in expand(template, 2022, 8)]
    done = []
    site = BrowserSite(f"http://127.0.0.1:{port}", load_profile(), headless=True)
    try:
        site.login("demo", "demo1234")
        sync(site, plans, 2022, 8, progress=lambda *a: done.append(a),
             should_stop=lambda: bool(stop_after) and len(done) >= stop_after)
    finally:
        site.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=PORTS)
    scenario = parser.parse_args().scenario
    port = PORTS[scenario]
    server = start_site(port, *(["--fail-every", "10"] if scenario == "fail" else []))
    try:
        started = time.perf_counter()
        if scenario == "stop":
            run(port, stop_after=20)
        run(port)
        result = {"version": "v3", "scenario": scenario, "speed": 1,
                  "seconds": round(time.perf_counter() - started, 1), **summarize(read_state(port)["plans"])}
    finally:
        server.kill()
    (ROOT / f"bench/results/v3-{scenario}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
