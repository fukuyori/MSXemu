"""Time one isolated, already initialized MSX workload. MIT 2026 fukuyori."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import threading
import time


def _parse_report(data, frames, detail, elapsed_ns):
    rows = data.splitlines()
    if len(rows) != (frames if detail else 0) + 1:
        raise ValueError("incomplete timing report")
    marker, hz, depth = rows.pop().split()
    hz = int(hz)
    if marker != b"PT-END" or int(depth) != 0 or hz <= 0:
        raise ValueError("invalid timing footer or nonempty stack")
    if not detail:
        return {}
    starts, durations, budgets = [], [], []
    for i, row in enumerate(rows):
        start, end, cycles = map(int, row.split())
        if (i and start < starts[-1] + durations[-1]) or end <= start:
            raise ValueError(f"wall clock failed to advance at frame {i + 1}")
        if cycles <= 0:
            raise ValueError(f"invalid frame budget at frame {i + 1}")
        starts.append(start)
        durations.append(end - start)
        budgets.append(cycles * 1_000_000 / hz)
    # The monotonic interval includes both pipe transfers. A large discrepancy
    # calls for another run even when the cause is scheduling, not a clock step.
    wall_us = starts[-1] + durations[-1] - starts[0]
    if abs(wall_us * 1000 - elapsed_ns) > max(5_000_000, elapsed_ns * 0.01):
        raise ValueError("wall clock and monotonic interval disagree")
    return dict(frame_us=durations, budget_us=budgets, wall_us=wall_us)


def _exchange(proc, expected):
    start = time.perf_counter_ns()
    proc.stdin.write(b"GO\n")
    proc.stdin.flush()
    reply = proc.stdout.readline()
    elapsed = time.perf_counter_ns() - start
    if reply.strip() != expected:
        raise ValueError(f"expected {expected!r}, got {reply[:200]!r}")
    return elapsed


def _run(command, root, timeout):
    with subprocess.Popen(command, cwd=root, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        # Keep blocking pipe reads on the measuring thread. The watchdog
        # also covers failed handshakes before and after the timed region.
        watchdog = threading.Timer(timeout, proc.kill)
        watchdog.start()
        try:
            ready = proc.stdout.readline()
            if ready.strip() != b"PT-READY":
                raise ValueError(f"workload did not start: {ready[:200]!r}")
            empty = _exchange(proc, b"PT-EMPTY")
            elapsed = _exchange(proc, b"PT-DONE")
            report = proc.stdout.read()
            if proc.wait() != 0:
                raise ValueError(f"Sigma failed: {report[:300]!r}")
            return empty, elapsed, report
        finally:
            watchdog.cancel()
            watchdog.join()
            if proc.poll() is None:
                proc.kill()


def measure(root, sigma, setup, warmup=120, frames=600, detail=False):
    """Run setup with PERF-FRAME ( -- ) in scope. Use separate calls for detail."""
    if type(warmup) is not int or warmup < 0 or type(frames) is not int or frames < 1:
        raise ValueError("expected nonnegative warmup and positive frame count")
    root = Path(root).resolve()
    build = root / "build"
    build.mkdir(exist_ok=True)
    driver = Path(__file__).with_name("perf-timing.fs").read_text(encoding="utf-8")
    source = (f"{setup}\nDECIMAL\n{warmup} CONSTANT PT-WARMUP\n"
              f"{frames} CONSTANT PT-FRAMES\n{int(bool(detail))} CONSTANT PT-DETAIL\n"
              f"{driver}").encode("utf-8")
    with tempfile.TemporaryDirectory(dir=build, prefix="perf-") as tmp:
        script = Path(tmp) / "measure.fs"
        script.write_bytes(source)
        arg = script.relative_to(root).as_posix()
        empty, elapsed, report = _run([sigma, arg], root, 60 + (warmup + frames) / 10)
    return dict(command=[Path(sigma).name, arg],
                script_sha256=hashlib.sha256(source).hexdigest(),
                warmup=warmup, frames=frames, detail=detail,
                empty_ns=empty, elapsed_ns=elapsed,
                **_parse_report(report, frames, detail, elapsed))
