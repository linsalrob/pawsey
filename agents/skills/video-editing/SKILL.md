---
name: video-editing
description: "Editing and compositing video on Setonix with ffmpeg: the right ffmpeg module, converting asciinema terminal recordings to mp4, fades at every edit, choosing cut points from audio, background removal (RobustVideoMatting) and transcription (Whisper) on GPUs, lightboard-style composites, readable terminal screencasts beside a presenter (zoom/inset layouts), retiming a screen recording to narration, plain-text teleprompter scripts, verifying splices, and sending results. Use before cutting, splicing, compositing, narrating, transcribing or re-encoding any video or audio, or writing a teleprompter script."
---

# Video editing on Setonix

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Rules that always apply

- **Fade at every edit.** Every cut or splice gets a crossfade: `xfade=transition=fade`
  on video and `acrossfade` on audio, about 0.5 s. Never leave a hard jump cut.
  Fade from black at the start and to black at the end of a reel.
- **Never fade over a word.** A fade must land in silence on both sides of the cut
  (see "Choosing cut points").
- **Check every splice by listening to it, using a transcript.** A cut that looks right in the word
  timestamps can still clip a word. Transcribe the rendered audio
  and check it before calling the edit done.
- **Keep the edit decisions as data.** Put the keep-ranges, clip lists and timing anchors
  at the top of the script, one per line, each with a comment quoting
  the words involved. A re-render is then cheap and reviewable.
- **Inputs are read-only.** Write intermediates to a `work/` directory and the
  final output to a new, clearly named file.

## ffmpeg on Setonix

- `/usr/bin/ffmpeg` has **no h264 decoder or encoder**. Use the module, and load
  `gcc-native/14` first or the module will not load:
  `module load gcc-native/14 ffmpeg/7.1`.
  It has libx264, hevc, prores_ks, xfade, acrossfade, colorkey, geq and
  loudnorm, but **no `drawtext`**.
- Long filter graphs: write them to a file and pass `-/filter_complex FILE`.
  `-filter_complex_script` is deprecated in ffmpeg 7.
- The `pytorch/*` modules are Singularity containers **with no ffmpeg inside**.
  - Do the decoding and encoding on the host side of a pipe.
  - Hand the Python inside the container a WAV file. Read it with the
    `wave` module, because `whisper.load_audio` shells out to ffmpeg.
  - Python driver scripts that call ffmpeg must run with the host
    `/usr/bin/python3` (3.6), not the container's python.
- Pixel-phone clips are HEVC with a rotation tag. ffmpeg autorotates them, so a
  1920x1080 file decodes as 1080x1920 portrait. Size raw-frame pipes
  for the rotated size.

## Slurm

- Encoding is CPU work. If `work` is backed up, a `gpu-highmem` (or `gpu-dev`)
  allocation starts much faster. Each GPU pack gives 8 cores, and
  `--gres=gpu:2` gives 16.
  - The site cli_filter **rejects `--cpus-per-task` or `--mem` on GPU jobs**.
  - Size the encoder's threads from `$SLURM_CPUS_ON_NODE`.
  - `gpu-dev` allows only one job per user.
- Observed speeds:
  - 1080p30 libx264 `-preset slow -crf 18` of a 3-layer composite runs at
    about 2x realtime on 16 cores.
  - RobustVideoMatting resnet50 runs at about real time on one MI250X GCD.
  - Whisper large-v3 transcribes a few minutes of audio in about a minute.
- Run short checks (transcribing a 10 s clip, a 2-pass downscale) with
  `srun` on `gpu-highmem`, not on the login node.
- Space and inodes: ProRes 4444 with alpha at 720x1280 is about 1.4 GB a
  minute. Delete `work/` intermediates when the user is finished with them.

## Transcription (Whisper)

- Install `openai-whisper --no-deps` (plus `tiktoken`, `numba` and `more-itertools`) in a
  venv with `--system-site-packages` over the pytorch container. The missing
  triton is harmless on ROCm.
- Download model weights with `curl` on the host, because SSL fails inside the
  container. Check the sha256 against the one embedded in the download URL.
- Call `transcribe(..., word_timestamps=True, condition_on_previous_text=False)`,
  with `fp16=True` on the GPU.
- Word **start** times are good to about 0.1 s. **End** times are unreliable, and on long
  files Whisper sometimes silently drops a word or a whole phrase.
  - Re-transcribe a short clip (about 10–15 s) before believing that a word
    is missing.
- To align a script to a transcript, normalise both (lowercase, strip
  punctuation) and use `difflib.SequenceMatcher(autojunk=False)`.

## Choosing cut points

- Find silences from audio energy, not from Whisper end times:
  - compute RMS in 25–50 ms windows of the 16 kHz mono WAV;
  - print a text bar chart around each proposed cut;
  - put the cut in a quiet run.
- With crossfade length F, each piece needs at least F of silence after its last
  wanted word and at least F before its first one. Where the silence is
  shorter (for example, a restart straight after a fumble):
  - keep the overlap, but set that side's curve to `nofade`, e.g.
    `acrossfade=d=0.5:c1=tri:c2=nofade`. The incoming word then
    arrives at full level while the silent tail fades out;
  - or move the cut.
