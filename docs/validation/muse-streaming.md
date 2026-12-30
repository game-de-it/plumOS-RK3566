# Muse spoken replies on RG-ARC-S

The common Muse build uses one streaming MP3 player for replies. The avatar view waits for the normal pose to reach the display before passing speech to the decoder. In-game hints use a screenshot preview and have their own voice switch. Saved media playback is separate.

## Device check

Run one Japanese conversation from Apps, select a suggested response, request a gameplay tip from the ROM list, preview the current time and leave the desk clock open for one five-minute interval. Compare the display acknowledgement, ALSA playback state and stream completion in each case.

| Live request | Speech request to ALSA running | Display to ALSA running | Speech request to end of reception | PCM recoveries |
| --- | ---: | ---: | ---: | ---: |
| Avatar starts the conversation | 1.08 s | 32 ms | 2.25 s | 0 |
| Suggested reply | 0.97 s | 43 ms | 2.46 s | 0 |
| NES gameplay tip from the ROM list | 0.96 s | 45 ms | 4.51 s | 0 |
| Desk time preview | 0.90 s | 43 ms | 1.46 s | 0 |
| Automatic desk remark | 1.42 s | 44 ms | 3.84 s | 0 |

Each row represents one run. Timing begins after reply generation. ALSA state was sampled roughly every 10 ms and does not measure acoustic latency. Playback began before reception finished in every case. The ROM tip used fallback suggestions. Both chat turns received four generated choices.

The in-game ON/OFF and cancellation checks used synthetic silent MP3 on the device. No new screenshot or microphone recording was sent. Mocked microphone input exercised the common reply path. Desk preferences were restored to remarks off, hourly off, 08:00–22:00. The installed bundle passed checksum verification.

## Regression checks

- Run the Muse package build with the pinned SDK. The ARM64 build passed 71 app tests and two localization tests, including a decoder test that withholds the end of the stream until PCM output starts.
- Run `bash prototype/muse/test_fe_consult.sh <prepared-source>/src/frontend` after applying the frontend patches. Check ROM selection, Apps, registration and removal. The pre-registration build failed the visibility assertion. The current patched source passed.
