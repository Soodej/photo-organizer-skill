# Photo organizer: a Claude skill

Turn photos scattered over a phone, iCloud, Google Photos, WhatsApp and old hard disks into **one library sorted
by year and month, without duplicates, with the right dates, and backed up.** Claude does the work and you make
the decisions, one simple question at a time.

It was built from a real project: about 40,000 photos and videos, including childhood photos mixed in with new
ones after a phone was emptied, photos family sent back with wrong dates, and old disks full of copies. Everything
that went wrong along the way became a rule in this skill.

## What it does
- Finds every photo and video in the folders and disks you point it to, and works out when each was really taken
  (camera, file name, Google notes, neighbouring photos), noticing when a date is only the day a photo was saved.
- Copies them into `Year/Month` folders. Exact copies go in once, and Live Photos stay together.
- Opens a **review page in your browser** for the unclear ones: click photos, pick a suggested date, keep or
  delete. Nothing moves until you say "apply", and every step can be undone.
- Finds look-alikes (resized or chat-sent copies, bursts) and keeps the best one, if you agree.
- Sorts screenshots by topic and finds photos of documents (Mac), if you want.
- Writes the dates into the files, so Apple Photos, iCloud and Google Photos show them in the right order.
- Helps you put them back into Apple Photos/iCloud, and makes and checks a backup.

## What it never does
- It never changes or deletes your original photos. It works on copies.
- It never deletes anything directly: "delete" first means a `To delete` folder, and it asks before emptying it.
- It does not look at your personal photos. You see them on your own computer; it compares pictures by
  fingerprints. It asks before looking at anything, even screenshots.
- It does not install anything or start long jobs without asking.

## What you need
- **Claude Code**: the Claude desktop app (Code tab), the VS Code extension, or the terminal app. You need a paid
  Claude plan.
- **A computer with enough free space** for one copy of your photos (on a Mac, copies on the same disk take no
  extra space). A **Mac** works best. Windows and Linux work for the main steps; a few extras are Mac only.
- **Python 3.** It comes with most Macs. If asked, accept the "command line developer tools" install.
- Later, Claude may suggest **exiftool**, a free tool for writing dates into files. It asks first.
- An **external disk** for the backup. Do not delete the old copies until the backup exists.

## Install
Run this in Terminal (Mac/Linux):
```bash
git clone https://github.com/Soodej/photo-organizer-skill ~/.claude/skills/photo-organizer
```
On Windows (PowerShell):
```powershell
git clone https://github.com/Soodej/photo-organizer-skill $env:USERPROFILE\.claude\skills\photo-organizer
```
No git? Click **Code > Download ZIP** on this page, unzip it, rename the folder to `photo-organizer`, and move it
into `.claude/skills/` in your home folder (create the folders if they do not exist).

Then open Claude Code in any folder and say, in any language: **"I want to organize my photos."**

## Tips
- Big collections take days, not minutes, mostly waiting for copies and for your own choices. You can stop any
  time; Claude keeps notes and continues next time.
- Keep the laptop on power, and keep external disks plugged in while a step runs. Eject before unplugging.
- Answer one question at a time. "I don't know the year" is a fine answer.

## Files
- `SKILL.md`: the instructions Claude follows.
- `references/`: background Claude reads when needed (dates, sources, review pages, Apple Photos, disks).
- `scripts/`: the tools (Python, no extra installs). Each one explains itself with `python3 scripts/NAME.py -h`.

MIT licence. Not made by or connected to Apple, Google or Anthropic.