- Fumbles and restarts: a speaker who restarts a sentence often repeats one or
  two words, and Whisper may merge or misplace them. Test two or three
  candidate cut points by rendering only the audio and transcribing each.
  Keep the one that reads cleanly.
- When pieces are crossfaded, overlap them on the timeline: each piece starts F before
  the previous one ends. The `xfade` offset for piece i is its start
  time on that overlapped timeline, and the total length shrinks by F per cut.
  Map transcript word times with the same offsets.

## Background removal (RobustVideoMatting)

- Use RVM `resnet50` weights. Clone the repo for `model.MattingNetwork`.
- Pipe frames through it on the GPU:
  - ffmpeg decodes to raw `rgb24` on stdout;
  - Python reads W×H×3 bytes per frame, runs `fgr, pha, *rec = m(src, *rec, downsample_ratio=r)`
    and carries `rec` from frame to frame;
  - Python writes raw `rgba` with straight alpha;
  - ffmpeg encodes that to ProRes 4444
    (`-c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le -alpha_bits 16`).
- Use `downsample_ratio` 0.25 for 1080p sources and 0.4–0.5 for 720p.
- Matte a few frames on CPU first and look at them before running the whole file on the GPU.

## Lightboard-style composite (presenter + handwriting / screen)

For a handwritten whiteboard or screen recording with narration, the layers are:

1. a solid canvas in the board's measured background colour;
2. the matted presenter, large and bottom-right, cropped at the frame
   bottom, with the left and right edges feathered
   (`geq ... a='alpha(X,Y)*min(1,min(X,W-1-X)/40)'`);
3. the board's ink on top, keyed with `colorkey=<bg>:0.06:0.08`.
   Writing then passes over the presenter, as on a lightboard.

Measure the background colour and the ink's extent with numpy on extracted
frames. `cropdetect` gives nothing useful on a dark board. Place the presenter
where the ink is sparse.

## Retiming a recording to narration

- Use cue times (e.g. from a teleprompter script) to pick anchors: each
  cue's board time maps to the narration time of the first matched
  word of that cue.
- Refine the cue times by measuring when each line actually starts being
  written: look for new ink at the left margin, sampled at 4 fps. Coarse cues cause speed
  spikes.
- Keep only anchors that increase on both axes, with gaps of 0.5 s or more.
- Retime each segment between anchors with `trim=b0:b1,setpts=(PTS-STARTPTS)*k`, then
  `concat`, `fps`.
- Hold the last frame under closing remarks with
  `tpad=stop_mode=clone:stop_duration=...`.
- Print the anchor table with the speed factor per segment and look for
  outliers before rendering.

## Highlight reels

- Pick 6–8 self-contained sentences from the transcript of the
  **rendered** video, using word-level times.
- Pad each clip with silence on both sides, as in "Choosing cut points".
- Join the clips with chained `xfade`/`acrossfade`. Offset for the next clip = running
  length − F.
- Transcribe the reel and check that no clip begins with the tail of the
  previous sentence.

## Terminal recordings (asciinema `.cast`) to mp4

- Render with `agg`, the official asciinema renderer, which writes an animated GIF.
  - It is not a module. Use the static release binary
    (`agg-x86_64-unknown-linux-musl` from the `asciinema/agg` GitHub releases).
  - The user has pre-approved downloading this binary from the official
    `asciinema/agg` releases. Do not ask first.
  - Keep it in `/scratch/$PAWSEY_PROJECT/$USER/software/bin/`.
  - v1.9.0 reads asciicast v3. In v3 the event times are intervals, not
    absolute times.
- Before rendering, sum the event intervals to get the length, and look at the longest gaps. agg
  shortens any pause longer than `--idle-time-limit` (default 5 s). Set the limit above the
  longest gap to keep real timing, or leave it to squeeze long waits.
- Render with
  `agg --font-size 18 --text-font-family "DejaVu Sans Mono" --idle-time-limit 10 --fps-cap 30 in.cast work/out.gif`.
  - With no `--theme`, it uses the colour theme stored in the recording.
  - Its preferred fonts (JetBrains Mono and others) are absent on Setonix. DejaVu Sans Mono is
    installed.
  - At 18 px a 172×33 terminal renders at about 1886×857.
  - agg holds the last frame for 3 s.
  - Ignore the `fontdb` warnings about texlive fonts.
- Convert to mp4 at a constant 30 fps. Pad to 1920×1080 in the terminal's background colour
  (`term.theme.bg` in the cast header):
  `ffmpeg -i work/out.gif -vf "fps=30,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x202124,format=yuv420p" -c:v libx264 -preset slow -crf 18 -tune stillimage -movflags +faststart -an out.mp4`.
  - About 80 s of terminal comes out at roughly 2 MB. It is light enough for the login node.
