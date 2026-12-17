---
name: photo-organizer
description: Organize a personal photo and video collection into one clean, dated, backed-up library. Gathers photos from phones, iCloud/Apple Photos exports, Google Photos and Takeout, WhatsApp/Telegram saves and old hard disks; finds exact copies and look-alikes; works out trustworthy dates and sorts into year/month folders; lets the person decide unclear cases on a local review page; sorts screenshots and photos of documents; writes the dates into the files; imports into Apple Photos/iCloud; makes and verifies a backup. Use this whenever someone wants to sort, clean up, de-duplicate, date, merge or back up their photos or videos, fix wrong dates or a mixed-up order in their photo library (for example after deleting and re-importing, or photos sent back by family), or tidy photos from an old disk, even if they never say "organize".
---

# Photo organizer

This skill comes from a real project of about three weeks. Roughly 40,000 photos and videos from an iPhone, Google
Photos and old backup disks became one dated library in year/month folders. It was then backed up, put back into
Apple Photos/iCloud, and the old copies were removed. The scripts save time, but what matters most is the
**method and the safety rules**: they come from things that went wrong.

Scripts are in `scripts/` next to this file. They need Python 3.8+ and nothing else, unless noted. Every script
explains itself with `-h`. Background reading, opened only when needed:

| File | Read it when |
|---|---|
| `references/dates.md` | deciding which date to believe, or a date looks odd |
| `references/sources.md` | getting photos out of iPhone/iCloud, Google, WhatsApp/Telegram or an old disk |
| `references/review-pages.md` | before opening the first review page |
| `references/special-cases.md` | screenshots, documents, Live Photos, weddings/events, scans, odd files, videos |
| `references/apple-photos.md` | importing into Apple Photos / iCloud, or Photos/iCloud acting up |
| `references/disks-and-backup.md` | external disks, Windows disks on a Mac, copying, backup and checks |

## Ground rules, and why

1. **Never touch the originals.** Copy into a new sorted folder. The sources stay as they are until the person
   agrees they can go, and that is only after a checked backup exists. A mistake in the sorted folder can then
   always be repaired from the source.
2. **Nothing is deleted directly.** "Delete" means moving to a `To delete` folder inside the sorted folder.
   Emptying it is a separate step: say how many files and how big, and wait for a clear yes. On a Mac, prefer
   moving to the Bin with Finder (it can be recovered) over erasing.
3. **Plan, show, ask, then do.** Every step has a read-only plan or dry run first. Show a short summary in plain
   words, ask, and only then act. Every move is logged, so it can be undone (`undo.py`).
4. **One simple question at a time.** Long reports overwhelm people. In the original project the person said the
   first report was "not understandable" and asked for one question at a time. Round the numbers, use everyday
   words, offer a suggested answer, and wait. Reply in the person's language.
5. **Be gentle with the computer.** Handle one photo at a time, use the processor only, and run at low priority
   (`taskpolicy -b` on a Mac, `nice` elsewhere; the scripts also lower their own priority). Four pictures analysed
   at once on the graphics chip froze and restarted a 2017 MacBook. Keep review pages to about a hundred photos per
   screen, because a page with 2,500 photos made the Mac hang.
6. **Build, then wait.** Do not start a long scan or job the person did not ask for. When they say "stop", stop at
   once and kill the process. In the original project a full scan was started by mistake, and the person had to
   ask for it to be stopped.
7. **Privacy.** Do not look at personal photos. Copies are found by fingerprints, and the person sees the
   pictures on a review page that is served only to their own browser. Viewing a picture sends it to Claude, so
   ask first, even for screenshots. Never write down card numbers, codes, addresses or health details seen in a
   picture; suggest deleting screenshots that show them.
8. **Space.** Check free space before copying. Keep at least 10 GB free; a full Mac disk makes everything
   fail. On a Mac, copies on the same disk are APFS clones, which take no extra space until changed.
9. **Long jobs survive.** Start them detached (`nohup ... > log 2>&1 &`) so that closing the chat does not
   kill them. On a Mac, add `caffeinate -ims` so the Mac and external disks do not sleep; disk sleep once
   unmounted a disk in the middle of a copy. All scripts can be run again and continue where they stopped.
10. **Write things down.** Keep `NOTES.md` in the work folder (template below) and update it after each step.
    Sessions end, and people come back days later; the next session must know where things stand.

## Setup (ask, then create)

- **Work folder** for lists, logs and choices, e.g. `~/Photo organizer work`. Never inside a source.
- **Sorted folder**: the new library, e.g. `~/Pictures/Photos sorted`. It needs room for one copy of everything,
  but on a Mac's own disk, copies from the same disk cost nothing.
- Optional tools; ask before installing anything:
  - **exiftool** (free) is only needed for step 6. Mac: `brew install exiftool`; others: exiftool.org.
  - **Pillow** (`pip install pillow pillow-heif`) is for look-alikes and previews on Windows/Linux. A Mac uses the
    built-in `sips` instead.
  - **Chrome** plays more video types on review pages than Safari.

In the commands below, `S` is the `scripts/` folder, `W` the work folder and `D` the sorted folder.

## The steps

### 0. Understand and gather
Ask, one question at a time: Where are the photos (phone or iCloud, Google Photos, WhatsApp or Telegram, old
computers and disks, photos family sent back)? What matters most (right order and dates, fewer duplicates, a
backup, one library in Apple Photos)? Is there a backup already? How much free space, and is there an external
disk? Then help get each source into **its own folder**; see `references/sources.md`. Never put new files
straight into the sorted folder. Before anything is changed, suggest an untouched copy of the originals if none
exists.

