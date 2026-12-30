#!/usr/bin/env python3
"""FluidFullSpeedSimulation (FFSS) module for Pyramid Sort Wave (#211).

Responsibility (RFP):
- Deterministic shuffled input generation (280 bars by default)
- State transitions & operation counts for sorting algorithms (standard shared replays)
- Clean bounded stop (status="capped") for Bogo Sort
- Emit `pyramid-sort-wave/v1` JSON/JSONL checkpoint records
No frame timing, plotting, or HTML/Canvas rendering lives here.
"""

from __future__ import annotations

import argparse
import bisect
import heapq
import json
import random
from dataclasses import asdict, dataclass
from typing import Callable

SCHEMA = "pyramid-sort-wave/v1"


@dataclass
class SortTrace:
    schema: str
    algorithm: str
    bar_count: int
    seed: int
    status: str  # "sorted" or "capped"
    operations: int
    step_cap: int | None
    checkpoints: list[dict[str, object]]


def make_shuffled(n: int = 280, seed: int = 42) -> list[int]:
    arr = list(range(n))
    random.Random(seed).shuffle(arr)
    return arr


def _is_sorted(arr: list[int]) -> bool:
    return all(arr[i] <= arr[i + 1] for i in range(len(arr) - 1))


def _sample_due(cps: list[dict[str, object]], op: int, every: int) -> bool:
    if type(every) is not int or every < 1:
        raise ValueError("checkpoint_every must be a positive integer")
    # Some algorithms reach a valid snapshot only after a swap or a block
    # of writes. A crossed interval still warrants one real snapshot.
    return not cps or op // every > int(cps[-1]["op"]) // every


def _record(cps: list[dict[str, object]], op: int, arr: list[int], every: int) -> None:
    if _sample_due(cps, op, every):
        cps.append({"op": op, "order": arr.copy()})


def _record_merge(
    cps: list[dict[str, object]], op: int, every: int,
    a: list[int], k: int, end: int, left: list[int], i: int, right: list[int], j: int,
) -> None:
    if _sample_due(cps, op, every):
        # The overwritten tail is not a full order; the unconsumed values
        # are still in the two source runs.
        cps.append({"op": op, "order": a[:k] + left[i:] + right[j:] + a[end:]})


def selection_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)
    for i in range(n):
        min_idx = i
        for j in range(i + 1, n):
            ops += 1
            if a[j] < a[min_idx]:
                min_idx = j
        if min_idx != i:
            a[i], a[min_idx] = a[min_idx], a[i]
            ops += 1
            _record(cps, ops, a, checkpoint_every)
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def pancake_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)

    def flip(k: int) -> None:
        nonlocal ops
        left, right = 0, k
        while left < right:
            a[left], a[right] = a[right], a[left]
            left += 1
            right -= 1
            ops += 1

    for size in range(n, 1, -1):
        max_idx = 0
        for i in range(1, size):
            ops += 1
            if a[i] > a[max_idx]:
                max_idx = i
        if max_idx != size - 1:
            if max_idx > 0:
                flip(max_idx)
                _record(cps, ops, a, checkpoint_every)
            flip(size - 1)
            _record(cps, ops, a, checkpoint_every)
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def odd_even_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)
    sorted_flag = False
    while not sorted_flag:
        sorted_flag = True
        for phase in (1, 0):
            for i in range(phase, n - 1, 2):
                ops += 1
                if a[i] > a[i + 1]:
                    a[i], a[i + 1] = a[i + 1], a[i]
                    ops += 1
                    sorted_flag = False
                    _record(cps, ops, a, checkpoint_every)
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def comb_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    gap = n
    sorted_flag = False
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)
    while not sorted_flag:
        gap = int(gap / 1.3)
        if gap <= 1:
            gap = 1
            sorted_flag = True
        i = 0
        while i + gap < n:
            ops += 1
            if a[i] > a[i + gap]:
                a[i], a[i + gap] = a[i + gap], a[i]
                ops += 1
                sorted_flag = False
                _record(cps, ops, a, checkpoint_every)
            i += 1
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def merge_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)

    def sort_range(lo: int, hi: int) -> None:
        nonlocal ops
        if hi - lo <= 1:
            return
        mid = (lo + hi) // 2
        sort_range(lo, mid)
        sort_range(mid, hi)
        left, right = a[lo:mid], a[mid:hi]
        i = j = 0
        k = lo
        while i < len(left) and j < len(right):
            ops += 1
            if left[i] <= right[j]:
                a[k] = left[i]
                i += 1
            else:
                a[k] = right[j]
                j += 1
            k += 1
            ops += 1
            _record_merge(cps, ops, checkpoint_every, a, k, hi, left, i, right, j)
        while i < len(left):
            a[k] = left[i]
            i += 1
            k += 1
            ops += 1
        while j < len(right):
            a[k] = right[j]
            j += 1
            k += 1
            ops += 1

    sort_range(0, len(a))
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def _insertion_range(a, lo, hi, cps, ops, every, gap=1):
    """Insertion on [lo,hi), also used by Tim, PDQ and gapped Shell passes."""
    for i in range(lo + gap, hi):
        key, j = a[i], i - gap
        while j >= lo:
            ops += 1
            if a[j] <= key:
                break
            a[j + gap] = a[j]
            j -= gap
            ops += 1
        a[j + gap] = key
        _record(cps, ops, a, every)
    return ops


