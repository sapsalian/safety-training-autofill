**English** | [한국어](STORY.ko.md)

# The story behind safety-training-autofill

safety-training-autofill grew out of **my first software with real users**.
Four managers at an apartment construction site in Korea used a small automation program I wrote in 2022 for more than two years.
In 2026 I went back to the same problem and redesigned it from scratch.

## The problem

Every month, managers register safety training plans on their company's site. Each plan means pressing Add and filling in 11 fields.
The site cannot load earlier plans, so more than 50 plans had to be typed again each month. I was told it took hours.

These are **plans** for upcoming training, not records that training took place.

## Three versions

v1 and v2 were moved into this repository in 2026 from the files that remained. Their commit dates match the original file timestamps.

The v1 and v2 recordings below are the old code re-run on the mock site in 2026, not footage from the field.
The clock shows the original speed.

### v1, February 2022: Excel

[Code](../legacy/v1/autoadd.py). It typed plans from an Excel form into the site, one after another.
The content was flexible, but every date needed its own ten rows.

![v1 reading two dates from the Excel form and typing them into the site](images/v1.gif)

### v2, July 2022: just the year and month

[Code](../legacy/v2/autoadd.py). Two recurring trainings were written into the code, and the program asked only for the year and month.
That left almost nothing to do by hand, but changing a training meant changing the code.
The site's menu had also changed by then, so the path to the page had to be updated.

![v2 asking for the year and month, then registering the whole month](images/v2.gif)

### v3, December 2026: a calendar

v3 combines the flexibility of v1 with the ease of v2. Plans are laid out on a calendar, and a training created once only needs a checkmark the next month.
v3 has been tested only on a mock site; v1 and v2 are the versions used in the field.

## The hard parts

### Not knowing where it stopped

If v2 was interrupted, the next run started again from the first day. Stopping it after 20 plans and rerunning it left 20 duplicates.

Saving progress to a file would help only while that file agrees with the site.
Instead, v3 **reads the site's list first, compares it with the calendar, and adds only what is missing.**
After an interruption, the remaining plans are simply the difference.

### Not knowing whether a save worked

v2 pressed Save and waited three seconds. When one save in ten failed, four required plans went missing without a word.

v3 checks the result and retries. The tricky case is **no answer at all**: the plan may have been saved with only the reply delayed,
so an immediate retry could create a duplicate. v3 reads the list first and retries only if the plan is not there.
It also reads the site once more at the end to confirm the result.

### Fixed waiting times

v2 always waited 12 seconds per plan in case a page was slow. v3 continues as soon as the field it needs appears.

### A site that changes

The menu change between v1 and v2 meant editing code. v3 keeps menu and field locations in a [settings file](../src/safety_training_autofill/sites/mock.json).

### A site that cannot be shown

The real site needs a company account and cannot be made public. I built **a mock site** that keeps the same steps
but uses fictional names and data to protect company information. The published v1 and v2 use those names too, so they run on it with their behavior unchanged.
It can fail or delay saves on demand, so old and new versions face the same conditions.

### Lost source code

Only the released exe of v1 was left. Its source was restored from the bytecode inside,
and the recompiled result matches all 491 instructions of the original.

## Results

Registering the 52 required plans on the mock site:

| | v2 | v3 |
|---|---|---|
| Time | 11 min 44 s | **34 s** |
| Missing when 1 in 10 saves fails | 4 | **0** |
| Duplicates when rerun after stopping at 20 | 20 | **0** |
| Registered on a public holiday by mistake | 2 | **0** |

See the [design notes](DESIGN.md) (Korean) for the architecture and how this was measured.
