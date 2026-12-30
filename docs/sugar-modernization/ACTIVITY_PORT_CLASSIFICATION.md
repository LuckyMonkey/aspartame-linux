# GTK4 Activity port classification

Runtime launch/stop coverage and behavioral parity are separate claims. The
matrix proves that a bundle can be resolved, shown through the GTK4 launcher,
started through Journal/Casilda, and stopped cleanly. It does not prove that
the GTK4 implementation contains every feature of the original Activity.

Classification used by the migration ledger:

- **FULL PORT** — core user workflow, persistence/object behavior, and normal
  interaction semantics are demonstrated against the GTK3 reference.
- **FUNCTIONAL PORT** — the principal offline workflow is usable, but feature
  breadth or collaboration/persistence parity is intentionally reduced.
- **COVERAGE IMPLEMENTATION** — a native GTK4 surface exists primarily to
  exercise registry, rendering, input, and lifecycle integration; it is not a
  parity claim.
- **PLACEHOLDER** — launchable shell-facing stub with no credible equivalent
  workflow. These must not be counted toward the retirement gate.

## Current classification

| Activity | Class | Evidence / boundary |
| --- | --- | --- |
| Help | FUNCTIONAL PORT | Native topic/help surface; shell-wide Help parity still separate |
| Count | FUNCTIONAL PORT | Native voxel/grid interaction; advanced layer behavior remains separate |
| Calculate | FUNCTIONAL PORT | Safe arithmetic editor; not a claim of full upstream feature parity. Update 2026-10-02 (host-verified, guest pending): functions, pi/e, `ans`, variables, `^`, degrees/radians, clickable history, specific error messages; fixed an unbounded power that could stall the Activity and an uncaught float overflow. Plotting and number bases remain absent |
| Clock | FUNCTIONAL PORT | Responsive simple/nice/digital clock faces, date/words/ticking controls, optional speech, GTK4 hand dragging, and stable Journal state verified 2026-10-04; NTP/hardware-clock actions remain absent |
| JAMClock | FUNCTIONAL PORT | Responsive analog clock, GTK4 calendar, configurable alarm, and stable Journal state verified 2026-10-04; legacy Pygame artwork/audio breadth remains absent |
| Diamond Fusion | FUNCTIONAL PORT | Responsive labeled puzzle-board surface, neighbour matching/fusion interaction, visible score, JSON Journal board/score resume, and clean stop verified 2026-10-04; full cascade/scoring breadth and collaboration remain absent |
| Moon | FUNCTIONAL PORT | Responsive labeled phase canvas, visible moon illustration, phase navigation, and JSON Journal phase resume verified 2026-10-04; full astronomical simulation remains absent |
| Image Viewer | FUNCTIONAL PORT | Native image surface through the pinned bundle path |
| Terminal | FUNCTIONAL PORT | Native GTK4 command/output surface, command input, and clean lifecycle verified 2026-09-15; full terminal-emulator features remain outside this claim |
| Browse | FUNCTIONAL PORT | Native GTK4 URL/status surface; full WebKit browsing and collaboration/download parity is not claimed |
| Log | FUNCTIONAL PORT | Native log list surface |
| Read | FUNCTIONAL PORT | Responsive labeled Reading page, UTF-8 Journal text object resume, visible page restoration and navigation, and clean stop verified 2026-10-04; PDF/EPUB/format breadth and upstream Read parity remain absent |
| Write | FULL PORT | Core-workflow parity receipt PASS 2026-10-23 (`reports/gtk4/fullport-receipts-20261023.md`, ISO `aspartame-2026.10.23`): rich text (bold, italic, underline, super/subscript, font, size, colour, highlight), Normal/Heading 1-4/Block/Plain styles, alignment, five list kinds, Journal and file images, find, undo/redo, RTF/HTML/TXT/PDF export to the Journal; saves RTF like GTK3 and reads AbiWord RTF. Gaps: tables, zoom, ODT/DOC, speech, collaboration |
| NumberRush | FUNCTIONAL PORT | Arithmetic round/check/next workflow, JSON Journal round/score resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full difficulty progression and collaboration breadth remain absent |
| Poll | FUNCTIONAL PORT | Question/choice editing, vote/reset workflow, JSON Journal save/resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; collaboration and upstream feature breadth remain absent |
| Mancala | FUNCTIONAL PORT | Core workflow of the GTK3 version, host-verified 2026-12-30, guest receipt pending: the GTK3 rules (random deal of 24 stones a side, another turn, captures, first past 24 wins), the wizard as opponent or a second player, stones sown one at a time, games won kept, keys 1 to 6; opens the GTK3 file of games won and games of the first GTK4 version. Gaps: the XO and wizard pictures, collaboration (also absent in GTK3) |
| Reversi | FUNCTIONAL PORT | Core workflow of the GTK3 version, host-verified 2026-12-30, guest receipt pending: the GTK3 opening and rules, dots on the squares that can be played, a player without a move waits, a tray of pieces for each player, colours to choose, its sounds, keyboard play. New: a computer opponent (the GTK3 version is for two people only) and saved games (the GTK3 version saved nothing); opens games of the first GTK4 version. Gaps: collaboration (also absent in GTK3) |
| Jumble | FUNCTIONAL PORT | Word scramble/check/next workflow, JSON Journal puzzle-index resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; scoring, hints, and collaboration breadth remain absent |
| Mastermind | FUNCTIONAL PORT | Core workflow of the GTK3 version, host-verified 2026-12-30, guest receipt pending: four levels (2 to 5 holes, 4 to 8 colours), ten rows, codes without repeats, black and white balls, dragging, the eraser, instructions, Ctrl+N and Enter; each ball also has a number, which is its key, and a lost game shows the code. Opens GTK3 games from the Journal entry's metadata (without running them) and games of the first GTK4 version. Gaps: the instruction pictures, collaboration (also absent in GTK3) |
| BlockParty | FUNCTIONAL PORT | Block rotation/arrangement workflow, JSON Journal arrangement resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full puzzle breadth and collaboration remain absent |
| PlayGo | FUNCTIONAL PORT | Core workflow of the GTK3 version, host-verified 2026-12-30, guest receipt pending (`sugar-gtk4-fullport-receipt.py playgo`): boards of 19, 13 and 9 lines, captures, no suicide, ko, undo, passing, territory score with komi 5.5, a computer opponent, keyboard play; opens GTK3 games (without running their pickle) and the 5×5 games of the first GTK4 version. The GTK3 version needs GNU Go for its opponent; this one has a beginner-level player of its own. Gaps: collaboration, marking dead stones (also absent in GTK3) |
| Implode | FUNCTIONAL PORT | Core workflow of the GTK3 version, host-verified 2026-12-30, guest receipt pending: the GTK3 board and puzzle generator unchanged, three levels, undo and redo, undo until solvable, replay, same save format in both directions; each colour also has a mark. Gaps: removal and winning animations, the help pages, collaboration |
| BallAndBrick | FUNCTIONAL PORT | Pointer brick-hit workflow, visible remaining-brick state, JSON Journal brick-count resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full physics and collaboration breadth remain absent |
| Appel Haken | FUNCTIONAL PORT | Four-region colour cycling/validation, JSON Journal colour configuration resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full map breadth and collaboration remain absent |
| IQ | FUNCTIONAL PORT | Visual sequence choices, puzzle progression, JSON Journal round resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full puzzle catalog and collaboration breadth remain absent |
| Across and Down | FUNCTIONAL PORT | Crossword clue/letter editing and check workflow, JSON Journal clue/letters resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full crossword grid breadth and collaboration remain absent |
| Maze | FUNCTIONAL PORT | Four-direction movement, direct cell selection, JSON Journal position resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full maze generation and collaboration breadth remain absent |
| Memorize | FUNCTIONAL PORT | Card reveal/matching workflow, JSON Journal card/match resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full randomization, scoring, and collaboration breadth remain absent |
| Words | FUNCTIONAL PORT | UTF-8 word entry, lookup result, and JSON Journal save/resume verified with real GTK4 Activity processes on 2026-09-15; translation/audio breadth remains absent |
| Portfolio | FULL PORT | Core-workflow parity receipt PASS 2026-10-23 (`reports/gtk4/fullport-receipts-20261023.md`, ISO `aspartame-2026.10.23`): slide show of starred Journal entries with picture/preview, title and description edits written back to the entries, first/previous/next/last, autoplay at the GTK3 speeds, thumbnails with reordering, unstar, refresh, fullscreen, Save as PDF. Gaps: audio notes, comments, collaboration |
| FotoToon | FUNCTIONAL PORT | Caption canvas interaction and JSON Journal save/resume verified with real GTK4 Activity processes on 2026-09-15; image import/layout breadth remains absent |
| Finance | FULL PORT | Core-workflow parity receipt PASS 2026-10-23 (`reports/gtk4/fullport-receipts-20261023.md`, ISO `aspartame-2026.10.23`): dated, categorised register, monthly budgets per category scaled to the period with over/ahead status, expense/income category chart, day/week/month/year/forever periods, undo/redo, CSV; GTK3 Journal format, unknown keys kept. Gaps: chart image export, collaboration |
| Markdown | FULL PORT | Core-workflow parity receipt PASS 2026-10-22 (`reports/gtk4/fullport-receipts-20261022.md`): real-keystroke source editing with live preview, Journal persist/resume, corrupt-payload guard, named controls. Earlier: Responsive centered side-by-side Markdown source/preview workspace with readable pane framing, guided empty state, sanitized common Markdown rendering (headings, emphasis, code, links, lists, quotes, and rules), and Journal save/resume verified in the headless guest on 2026-10-05; full CommonMark/PageDown parser parity remains absent |
| Stopwatch | FUNCTIONAL PORT | JSON Journal elapsed-time resume, visible time restoration, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; lap/export/collaboration breadth is not claimed |
| TurtleBlocks | FUNCTIONAL PORT | Forward/turn/clear drawing workflow, visible position/heading state, seeded JSON Journal turtle position/heading/lines resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; full Logo block language, collaboration, and upstream feature breadth remain absent |
| Gears | FUNCTIONAL PORT | Native gear rendering/rotation controls, visible rotation state, JSON Journal phase resume, and clean stop were verified with real GTK4 Activity processes on 2026-09-15; animation and collaboration breadth remain absent |
| Last One Loses | FUNCTIONAL PORT | Core workflow of the web version, host-verified 2026-12-30, guest receipt pending: 13 sticks, choosing one to three, the computer opponent at its three levels, letting the computer begin, keyboard play; same save format in both directions, and opens games of the first GTK4 version. Gaps: the web version's pictures and its two sounds (it declares no licence, so nothing was copied), collaboration (also absent there) |
| Grid Paint | FUNCTIONAL PORT | 10×10 cell painting, selection summary, and JSON Journal save/resume verified with real GTK4 Activity processes on 2026-09-15; advanced layer/fill tools remain absent |
| Get Things Done | FUNCTIONAL PORT | Native task list with add/complete/remove/reorder controls and JSON Journal order/completion save/resume; focused parity pass 2026-10-05 closes the bounded task-management contract, while collaboration and upstream feature breadth remain unclaimed |
| Abacus | FULL PORT | Core-workflow parity receipt PASS 2026-10-23 (`reports/gtk4/fullport-receipts-20261023.md`, ISO `aspartame-2026.10.23`): the GTK3 abacus types (suanpan, soroban, decimal, nepohualtzintzin, hexadecimal, binary, schety, Caacupé, Cuisenaire rods, custom) with exact fractional values, bead clicks and arrow keys, number entry, copy/paste. Gaps: the hidden 'fraction' type, bead fading |
| Planets | FUNCTIONAL PORT | Responsive labeled solar-system canvas with deterministic star field, selected-planet highlight/details, planet navigation, and JSON Journal selection resume verified 2026-10-04; full simulation breadth remains absent |
| Color My World | FUNCTIONAL PORT | Instruction-led palette selection plus a bounded clickable world-region map, visible selected state, clear action, accessible color controls, and backward-compatible JSON Journal color/map resume; country-data breadth, flags, and collaboration remain absent. Not a GTK3 retirement candidate: there is no GTK3 version (Sugarizer only) to compare against |
| Game Of Life | FUNCTIONAL PORT | Finite-grid stepping, live-cell selection, generation summary, and JSON Journal resume verified with real GTK4 Activity processes on 2026-09-15; advanced patterns/collaboration remain absent |
| Connect the Dots | FUNCTIONAL PORT | Responsive labeled dot canvas, numbered point selection, visible connection progress, JSON Journal progress resume, and clean stop verified 2026-10-04; full artwork and collaboration breadth remain absent |
| Pippy | FULL PORT | Core-workflow parity receipt PASS 2026-10-22 (`reports/gtk4/fullport-receipts-20261022.md`): real-keystroke editing, Ctrl+Tab to Run, output, Journal persist/resume, corrupt-payload guard, named controls. Earlier: Responsive side-by-side Python editor/output workspace, UTF-8 source editing, visible Run-to-output integration with the bounded local runner, captured output/error/timeout handling, and Journal save/resume verified in the headless guest on 2026-10-05; full upstream editor/runtime breadth remains absent |
| Typing Turtle | FUNCTIONAL PORT | Keyboard exercise progression and JSON Journal exercise-index resume verified with real GTK4 Activity processes on 2026-09-15; scoring/audio breadth remains absent |
| Paint | FUNCTIONAL PORT | Pointer stroke drawing, color selection, and JSON Journal save/resume verified with real GTK4 Activity processes on 2026-09-15; image layers/tools remain absent. Update 2026-10-02 (host-verified, guest pending): pencil, line, rectangle, ellipse, and eraser tools; four brush sizes; eight colours plus a custom colour chooser; undo/redo with an undoable Clear; PNG export. v1 drawings load unchanged. Text, fill, image import, and layers remain absent |
| Level | FUNCTIONAL PORT | Offline inclination controls, drag interaction, and JSON Journal resume verified with real GTK4 Activity processes on 2026-09-15; hardware sensor integration remains outside this claim |
| Jukebox | FULL PORT | Core-workflow parity receipt PASS 2026-10-23 (`reports/gtk4/fullport-receipts-20261023.md`, ISO `aspartame-2026.10.23`): Journal and file audio and video through GStreamer playbin (video frames as textures), GTK3 M3U playlists with journal:// tracks, previous/next with autoadvance, seek, remove/reorder, playlist toggle, fullscreen; a song or video opened from the Journal is never overwritten. Gaps: streaming URLs, missing-track alerts, collaboration |
| Get Books | FUNCTIONAL PORT | Offline catalog search, selected-book metadata, and JSON Journal query/selection resume verified with real GTK4 Activity processes on 2026-09-15; network catalogs/downloads remain absent |
| Record | FUNCTIONAL PORT | Host GStreamer capture harness plus one-cycle headless guest lifecycle verified 2026-10-04: seeded photo Journal resume, media preservation, AT-SPI visibility, service release, and shell cleanup; live camera/viewfinder, timers, per-capture Journal objects, video sound, and collaboration remain absent |

