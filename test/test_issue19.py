# SPDX-License-Identifier: MPL-2.0

import os
import subprocess
import sys
import threading

import meteorjson


def test_deep_loads_with_small_stack():
    if sys.platform != "linux":
        return

    if os.environ.get("METEORJSON_ISSUE19_SUBPROCESS") != "1":
        # A regression here is a native crash: the C parser overflowing
        # its stack segfaults instead of raising. Run the real check in
        # a subprocess so it fails this test instead of killing the
        # whole suite (as the ulimit variant did).
        env = dict(os.environ, METEORJSON_ISSUE19_SUBPROCESS="1")
        result = subprocess.run(
            [sys.executable, __file__],
            check=False,
            capture_output=True,
            env=env,
        )
        assert result.returncode == 0, (result.returncode, result.stderr)
        return

    # meteorjson is imported up front on the main thread with the full
    # stack; each worker thread below exercises only the parser recursion
    # from trailofbits/meteorjson#19. Capping the whole interpreter with
    # `ulimit -s 96` is no longer viable: CPython 3.14.11/3.15.3 reserve a
    # 64 KiB margin below the stack pointer for the import lock
    # (gh-159652), so the interpreter itself no longer fits (boo#1295761).
    # Some platforms refuse a 64 KiB thread stack outright (ppc64le and
    # aarch64 glibc need at least 128 KiB): use the smallest size
    # threading accepts.
    for candidate in (64 * 1024, 128 * 1024, 256 * 1024):
        try:
            threading.stack_size(candidate)
        except (ValueError, RuntimeError):
            continue
        break
    else:
        raise AssertionError(f"threading accepts no stack size up to {candidate}")
    try:
        for opening, closing in ((b"[", b"]"), (b'{"a":', b"}")):
            payload = opening * 1024 + b"0" + closing * 1024
            outcome = {}

            def target():
                try:
                    value = meteorjson.loads(payload)
                    for _ in range(1024):
                        value = value[0] if isinstance(value, list) else value["a"]
                    outcome["value"] = value
                except BaseException as exc:  # noqa: BLE001 - reported back to the main thread
                    outcome["error"] = exc

            thread = threading.Thread(target=target)
            thread.start()
            thread.join()
            assert "error" not in outcome, outcome.get("error")
            assert outcome.get("value") == 0
    finally:
        threading.stack_size(0)


if __name__ == "__main__":
    test_deep_loads_with_small_stack()
