# Changelog

## 2.8.1 — Voice Clean (candidate)

- Native RNNoise LADSPA with embedded model, configurable VAD, release and lookback, at 48 kHz mono. FFmpeg latency compensation requested; no extra amplitude gate. Optional system dependency: noise-suppression-for-voice on Arch.
- Short dependency preflight before accepting configuration; labeled A/B playback. Legacy custom FFmpeg models remain available via CLI. No change to continuous replay or other tracks.
- Candidate: native integration and acoustic quality need target-system verification before publication.

## 2.8.0 — Mic Clean

- Optional microphone-only processing when saving clips with independent audio tracks. Gentle and balanced noise reduction, adjustable downward gate, optional local FFmpeg RNNoise model. Off by default; no continuous processing during capture.
- Copy video and other audio tracks without re-encoding; optional additional original clip. Unexpected track layout or filter failure keeps the original clip. Mixed audio is not filtered.
- Audio routing settings and explicit five-second raw/filtered microphone playback test (requires FFmpeg PulseAudio input and paplay). No desktop audio changes.
- Candidate pending full test suite and real desktop validation. Not yet a stable release.

## 2.7.1 — Audio Rescue

- Prepare a temporary all-track preview on playback request for multitrack clips, copying video and preserving individual audio tracks. Single-track clips play directly; originals are never rewritten. Library, single-clip editor and Director use the same preview mechanism.
- Recover missing Qt active tracks, debounce device changes, ignore virtual recorder outputs and disable the experimental decoded peak meter by default (opt in with LOLREPLAY_AUDIO_METER=1).
- Opt-in direct microphone capture via LOLREPLAY_DIRECT_MIC=1 for testing without the virtual bridge. Mixed audio with an explicit physical output and direct microphone was confirmed by the maintainer; the notification conflict still needs independent isolation. No automatic capture-mode migration.
- The maintainer confirmed correct playback after testing the updated branch and requested publication. The new automated regression tests and full suite have not yet been confirmed for this release.

## 2.7.0 — Director

- Add a visual Director workspace from the Editor page: thumbnail library picker, multi-select, selectable timeline, drag-to-reorder and move buttons, automatic trim/volume/zoom/text controls, integrated original-clip preview, separate Music tab and keyboard shortcuts. Supports up to twelve segments, trims, center zoom, literal text overlays, fade-to-black and audio fades. Separate track gains and optional looping local music.
- Save/open JSON projects without rendering; undo/redo committed project edits. Export a normalized 1080p landscape, vertical or square H.264/AAC MP4 at 30/60 FPS using a cancellable worker; originals are not replaced. Validate source identities, duration and destination; retain validated output in local recovery storage if publication fails.
- Cooperative, non-blocking cancellation with child-process cleanup, reduced render priority and a protected final publication step.
- Existing single-clip editor and recorder remain unchanged. Director previews the original trim internally when Qt Multimedia is available, with external fallback; effects are rendered at export, not in a live composited preview. No overlapping crossfades or arbitrary overlapping video layers. Requires FFmpeg drawtext support for titles. The maintainer reports all automated tests passing, including the eight Director tests. Manual desktop cancellation and extended rendering have not been independently verified.

## 2.6.0 — Sound Control

- Choose independent playback output for library and editor, follow system default or keep an explicit device with fallback if disconnected. Qt device change notifications; no capture restart.
- Select a recorded audio track in the library. Optional decoded audio peak meter on compatible Qt/FFmpeg playback backends, capped at ten updates per second. Existing editor track gains apply to export; preview plays one track at a time.
- On-demand application mixer for active desktop playback streams (volume and mute); changes affect the desktop, not isolated recording gains. No background polling. Add selected-applications-only mode to capture settings.
- Retain PulseAudio-compatible Qt playback default and preserve recording engine, existing clips and configuration. Maintainer reports all 92 automated tests passing and approves publication. Extended desktop audio/device-switching validation has not been independently verified.

## 2.5.1 — Audio Hotfix

- Default the Qt interface to the PulseAudio-compatible backend before importing Qt multimedia, including when launched directly. Explicit QT_AUDIO_BACKEND overrides remain supported.
- Fix playback routed to the wrong headphones on the reported Arch/PipeWire setup. The maintainer confirmed playback using the same environment override. Other audio configurations and full regression tests still require validation.
- No changes to recording, audio capture, clip files, buffer management or existing settings.

