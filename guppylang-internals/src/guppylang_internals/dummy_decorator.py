from typing import Any, TypeVar


class _DummyGuppy:
    """A dummy class with the same interface as `@guppy` that does nothing when used to
    decorate functions.

    We use this during sphinx builds as a mock for the decorator, to ensure that Guppy
    functions are recognized as regular functions and included in docs.
    """

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        if kwargs:
            return _DummyGuppy()
        match args:
            case [f]:
                return f

    def comptime(self, f: Any) -> Any:
        return f

    def struct(self, *args: Any, **kwargs: Any) -> Any:
        if args:
            return args[0]
        return lambda cls: cls

    def enum(self, cls: Any) -> Any:
        return cls

    def protocol(self, cls: Any) -> Any:
        return cls

    def unitary(self, cls: Any) -> Any:
        return cls

    def require(self, f: Any, *args: Any, **kwargs: Any) -> Any:
        return f

    def type_var(self, name: str, *args: Any, **kwargs: Any) -> Any:
        return TypeVar(name)

    def nat_var(self, name: str, *args: Any, **kwargs: Any) -> Any:
        return TypeVar(name)

    def const_var(self, name: str, *args: Any, **kwargs: Any) -> Any:
        return TypeVar(name)

    def declare(self, f: Any) -> Any:
        return f

    def overload(self, *args: Any, **kwargs: Any) -> Any:
        return lambda f: f

    def constant(self, *args: Any, **kwargs: Any) -> Any:
        return None

    def _extern(self, *args: Any, **kwargs: Any) -> Any:
        return None

    def pytket(self, *args: Any, **kwargs: Any) -> Any:
        return lambda f: f

    def load_pytket(self, *args: Any, **kwargs: Any) -> Any:
        return None


def _dummy_custom_decorator(*args: Any, **kwargs: Any) -> Any:
    """Dummy version of custom decorators that are used during Sphinx builds."""

    def decorator(*decorator_args: Any, **decorator_kwargs: Any) -> Any:
        if (
            len(decorator_args) == 1
            and callable(decorator_args[0])
            and not decorator_kwargs
        ):
            return decorator_args[0]

        return lambda f: f

    return decorator


def sphinx_running() -> bool:
    """Checks if guppylang was imported during a sphinx build."""
    # This is the most general solution available at the moment.
    # See: https://github.com/sphinx-doc/sphinx/issues/9805
    try:
        import sphinx  # type: ignore[import-untyped, import-not-found, unused-ignore]

        return hasattr(sphinx, "application")
    except ImportError:
        return False
