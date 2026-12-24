"""Stage the measured audio reserve in a disposable RK3566 runtime tree."""
from pathlib import Path
import hashlib,sys
root = Path(sys.argv[1])
launcher = 'bin/plumos-retroarch-launch'
target = root / launcher
s = target.read_text()

def before(marker, addition):
    global s
    if s.count(marker) != 1:
        raise SystemExit('Review Yabanjin launch point: '+marker)
    s = s.replace(marker, addition+marker)

# Older runtime trees have a private Flycast implementation. Newer ones
# already source the shared helper and restore it on all exit paths.
if '# Yabanjin SH-2 audio reserve' not in s:
    if 'plumos_dmc_apply 780000000' not in s:
        before('cleanup() {\n    restore_flycast_dmc', '. "$PLUMOS_ROOT/share/runtime/dmc-floor.sh"\n')
        before('    restore_flycast_dmc || echo', '    plumos_dmc_restore || echo "RetroArch: memory clock restore failed" >&2\n')
    before('    flycast2021|flycast2021_malisx2)\n', '''    yabanjin)
        # Yabanjin SH-2 audio reserve
        plumos_dmc_apply 1056000000 || echo 'RetroArch: Yabanjin memory clock floor unavailable' >&2
        ;;
''')
    before('if [ "$core_id" = flycast2021 ]; then\n', '''if [ "$core_id" = yabanjin ]; then
    # RetroArch can save append settings into the main config on exit.
    if [ -z "$session_config" ]; then
        session_config=$($BB mktemp "${config%/*}/.yabanjin-session.cfg.XXXXXX")
        $BB cp "$config" "$session_config"
        config=$session_config
    fi
    printf '%s\\n' 'audio_latency = "320"' >>"$append_config"
fi
''')
    index = root / 'components/retroarch/checksums.sha256'
    hashes = {name: digest for digest, name in (line.split('  ', 1) for line in index.read_text().splitlines())}
    target.write_text(s)
    hashes[launcher] = hashlib.sha256(target.read_bytes()).hexdigest()
    index.write_text(''.join(f'{v}  {k}\n' for k, v in hashes.items()))
