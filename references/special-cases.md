# Special cases

## Screenshots
- The scan finds them by name, by the phone's own "Screenshot" mark inside the file, and by PNGs at a screen size.
  They go to `Screenshots/<year>`.
- **By topic.** Ask which topics the person wants (in the original project: recipes, bead art, home ideas,
  shopping, hair, chats, documents and payments, travel, family, other). Then either:
  - the person sorts on the review page: `review.py --folder Screenshots --action "Recipes=Screenshots/Recipes" ...`; or
  - with explicit permission, Claude looks at small previews and sorts them. It is faster, reads any language, but
    sends the pictures to Claude.
- **Screenshots of family photos** (from Instagram, phone galleries, video calls): look for the real photo
  among the library with the look-alike step. If it is found, the screenshot can go. If not, the person can crop
  the screenshot into a photo (automatic cropping was not good enough; people preferred to draw the box). The
  screenshot's date is when it was taken, not when the photo was, though a post date shown on screen is a good
  clue.
- Screenshots of cards, codes, bank or health pages: do not record the details; suggest deleting them.

## Photos of documents (passports, letters, receipts)
- Mac: `python3 S/mac/documents.py --work W --root D` uses Apple's built-in classifier, one photo at a time, then
  opens as a review page with a "Documents" button. Very likely ≥ 0.7, probably ≥ 0.4, maybe ≥ 0.15 (many of the
  "maybe" ones are ordinary photos).
- Ask where documents should go: they could stay in their year folders, go to one `Documents` folder, or go to
  the person's document archive. In one project, 243 pictures sent to "Documents to check" turned out to be
  ordinary photos.
- Before deleting a document photo, check that the same document exists elsewhere, e.g. as a PDF scan. A
  fingerprint cannot see that a JPEG and a PDF are the same page, so ask the person.

## Live Photos
A Live Photo is a picture plus a short video (`IMG_1234.HEIC` + `IMG_1234.MOV`, about 3 seconds). They must stay
together, keep the same name and move together; all scripts do this. Do not count or review the clips
separately.

## Weddings and other big events
The person may want an event kept exactly as it was, with its own sub-folders and every photo, even near-copies:
`plan.py --folder-date "Wedding=2024-07" --keep-together "Wedding"`, then `lookalikes.py --exclude "Wedding"`.
Never thin out such a folder without asking. Event folders can be huge (one was 290 GB of video), so ask whether
they belong in Apple Photos/iCloud at all.

## Old scans
Scanner files carry the scan date. Use the folder names, or ask the person for the decade. "Year unknown" is a
fine answer: keep a `No date` folder rather than guessing wrong.

## Files that are not what their name says
- Photos named `.MOV`/`.MP4` (seen 70 times in one backup). `plan.py` gives them the right ending when copying.
- `.jpg` files that are really WebP or HEIC (common in downloads). Same fix.
- Cut-off files (an interrupted copy, `~xxx.tmp`). If a complete copy exists, keep that one.
- A video that will not play anywhere may be cut off: check its size against what it should be before calling it
  a format problem.

## Videos
- Sort videos the same way as photos, but **photos first, videos later**: videos are big and slow and need more
  space.
- Videos cannot be matched by length or look reliably: in one test, length matching paired a 2019 clip with a
  2024 wedding clip. Only exact copies count as copies.
- Very large videos (over 1 GB) are often edited films or raw event footage. Ask before importing them into
  Photos/iCloud.
- VP9 videos (often from Google) are refused by Apple Photos. See `apple-photos.md`.

## Very busy months
A month with thousands of photos, such as a trip or a new baby, can be reviewed on its own:
`review.py --folder "2023/08"`, keeping and deleting. Do one month per page, and photos and videos separately if
it is slow.
