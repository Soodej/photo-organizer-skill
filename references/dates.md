# Which date to believe

The scan records one best date per file, `how` it was found and a `trust` level. Those rules come from checking
thousands of real files whose true date was known.

## Trust levels used by the scripts

| how | trust | what it really is |
|---|---|---|
| `exif` | strong | the camera's DateTimeOriginal. Right unless the camera clock was wrong (see below) |
| `xmp-inside` | strong | a date written inside the file by an app (iPhone screenshots carry one) |
| `video-local` | strong | Apple's creationdate in a MOV/MP4: local time when filmed |
| `camera-name` | strong | `IMG_20190512_101500.jpg`, `PXL_...`, `20190512_101500.jpg`: Android and Samsung camera names |
| `video-utc` | medium | the movie header time, stored in UTC. Near midnight or at the end of a month it can be off by a day or a month |
| `takeout` | medium | Google Takeout's photoTakenTime, trusted only when clearly before the upload time |
| `whatsapp-name` | medium | `IMG-20190312-WA0004.jpg`: the day it was **received**. Right for fresh photos, wrong for old photos sent later |
| `screenshot-name` | medium | when the screenshot was made: right for the screenshot itself |
| `name` | medium | any other date in the name |
| `saved-name` | weak | `IMG_20210909_081515_023.jpg` (three digits at the end): Telegram, Instagram and other apps name saved pictures by the **save** time. In the original project, 59 photos were filed under the wrong year because of this |
| `photos-app` | weak | the `.xmp` beside an export from Apple Photos. For pictures without a camera date, it is the day they were added to Photos |
| `takeout-upload` | weak | Google's date when it equals the upload day |
| `file-date` | weak | when the file was last saved or copied. Sometimes right (see "Clues") |

By default, strong and medium dates go straight into year/month (`plan.py --trust medium`). Weak dates go to
`To check` as suggestions. Ask the person about the medium ones that matter, usually WhatsApp names, and re-plan
with `--trust strong` if they do not trust them.

## Traps seen in practice
- **The save-day pile.** After an iPhone was emptied, family sent photos back. Over 2,000 of them carried the
  same date (the day they were saved), and childhood photos showed up among recent ones. `plan.py` flags any day
  with 30 or more non-camera dates (`--bulk`).
- **Camera clock not set:** 1 January at 00:00, often 2000, 2005 or 2012. Seventy Google videos all said
  2012-11-21.
- **Wrong camera clocks at events.** Wedding cameras said 2012, 2018 and 2019 for a July 2024 wedding, and an
  old Sony said 2010 for photos from 2016. When the person knows the event date, use `--folder-date`.
- **Scanner dates** are the day of scanning, not of the photo. Old prints scanned in 2009-2011 got the right year
  from the folder names instead.
- **Batches set by hand.** Hundreds of photos on one day, all at round minutes late at night, were dates someone
  had typed in. Ask whether they are right; in the original project they were.
- **Different year between copies.** When two copies of the same photo disagree on the year, ask. When they
  agree on the year and one has a more exact month or day, use the more exact one.
- **Instagram and story screenshots** show the post date ("March 2020"). That is a good clue for the photo inside.
- **Time zones.** The summer-time offset differs from the winter one. When writing video dates, use the offset
  of that date, not of today. A bug in the original project wrote December's offset into summer videos.

## Calendars
Folder names may use another calendar. Persian (solar hijri) years: add 621 (1403 = 2024). The Persian year
starts around 21 March, so January to March belong to the next Gregorian year (1403 runs from March 2024 to
March 2025). `plan.py` reads Persian years 1330-1419 in folder names as suggestions. Ask before relying on other
calendars (Hebrew, Islamic lunar, Buddhist years 25xx).

## Clues for photos without a date
`plan.py` puts these into the suggestion it shows on the review page:
- **Neighbouring photo numbers.** Phones and cameras number photos in order (`IMG_1234`). Dated files in the same
  folder within 25 numbers gave the right month 92-100% of the time when tested on known dates. Neighbours from
  other folders were unreliable (50-62%), so they are not used.
- **The folder.** A year written in the folder name, or a year shared by at least 80% of the dated photos in the
  same folder.
- **The file date.** Test it before trusting it: in one folder it matched the real month for 73-88% of the dated
  files, while in another (an iCloud download) every file had the download day.
- **Look-alikes.** A dated photo from the same event (same place and people) gives the month. On the review page
  the person sees these side by side.

## Writing dates into files (write_dates.py)
- The folder is the decision. A date already inside that agrees with the folder (same year, and same month when
  the folder has one) is kept.
- Otherwise the file gets the 15th of the month, or 1 July for a year-only folder, at 12:00, plus one second per
  file in name order. The middle of the period keeps the photo in the right year and month in every time zone.
- Photos get the three EXIF dates; videos get the QuickTime dates in UTC and Apple's CreationDate with the date's
  own offset. Files also get their file dates. BMP and GIF cannot hold a date, so only the file date is set.
- Live Photo clips without a date are harmless: Photos shows the picture's date.
