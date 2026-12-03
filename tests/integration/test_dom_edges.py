from hugr.ops import Input, DataflowBlock, CFG, FuncDefn
from hugr import InPort

from guppylang.decorator import guppy


def test_shortcircuit5(validate):
    @guppy
    def foo(a: bool, b: bool, c: bool, d: bool, e: bool) -> bool:
        return a or b or c or d or e

    pkg = foo.compile_function()
    validate(pkg)

    hugr = pkg.modules[0]
    input_nodes = [
        n
        for n, data in hugr.nodes()
        if isinstance(data.op, Input)
        and isinstance(hugr[data.parent].op, DataflowBlock)
    ]
    assert len(input_nodes) == 7
    [cfg] = [n for n, data in hugr.nodes() if isinstance(data.op, CFG)]
    entry_block, *_ = hugr[cfg].children

    for n in input_nodes:
        # Only the entry-block's Input should have outports
        assert (hugr.num_ports(n, "out") == 0) ^ (hugr[n].parent == entry_block)


def test_loop_invariant(validate):
    @guppy
    def foo(a: int) -> int:
        asq = a * a
        while a < 10:
            a += asq
        return a

    pkg = foo.compile_function()
    validate(pkg)

    # With default optimization the loop-invariant is moved out of the CFG
    hugr = pkg.modules[0]
    [iadd] = [n for n, data in hugr.nodes() if "iadd" in str(data.op)]
    [imul] = [n for n, data in hugr.nodes() if "imul" in str(data.op)]
    func = hugr[imul].parent
    assert isinstance(hugr[func].op, FuncDefn)
    bb = hugr[iadd].parent
    assert isinstance(hugr[bb].op, DataflowBlock)
    cfg = hugr[bb].parent
    assert isinstance(hugr[cfg].op, CFG)
    assert hugr[cfg].parent == func
    [(_, tgts)] = list(hugr.outgoing_links(imul))
    assert tgts == [InPort(iadd, 1)]
