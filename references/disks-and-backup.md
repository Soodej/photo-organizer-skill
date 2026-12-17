# External disks, copying and backup

## Disk formats
| Format | Mac | Windows | Notes |
|---|---|---|---|
| APFS | read/write | no | best for a Mac-only backup disk |
| exFAT | read/write | read/write | for disks used with both; no extra software |
| NTFS (Windows) | **read only** | read/write | the Mac can copy FROM it, not TO it |

- **Never reformat a disk that holds data** to fix a format problem. Formatting erases everything.
- Writing to NTFS from a Mac needs extra software (e.g. Paragon NTFS, which has a free trial). In the original
  project, files moved one by one through such a driver later became unreadable: about 15,000 files, all of them
  extra copies, luckily. Safer: copy everything off the disk to another, check it byte by byte, reformat as exFAT
  (with a clear yes), copy back, and check again.
- Always **eject** before unplugging. If a disk was pulled out, let macOS check it when it comes back
  (`diskutil verifyVolume`, or `fsck_exfat` for exFAT) before writing to it.

## Long copies to a USB disk
- Run detached, under `caffeinate -ims` on a Mac. The Mac's "put hard disks to sleep" setting unmounted a disk
  twice, each time exactly when a copy paused for 10 minutes.
- **Spotlight** indexes a freshly filled disk and slows everything. Turn it off for that disk only, with an empty
  file `.metadata_never_index` at the disk's top level. Delete the file to turn indexing back on.
- Many small files are slow: a 2.5" USB disk copied photos at only 10-25 MB/s (0.1-0.35 s per file), while big
  videos went at 80 MB/s. That is normal, not a failing disk, and rests do not help. If copying stays very slow
  even for big files, try another cable or port and test the speed before blaming the disk.
- Make copy jobs resumable (log each finished file) and check the result at the end, not during the copy.
- `find -type f` can mislabel folders on some third-party disk drivers. Python's `os.lstat` is more reliable.

## Backup
- **3-2-1:** three copies, on two different kinds of storage, one away from home. iCloud or Google Photos
  syncing is not a backup: deleting a photo deletes it everywhere.
- Copy the whole sorted folder (`rsync -rt --progress SOURCE/ DEST/` or Finder), then
  `python3 S/verify_copy.py SOURCE DEST`. It compares every byte, and in the original project found 0
  differences in 18,317 files (378 GB).
- Until this is done, remind the person at the end of each session that the sorted folder is the only organized
  copy.
- Rough sizes: a phone library is about 30-40 GB; ten years of family photos and videos, without event footage,
  about 300-400 GB. A 2 TB disk is the sensible minimum for a library with videos and its old backups; 4 TB gives
  room.

## Deleting old copies (only at the end)
1. The backup is checked (`verify_copy.py`: 0 missing, 0 different).
2. Everything in the source has been accounted for: copied, an exact copy of something kept, or deleted by the
   person on a page. List anything else (e.g. 29 small clips once) and save it before going on.
3. Tell the person what would go and how big it is. Wait for a yes. Prefer the Bin to erasing, and do not empty
   the Bin for them.
4. Keep the lists of what went (`moved-to-bin.csv`, or similar) in the work folder.
