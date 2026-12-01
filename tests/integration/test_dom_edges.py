from hugr.ops import Input, DataflowBlock, CFG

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
