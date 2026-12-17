# Getting the photos out of each place

Each source goes into its own new folder. Keep it untouched until the end.

## Before anything: look for lost originals
If photos were deleted, check before they are gone for good: Apple Photos' Recently Deleted (30 days); Google
Photos' Bin (60 days); old phones and their computer backups; Time Machine; old laptops and disks; chat apps
(WhatsApp, Telegram, Viber) on every device; family members' phones; Dropbox, OneDrive and Google Drive; the
Windows recycle bin on old disks (`$RECYCLE.BIN`, where one project found 97 photos and videos that existed
nowhere else).

## iPhone / iCloud / Apple Photos (Mac)
- In Photos on the Mac: Settings, iCloud, "Download Originals to this Mac", and wait until everything is
  downloaded.
- Select all, then File > Export > **Export Unmodified Original**, with "Export IPTC as XMP" ticked. You get the
  real files (HEIC, MOV, Live Photo clips) and `.xmp` notes with the date Photos shows.
- The Photos window may show fewer items than the export contains: the export also holds exact extra copies and
  Live clips.
- Screenshots: Photos knows them (the Screenshots album), and the scan also spots them by their inner mark.
- Never edit inside the `.photoslibrary` package; the scripts skip it.

## Google Photos
- **Takeout** (takeout.google.com, only Google Photos) gives your own library with `.json` notes holding
  `photoTakenTime`. Names are cut at about 50 characters, and newer exports name the note
  `<name>.supplemental-metadata.json`. The scripts handle both. The note's date is trusted only when it is clearly
  before the upload.
- **Album "Download all"** gives ZIPs of shared albums too, but without notes; the file dates are just the
  download time.
- Unpack each ZIP into its own folder and check the file count against the ZIP. If macOS's unzip fails on a big
  ZIP, Python's `zipfile` usually works. Delete the ZIPs only after checking, and with a yes.
- Many Google videos are **VP9**, which a Mac's QuickLook and Photos cannot read (see `apple-photos.md`).
- Before deleting anything from Google Photos, make sure it is all in the sorted folder and backed up.

## WhatsApp, Telegram and other chats
- WhatsApp names carry the received date; Telegram and Instagram saves carry the save time (see `dates.md`).
- Chat apps shrink photos, so a chat copy is usually a smaller look-alike of an original that exists somewhere.
  The look-alike step keeps the bigger one.

## Old computers and disks
- Scan in place, read-only. Copy only what the plan needs.
- A Windows disk (NTFS) is **read-only on a Mac**. Do not reformat it to "fix" that: it erases everything. See
  `disks-and-backup.md`.
- Old backups hold many copies of the same folders. Compare by content before calling anything a copy: in a
  sample of 150 "same name and size" files, one was different.
- Program installers, `Thumbs.db`, `desktop.ini`, `.lnk` and Office lock files (`~$...`) are not photos; the scan
  ignores them.

## Photos from family and friends
They often come back without their original dates. That makes the save-day pile, which needs the review page.
Ask the person who sent them for the original files: phones keep the date inside the original, while chat apps
strip it.