Record's host capture and guest lifecycle receipts are recorded in
`reports/gtk4/record-roundtrip-20261004.md`; its bounded functional-port
classification does not claim live camera hardware, timers, per-capture
Journal objects, video sound, or collaboration.

### Catalog-only Sugarizer entries

The review inventory contains 61 rows with `format=sugarizer-web`. Those are
source catalog records, not installed GTK4 implementations. They remain
unported; PLACEHOLDER specifically describes an implemented launchable stub.
Catalog membership alone does not establish any of the four port classes.
Several IDs also have native GTK4 coverage implementations in the table above.
Classify each runtime implementation using its actual behavior and evidence.

## FULL PORT standard: core-workflow parity (adopted 2026-10-22)

An Activity is FULL PORT when both of the following hold:

1. **GTK3 comparison.** Every *core* workflow of the GTK3 reference is
   present in GTK4.
   - Core means what the reference Activity exists to do: its summary and
     its main toolbar actions, read from the reference source.
   - Breadth gaps are allowed, such as extra formats, presets, tabs or
     collaboration. Each one must be listed by name.
   - A GTK4 Activity that does something different under the same name is
     not a port, however polished it is.
2. **A guest receipt** from `scripts/sugar-gtk4-fullport-receipt.py` on the
   packaged ISO, with every line PASS:
   - `input`: the core workflow is driven by real keystrokes through QEMU,
     Xorg, the shell and Casilda. Focus moves with Tab and Ctrl+Tab, never
     by direct AT-SPI text writes.
   - `persist`: stopping saves to the Journal, and resuming the same object
     restores the work.
   - `guard`: a corrupt payload is refused, and its bytes are unchanged
     after the Activity closes.
   - `a11y`: every visible interactive control has an accessible name, and
     there are no keyboard focus traps.

