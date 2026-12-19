#!/usr/bin/env python3
"""FluidFullSpeedSimulation (FFSS) module for Pyramid Sort Wave (#211).

Responsibility (RFP):
- Deterministic shuffled input generation (280 bars by default)
- State transitions & operation counts for 9 sorting algorithms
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


def tim_sort(arr: list[int], checkpoint_every: int = 1000) -> tuple[int, str, list[dict[str, object]]]:
    a = arr.copy()
    n = len(a)
    ops = 0
    min_run = 32
    cps: list[dict[str, object]] = []
    _record(cps, ops, a, checkpoint_every)

    for start in range(0, n, min_run):
        end = min(start + min_run, n)
        for i in range(start + 1, end):
            key = a[i]
            j = i - 1
            while j >= start:
                ops += 1
                if a[j] > key:
                    a[j + 1] = a[j]
                    j -= 1
                    ops += 1
                else:
                    break
            a[j + 1] = key
            _record(cps, ops, a, checkpoint_every)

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

    def insertion(lo: int, hi: int) -> None:
        nonlocal ops
        for i in range(lo + 1, hi + 1):
            key = a[i]
            j = i - 1
            while j >= lo:
                ops += 1
                if a[j] > key:
                    a[j + 1] = a[j]
                    j -= 1
                    ops += 1
                else:
                    break
            a[j + 1] = key
            _record(cps, ops, a, checkpoint_every)

    def qsort(lo: int, hi: int) -> None:
        nonlocal ops
        while lo < hi:
            if hi - lo < 24:
                insertion(lo, hi)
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
}


def run_experiment(n: int = 280, seed: int = 42, bogo_cap: int = 1000) -> list[SortTrace]:
    base = make_shuffled(n=n, seed=seed)
    traces: list[SortTrace] = []
    for name, fn in ALGORITHMS.items():
        if name == "bogo_sort":
            ops, status, cps = fn(base, checkpoint_every=250, step_cap=bogo_cap, seed=seed)
            cap: int | None = bogo_cap
        else:
            # Patience places one value per operation during its output phase.
            # Its entire run is 2*n operations, so use a smaller interval.
            every = max(1, n // 2 if name == "patience_sort" else n * 4)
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
    p.add_argument("--out", help="Write JSONL output to file path")
    args = p.parse_args()

    traces = run_experiment(n=args.bars, seed=args.seed, bogo_cap=args.bogo_cap)
    lines = [json.dumps(asdict(t), ensure_ascii=False) for t in traces]
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    else:
        print("\n".join(lines))


if __name__ == "__main__":
    main()