- A straight conversion has no edits, so it gets no fades.
- Check frames, especially the first command line.
  - Pasted or edited commands leave redraw artefacts (e.g. `curl -curl -fsSL …`)
    from bracketed paste, `\u001b[7m…\u001b[27m`, and cursor moves.
  - If the user hand-edits the cast to remove one, check that the command's
    event still ends with `\r\n`. Otherwise the next output joins the end of
    the command line.
  - Fix a copy in `work/` with `json.loads`/`json.dumps` per line, and leave the user's cast as it is.

## Screencasts in a narrated composite (terminal beside the presenter)

A 172-column terminal squeezed beside a full-size presenter comes out at about 13 px text,
which is too small to read. Measure the content and give each phase its own layout instead:

- **Measure first.** On frames of the mp4, find the rightmost ink in each 26 px text row
  (18 px agg font). Plain shell commands usually use only the top few rows and less than
  1200 px. A TUI agent (agy, Claude, Codex) uses the full width.
- **Shell phase: zoom.** Crop the used rows (include the row where the next command,
  e.g. `agy`, is typed) and scale about 1.55× (~28 px text). Place it in the empty band
  above the presenter's head; the matte is transparent there. The presenter stays full size.
- **TUI phase: native size, small presenter.** 172 columns at 18 px already fill the
  1920 px width, so don't scale down. Shrink the presenter to an inset of about 270×480,
  bottom-right, on top of the terminal. It only hides the status line and the ends of divider rules.
- **Change layout with a whole-frame crossfade.** Build each layout as a complete composite
  (canvas + terminal + presenter at that size) and `xfade` them over 0.5 s. Time it to when
  the TUI starts drawing. The presenter dissolves from large to small.
- **Key the terminal.** Use `colorkey` on the terminal background (`term.theme.bg`) over a canvas
  in the board colour, so board→terminal crossfades show no rectangle.
- **Retime from cast events.** Sum the cast intervals to get the time of each keystroke and
  output (redact secrets when printing). Anchor these to narration words: output printed, each
  command typed, prompt sent, the agent's final summary. Slow segments (e.g. 0.04×, holding on a line
  while it is explained) are fine. Hold the last frame to the end.
- Worked example: `videos/secret_keys/scripts/compose.py`. The layout settings
  (`SHELL_CROP`, `ZOOM`, `AGY_XY`, presenter inset, `AGY_SW`) are at the top.

## Handwritten-board recordings: clean-up and retiming notes

- **Find pen changes and app chrome from pixels.** At 2–4 fps, measure ink in the top-left
  colour-wheel area and in the toolbar strip (top ~7 rows at 480×270). Cut those spans.
  Check backtracks (ink count dropping, eraser) and page clears (ink falling to ~0) on
  timestamp-labelled contact sheets made with Pillow (no `drawtext` in the module).
- **Hide leftover chrome with `drawbox`** in the board colour before `colorkey`: window
  controls in the first seconds, the app's top handle, its corner button.
- **Cap the board speed-up at about 2×.** If the speaker reads a list faster than it was
  written, drop the in-between anchors and let the line land just after it is said.
  Handwriting faster than that looks frantic.
- **`xfade` needs a constant frame rate.** Add `fps=30` after every `trim`/`setpts` that
  feeds an `xfade`, or it fails with "current rate of 1/0 is invalid".
- **Choose takes by scoring, not by guessing.** Align each take's Whisper words to each
  teleprompter cue (`difflib`), and compare percentage matched, mean word probability, largest gap and extra
  words. One complete, clean take usually beats splicing partial takes, which adds visible jumps
  in the presenter's position.
- **When GPUs are queued, run on CPU.** Whisper large-v3 on 32 `work` cores transcribed ~9 min of
  audio in ~12 min. RVM can matte on CPU at the output size (720×1280, `downsample_ratio`
  0.4). Submit both and cancel the loser. A short 1-GPU job on `gpu-highmem` often backfills
  onto a partly free node.

## Teleprompter scripts from silent video

- Sample frames (e.g. every 10 s, plus a denser pass to find page changes).
- Read the handwriting, and write cue headers `[m:ss — what appears]` followed by the spoken lines.
- Aim for about 90 words a minute for a talk paced by handwriting, so there are pauses
  while the writing catches up.
- Deliver **plain text** (`teleprompter.txt`): the user's teleprompter app does not render
  markdown. Use one line per paragraph with a blank line between, and ASCII punctuation. Include the cue
  lines only if asked; a spoken-text-only version is often wanted.
- Put cue times on the **edited** timeline (after the planned cuts), and keep the keep-ranges
  in a script so the later edit matches the cues.
- Build it from the rough audio's transcript plus the board. Use the board's own wording, and fix
  mis-hearings (e.g. "codecs" → Codex, "Yarmouth" → llama.cpp/Ollama). Flag any guess.

## Delivering

- Probe the output (`ffprobe` durations of the video and audio streams), and look at frames across the
  whole video, including one in the middle of a crossfade.
- Chat file transfer is capped at about 30 MiB. Make a review copy with a 2-pass encode
  (e.g. 720p, `-b:v 360k`, mono AAC 64k), and give the path
  of the full-quality master.
- Report the cuts made, in words, so the user can check the editing choices.