### 1. Scan (read-only)
```
python3 S/scan.py --work W --source phone="~/Desktop/iPhone export" --source disk="/Volumes/Old disk/Photos"
```
It lists every photo and video: what it really is, its best date and how trustworthy that date is, the camera,
pixels, screenshot signs, and a key that recognises copies even after dates were written into them. Tell the
person only the headline: how many photos and videos, how many exact copies, and how many have a reliable date.

### 2. Plan (read-only)
```
python3 S/plan.py --work W --dest D [--folder-date "TEXT=YYYY-MM"] [--keep-together "TEXT"] [--trust strong]
```
Trusted dates go to `YYYY/MM`. Everything doubtful goes to `To check/<why>/<old folder>` with a suggested date:
only a save date, no date, many on one day, camera clock never set, or a year that clashes with the folder name.
Screenshots go to `Screenshots/<year>`. Exact copies are copied once, and Live Photo clips stay with their
picture. Read `plan-summary.txt` and turn it into a few simple questions, for example:
- "About 2,000 photos carry 15 March 2026, which is the day they were saved, not taken. I'll put them in
  'To check' so you can date them on a page. OK?"
- "These 600 have their date in a WhatsApp name (the day they were received). Shall I trust that?" (If not,
  re-plan with `--trust strong`.)
- "The folder 'Wedding' has camera dates from 2012 to 2019, but you said it was July 2024. Shall I date the whole
  folder July 2024 and keep it together?" (`--folder-date "Wedding=2024-07" --keep-together "Wedding"`)
Plan again after each answer; it takes seconds.

### 3. Copy
```
python3 S/apply_plan.py --work W --dest D          # dry run: counts and space needed
python3 S/apply_plan.py --work W --dest D --go     # copy (each copy checked, logged in W/copied.csv)
```
For big collections, run it detached (rule 9).

### 4. Review pages: the person decides
Read `references/review-pages.md` first. The usual order is:
1. `To check`: `python3 S/review.py --work W --root D --folder "To check"`. Suggested dates take one click.
2. Look-alikes: `python3 S/lookalikes.py --work W --root D`, then `review.py ... --list W/review-lookalikes.json`.
   The best copy starts as Keep and the others as Delete.
3. Anything the person wants: a busy month (`--folder "2023/08"`), series shots
   (`lookalikes.py --same-folder --max-bits 8`), screenshots by topic (`--folder Screenshots --action "Recipes=Screenshots/Recipes" ...`),
   or photos of documents (Mac: `python3 S/mac/documents.py`).

Start the page detached, open it in the browser, and tell the person in two or three lines what to click. When
they say "done" or "apply", run `apply_review.py --name NAME` as a dry run, then with `--go`. Report the batch
number (for `undo.py`). Then ask before emptying `To delete`.

### 5. Write the dates into the files
Photos, iCloud and Google sort by the date inside the file, not by folder, so the folders alone are not enough.
```
python3 S/write_dates.py --work W --root D          # dry run
python3 S/write_dates.py --work W --root D --go     # needs exiftool; keeps a copy of every changed file first
```
Files already right are left alone. Others get the 15th of their folder's month (or 1 July for year-only
folders) at 12:00, one second apart in name order, so the order is kept. The script checks every file afterwards
and reports any that failed.

### 6. Back up and check
Copy the whole sorted folder to another disk, then check it byte by byte:
`caffeinate -ims python3 S/verify_copy.py D "/Volumes/Backup/Photos sorted"` (leave out `caffeinate` off a Mac).
Explain 3-2-1: three copies, on two kinds of storage, one away from home. iCloud or Google sync is not a backup:
a deletion syncs too. Remind the person at the end that until this is done, the sorted folder is the only
organized copy.

### 7. Optional: Apple Photos / iCloud
See `references/apple-photos.md`: import one file at a time, check the counts on the Mac and phone, and fix
anything Photos refuses.

### 8. Removing the old copies: last, and only with a yes
Remove the sources only when all of these are true: the backup is checked, the counts match (and with iCloud, the
phone shows the same total as the Mac), and nothing is left over. Tell the person exactly what would go and how
big it is. Prefer the Bin to erasing.

## Adding new photos later
Put new files in a new folder (never straight into the sorted one). Scan it together with the library:
`scan.py --source new=... --source library=D`. `plan.py` then skips photos that are already in the library and
lists, in `better-dates.csv`, library photos the new files would date more exactly. The rule from the original
project: if the new date is in the same year and more exact, use it; if the year differs, ask. Then continue
with steps 3-6.

## NOTES.md template (in the work folder)
```
# Photos: where it stands (update after every step)
Sources: <name = folder, untouched? still needed?>
Sorted folder: <path>   Backup: <where, checked on DATE / none yet>
Decisions: <the person's rules, e.g. "wedding = July 2024, keep whole", "trust WhatsApp dates">
Done: <step, date, counts, batch numbers>
Waiting: <pages open, To delete not emptied (N files, X GB)>
Next: <one line>
```

## Lessons that cost time before
- File names lie. A `.MOV` may be a JPEG, and a `.jpg` may be WebP or HEIC. Use the `fix_ext` column; exiftool
  refuses to write to wrongly named files.
- macOS ignores upper and lower case, so `IMG_1.MOV` and `IMG_1.mov` are the same file. A script once listed a
  Live clip twice and stopped halfway.
- Camera clocks are often wrong: a wedding shot with three cameras showed 2012, 2018 and 2019. Trust what the
  person says about an event over the camera.
- `log` in zsh is a built-in, not macOS's log tool: use `/usr/bin/log show ...`.
- Saying "no errors" without checking is worse than saying "not checked". Check, then report.
- When the person moves or deletes files by hand in between, pages and scripts must cope. They hide missing
  files and skip them; tell the person rather than restoring anything.