## 2.5.0 — Alive

- Add searchable Animations settings: master switch, hover glow/wash/underline, click ripple/flash/outline, navigation slide/fade/sweep, save pulse/outline, and Replay orbit/particles/scanline/drift. Adjust duration, intensity, curve, frame rate and artwork speed; test and reset effects.
- Add local image/GIF and supported silent video wallpapers for Replay artwork and the application background, independently. Adjustable speed, frame presentation cap, application wallpaper darkness and scaling. Optional panel translucency over wallpaper; keep native video surfaces opaque for legibility; local files only.
- Suspend motion when unfocused, minimized or hidden; optionally suspend during recording. Shared on-demand UI timer, bounded image/video file and frame sizes, no audio output or recorder changes. Decoder FPS is not guaranteed to match the presentation cap. Video support depends on installed Qt multimedia codecs.
- Store animation and wallpaper preferences separately from Creative Studio profiles. Existing still backgrounds remain compatible. Add model and Qt regression coverage. Maintainer approves the tested desktop experience for release. Full automated-suite results and extended runtime performance validation have not been independently verified.

## 2.4.0 — Creative Freedom

- Add Creative Studio on Replay and in Appearance/Display. Preview draft changes, undo/redo, cancel or apply, restore the default layout and save/load/delete up to sixteen local profiles, including widget positions and styles.
- Place the dock at any edge, move the command hub above or below, choose its optional branding/status/hotkey, and hide it on Replay when capture controls remain available. Other pages retain the hub. Narrow windows use compact controls; side docks are icon-only.
- Customize palette overrides, font family and weight, dock size, corner radius, margin, widget spacing, surface color blending, individual widget background/radius and responsive media split direction. No native desktop blur, free pixel positioning or GIFs.
- Reflow existing widgets without recreating native media players. Preserve unrelated preferences and capture configuration. Include the two new modules in installation/release manifests.
- Add pure model and Qt regression tests. Maintainer reports all regression tests passing and approves the visual result for release. Installed upgrade validation remains pending.

## 2.3.0 — Modular

- Convert the four existing Replay cards into independent layout widgets. Expand to twenty widgets: favorites, storage, latest clip, today's clips, seven-day activity, library size, recorded games, top game, longest indexed clip, capture quality, audio, microphone, buffer, clip length, quick save and global shortcut. Use existing data and controls without additional background polling. Group the catalog into Capture, Media library and System.
- Edit widgets directly on the Replay page: drag handles onto another handle or use accessible arrow buttons, set one/two/three-column widths and compact/normal/large height presets, hide and restore cards, reset the factory layout. Narrow displays use one column; content retains its minimum usable size.
- Persist validated layout data locally, independent of recording configuration. Preserve the global command hub and hotkey regardless of visible widgets. Include the new layout module in the installer and release manifest.
- Add pure layout tests and responsive integration coverage. Maintainer reports all 81 regression tests passing, including Qt offscreen integration, and requests publication. Real-world upgrade validation remains pending. Free-position editing of the entire interface remains outside this release.

## 2.2.0 — Control Center

- Redesign the eleven existing settings categories with icon tiles, descriptions, a searchable local index and direct navigation to matching controls. Search ignores accents and case.
- Add live schematic previews of Overdrive in Appearance and Display, reflecting the selected theme, corner radius, density, artwork and dock mode. Update preset miniatures to show the top hub and bottom dock.
- Group preferences into individual cards with accessible switches and stepped sliders for text size, wallpaper darkness and library refresh interval. Preserve existing choices and saved values.
- Avoid unnecessary library refreshes when adjusting UI preferences. No additional dependencies or background polling.
- Extend responsive tests for search, category navigation, previews and settings synchronization. Maintainer approved the visual design and requested merge; full automated regression and integrated upgrade validation not yet confirmed. Community sharing and modular layouts are not included.

## 2.1.0 — Playback

- Add a compact speed menu beside the clip player volume and in fullscreen, with eight choices from 0.25× to 2×.
- Apply playback rates directly to existing Qt media players; no reopening, seeking, library refresh or theme rebuild. Synchronize both controls and Playback settings, and remember the selection across restarts. Export speed and recorded files are unaffected.
- Add regression checks for rate actions, preference persistence and fullscreen synchronization; Maintainer reports all tests passing and successful playback validation on Arch Linux.

