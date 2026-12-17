# Apple Photos and iCloud

The original project put about 11,000 sorted photos and videos back into Apple Photos, so they synced to the
iPhone through iCloud. This is what worked.

## Before importing
- Write the dates into the files first (`write_dates.py`). Photos sorts by the date inside, not by folder.
- Free space: importing makes a second copy inside the Photos library. Turn on Photos > Settings > iCloud >
  **Optimise Mac Storage**, keep at least 10 GB free, and import year by year.
- Leave out what the person does not want on the phone: huge event folders, edited films, project files (.pptx,
  .prproj and so on).
- Ask whether old pictures already in Photos with wrong dates should go first. In the original project the
  person deleted everything in Photos after the backup was checked, then imported the sorted library.
  Recently Deleted keeps items for 30 days.

## Import one file at a time
Importing many files at once failed in ways that were hard to see: one refused file sank its whole group, and
Photos got stuck. One file at a time, with a log, was reliable. Test with one small year first, and ask the
person to check it on the phone.

```applescript
-- import1.applescript   usage: osascript import1.applescript "/full/path/photo.jpg"   prints how many were imported
on run argv
    set f to (POSIX file (item 1 of argv)) as alias
    tell application "Photos"
        with timeout of 600 seconds
            set r to import {f} skip check duplicates true
        end timeout
    end tell
    return (count of r)
end run
```
Drive it from a small script that walks one year folder, skips what is already in the log, writes `path, result`
for each file, and stops when free space drops under 10 GB. Run it detached under `caffeinate -ims`. The first
run asks for permission to control Photos.

**`skip check duplicates true` means Photos will NOT spot copies**, so never import the same folder twice. Before
resuming after a stop, compare what Photos has (by file name and size) with the folder.

## When Photos refuses or gets stuck
- **"Unknown error", or nothing imports:** quit and reopen Photos, then continue one file at a time.
- **VP9 videos** (many Google Photos downloads) are refused, because the Mac cannot decode them. Make H.264
  copies and import those, keeping the originals. With ffmpeg (ask before installing):
  `ffmpeg -i in.mp4 -map_metadata 0 -c:v h264_videotoolbox -b:v 10M -c:a aac out.mp4` (Mac), or `-c:v libx264
  -crf 20` elsewhere.
- **"Duplicate burst photos are not supported":** the file carries a burst identifier that Photos already has.
  Import a copy with the burst information removed from its metadata, and keep the original. The original project
  did this for about 100 photos named "IMG_xxxx (1).JPG".
- **A few videos appear at the end of the library** (today's date): they had no date inside. Fix them in Photos
  (Image > Adjust Date and Time), or write their date and import again.

## Screenshots and documents in Photos
Photos cannot hide items inside a folder, so they show in the timeline. Ask the person: put them in albums, or
give them all one date so they sit together. In the original project they were set to one day, and the real
dates were saved in a list so it can be undone.

## Is it all in iCloud?
- The Mac's library count (the Photos window, or `osascript -e 'tell application "Photos" to count media items'`)
  must equal the count on the iPhone (Photos > Library, at the bottom) once uploading has finished.
- "Syncing N items" that never ends: check the smart album "Unable to upload to iCloud Photos", restart the Mac,
  and if it is still stuck, use Repair Library (quit Photos, hold Option+Command while opening it). In the
  original project, 39 items were stuck until then.
- Logs: `/usr/bin/log show --last 1h --predicate 'process == "cloudphotod"'`. In zsh, plain `log` is a different
  command and silently does nothing.
- Only when the counts match, and a checked backup exists, offer to move the imported files from the sorted
  folder to the Bin (if the person wants Photos to be the only home). Keep a list of what was moved.
