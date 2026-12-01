from abc import ABC, abstractmethod
from collections.abc import Hashable, Iterable
from enum import Enum

from guppylang_internals.cfg.bb import BB, VariableStats

# Analysis result is a mapping from basic blocks to lattice values
type Result[T] = dict[BB, T]


class Analysis[T](ABC):
    """Abstract base class for a program analysis pass over the lattice `T`"""

    def eq(self, t1: T, t2: T, /) -> bool:
        """Equality on lattice values"""
        return t1 == t2

    @abstractmethod
    def include_unreachable(self) -> bool:
        """Whether unreachable BBs and jumps should be taken into account for the
        analysis."""

    @abstractmethod
    def initial(self) -> T:
        """Initial lattice value"""

    @abstractmethod
    def join(self, *ts: T) -> T:
        """Lattice join operation"""

    @abstractmethod
    def run(self, bbs: Iterable[BB]) -> Result[T]:
        """Runs the analysis pass.

        Returns a mapping from basic blocks to lattice values at the start of each BB.
        """


class ForwardAnalysis[T](Analysis[T], ABC):
    """Abstract base class for a program analysis pass running in forward direction."""

    @abstractmethod
    def apply_bb(self, val_before: T, bb: BB, /) -> T:
        """Transformation a basic block applies to a lattice value"""

    def run(self, bbs: Iterable[BB]) -> Result[T]:
        """Runs the analysis pass.

        Returns a mapping from basic blocks to lattice values at the start of each BB.
        """
        if not self.include_unreachable():
            bbs = [bb for bb in bbs if bb.reachable]
        vals_before = {bb: self.initial() for bb in bbs}  # return value
        vals_after = {bb: self.apply_bb(vals_before[bb], bb) for bb in bbs}  # cache
        queue = set(bbs)
        while len(queue) > 0:
            bb = queue.pop()
            preds = (
                bb.predecessors + bb.dummy_predecessors
                if self.include_unreachable()
                else bb.predecessors
            )
            vals_before[bb] = self.join(*(vals_after[pred] for pred in preds))
            val_after = self.apply_bb(vals_before[bb], bb)
            if not self.eq(val_after, vals_after[bb]):
                vals_after[bb] = val_after
                queue.update(bb.successors)
        return vals_before


class BackwardAnalysis[T](Analysis[T], ABC):
    """Abstract base class for a program analysis pass running in backward direction."""

    @abstractmethod
    def apply_bb(self, val_after: T, bb: BB, /) -> T:
        """Transformation a basic block applies to a lattice value"""

    def run(self, bbs: Iterable[BB]) -> Result[T]:
        """Runs the analysis pass.

        Returns a mapping from basic blocks to lattice values at the start of each BB.
        """
        vals_before = {bb: self.initial() for bb in bbs}
        queue = set(bbs)
        while len(queue) > 0:
            bb = queue.pop()
            succs = (
                bb.successors + bb.dummy_successors
                if self.include_unreachable()
                else bb.successors
            )
            val_after = self.join(*(vals_before[succ] for succ in succs))
            val_before = self.apply_bb(val_after, bb)
            if not self.eq(vals_before[bb], val_before):
                vals_before[bb] = val_before
                queue.update(bb.predecessors)
        return vals_before


# For live variable analysis, we also store a BB in which a use occurs as evidence of
# liveness.
type LivenessDomain[VId: Hashable] = dict[VId, BB]


class LivenessAnalysis[VId: Hashable](BackwardAnalysis[LivenessDomain[VId]]):
    """Live variable analysis pass.

    Computes the variables that are live before the execution of each BB. The analysis
    runs over the lattice of mappings from variable names to BBs containing a use.
    """

    stats: dict[BB, VariableStats[VId]]

    def __init__(
        self,
        stats: dict[BB, VariableStats[VId]],
        initial: LivenessDomain[VId] | None = None,
        include_unreachable: bool = False,
    ) -> None:
        self.stats = stats
        self._initial = initial or {}
        self._include_unreachable = include_unreachable

    def eq(self, live1: LivenessDomain[VId], live2: LivenessDomain[VId]) -> bool:
        # Only check that both contain the same variables. We don't care about the BB
        # in which the use occurs, we just need any one, to report to the user.
        return live1.keys() == live2.keys()

    def initial(self) -> LivenessDomain[VId]:
        return self._initial

    def include_unreachable(self) -> bool:
        return self._include_unreachable

    def join(self, *ts: LivenessDomain[VId]) -> LivenessDomain[VId]:
        res: LivenessDomain[VId] = {}
        for t in ts:
            res |= t
        return res

    def apply_bb(self, live_after: LivenessDomain[VId], bb: BB) -> LivenessDomain[VId]:
        stats = self.stats[bb]
        return dict.fromkeys(stats.used, bb) | {
            x: b
            for x, b in live_after.items()
            if x not in stats.assigned and x not in stats.assigned_in_modifier_block
        }


