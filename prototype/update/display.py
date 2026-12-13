# Loaded by the updater before any runtime files are replaced.
_display = None
_display_last = None


def close_display():
    global _display
    if _display is None:
        return
    try:
        _display.stdin.close()
        _display.wait(timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        _display.kill()
        _display.wait()
    _display = None


def show_progress(stage, done=0, total=0):
    global _display, _display_last
    if os.environ.get('PLUMOS_UPDATE_PROGRESS', '1') == '0':
        return
    percent = min(100, done * 100 // total) if total else -1
    if (stage, percent) == _display_last:
        return
    if not _display_last or stage != _display_last[0]:
        print('progress', stage, 'uptime', time.monotonic(), file=sys.stderr, flush=True)
    _display_last = (stage, percent)
    try:
        if _display is None:
            import atexit
            _display = subprocess.Popen([str(PLUMOS_ROOT/'bin/plumos-update-display')],
                                        stdin=subprocess.PIPE, bufsize=0)
            atexit.register(close_display)
            os.set_blocking(_display.stdin.fileno(), False)
        _display.stdin.write(f'{stage} {percent}\n'.encode('ascii'))
        if stage == 'update_error':
            time.sleep(4)
    except OSError as exc:
        print('update display unavailable:', exc, file=sys.stderr, flush=True)
        close_display()
