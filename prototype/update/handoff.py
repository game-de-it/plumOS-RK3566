# Signed 0.2.3 compatibility entry point. Runs before the normal FE can mark
# the machine ready. No service, bootloader, key or permanent wrapper change.
def handoff():
    controller = PLUMOS_ROOT / 'bin/plumos-controller-ui'
    bundle = PLUMOS_ROOT / 'share/update/next-runtime.tar.gz'
    with update_lock():
        journal = json.loads(JOURNAL_FILE.read_text())
        if (journal['status'] != 'pending_health' or not RUNTIME_PENDING.exists()
                or journal['previous_version'] != '0.2.3' or journal['version'] != '0.2.4'):
            raise UpdateError('unexpected transition state')
        show_progress('update_verify')
        try:
            # Move within ext4. On interruption apply-pending removes staging.
            STAGING_ROOT.mkdir(parents=True, exist_ok=True)
            inner = STAGING_ROOT / 'signed.tar.gz'
            os.replace(bundle, inner)
            # Restore original FE before staging the real delta, so its own
            # journal always rolls back to the unmodified previous runtime.
            rollback_runtime('release transition files', handoff=True)
            if sha256_file(inner) != '@DIGEST@':
                raise UpdateError('runtime digest mismatch')
            manifest, _, _ = load_package(inner)
            current_compatibility(manifest)
            if (manifest['version'], manifest['source_version']) != ('0.2.4', '0.2.3'):
                raise UpdateError('wrong runtime versions')
            apply_runtime(inner, manifest)
        except Exception as error:
            recover_prior_runtime()
            record_failure(str(error))
            show_progress('update_error')
            print('runtime update failed:', error, file=sys.stderr, flush=True)
        finally:
            close_display()
        remove_path(STAGING_ROOT)
    os.execv(controller, [str(controller), *sys.argv[1:]])


if __name__ == '__main__':
    handoff()
