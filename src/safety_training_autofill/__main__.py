from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from PyQt6.QtCore import QStandardPaths
from PyQt6.QtWidgets import QApplication

from .store import Store
from .ui import theme
from .ui.main_window import MainWindow


def main() -> None:
    parser = argparse.ArgumentParser(description="안전교육 계획을 달력으로 짜고 사이트에 빠진 것만 등록합니다.")
    parser.add_argument("--data", type=Path, help="자료 파일 위치")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("safety-training-autofill")
    app.setStyleSheet(theme.STYLE)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation))
    today = date.today()
    following = (today.year + today.month // 12, today.month % 12 + 1)  # 보통 다음 달 계획을 짠다
    window = MainWindow(Store(args.data or folder / "plans.db"), *following)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
