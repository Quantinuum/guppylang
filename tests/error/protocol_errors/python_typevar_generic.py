from typing import Generic, TypeVar

from guppylang.decorator import guppy


X = TypeVar("X")  # This is a Python type variable, not a Guppy one!


@guppy.protocol
class MyProto(Generic[X]):
    @guppy.require
    def foo(self: "MyProto") -> None: ...


MyProto.compile()