## 2.0.0 — Overdrive

- Remove the permanent sidebar. Center a floating bottom dock with four pages, active-page accent and compact icon-only navigation.
- Persistent command hub exposes actual recorder state, duration, start/stop and save on every page; uses existing recorder guards and shortcuts.
- Recompose Replay with a cinematic hero next to capture controls, telemetry across the workspace and a full-width gallery. Add a static theme-aware diagonal artwork treatment and larger clip thumbnails with play affordance.
- Refine editor stage, settings navigation, global typography and surfaces. Keep previous themes and wallpapers, no background animation timers, no new dependencies.
- Fixed dashboard composition; movable widgets and community layout presets are not implemented. Maintainer approved the visual direction and requested merge; full automated regression and integrated upgrade validation not yet confirmed.

## 1.9.0 — Bento Dashboard

- Rebuild Replay as a fixed editorial grid: cinematic artwork and capture session on top, full-width control console and recent gallery below.
- Display actual library clip count, favorites and disk size from the existing snapshot and metadata; preserve artwork choices, latest clip controls and shortcuts.
- Narrow layouts put capture controls first and stack cards. Preserve 1.8 theme and customization options, with no new dependencies or background timers.
- No movable widgets, live wallpapers or recorder/export changes. Maintainer reports all automated regression tests passing on Arch Linux; visual and integrated update smoke tests remain pending.

## 1.8.0 — Shadow Interface

- Floating shell-inspired panels and navigation on larger windows, with Crystal, Minimal and Classic styles; compact layouts retain their tested spacing targets.
- Obsidian, Arctic, Ember and Rose Quartz palettes in addition to existing themes and custom colors. New installs default to Obsidian; existing theme choices preserved.
- Adjustable corners, density, accent lighting, icon-only navigation, wallpaper scaling/dimming and optional caption overlay. Preferences stored locally.
- Refined library cards, editor timeline and updater presentation. No new dependencies, animations or compositor-specific blur; Crystal is a static gradient style.
- Capture and export behavior unchanged. Maintainer reports all automated tests passing on Arch Linux; live visual and cross-distribution validation of 1.8.0 remain pending.

## 1.7.2 — Interface polish

- Refine clip tiles with rounded borders, subtle hover treatment, a clearer selected state and visible keyboard focus.
- Harmonize control corners, settings navigation, wallpaper preview and footer styling across themes.
- Give the wallpaper action a dedicated original icon; distinguish unavailable/interrupted recorder states from standby using text and color.
- Keep recording, exports, storage, preferences and layout breakpoints unchanged. No new dependencies or animation.
- Maintainer reports the full automated suite passing on Arch Linux. Visual and integrated upgrade smoke tests remain pending.

## 1.7.1 — Replay backgrounds

- Classic logo plus five static logo-based wallpapers: Crimson Glow, AMOLED Minimal, Midnight Orbit, Cyber Grid and Crimson Horizon.
- Choose the latest clip or a local still image; persist selection in UI settings and fall back to classic logo if unavailable.
- Appearance preview and quick right-click menu; bounded image decoding and cached static presets, no live wallpapers or new dependencies.
- Latest-clip artwork can request its thumbnail even with general library thumbnails disabled.
- Wallpaper mode shows only the background name and change action; latest clip metadata and playback actions are exclusive to latest-clip mode. The newest clip stays in Recent clips when using a wallpaper.
- Maintainer reported all automated tests passing and tested the wallpaper UI on Arch Linux. Cross-distribution validation remains pending.

## 1.7.0 — Performance & Polish (2026-11-26)

- Consolidate smart library, automatic audio tracks, editor and game detection from 1.3–1.6.
- Optional close-to-tray with start/save/stop controls; quitting the interface leaves the independent recorder running.
- Lightweight status checks in the background, unexpected stop notification, manual restart; no automatic reset of replay history.
- Reduce repeated configuration and unchanged-library UI work; cap thumbnail pixmap references and reuse game identity briefly.
- Local interface RAM and thumbnail diagnostics. Version unified across wrapper, UI, updater and installer.
- Compact library filters and responsive video sizing; regression tests fixed without weakening geometry checks.
- Maintainer reported 71/71 automated tests passing on Arch Linux. Broader live hardware, tray and performance validation remains ongoing.

