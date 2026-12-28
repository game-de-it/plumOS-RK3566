# RG353M Online Update — 2026-12-28

Tested a new frontend and online helper on the existing SD1 (Base OS 0.2.4).
The public 0.2.6 image does not contain this menu. Backed up the frontend
and all seven files affected by the public 0.2.7 runtime delta. Restored
those seven paths to verified 0.2.6 contents before testing.

## Device results

- Operated the real frontend through input events and checked its display.
  START → System Settings showed System Update and Online Update separately.
- Online Update showed 0.2.6 → 0.2.7 (2.2 MiB) with Back selected.
  Cancelled with B. No download directory or pending request appeared.
- Reopened and chose Download and restart. The device downloaded the public
  runtime from GitHub and used the installed update key. The standard request
  referenced the separate updates/.online/runtime.tar.gz file. SHA-256
  matched the published package before and after restart.
  `73346bc7c46b3217474ac6ab4f097c523f36f502da7efd7b6038429b67dd2307`
- Automatic reboot completed. The boot ID changed, runtime reported
  0.2.7 and runtime_healthy, and Base OS stayed at 0.2.4. All seven paths
  matched the release. All 32 sampled save, state and configuration files
  retained their original hashes.
- Restored the newer local DraStic changes and verified the seven original
  hashes. Left the new frontend and online helper installed. The next check
  showed Up to date (0.2.7) without an install action. Returned to the frontend.
  The standard SD scan listed four existing archives and excluded the online
  download. No second installation was performed.

## Build and failure tests

Built the AArch64 frontend in Docker. Exercised signed request, pending
application, rollback without health confirmation and successful health
confirmation in the extracted runtime. Run
`python3 -B prototype/update/test-online.py` for release selection, download
integrity, separation from manual packages, rejection and disk-space tests.
