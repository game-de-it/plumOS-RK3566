# Music Player

[日本語](music.ja.md) · [User guide](README.md)

1. Create a `Music` folder at the root of the SD1 user partition or SD2. Copy tracks into it. You can use a subfolder for each album.
2. In the frontend, choose **START → Apps → Music Player**. Playback starts paused. Press **A** to play.
3. To choose a track, press **B**, open **Songs**, select a track with the D-pad and press **A**. Press **SELECT + START** to exit.

![Pixel Room on an RG353M](../images/music-pixel-room.png)

The player scans both cards, including the existing `Roms/music/` and `Roms/_etc/music/` folders. Supported formats include MP3, FLAC, WAV, M4A, Ogg Vorbis and Opus. After adding tracks, reopen the player and look under **Songs**. New tracks do not automatically join a saved queue. If you see **Empty**, check the folder and file format.

## Playback controls

| Button | Action |
| --- | --- |
| A | Play or pause. Confirm a selection in a list |
| B | Open the library or go back one level |
| D-pad left / right | Seek back or forward five seconds. Hold to accelerate |
| D-pad up / down | Browse the queue. Press A to play or B to close |
| L1 / R1 | Previous or next track |
| L2 / R2 | Previous or next album in the queue |
| X | Toggle favorite. In a track list, append to the queue. In the queue, remove a track other than the current one |
| Y | Cycle through eight themes |
| SELECT | Cycle through in order, repeat all, repeat one and shuffle |
| START | Open settings. Choose **Exit** to quit |
| SELECT + START | Return to Apps |

**Settings** include silence skipping, crossfade (off or 1–5 seconds), ReplayGain volume correction, EQ, lyrics and resume. The player saves settings, queue, favorites and playback position locally.

**Artwork and lyrics** can travel with your music. Embed artwork or put `cover.jpg` or `folder.png` in the album folder. Put `Track.lrc` beside `Track.flac` for timed lyrics. Use paths relative to the playlist file in M3U or M3U8 playlists. The player can also split an album into tracks using an external CUE sheet.