## Included in 1.7.0 — 1.6 game detection

- Automatically identify focused Steam/Proton games from app IDs and local manifests, and supported native games from known window classes.
- Sample every two seconds while the recorder is active; label each new replay from the most frequently focused recognized game in its recent interval.
- Show game labels on clip tiles and preserve game metadata through editing. No manual game-name input.
- Unknown and historical clips remain unclassified. Live compositor validation pending.

## Included in 1.7.0 — 1.5 editor development

- Timeline filmstrip generated by a single low-priority FFmpeg process; 1×–8× zoom and timeline scrolling.
- Loop the selected range.
- Original, vertical and square export formats, 0.5×–2× export speed with pitch-preserving audio, three quality presets and output duration.
- New copy by default; optional replacement for single-track MP4 only. Multitrack originals remain intact.
- Desktop validation pending.

## Included in 1.7.0 — 1.4 multitrack development

- Opt-in automatic application tracks detected at replay startup; up to eight separate apps plus one inverse catch-all track, with ordinary output fallback if discovery is unavailable.
- Remove manual application-name entry from GUI; retain legacy CLI configuration compatibility.
- Clarify single-track clips in the editor.
- Opt-in system and microphone separation.
- Original mixed recording remains the default.
- Independent per-track export gains and individual track preview; preserve multitrack originals by exporting a mixed copy.
- Live GSR/PipeWire/Qt validation pending.

## Included in 1.7.0 — Smart library (1.3 development)

- Persistent local favorites, manually assigned games and tags using SQLite.
- Search by clip name, game or tags; filter favorites and games.
- Preserve metadata when renaming clips within the application.
- Add rolling date and media-duration filters; index actual durations with low-priority ffprobe jobs in the foreground.
- Cache up to 128 generated thumbnails locally (maximum 1 MiB per image); invalidate by file identity.
- No recording changes or automatic media deletion.
- GUI and desktop verification pending.

## 1.2.0 — Manual updates (preview)

- Add opt-in update checks, version selection, release notes and explicit confirmation in Settings.
- Stable releases only by default; optional preview releases.
- Verify official ZIP digest and archive paths; check dependencies and recorder status before updating.
- Transactional rollback for caught installer errors; retain backups.
- No automatic network checks, no changes to recording logic.
- GUI and live release-download validation pending.

## 1.1.0 — Layout stability

- Isolate hidden-page size hints from the active workspace.
- Adapt library and editor splitters to usable logical width and height; preserve manually adjusted split sizes until orientation changes.
- Keep native video outside scroll areas; allow smaller video and controls, and bound long combo-box text.
- Reflow controls and theme tiles on compact windows.
- Expand the release test matrix; live Qt/Wayland verification is required before stable release.
- Recording, audio, storage and export logic unchanged.

## 1.0.4 — Library layout hotfix

- Keep library playback outside scroll areas, with a separate scrollable playback and management controls panel.
- Remove rigid library splitter height and allow the video preview to shrink on small displays.
- Preserve the editor fix, direct seeking, existing preferences and recording behavior.
- Library fix awaiting live Wayland verification.

## 1.0.3 — Editor layout hotfix

- Keep the native editor video surface outside scroll areas; scroll trim, audio and export controls separately.
- Preserve the responsive layout and direct seeking from 1.0.2.
- No functional recording, audio routing, storage or export engine changes.
- Editor layout fix confirmed by the maintainer on Debian 13 / Hyprland; Arch UI retest pending.

## 1.0.2 — Responsive desktop

- Adapt to logical window size and accessibility scaling; compact navigation, scrollable workspaces and stacked panels on narrow windows.
- Absolute click and drag seeking in library and fullscreen playback; improve editor trim-handle hit testing.
- Reorganize settings into ten categories with desktop navigation and a compact selector; group internal shortcuts.
- Preserve recording, audio, storage, external drive recovery and existing preferences.
- Arch/AMD and Debian/Intel capture verified by the maintainer in 1.0.1; new UI needs live testing.

## 1.0.1 — Encoder compatibility

- Retry in CQP when the current recorder explicitly rejects CBR; retain CBR on compatible hardware.
- Select automatic, CBR or CQP rate control from settings or CLI.
- Create the default local library on install without recreating missing external libraries.
- Correct the diagnostic version and document the tested Debian setup.
- Debian capture was confirmed with the manual 1.0.0 workaround; the new automatic retry needs live testing.

