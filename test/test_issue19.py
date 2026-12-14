# SPDX-License-Identifier: MPL-2.0

import sys
import threading

import meteorjson


def test_deep_loads_with_small_stack():
    if sys.platform != "linux":
        return

    # meteorjson is imported up front on the main thread with the full
    # stack; each worker thread below exercises only the parser recursion
    # from trailofbits/meteorjson#19. Capping the whole interpreter with
    # `ulimit -s 96` is no longer viable: CPython 3.14.11/3.15.3 reserve a
    # 64 KiB margin below the stack pointer for the import lock
    # (gh-159652), so the interpreter itself no longer fits (boo#1295761).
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

        threading.stack_size(64 * 1024)
        try:
            thread = threading.Thread(target=target)
            thread.start()
            thread.join()
        finally:
            threading.stack_size(0)
        assert "error" not in outcome, outcome.get("error")
        assert outcome.get("value") == 0


if __name__ == "__main__":
    test_deep_loads_with_small_stack()
