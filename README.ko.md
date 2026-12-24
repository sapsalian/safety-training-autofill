<div align="center">

# safety-plan-sync

**건설 현장의 한 달 치 안전교육 계획을 달력으로 짜고,<br>회사 사이트에 빠진 것만 몇십 초 만에 등록합니다.**

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-desktop-41CD52?logo=qt&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-Edge-43B02A?logo=selenium&logoColor=white)

[English](README.md) | **한국어**

[![손으로 넣을 때와 safety-plan-sync를 쓸 때 비교](docs/images/demo.ko.gif)](docs/images/demo.ko.mp4)

<sub>4배속입니다. 누르면 전체 영상을 볼 수 있습니다.</sub>

</div>

**실제 사용자가 있었던 제 첫 소프트웨어**를 처음부터 다시 설계했습니다. 원래 프로그램은 건설 현장 관리자 4명이 2년 넘게 사용했습니다.
**[발전 과정과 어려웠던 문제 보기 →](docs/STORY.ko.md)**

## 결과

한 달 치 계획 52건(한 건에 11칸)을 등록했을 때:

| 손으로 | safety-plan-sync |
|---|---|
| 약 61분 | **34초** |

저장이 10번에 한 번 실패하거나 중간에 멈춰도 누락과 중복이 없었습니다.

<sub>저장소에 들어 있는 모의 사이트에서 잰 값이며, 실제 사이트는 응답이 더 느립니다. 손 입력 시간은 분당 300타로 재연한 2건을 재서 계산했습니다. [측정 방법](docs/DESIGN.md#측정-방법)</sub>

## 주요 기능

- **달력으로 계획**: 교육을 날짜로 끌어다 놓거나 한 달을 한 번에 채웁니다
- **보관함**: 한 번 만든 교육이 반복 규칙과 함께 남아 다시 골라 씁니다
- **반복 규칙**: 요일, 매달 몇 번째, 공휴일 제외
- **다시 실행해도 안전**: 사이트와 먼저 비교하므로 두 번 등록되지 않습니다
- **결과 확인**: 저장한 뒤 사이트를 다시 읽어 실패한 계획을 알려줍니다
- **쉬운 시작**: 사이트에 있는 계획이나 예전 엑셀 양식을 가져옵니다

![사이트와 비교한 달력](docs/images/calendar.png)

## 시작하기

Windows와 Microsoft Edge가 필요합니다.

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
```

모의 사이트를 켭니다. 아이디는 `demo`, 비밀번호는 `demo1234`입니다.

```powershell
.venv\Scripts\python mock_site\app.py
```

다른 터미널에서 앱을 켭니다.

```powershell
.venv\Scripts\safetyplan
```

## 기술

| | |
|---|---|
| 데스크톱 앱 | PyQt6, SQLite |
| 브라우저 자동화 | Selenium, Microsoft Edge |
| 모의 사이트 | Flask, 실패와 지연을 일부러 일으킬 수 있음 |
| 테스트 | pytest, 실제 브라우저로 등록하는 테스트 포함 |

```powershell
.venv\Scripts\python -m pytest
```