## 1.0.0 — First public release

- First public release of the user-tested 0.9.9.1 feature set.
- Unified version labels, public installation documentation and credits.
- Niri remains experimental; no universal distribution compatibility claim.

## 0.9.9.1

- Editable internal keyboard shortcuts and optional shortcuts for additional clip/editor actions.
- Global replay key setup with configuration backups and conservative conflict checks.
- Translated shortcut settings in all nine languages.

## 0.9.9

- Sixteen validated, persistent interface preferences, translated into all nine supported languages.
- Text scaling, contrast, focus visibility, control size, thumbnails, playback, startup and polling controls.
- Reset only these preferences; leave recorder, clips, language and theme intact.
- Preserve the 0.9.8 translation scope hotfix.

## 0.9.8

- Nine interface languages; choose in Settings / Appearance, then reopen the UI.
- Native Qt dialog translation when the platform provides Qt translation files.
- Recorder output and technical logs remain in their original language.

## 0.9.7

- Quality-of-life improvements to the library, navigation and playback.
- Fix compositor detection call and version mismatch.

## 0.9.6

- Refresh desktop launcher icon paths and preserve old icon backups.
- Keep existing desktop entry ID.

# Historical release notes

These notes describe older releases and may contain superseded instructions, including the retired artwork. Use README.md for current instructions.

# lolreplay 0.9.3

Local instant replay frontend for the already-installed Crimson Clips engine.

## Install on Arch

`sudo pacman -S --needed pyside6 qt6-wayland qt6-multimedia qt6-multimedia-ffmpeg ffmpeg`

Close any old lolreplay window, then run `python3 install.py` and `lolreplay`. Existing recorder, F8 configuration, clip paths and microphone settings are preserved. Closing the UI does not stop replay. The installer keeps backups of modified executables and desktop entry. The desktop entry ID stays crimson-clips to preserve dock pins.

## 0.3.1 visual update

- Featured latest clip, custom-drawn media tiles, compact replay controls and storage usage indicator.
- Theme previews in Settings; existing theme choice is preserved.
- Existing recorder, shortcut, clip path and microphone configuration are not modified.
- Tested for Python syntax and installation with a temporary home. Qt rendering and actual media playback must be validated on the target Linux desktop.

## Features

- Replay dashboard, four duration buttons, real recorder status and recent clip thumbnails.
- Library search and integrated Qt Multimedia playback with seek and volume; external-player fallback.
- Themes, existing CLI commands, existing clip folder and no uploads.
- `lolreplay --version` reports the installed release.

See 0.5 notes below for experimental microphone and external storage. Niri, long-session reliability and actual Qt playback on target hardware remain untested. Existing F8 behavior is unchanged. Qt multimedia availability and codec support depend on the system.

## Artwork

The supplied orb is a modification of FreeBSD branding for personal testing only. The MIT license applies to code, not the orb; obtain applicable permission or replace it before public distribution. This project is not affiliated with FreeBSD.

## 0.4 — Editor

Same 0.3.1 visual base, new Editor tab. Open a clip from Library or via the file chooser. Drag trim handles, scrub the timeline, or enter IN/OUT in seconds. Play selection previews the source only; export applies audio controls and optionally loops a local music file. Original audio tracks are combined in the new MP4 (not in the original). Export uses CPU H.264 (libx264), AAC, and an asynchronous cancellable FFmpeg process. Output is published only on success and never overwrites an existing file. Use a local Linux filesystem supporting hard links; external storage is still deferred. Rename is no-overwrite; Move to trash uses Qt's system trash, with no permanent-delete fallback. Do not edit recordings that are still being written. Microphone issue and Niri support remain deferred. The orb remains for personal testing only.

Rollback: close the UI and run `python3 ~/Projects/lolreplay-0.3.1/install.py`. The recorder, F8, media, and preferences remain unchanged.

## 0.4.1 — Direct editing

Editor reads the same configured clip directory as Library, and shows its videos in a thumbnail selector. Entering Editor opens the newest clip if no edit is loaded. Existing selections and trim settings are preserved on library refresh; choosing another clip resets trim. Replay also has an Edit clip button. Export saves a new `-edit.mp4` (or `-edit-2.mp4`, etc.) directly into the library with no file picker. The local music picker remains optional. Export still requires a local filesystem supporting hard links and never overwrites existing files. Recorder, F8 and configuration are unchanged.

