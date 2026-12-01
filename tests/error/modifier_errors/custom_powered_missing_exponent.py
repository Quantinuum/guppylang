from guppylang import guppy


@guppy.unitary
class gate:
    @guppy
    def __call__() -> None:
        pass

    @guppy
    def powered() -> None:
        pass


gate.check()