def _finish(a, ops, cps):
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def insertion_sort(arr, checkpoint_every=1000):
    a, cps = arr.copy(), []
    _record(cps, 0, a, checkpoint_every)
    ops = _insertion_range(a, 0, len(a), cps, 0, checkpoint_every)
    return _finish(a, ops, cps)


def shell_sort(arr, checkpoint_every=1000):
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    gap = len(a) // 2
    while gap:
        ops = _insertion_range(a, 0, len(a), cps, ops, checkpoint_every, gap)
        gap //= 2
    return _finish(a, ops, cps)


def bubble_sort(arr, checkpoint_every=1000):
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    for end in range(len(a) - 1, 0, -1):
        changed = False
        for i in range(end):
            ops += 1
            if a[i] > a[i + 1]:
                a[i], a[i + 1] = a[i + 1], a[i]
                ops += 1
                changed = True
                _record(cps, ops, a, checkpoint_every)
        if not changed:
            break
    return _finish(a, ops, cps)


def cocktail_sort(arr, checkpoint_every=1000):
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    lo, hi = 0, len(a) - 1
    while lo < hi:
        changed = False
        for i in range(lo, hi):
            ops += 1
            if a[i] > a[i + 1]:
                a[i], a[i + 1] = a[i + 1], a[i]
                ops += 1
                changed = True
                _record(cps, ops, a, checkpoint_every)
        hi -= 1
        if not changed:
            break
        changed = False
        for i in range(hi, lo, -1):
            ops += 1
            if a[i - 1] > a[i]:
                a[i - 1], a[i] = a[i], a[i - 1]
                ops += 1
                changed = True
                _record(cps, ops, a, checkpoint_every)
        lo += 1
        if not changed:
            break
    return _finish(a, ops, cps)


def gnome_sort(arr, checkpoint_every=1000):
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    i = 1
    while i < len(a):
        if i == 0:
            i = 1
            continue
        ops += 1
        if a[i - 1] <= a[i]:
            i += 1
        else:
            a[i - 1], a[i] = a[i], a[i - 1]
            ops += 1
            i -= 1
            _record(cps, ops, a, checkpoint_every)
    return _finish(a, ops, cps)