## 0.4.2 — Dark UI polish

Keeps the 0.4.1 layout and editor. Uses Qt Fusion with an application-wide dark palette and styles for transient dialogs, spin boxes, combo boxes, menus, tooltips, focus and scrollbars. Native file dialogs are disabled within lolreplay only. Hyprland window decorations are controlled by the compositor and are not changed. No recorder, clip storage, F8 or export changes. Qt runtime appearance still needs target desktop validation. Rollback: run `python3 ~/Projects/lolreplay-0.4.1/install.py` after closing the UI.


## 0.5 — experimental microphone and protected library

Stop replay before installing (save anything you need first). This release updates the engine at the existing path, preserving the F8 binding and keeping timestamped backups. Settings now includes Change folder, Recovery folder, Choose microphone and Enable/Disable microphone. Changes require stopping replay, which clears the RAM buffer. The microphone is off by default for a fresh configuration. The optional bridge uses session-only PipeWire-Pulse modules, mixing the virtual monitor with system audio. It does not edit shell, WirePlumber or PipeWire configuration; the physical microphone is still opened by the loopback. Modules are removed on normal stop and the watchdog attempts cleanup on unexpected recorder exit. If needed run `lolreplay stop` again. The OSD workaround needs a real G733/Hyprland test. Audio bridge failures prevent start rather than silently recording without voice. Stop replay when you do not need the mic.

Choose the mounted destination folder from Settings while stopped. A hidden library identity marker prevents confusion with an empty mountpoint; do not delete it. Existing custom paths must be selected again. A registered library uses the internal recovery folder for staging, then publishes completed clips without overwrite. If a transfer fails the local copy remains; use Settings > Recovery folder to retrieve it. There is no automatic retry or migration of earlier clips. Editor exports also stage locally. Keep enough free space on the internal drive. Actual hot-unplug behavior, exFAT/NTFS support and Qt rendering need target-system tests. Do not intentionally unplug a disk while writing; safely unmount it instead.

Rollback: stop replay with `lolreplay stop`, close UI, reinstall 0.4.2 and restore the timestamped `crimson-clips.bak-*` engine backup created by this installer. The 0.4.2 installer alone does not restore the engine. Select the desired output directory before restarting the old engine; it lacks the new disk guard.

## 0.5.1 — Drive discovery
Settings > Detected drives lists data filesystems from lsblk, including unmounted external devices, and opens the folder picker at their actual mountpoint. Explicitly confirm mounting via udisksctl (udisks2, with system permissions, no sudo). Existing Change folder also shows mounted drives in its sidebar. Choose or create a writable clip folder on the drive. No format, partition or permission changes are made. The original 0.5 engine, audio bridge, recovery/publish and editor code are unchanged. System filesystems, unsupported filesystems and locked encrypted devices are not listed; unlock in the system first. Detection uses lsblk rather than guessing mountpoint paths; no automount or automatic migration. Actual device mounting and GUI rendering require target testing.

## 0.6 — Appearance, audio routing and in-place editing

Stop replay before installing; save important buffered footage first. If the old stop command throws KeyError: index after stopping the recorder, check `lolreplay status` before installing. The new audio cleanup uses the numeric IDs from `pactl list short modules`, and verifies the unique bridge name and module type before unloading. The working loopback topology is unchanged. Output selection chooses which playback device monitor to record, not the system's playback route or the player's output. Auto preserves the old default_output behavior. Changing devices or storage requires stopping the recorder. The real G733, audio routing and external disk still require target tests.

Settings now includes five dark presets and a saved custom palette (background, panels, borders and accent), a live swatch preview, and a scrollable settings page. Light background colors are restricted for readability. The overview, clips, editor, navigation and controls share the palette. No changes to Hyprland decorations.

