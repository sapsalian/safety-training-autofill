<div align="center">

# safety-training-autofill

**건설 현장의 한 달 치 안전교육 계획을 달력으로 짜면,<br>회사 사이트에 빠진 것만 골라 자동으로 입력합니다.**

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-desktop-41CD52?logo=qt&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-Edge-43B02A?logo=selenium&logoColor=white)

[English](README.md) | **한국어**

[![손으로 넣을 때와 safety-training-autofill을 쓸 때 비교](docs/images/demo.ko.gif)](#전체-영상)

<sub>양쪽 모두 10배속으로 시작하고, 앱이 끝난 뒤 남은 손 입력은 580배속입니다. [전체 영상 보기 (64초)](#전체-영상)</sub>

</div>

**실제 사용자가 있었던 제 첫 소프트웨어**를 처음부터 다시 설계했습니다. 원래 프로그램은 건설 현장 관리자 4명이 2년 넘게 사용했습니다.
**[발전 과정과 어려웠던 문제 보기 →](docs/STORY.ko.md)**

## 결과

한 달 치 계획 52건(한 건에 11칸)을 등록했을 때:

| 손으로 | safety-training-autofill, 첫 달 | 다음 달부터 |
|---|---|---|
| 60분 30초 | **2분 52초** | **33초** |

첫 달에는 교육 2종을 처음 입력하는 시간까지 들어 있습니다. 앱이 끝났을 때 손으로는 52건 중 2건을 마쳤습니다.
저장이 10번에 한 번 실패하거나 중간에 멈춰도 누락과 중복이 없었습니다.

<sub>저장소에 들어 있는 모의 사이트에서 잰 값이며, 실제 사이트는 응답이 더 느립니다. 양쪽 모두 분당 300타로 재연했고, 다음 달은 46건입니다. [측정 방법](docs/DESIGN.md#측정-방법)</sub>

### 전체 영상

https://github.com/user-attachments/assets/41fe5663-383c-413d-a7b0-918368ec82a1

## 주요 기능

- **체크 한 번으로 한 달 계획**: 교육을 체크하면 달력이 채워지고, 날짜를 누르면 그날만 바꿉니다
- **한 번 만들어 매달 사용**: 교육마다 내용과 반복 규칙이 남습니다
- **반복 규칙**: 요일, 매달 몇 번째, 공휴일 제외
- **버튼 하나로 등록**: 사이트를 먼저 확인하고, 한 번 물은 뒤 빠진 것만 넣습니다
- **결과 확인**: 저장한 뒤 사이트를 다시 읽어 실패한 계획을 알려줍니다
- **되돌리기**: 달력과 교육 목록에서 바꾼 것은 모두 되돌릴 수 있습니다

![한 달 계획과 날짜 창](docs/images/calendar.png)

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
.venv\Scripts\safety-training-autofill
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
