# Review pages

The review page is where the person makes the decisions Claude should not make: which date, which copy to
keep, and what to delete. It runs on the person's own computer (`127.0.0.1`), and only their browser sees the
pictures. People in the original project used it for about 15 rounds and liked it most of all the tools.

## Running one
```
nohup python3 S/review.py --work W --root D --folder "To check" --port 8790 > W/review.log 2>&1 &
```
Open `http://127.0.0.1:8790/` in Chrome (on a Mac: `open -a "Google Chrome" URL`). Use a different `--port` if
another page is still running. Stop it with `kill $(lsof -tiTCP:8790 -sTCP:LISTEN)` (Mac/Linux) when the person
is done. Choices are saved after every click to `W/decisions-NAME.json`, so closing the browser or the page loses
nothing.

Sources of a page:
- `--folder REL`: every photo and video under `D/REL`; each sub-folder is one group. Suggestions come from
  `W/copied.csv`.
- `--list FILE`: a list made by another step (`review-lookalikes.json`, `review-documents.json`). Items can come
  with a pre-set choice (best copy = Keep, others = Delete).
- `--action "Label=Folder"` adds a button that sends the selected photos to `D/Folder`. It is good for sorting
  screenshots by topic, or sending photos to `Documents`.

## What to tell the person (short)
> The page is open. Click photos to select them (Shift-click selects a range, "Select all" a whole group).
> Then choose a year (and month if you know it) and press **Set date**, or press **Delete** or **Keep**.
> A purple suggestion such as "Jul 2015?" sets that date with one click. Nothing is moved until you tell me
> "apply". Deleted photos go to a "To delete" folder first.

## Lessons that shaped the page
- **Typing years is hard; clicking suggestions is easy.** The person asked for one-click suggestions instead of
  typing, and "Use this date for all here" per group.
- **Select many, then decide once.** Tick boxes, Shift ranges and "Select all" per group made hundreds of
  decisions quick.
- **Small pages.** One busy month on one page (2,500 photos) made the Mac hang. Use about 100 photos per screen
  (`--per-page`) and only one big section per run. Previews are small JPEGs made one at a time.
- **Batches with "next".** For hundreds of groups, work in rounds. When the person says "next", apply that
  batch and restart the page with what is left. Applied photos disappear from the page by themselves.
- **Hide what is gone.** People also delete in Finder or Explorer while a page is open. The page hides missing
  files, and `apply_review.py` skips them.
- **Undo** must work across restarts; it is saved with the choices. After applying, `undo.py` puts a whole batch
  back.
- **Keep the decision with the person.** Pre-set choices, such as "the biggest copy is kept", are only a starting
  point the person can change. Never apply a page the person has not finished or approved.
- **Videos.** The page shows the first frame and plays the video when 🔍 is clicked. Old formats (AVI, 3GP, VP9)
  may not play in the browser; offer to open them in the computer's player.
- **Two sources of truth disagree** (e.g. the same photo marked Delete on one page and Keep on another): show
  just those photos on a small page and let the person decide once.

## After the page
```
python3 S/apply_review.py --work W --root D --name NAME          # dry run: counts
python3 S/apply_review.py --work W --root D --name NAME --go     # moves; prints the batch number
```
Then: "N photos moved, M are in 'To delete' (X MB). Shall I move 'To delete' to the Bin?" On a Mac, move to the
Bin with Finder so it can be recovered:
`osascript -e 'tell application "Finder" to delete POSIX file "/full/path/To delete"'`.
