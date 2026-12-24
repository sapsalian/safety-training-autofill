<div align="center">

# safety-training-autofill

**Plan a month of construction-site safety training on a calendar.<br>The app fills in the company site for you, adding only what is missing.**

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-desktop-41CD52?logo=qt&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-Edge-43B02A?logo=selenium&logoColor=white)

**English** | [한국어](README.ko.md)

[![Registering by hand and with safety-training-autofill, side by side](docs/images/demo.en.gif)](#full-video)

<sub>Both sides start at 10x speed; once the app is done, the rest by hand plays at 580x. [Watch the full video (64 s)](#full-video)</sub>

</div>

A ground-up redesign of **my first software with real users**: four construction-site managers in Korea used the original for more than two years.
**[Read the story: how it evolved and what was hard →](docs/STORY.md)**

## Results

Registering 52 plans for one month, 11 fields each:

| By hand | safety-training-autofill, first month | From the next month on |
|---|---|---|
| 60 min 30 s | **2 min 52 s** | **33 s** |

The first month includes typing in the two trainings once. When the app finished, only 2 of 52 plans were done by hand.
Nothing was missing or duplicated, even when one save in ten failed or the run was stopped halfway.

<sub>Measured on the included mock site; a real site responds more slowly. Both sides are re-enacted at 300 keystrokes per minute. The next month had 46 plans. [How it was measured](docs/DESIGN.md#측정-방법)</sub>

### Full video

https://github.com/user-attachments/assets/ca8bb4ab-c3bb-4e33-8e99-6046a8b7a9fc

## Features

- **One checkbox per training**: check it and the month fills in; click a day to change just that day
- **Create once, reuse every month**: each training keeps its content and repeat rule
- **Smart repeats**: weekdays, nth week of the month, Korean public holidays skipped
- **One button to register**: checks the site first, asks once, then adds only what is missing
- **Verified results**: reads the site again after saving and reports anything that failed
- **Undo**: any change to the calendar or the training list can be reversed

![A month of plans with one day open](docs/images/calendar.png)

## Quick start

Requires Windows and Microsoft Edge.

```powershell
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
```

Start the mock site (ID `demo`, password `demo1234`):

```powershell
.venv\Scripts\python mock_site\app.py
```

Start the app in another terminal:

```powershell
.venv\Scripts\safety-training-autofill
```

## Built with

| | |
|---|---|
| Desktop app | PyQt6, SQLite |
| Browser automation | Selenium, Microsoft Edge |
| Mock site | Flask, with failures and delays on demand |
| Tests | pytest, including runs in a real browser |

```powershell
.venv\Scripts\python -m pytest
```
