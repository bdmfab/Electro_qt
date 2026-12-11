"""Optional timing: start the program with ELECTRO_PROFILE=1 (e.g. `ELECTRO_PROFILE=1 python run_electro.py`) and every
decorated step that takes over 20 ms prints its time to the terminal. For finding what is slow on a big job."""
import functools
import os
import sys
import time

ON = bool(os.environ.get("ELECTRO_PROFILE"))


def timed(name):
    def deco(f):
        if not ON:
            return f

        @functools.wraps(f)
        def w(*a, **k):
            t = time.perf_counter()
            try:
                return f(*a, **k)
            finally:
                dt = (time.perf_counter() - t) * 1000
                if dt >= 20:
                    print(f"[profile] {name}: {dt:.0f} ms", file=sys.stderr, flush=True)
        return w
    return deco
