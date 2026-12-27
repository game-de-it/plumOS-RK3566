    # Both markers belong to this launch. Do not use a log line or the
    # existence of the shm file (created before ftruncate) as a barrier.
    # Serialize the ARMHF core's initial 2D worker handoff. The GLES
    # runner keeps its own affinity. Restore every core thread at first flip.
    affinity=$("$BB" awk '/^Cpus_allowed:/ {print $2}' /proc/self/status)
    set --
    case "$affinity" in
        ''|*[!0-9a-fA-F]*) affinity="" ;;
        *)
            mask=$((0x$affinity))
            if [ "$mask" -gt 0 ] && "$BB" taskset -p "$$" >/dev/null 2>&1; then
                set -- "$BB" taskset "$(printf %x "$((mask & -mask))")"
            else
                affinity=""
            fi
            ;;
    esac
    drastic_attempt=0
    while :; do
        drastic_attempt=$((drastic_attempt + 1))
        export PLUMOS_DRASTIC_READY="$drastic_scratch/ready.$drastic_attempt"
        export PLUMOS_DRASTIC_PRESENTED="$drastic_scratch/presented.$drastic_attempt"
        "$BB" rm -f /dev/shm/NDS_SHM /tmp/NDS_SHM
        start_drastic_runner
        reason=runner-not-ready
        ticks=0
        while kill -0 "$runner_pid" 2>/dev/null && [ "$ticks" -lt 100 ]; do
            if [ -f "$PLUMOS_DRASTIC_READY" ]; then
                printf 'drastic_runner=result=ready attempt=%s pid=%s\n' "$drastic_attempt" "$runner_pid" >>"$log"
                start_drastic_core "$@"
                reason=no-first-frame
                break
            fi
            "$BB" usleep 50000
            ticks=$((ticks + 1))
        done

        if [ -n "$drastic_pid" ]; then
            ticks=0
            while [ ! -f "$PLUMOS_DRASTIC_PRESENTED" ] && [ "$ticks" -lt 200 ]; do
                kill -0 "$drastic_pid" 2>/dev/null || break
                kill -0 "$runner_pid" 2>/dev/null || break
                "$BB" usleep 50000
                ticks=$((ticks + 1))
            done
            # Never restart a running game or replay a user exit.
            if [ -f "$PLUMOS_DRASTIC_PRESENTED" ] || ! kill -0 "$drastic_pid" 2>/dev/null; then
                if [ -f "$PLUMOS_DRASTIC_PRESENTED" ]; then
                    if [ -n "$affinity" ]; then
                        "$BB" taskset -ap "$affinity" "$drastic_pid" >>"$log" 2>&1 ||
                            printf 'drastic_affinity=restore-failed\n' >>"$log"
                    fi
                    printf 'drastic_presented=1 attempt=%s\n' "$drastic_attempt" >>"$log"
                fi
                rc=0
                wait "$drastic_pid" || rc=$?
                drastic_pid=""
                break
            fi
        fi

        printf 'drastic_startup=%s attempt=%s\n' "$reason" "$drastic_attempt" >>"$log"
        stop_drastic_child "$drastic_pid"
        drastic_pid=""
        stop_drastic_child "$runner_pid"
        runner_pid=""
        if [ "$drastic_attempt" -ge 2 ]; then
            printf 'stage=S62_RUNTIME result=failed emulator=drastic reason=%s\n' "$reason" >>"$route_log"
            rc=1
            break
        fi
    done