def heap_sort(arr, checkpoint_every=1000):
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)

    def sift(root, end):
        nonlocal ops
        while (child := 2 * root + 1) < end:
            if child + 1 < end:
                ops += 1
                if a[child] < a[child + 1]:
                    child += 1
            ops += 1
            if a[root] >= a[child]:
                return
            a[root], a[child] = a[child], a[root]
            ops += 1
            _record(cps, ops, a, checkpoint_every)
            root = child

    for root in range(len(a) // 2 - 1, -1, -1):
        sift(root, len(a))
    for end in range(len(a) - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        ops += 1
        _record(cps, ops, a, checkpoint_every)
        sift(0, end)
    return _finish(a, ops, cps)


def quick_sort(arr, checkpoint_every=1000):
    """Iterative Lomuto partition (last element pivot), distinct from PDQ's hybrid."""
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    pending = [(0, len(a) - 1)]
    while pending:
        lo, hi = pending.pop()
        if lo >= hi:
            continue
        pivot, i = a[hi], lo
        for j in range(lo, hi):
            ops += 1
            if a[j] <= pivot:
                if i != j:
                    a[i], a[j] = a[j], a[i]
                    ops += 1
                    _record(cps, ops, a, checkpoint_every)
                i += 1
        if i != hi:
            a[i], a[hi] = a[hi], a[i]
            ops += 1
            _record(cps, ops, a, checkpoint_every)
        pending.extend(((i + 1, hi), (lo, i - 1)))
    return _finish(a, ops, cps)


def _integer_bounds(arr):
    if any(not isinstance(v, int) or isinstance(v, bool) for v in arr):
        raise ValueError("counting and radix sort require integers")
    return (min(arr), max(arr)) if arr else (0, 0)


def _bucket_pass(a, key, count, cps, ops, every):
    """Stable distribution, then gather; snapshots retain all unconsumed input."""
    buckets = [None] * count
    for i, value in enumerate(a):
        k = key(value)
        if buckets[k] is None:
            buckets[k] = []
        buckets[k].append(value)
        ops += 1
        if _sample_due(cps, ops, every):
            partial = [v for bucket in buckets if bucket for v in bucket]
            cps.append({"op": ops, "order": partial + a[i + 1:]})
    ordered = [v for bucket in buckets if bucket for v in bucket]
    ops += len(ordered)
    _record(cps, ops, ordered, every)
    return ordered, ops


def counting_sort(arr, checkpoint_every=1000):
    """Stable direct-index counting buckets, with an explicit bounded value range."""
    a, cps = arr.copy(), []
    _record(cps, 0, a, checkpoint_every)
    low, high = _integer_bounds(a)
    span = high - low + 1
    if span > 65_536:
        raise ValueError("counting sort range exceeds 65536 values")
    a, ops = _bucket_pass(a, lambda value: value - low, span, cps, 0, checkpoint_every)
    return _finish(a, ops, cps)


def radix_sort(arr, checkpoint_every=1000):
    """Stable LSD base-10 buckets; offset exactly handles negative integers."""
    a, cps, ops = arr.copy(), [], 0
    _record(cps, 0, a, checkpoint_every)
    low, high = _integer_bounds(a)
    place = 1
    while high - low >= place:
        a, ops = _bucket_pass(a, lambda value: ((value - low) // place) % 10, 10,
                              cps, ops, checkpoint_every)
        place *= 10
    return _finish(a, ops, cps)


def tim_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    ops = 0
    min_run = 32
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)

    for start in range(0, n, min_run):
        end = min(start + min_run, n)
        ops = _insertion_range(a, start, end, cps, ops, checkpoint_every)

    size = min_run
    while size < n:
        for left in range(0, n, 2 * size):
            mid = min(n, left + size)
            right = min(n, left + 2 * size)
            if mid < right:
                l_part, r_part = a[left:mid], a[mid:right]
                i = j = 0
                k = left
                while i < len(l_part) and j < len(r_part):
                    ops += 1
                    if l_part[i] <= r_part[j]:
                        a[k] = l_part[i]
                        i += 1
                    else:
                        a[k] = r_part[j]
                        j += 1
                    k += 1
                    ops += 1
                    _record_merge(cps, ops, checkpoint_every, a, k, right, l_part, i, r_part, j)
                while i < len(l_part):
                    a[k] = l_part[i]
                    i += 1
                    k += 1
                    ops += 1
                while j < len(r_part):
                    a[k] = r_part[j]
                    j += 1
                    k += 1
                    ops += 1
        size *= 2

    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def patience_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)
    piles: list[list[int]] = []
    tops: list[int] = []
    for x in a:
        idx = bisect.bisect_left(tops, x)
        ops += 1
        if idx == len(piles):
            piles.append([x])
            tops.append(x)
        else:
            piles[idx].append(x)
            tops[idx] = x
    heap: list[tuple[int, int]] = [(p[-1], i) for i, p in enumerate(piles)]
    heapq.heapify(heap)
    out: list[int] = []
    while heap:
        val, p_idx = heapq.heappop(heap)
        piles[p_idx].pop()
        out.append(val)
        ops += 1
        if piles[p_idx]:
            heapq.heappush(heap, (piles[p_idx][-1], p_idx))
        if _sample_due(cps, ops, checkpoint_every):
            # The unplaced values are in the piles, not in the old input tail.
            cps.append({"op": ops, "order": out + [x for pile in piles for x in pile]})
    cps.append({"op": ops, "order": out.copy()})
    return ops, "sorted", cps


def pdq_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)

    def qsort(lo: int, hi: int) -> None:
        nonlocal ops
        while lo < hi:
            if hi - lo < 24:
                ops = _insertion_range(a, lo, hi + 1, cps, ops, checkpoint_every)
                return
            mid = (lo + hi) // 2
            if a[mid] < a[lo]:
                a[lo], a[mid] = a[mid], a[lo]
            if a[hi] < a[lo]:
                a[lo], a[hi] = a[hi], a[lo]
            if a[hi] < a[mid]:
                a[mid], a[hi] = a[hi], a[mid]
            pivot = a[mid]
            i, j = lo, hi
            while i <= j:
                while a[i] < pivot:
                    i += 1
                    ops += 1
                while a[j] > pivot:
                    j -= 1
                    ops += 1
                if i <= j:
                    a[i], a[j] = a[j], a[i]
                    ops += 1
                    _record(cps, ops, a, checkpoint_every)
                    i += 1
                    j -= 1
            if j - lo < hi - i:
                qsort(lo, j)
                lo = i
            else:
                qsort(i, hi)
                hi = j

    qsort(0, len(a) - 1)
    cps.append({"op": ops, "order": a.copy()})
    return ops, "sorted", cps


