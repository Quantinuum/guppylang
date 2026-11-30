"""Regression tests for memory-related issues."""

import gc
import weakref

import pytest

from guppylang import guppy


def test_definitions_during_tracing_release_previous_modules(validate):
    """Definitions created during tracing must not keep their context alive
    unnecessarily.

    Regression test for <https://github.com/Quantinuum/guppylang/issues/2411>
    This used to cause memory leaks when ran repeatedly.
    """

    @guppy.comptime
    def main() -> int:
        @guppy
        def inner() -> int:
            return 1

        return inner()

    first = weakref.ref(main.compile_function().modules[0])
    validate(main.compile_function())
    gc.collect()
    assert first() is None


def test_definitions_from_helpers_release_previous_modules(validate):
    """Definitions created while calling helpers during tracing must not keep
    their context alive unnecessarily.

    Regression test for <https://github.com/Quantinuum/guppylang/issues/2411>
    This used to cause memory leaks when ran repeatedly.
    """

    def make_function():
        @guppy
        def first() -> int:
            return later()

        # Name resolution needs to see definitions added after @guppy ran.
        @guppy
        def later() -> int:
            return 1

        return first

    @guppy.comptime
    def main() -> int:
        inner = make_function()
        return inner()

    first = weakref.ref(main.compile_function().modules[0])
    validate(main.compile_function())
    gc.collect()
    assert first() is None


def test_recursive_nested_definitions_release_previous_modules(validate):
    """Definitions created during recursive tracing must not keep
    their context alive unnecessarily.

    Regression test for <https://github.com/Quantinuum/guppylang/issues/2411>
    This used to cause memory leaks when ran repeatedly.
    """

    @guppy.comptime
    def main() -> int:
        @guppy
        def inner() -> int:
            def recurse(n: int) -> int:
                if n == 0:
                    return 0
                return recurse(n - 1)

            return recurse(1)

        return inner()

    first = weakref.ref(main.compile_function().modules[0])
    validate(main.compile_function())
    gc.collect()
    assert first() is None


def test_recompilation_observes_enclosing_scope_changes(run_int_fn):
    """Snapshotting generated definitions must preserve live enclosing scopes."""
    value = 1

    @guppy.struct
    class Box:
        contents: int

    @guppy
    def main() -> int:
        def read(n: int) -> int:
            if n == 0:
                return value
            return read(n - 1)

        return Box(read(1)).contents

    run_int_fn(main, 1)
    value = 2
    run_int_fn(main, 2)


@pytest.mark.parametrize("fail", [False, True])
@pytest.mark.parametrize("nested", [False, True])
def test_custom_call_checker_releases_context(fail, nested):
    from contextlib import nullcontext

    from guppylang_internals.definition.custom import CustomCallChecker

    class Payload:
        pass

    class Checker(CustomCallChecker):
        def synthesize(self, args):
            raise NotImplementedError

    checker = Checker()

    def check():
        context, node, function = Payload(), Payload(), Payload()
        references = [weakref.ref(value) for value in (context, node, function)]
        with (
            pytest.raises(ValueError, match="checking failed")
            if fail
            else nullcontext()
        ):
            with checker._setup(context, node, function):
                if nested:
                    with checker._setup(context, node, function):
                        pass
                    assert checker.ctx is context
                if fail:
                    raise ValueError("checking failed")
        return references

    references = check()
    gc.collect()
    assert all(reference() is None for reference in references)
    assert not hasattr(checker, "ctx")
    assert not hasattr(checker, "node")
    assert not hasattr(checker, "func")


@pytest.mark.parametrize("nested_raises", [False, True])
def test_custom_call_checker_restores_outer_context(nested_raises):
    from contextlib import nullcontext

    from guppylang_internals.definition.custom import CustomCallChecker

    class Payload:
        pass

    class Checker(CustomCallChecker):
        def synthesize(self, args):
            raise NotImplementedError

    checker = Checker()
    ctx1, node1, func1 = Payload(), Payload(), Payload()
    ctx2, node2, func2 = Payload(), Payload(), Payload()

    with checker._setup(ctx1, node1, func1):
        with (
            pytest.raises(ValueError, match="nested failure")
            if nested_raises
            else nullcontext()
        ):
            with checker._setup(ctx2, node2, func2):
                assert (checker.ctx, checker.node, checker.func) == (ctx2, node2, func2)
                if nested_raises:
                    raise ValueError("nested failure")
        assert (checker.ctx, checker.node, checker.func) == (ctx1, node1, func1)

    assert not hasattr(checker, "ctx")
    assert not hasattr(checker, "node")
    assert not hasattr(checker, "func")


@pytest.mark.parametrize("nested_raises", [False, True])
def test_custom_inout_call_compiler_restores_outer_context(nested_raises):
    from contextlib import nullcontext

    from guppylang_internals.definition.custom import CustomInoutCallCompiler

    class Payload:
        pass

    class Dfg:
        def __init__(self, builder):
            self.builder = builder

    class Compiler(CustomInoutCallCompiler):
        def compile_with_inouts(self, args):
            raise NotImplementedError

    compiler = Compiler()
    builder = Payload()
    outer = (Payload(), Dfg(builder), Payload(), Payload(), Payload(), Payload())
    inner = (Payload(), Dfg(builder), Payload(), Payload(), Payload(), Payload())
    ast_context = Payload()

    with compiler._setup(*outer):
        assert compiler.builder.current_ast_node is outer[3]
        builder.current_ast_node = ast_context
        with (
            pytest.raises(ValueError, match="nested failure")
            if nested_raises
            else nullcontext()
        ):
            with compiler._setup(*inner):
                assert (
                    compiler.type_args,
                    compiler.dfg,
                    compiler.ctx,
                    compiler.node,
                    compiler.ty,
                    compiler.func,
                ) == inner
                assert builder.current_ast_node is inner[3]
                if nested_raises:
                    raise ValueError("nested failure")
        assert (
            compiler.type_args,
            compiler.dfg,
            compiler.ctx,
            compiler.node,
            compiler.ty,
            compiler.func,
        ) == outer
        assert builder.current_ast_node is ast_context

    for attribute in ("type_args", "dfg", "ctx", "node", "ty", "func"):
        assert not hasattr(compiler, attribute)