Save changes replaces an MP4 at the same path after explicit confirmation, successful FFmpeg export, media probe and identity checks. It stages locally, copies to a hidden temporary file on the destination filesystem, then atomically renames over the original. The previous version is not kept after success. Failed/cancelled exports do not replace the original; completed exports that cannot be committed are retained in the local recovery folder. Non-MP4 files can be viewed, but in-place editing is MP4 only. Do not edit files while another app writes them. Music preview is still source-only. For tests run `python3 test_core.py` in the extracted directory (FFmpeg required). Tested with synthetic audio module lists, real FFmpeg trim and temporary local directories simulating storage failures; Qt rendering, real hardware, and external filesystem behavior not verified here.

## 0.6.2 — Playback polish

- Full screen in Clips and Editor, with playback, seek and Escape/F11 to exit. Reuses the existing media player and restores the inline preview.
- The F8 duration selector in the top bar is available on every page and shares the same configuration as the Replay duration buttons. No restart needed.
- Recorder, audio bridge, disk handling, clip export and themes unchanged from 0.6.

## 0.6.3

Top duration button uses a themed menu instead of the clipped Qt combo box. Custom durations from 2 seconds up to the configured replay buffer (default 1200 seconds) are accepted by both the CLI and F8 save path; no recorder restart needed for changing the save duration. Audio and storage implementations unchanged.


## 0.7 — Niri (experimental)

- Detects Niri and Hyprland from the session environment. Hyprland retains the previous capture target and bindings.
- On Niri, the default is GPU Screen Recorder's PipeWire portal (`-w portal`), with a monitor-sharing dialog at start and a longer startup grace period. Use a working `niri-session` and the GNOME screencast portal. The portal must be authorized by the user. If direct capture is supported on your hardware, stop replay and run `lolreplay niri-capture screen` to select the first monitor instead; `lolreplay niri-capture portal` restores the default. No automatic fallback or permission changes.
- `lolreplay niri-bind` is opt-in from a Niri session; it validates the existing and candidate KDL with the installed `niri` binary, retains a timestamped backup, and refuses ambiguous configs or detected F8 conflicts. If it refuses a config with includes or unusual formatting, run `lolreplay niri-bind-print` and insert the printed line into the existing active `binds {}` section; then run `niri validate`. Do not create a second binds block. For nonstandard config paths, `lolreplay niri-bind --config /path/to/config.kdl`.
- `lolreplay doctor` reports compositor and backend. Settings includes the same info and Niri setup controls. Existing audio, storage, editor and themes are unchanged. Fresh installation no longer needs a prior Crimson Clips installation; the listed dependencies must already be installed.
- Regression tests: `python3 -m unittest -v test_core test_compositor`. Actual compositor, portal, GPU, shortcut and audio behavior must still be validated in real Niri and Hyprland sessions.
- Reference: https://niri-wm.github.io/niri/Screencasting.html ; https://niri-wm.github.io/niri/Configuration%3A-Key-Bindings.html ; https://man.archlinux.org/man/extra/gpu-screen-recorder/gpu-screen-recorder.1.en

## 0.8 — Performance
- Background UI polling and new thumbnail jobs pause when the application is inactive or minimized. Capture, F8 and running exports continue independently. Refresh resumes on focus. An existing thumbnail job may finish.
- Thumbnail decoding/filtering/encoding use one FFmpeg thread each and nice +10 when available.
- Settings → Performance: Light 30 FPS/6 Mbps, Balanced 60 FPS/12 Mbps, High 60 FPS/20 Mbps. Existing settings are retained; quality changes require stopping replay.
- Replay history can be set to 30–1200 seconds. The selected F8 length is clamped if needed. The displayed MB is an estimate of video payload, not measured RAM.
- CLI: `lolreplay profile light|balanced|high`, `lolreplay buffer 300`.
- Niri remains experimental; real compositor and game performance measurements pending.

## 0.9 — Stability

- Recorder status: 0 running, 1 stopped (gsr-cli reports not running), 2 unknown/error. IPC requests have bounded timeouts. Concurrent engine commands wait at most five seconds for the lock.
- Invalid configuration is reported without overwriting the file. Status and Stop no longer depend on readable settings. The UI blocks configuration changes until repaired.
- Startup failure stops the spawned recorder and cleans up the isolated audio bridge. Stop waits for the recorder to confirm shutdown before releasing audio. Malformed audio state is reported without unloading unrelated modules.
- Storage copies verify that the source did not change. Failed transfers retain the local recovery file. Completed exports are retained locally if committing them fails.
- Installer checks dependencies and refuses to install while another engine operation holds the lock. Existing per-file backups remain available.

