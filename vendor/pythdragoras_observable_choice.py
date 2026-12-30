"""Bounded bit decision index, strong Kleene predicates, next observations.

Not a reduced ordered BDD, probabilistic classifier or imputation oracle.
Core matching/index/probe operations use integers and no multiplication.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Prototype:
    name: str
    must: int = 0
    forbid: int = 0
    clauses: tuple = ()


class ObservableChoice:
    def __init__(self, prototypes, width, node_budget=4095, leaf_size=2):
        if type(width) is not int or not 1 <= width <= 1024 or node_budget < 1 or leaf_size < 1:
            raise ValueError('invalid index limits')
        self.width, self.universe = width, (1 << width)-1
        self.prototypes = tuple(prototypes)
        if len({p.name for p in self.prototypes}) != len(self.prototypes):
            raise ValueError('duplicate class names')
        for p in self.prototypes:
            for mask in (p.must, p.forbid, *p.clauses):
                self._mask(mask)
            if p.must & p.forbid or any(not (clause & ~p.forbid) for clause in p.clauses):
                raise ValueError('unsatisfiable prototype')
        self.nodes = 0
        def build(ids, used):
            self.nodes += 1
            if len(ids) <= leaf_size or self.nodes + 2 > node_budget:
                return (0, ids)
            best = None
            for b in range(width):
                bit = 1 << b
                if used & bit:
                    continue
                one = tuple(i for i in ids if not self.prototypes[i].forbid & bit)
                zero = tuple(i for i in ids if not self.prototypes[i].must & bit)
                # Don't-care prototypes survive both outcomes. Require progress.
                worst = max(len(one), len(zero))
                if worst >= len(ids):
                    continue
                key = (worst, len(one)+len(zero), b)
                if best is None or key < best[0]:
                    best = key, bit, zero, one
            if best is None:
                return (0, ids)
            _, bit, zero, one = best
            # Reserve the sibling root while constructing the first subtree.
            self.nodes += 1
            left = build(zero, used | bit)
            self.nodes -= 1
            return (bit, left, build(one, used | bit))
        self.root = build(tuple(range(len(self.prototypes))), 0)

    def _mask(self, value):
        if type(value) is not int or value < 0 or value & ~self.universe:
            raise ValueError('mask outside declared width')

    def evaluate(self, proto, active, observed):
        """Strong Kleene AND of required literals and positive OR clauses."""
        active &= observed
        if proto.must & observed & ~active or proto.forbid & active:
            return 'false'
        unknown = bool((proto.must | proto.forbid) & ~observed)
        for clause in proto.clauses:
            if clause & active:
                continue
            if not clause & ~observed:
                return 'false'
            unknown = True
        return 'unknown' if unknown else 'true'

    def query(self, active, observed, *, skip=0, costs=None, settle=False):
        """Compatible classes with their truth, and the next observation (see next_probe for the options)."""
        self._mask(active)
        self._mask(observed)
        active &= observed  # garbage in unobserved bits has no evidential value
        pending, ids, tests = [self.root], set(), 0
        while pending:
            node = pending.pop()
            bit = node[0]
            if not bit:
                ids.update(node[1])
                continue
            tests += 1
            if not observed & bit:
                pending.extend(node[1:])
            else:
                pending.append(node[2] if active & bit else node[1])
        survivors = [(i, self.evaluate(self.prototypes[i], active, observed)) for i in sorted(ids)]
        survivors = [(i, state) for i, state in survivors if state != 'false']
        indices = [i for i, _ in survivors]
        return dict(status='rejected' if not indices else 'unique' if len(indices)==1 else 'ambiguous',
                    candidates=[dict(name=self.prototypes[i].name, truth=state) for i,state in survivors],
                    bit_tests=tests, candidates_evaluated=len(ids),
                    next_probe=self.next_probe(indices, active, observed, skip=skip, costs=costs, settle=settle))

    def next_probe(self, indices, active, observed, *, skip=0, costs=None, settle=False):
        """Greedy one-step choice of the next observation.

        By default: minimax candidate counts, including don't-care survivors,
        over the bits that drop a candidate whichever value is observed.
        settle=True is for candidates that do not exclude one another. It
        counts the candidates left 'unknown' rather than the survivors, and
        admits a bit as soon as one of its values decides a candidate (true or
        false), since such observations mostly decide on one side only. A
        single undecided candidate is then still worth an observation.
        skip masks unobserved bits that must not be proposed (asked, without an
        answer); the candidates that need them stay unknown.
        costs maps bits to explicit nonnegative integer score units, not
        physical units, subtracted from the gain: eight units per candidate
        dropped under both values, or with settle four per candidate decided
        under one value. Ties favor fewer candidates left, then the lower bit.

        Exact one-step branch counts; no claim of globally optimal query depth.
        No recommendation means abstain, not that the candidates are decided.
        """
        self._mask(skip)
        costs = {} if costs is None else costs
        if type(settle) is not bool or not isinstance(costs, dict):
            raise ValueError('invalid probe options')
        for b, cost in costs.items():
            if (type(b) is not int or not 0 <= b < self.width
                    or type(cost) is not int or cost < 0):
                raise ValueError('invalid probe cost')
        if settle:
            total = sum(self.evaluate(self.prototypes[i], active, observed) == 'unknown' for i in indices)
        else:
            total = len(indices) if len(indices) > 1 else 0
        if not total:
            return None
        best = None
        for b in range(self.width):
            bit = 1 << b
            if (observed | skip) & bit:
                continue
            states = [[self.evaluate(self.prototypes[i], (active & ~bit) | (bit if value else 0), observed | bit)
                       for i in indices] for value in (0, 1)]
            survivors = tuple(sum(state != 'false' for state in row) for row in states)
            found = dict(bit=b, zero_survivors=survivors[0], one_survivors=survivors[1])
            if settle:
                unknown = tuple(sum(state == 'unknown' for state in row) for row in states)
                decided = total - unknown[0] + total - unknown[1]
                gain = (decided << 2) - costs.get(b, 0)
                key = (-gain, max(unknown), b)
                found.update(zero_unknown=unknown[0], one_unknown=unknown[1])
            else:
                decided = total - max(survivors)
                gain = (decided << 3) - costs.get(b, 0)
                key = (-gain, sum(survivors), b)
            if decided > 0 and (best is None or key < best[0]):
                if costs:
                    found.update(score=gain, acquisition_cost=costs.get(b, 0))
                best = key, found
        return None if best is None else best[1]