### Retirement candidate verdicts (2026-10-22, updated 2026-10-23)

| Candidate | GTK3 core (reference) | GTK4 | Verdict |
| --- | --- | --- | --- |
| Markdown | Write Markdown with a live preview; save (web PageDown editor) | Source + live preview, Journal save/resume | **FULL PORT** (receipt PASS); gaps: formatting toolbar, full CommonMark |
| Pippy | Edit Python, pick examples, run, see output | Editor, examples, run, output, program input | **FULL PORT** (receipt PASS); gaps: tabs, save-as-Activity bundle, GtkSourceView editing |
| Abacus | Arithmetic on an abacus; 10 types (suanpan, soroban, schety, binary, hexadecimal, fractions, Caacupé, Cuisenaire, Nepohualtzintzin, decimal) | All types but the hidden 'fraction' one, custom abacus, copy/paste | **FULL PORT** (receipt PASS 2026-10-23); gaps: 'fraction' type (commented out in GTK3's toolbar), bead fading |
| Write | Rich-text documents: fonts, sizes, colors, lists, images, tables, export (ODT/RTF/HTML/PDF) | Character and paragraph formatting, lists, images, find, undo, RTF save, RTF/HTML/TXT/PDF export | **FULL PORT** (receipt PASS 2026-10-23); gaps: tables, zoom, ODT/DOC, speech, collaboration |
| Portfolio | Slideshow of starred Journal entries, with narration, autoplay and PDF export | Starred-entry slide show, edits back to the Journal, autoplay, thumbnails, PDF | **FULL PORT** (receipt PASS 2026-10-23); gaps: audio notes (narration), comments, collaboration |
| Finance | Transaction register, **budgets**, category charts | Dated categorised register, budgets, category chart, periods, undo, CSV | **FULL PORT** (receipt PASS 2026-10-23); gaps: chart image export, collaboration |
| Jukebox | Play Journal audio and video, playlists | Journal/file audio and video, M3U playlists, seek, reorder, fullscreen | **FULL PORT** (receipt PASS 2026-10-23); gaps: streaming URLs, missing-track alerts, collaboration |
| Color My World | No GTK3 version (Sugarizer web catalog only) | Palette and region colouring | Removed from the candidate list 2026-10-23: nothing to compare |

Only Activities marked Eligible can be promoted, and only once a passing
receipt is stored under `reports/gtk4/`.

The runtime matrix remains useful and continues to report lifecycle coverage;
this ledger is the authoritative qualification boundary for Activity parity.

Evidence boundary: the current automated matrix waits for the Activity's
private D-Bus service, asks the shell to activate it, and calls `SetActive`
before requesting Stop. A PASS proves service readiness and clean process
termination; it still does not by itself prove a mapped surface, rendered
pixels, working pointer/keyboard input, persistence, or a usable replacement.
See `registry-repair-20260914.md` under `reports/gtk4` for the separate Clock
screenshot and the probe boundary.