class DefAssignmentSource(Enum):
    """The source from which a variable is definitely assigned, if not resolved to
    a single basic block."""

    """Bottom of lattice - no known source - used to bootstrap the analysis and still
    allow reaching the greatest fixed point: joins with any X to give X"""
    NONE = "None"

    """Top of lattice; multiple sources - joins with anything to give MULTIPLE"""
    MULTIPLE = "Multiple"


def join_def_ass(
    bb1: BB | DefAssignmentSource, bb2: BB | DefAssignmentSource
) -> BB | DefAssignmentSource:
    if bb1 == DefAssignmentSource.NONE:
        return bb2
    if bb2 == DefAssignmentSource.NONE:
        return bb1
    if bb1 == bb2:
        return bb1
    return DefAssignmentSource.MULTIPLE


# Set of variables that are definitely assigned at the start of a BB
type DefAssignmentDomain[VId: Hashable] = dict[VId, BB | DefAssignmentSource]

# Set of variables that are assigned on (at least) some paths to a BB. Definitely
# assigned variables are a subset of this
type MaybeAssignmentDomain[VId: Hashable] = set[VId]

# For assignment analysis, we do definite- and maybe-assignment in one pass
type AssignmentDomain[VId: Hashable] = tuple[
    DefAssignmentDomain[VId], MaybeAssignmentDomain[VId]
]


class AssignmentAnalysis[VId: Hashable](ForwardAnalysis[AssignmentDomain[VId]]):
    """Assigned variable analysis pass.

    Computes the set of variables (i.e. `V`s) that are definitely assigned at the start
    of a BB. Additionally, we compute the set of variables that are assigned on (at
    least) some paths to a BB (the definitely assigned variables are a subset of this).
    """

    stats: dict[BB, VariableStats[VId]]
    all_vars: set[VId]
    ass_before_entry: set[VId]
    maybe_ass_before_entry: set[VId]

    def __init__(
        self,
        stats: dict[BB, VariableStats[VId]],
        ass_before_entry: set[VId],
        entry: BB,
        maybe_ass_before_entry: set[VId],
        include_unreachable: bool = False,
    ) -> None:
        """Constructs an `AssignmentAnalysis` pass for a CFG.

        Also takes a set variables that are definitely assigned before the entry of the
        CFG (for example function arguments).
        """
        assert ass_before_entry.issubset(maybe_ass_before_entry)
        self.stats = stats
        self.ass_before_entry = ass_before_entry
        self.maybe_ass_before_entry = maybe_ass_before_entry
        self.entry = entry
        self.all_vars = (
            set.union(*(set(stat.assigned.keys()) for stat in stats.values()))
            | ass_before_entry
        )
        self._include_unreachable = include_unreachable

    def initial(self) -> AssignmentDomain[VId]:
        # Note that definite assignment must start with `all_vars` instead of only
        # `ass_before_entry` since we want to compute the *greatest* fixpoint.
        # ALAN: however, I think this won't work, since the None-values will prevent
        # any variable (other than that assigned by the block itself) gaining a non-None
        # assigning block (which doesn't seem wrong, but seems contrary to the comment).
        # So that *might* be ok, but in which case the comment above is wrong ;-).
        # If it doesn't work, we'll need ForwardsAnalysis to pass the BB to initial(),
        # and use it as the value here.
        return (
            {
                **dict.fromkeys(self.all_vars, DefAssignmentSource.NONE),
                **dict.fromkeys(self.ass_before_entry, self.entry),
            },
            self.maybe_ass_before_entry,
        )

    def include_unreachable(self) -> bool:
        return self._include_unreachable

    def join(self, *ts: AssignmentDomain[VId]) -> AssignmentDomain[VId]:
        # We always include the variables that are definitely assigned before the entry,
        # even if the join is empty
        if len(ts) == 0:
            return dict.fromkeys(
                self.ass_before_entry, self.entry
            ), self.ass_before_entry

        def_ass, _ = ts[0]
        def_ass = dict(def_ass)  # copy to avoid mutating the original
        maybe_ass = set.union(*(m for _d, m in ts))
        for d, _ in ts[1:]:
            # Intersect keys
            for k in [v for v in def_ass if v not in d]:
                del def_ass[k]
            for v, bb in d.items():
                if bb2 := def_ass.get(v):
                    def_ass[v] = join_def_ass(bb, bb2)
        return def_ass, maybe_ass

    def apply_bb(
        self, val_before: AssignmentDomain[VId], bb: BB
    ) -> AssignmentDomain[VId]:
        stats = self.stats[bb]
        def_ass_before, maybe_ass_before = val_before
        return (
            {**def_ass_before, **dict.fromkeys(stats.assigned.keys(), bb)},
            maybe_ass_before | stats.assigned.keys(),
        )

    def run_unpacked(
        self, bbs: Iterable[BB]
    ) -> tuple[Result[DefAssignmentDomain[VId]], Result[MaybeAssignmentDomain[VId]]]:
        """Runs the analysis and unpacks the definite- and maybe-assignment results."""
        res = self.run(bbs)
        return {bb: res[bb][0] for bb in res}, {bb: res[bb][1] for bb in res}