### Tests

Run `python3 -m unittest discover -v` in the source directory. The tests require FFmpeg and FFprobe, and use temporary directories and mocked recorder/audio operations. They do not require PySide6 or live capture hardware.

### Manual release checklist (not covered by automated tests)

1. Hyprland: start/stop repeatedly, save with F8 while playing, verify system audio and G733 microphone with no OSD.
2. Change recording duration and capture quality; confirm settings persist after relaunch.
3. Verify that the recorder continues when the GUI is closed. Check that F8 works when GUI is inactive.
4. External disk: stop before unplugging in normal use. To test the absent-disk recovery path safely, use a disposable test library and no important data. Recovery files live in `~/.local/state/crimson-clips/recovery`; access through Settings > Recovery folder. Nothing is automatically deleted there.
5. Edit a disposable clip, cancel an export, then save changes; confirm the original is replaced only after successful export.
6. Test fullscreen, all themes and small windows. Check playback and thumbnail updates.
7. Niri: portal permission, capture, audio, F8 and shutdown. Experimental until validated on an actual Niri session.

No claim of full crash-proof operation or physical-disk durability under sudden power loss is made.


## 0.9.1 — Interface refinement

- Media-first visual hierarchy, flatter surfaces, compact playback actions, original line icons and an off-centre branded empty state. No added runtime dependencies beyond existing PySide6.
- Settings organized into Appearance, Capture & storage and System tabs. All previous controls remain accessible.
- Refined trim timeline with tick marks and a visible playhead; editing and export semantics are unchanged.
- Existing theme preferences, recorder, audio, storage, compositor and FFmpeg export code are retained. No continuous decorative animations.
- The existing icon is retained for local testing; do not distribute it publicly until FreeBSD trademark/logo permissions have been checked or a distinct replacement chosen.
- GUI and compositor testing remain manual; this release is not a public 1.0.


## 0.9.2 — Replay workspace and portability

- The Replay artwork uses the actual capture status, palette and selected duration. No decorative animation or additional background jobs. The small history ruler represents configured lengths, not measured buffered footage. Collection size is calculated from the existing library scan.
- Run `python3 install.py --check` for a read-only prerequisite report. This is not a certification of GPU or compositor compatibility.
- Arch Linux has user testing; other distributions are unverified. Niri is experimental. Ubuntu is not an official support target. The installer uses Python and per-user paths, not a package manager. Install a compatible native GPU Screen Recorder with `gsr-cli`, FFmpeg/FFprobe (including libx264 and AAC for editing), Python 3.10+, PySide6 with Qt Multimedia and a working Wayland platform plugin, PipeWire with PulseAudio compatibility (`pactl`), and optional UDisks2/lsblk for drive discovery. Exact package names and versions vary by distribution. A Flatpak-only recorder is not automatically supported. NixOS may need packaging or a suitable environment.
- A fresh install does not set F8 automatically. On Hyprland, use an unused F8 key in your active compositor config to execute the absolute path to `~/.local/bin/lolreplay` followed by `save` (expand `~` to your home path). Lua-based config: `hl.bind("F8", hl.dsp.exec_cmd("/home/YOUR_USER/.local/bin/lolreplay save"))`. Legacy config: `bind = , F8, exec, /home/YOUR_USER/.local/bin/lolreplay save`. Use only the syntax for your installed Hyprland; do not overwrite an existing bind. On Niri use `lolreplay niri-bind`.
- The current artwork is for private testing only; clear rights or replace it before public distribution.


## 0.9.3 — Playback interactions

- Single-click a clip tile to start playback; click it again or click the video itself to pause/resume. Latest capture and recent clips also open with a single click. Without integrated multimedia, the library retains double-click to open externally.
- Click-to-toggle is shared by the library, editor and fullscreen playback surfaces. The editor continues to play the selected trim range and ignores clicks while exporting.
- The current FreeBSD-derived icon is retained for local testing, not cleared for public distribution. The Foundation's trademark terms prohibit modifications and incorporation into other logos under standard permissions: https://freebsdfoundation.org/legal/trademark-usage-terms-and-conditions/ . Obtain explicit written permission for the exact design or replace it before public release. The software license does not grant rights to this artwork.
- Manual GUI check: click each preview twice, switch clips, test fullscreen, and verify export in progress cannot resume editor playback.