def bogo_sort(
    arr: list[int], checkpoint_every: int = 250, step_cap: int = 1000, seed: int = 42
) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    rng = random.Random(seed + 999)
    ops = 0
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)
    while not _is_sorted(a) and ops < step_cap:
        rng.shuffle(a)
        ops += 1
        _record(cps, ops, a, checkpoint_every)
    status = "sorted" if _is_sorted(a) else "capped"
    cps.append({"op": ops, "order": a.copy()})
    return ops, status, cps


ALGORITHMS: dict[str, Callable[..., tuple[int, str, list[dict[str, object]]]]] = {
    "pancake_sort": pancake_sort,
    "tim_sort": tim_sort,
    "odd_even_sort": odd_even_sort,
    "merge_sort": merge_sort,
    "patience_sort": patience_sort,
    "comb_sort": comb_sort,
    "pdq_sort": pdq_sort,
    "selection_sort": selection_sort,
    "bogo_sort": bogo_sort,
    "bubble_sort": bubble_sort,
    "insertion_sort": insertion_sort,
    "heap_sort": heap_sort,
    "quick_sort": quick_sort,
    "shell_sort": shell_sort,
    "counting_sort": counting_sort,
    "radix_sort": radix_sort,
    "cocktail_sort": cocktail_sort,
    "gnome_sort": gnome_sort,
}


def run_experiment(n: int = 280, seed: int = 42, bogo_cap: int = 1000, *,
                   checkpoint_every: int | None = None) -> list[SortTrace]:
    if type(n) is not int or n < 0 or type(bogo_cap) is not int or bogo_cap < 0:
        raise ValueError("n and bogo_cap must be non-negative integers")
    if checkpoint_every is not None and (type(checkpoint_every) is not int or checkpoint_every < 1):
        raise ValueError("checkpoint_every must be a positive integer")
    base = make_shuffled(n=n, seed=seed)
    traces: list[SortTrace] = []
    for name, fn in ALGORITHMS.items():
        if name == "bogo_sort":
            ops, status, cps = fn(base, checkpoint_every=checkpoint_every or 250, step_cap=bogo_cap, seed=seed)
            cap: int | None = bogo_cap
        else:
            # Short or linear passes need closer real snapshots by default.
            every = checkpoint_every or max(1, n // 2 if name in ("patience_sort", "counting_sort", "radix_sort") else n * 4)
            ops, status, cps = fn(base, checkpoint_every=every)
            cap = None
        traces.append(
            SortTrace(
                schema=SCHEMA,
                algorithm=name,
                bar_count=n,
                seed=seed,
                status=status,
                operations=ops,
                step_cap=cap,
                checkpoints=cps,
            )
        )
    return traces


def main() -> None:
    p = argparse.ArgumentParser(description="FFSS Pyramid Sort Wave simulation emitter")
    p.add_argument("--bars", type=int, default=280)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--bogo-cap", type=int, default=1000)
    p.add_argument("--checkpoint-every", type=int, help="Sample this many operations apart")
    p.add_argument("--out", help="Write JSONL output to file path")
    args = p.parse_args()

    traces = run_experiment(n=args.bars, seed=args.seed, bogo_cap=args.bogo_cap, checkpoint_every=args.checkpoint_every)
    lines = [json.dumps(asdict(t), ensure_ascii=False) for t in traces]
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
