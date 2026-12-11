"""Source spans representing locations in the code being compiled."""

import ast
import linecache
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import assert_never

from guppylang_internals.ast_util import get_file, get_line_offset, get_source
from guppylang_internals.error import InternalGuppyError
from guppylang_internals.ipython_inspect import normalize_ipython_dummy_files


@dataclass(frozen=True, order=True)
class Loc:
    """A location in a source file."""

    file: str

    #: Line number starting at 1
    line: int

    #: Column number starting at 1
    column: int

    def __str__(self) -> str:
        """Returns the string representation of this source location."""
        file = normalize_ipython_dummy_files(self.file)
        return f"{file}:{self.line}:{self.column}"

    def shift_left(self, cols: int) -> "Loc":
        """Returns a new location shifted to left by the given number of columns."""
        assert self.column >= cols
        return Loc(self.file, self.line, self.column - cols)

    def shift_right(self, cols: int) -> "Loc":
        """Returns a new location shifted to right by the given number of columns."""
        return Loc(self.file, self.line, self.column + cols)


@dataclass(frozen=True)
class Span:
    """A continuous sequence of source code within a file."""

    #: Starting location of the span (inclusive)
    start: Loc

    # Ending location of the span (exclusive)
    end: Loc

    def __post_init__(self) -> None:
        if self.start.file != self.end.file:
            raise InternalGuppyError("Span: Source spans multiple files")
        if self.start > self.end:
            raise InternalGuppyError("Span: Start after end")

    def __contains__(self, x: "Span | Loc") -> bool:
        """Determines whether another span or location is completely contained in this
        span."""
        if self.file != x.file:
            return False
        if isinstance(x, Span):
            return self.start <= x.start <= self.end <= x.end
        return self.start <= x <= self.end

    def __and__(self, other: "Span") -> "Span | None":
        """Returns the intersection with the given span or `None` if they don't
        intersect."""
        if self.file != other.file:
            return None
        if self.start > other.end or other.start > self.end:
            return None
        return Span(max(self.start, other.start), min(self.end, other.end))

    def __len__(self) -> int:
        """Returns the length of a single-line span in columns.

        Querying the length of multiline spans raises an `InternalGuppyError`.
        """
        if self.is_multiline:
            raise InternalGuppyError("Span: Tried to compute length of multi-line span")
        return self.end.column - self.start.column

    @property
    def file(self) -> str:
        """The file containing this span."""
        return self.start.file

    @property
    def is_multiline(self) -> bool:
        """Whether this source sequence spans multiple lines."""
        return self.start.line != self.end.line

    def shift_left(self, cols: int) -> "Span":
        """Returns a new span that is shifted to the left by the given number of
        columns."""
        return Span(self.start.shift_left(cols), self.end.shift_left(cols))

    def shift_right(self, cols: int) -> "Span":
        """Returns a new span that is shifted to the right by the given number of
        columns."""
        return Span(self.start.shift_right(cols), self.end.shift_right(cols))


#: Objects in the compiler that are associated with a source span
type ToSpan = ast.AST | Span


def to_span(x: ToSpan) -> Span:
    """Extracts a source span from an object."""
    if isinstance(x, Span):
        return x
    file, line_offset = get_file(x), get_line_offset(x)
    assert file is not None
    assert line_offset is not None
    # x.lineno and line_offset both start at 1, so we have to subtract 1
    start = Loc(
        file,
        x.lineno + line_offset - 1,  # type: ignore[attr-defined]
        x.col_offset,  # type: ignore[attr-defined]
    )
    end = Loc(
        file,
        (x.end_lineno or x.lineno) + line_offset - 1,  # type: ignore[attr-defined]
        x.end_col_offset or x.col_offset,  # type: ignore[attr-defined]
    )
    return Span(start, end)


def extract_header_span(node: ast.ClassDef | ast.FunctionDef) -> Span:
    match node:
        case ast.ClassDef():
            return class_header_span(node)
        case ast.FunctionDef():
            return function_header_span(node)
        case _:
            assert_never(node)


def class_header_span(class_def: ast.ClassDef) -> Span:
    """Returns a span covering only the name of a class definition."""
    source = get_source(class_def)
    class_span = to_span(class_def)
    assert source is not None

    lines = source.splitlines()
    wrapper_lines = int(source[0].isspace())
    line_idx = class_def.lineno - wrapper_lines - 1
    definition_line_idx = line_idx
    col = class_def.col_offset

    while True:
        source_line = lines[line_idx]
        while col < len(source_line) and source_line[col].isspace():
            col += 1
        if col < len(source_line) and source_line[col] != "\\":
            break
        line_idx += 1
        col = 0

    name_end = col
    while name_end < len(source_line) and source_line[name_end] != "\n":
        name_end += 1

    source_line_num = class_span.start.line + line_idx - definition_line_idx
    start_col = len(source_line[:col].encode())
    end_col = len(source_line[:name_end].encode())
    return Span(
        Loc(class_span.file, source_line_num, start_col),
        Loc(class_span.file, source_line_num, end_col),
    )


def function_header_span(func_def: ast.FunctionDef) -> Span:
    """Returns a span covering only the function header up to and including `:`."""
    start = to_span(func_def).start
    source = get_source(func_def)
    file = get_file(func_def)
    line_offset = get_line_offset(func_def)
    # `check_signature` is only called on AST nodes that have been processed by
    # `annotate_location`, so source metadata is always available.
    assert source is not None
    assert file is not None
    assert line_offset is not None

    lines = source.splitlines()
    # `parse_source` wraps indented functions in a synthetic class so that Python can
    # parse them without changing their column offsets. The wrapper is not included in
    # `source`, so `func_def.lineno` points 2 lines below the definition line.
    wrapper_lines = int(source[0].isspace())
    line_idx = func_def.lineno - wrapper_lines - 1
    paren_depth = 0
    for i, line in enumerate(lines[line_idx:], start=line_idx):
        col_begin = func_def.col_offset if i == line_idx else 0
        for col, char in enumerate(line[col_begin:], start=col_begin):
            if char == "(":
                paren_depth += 1
            elif char == ")":
                paren_depth -= 1
            elif char == ":" and paren_depth == 0:
                return Span(start, Loc(file, i + line_offset + wrapper_lines, col + 1))

    raise InternalGuppyError("function_header_span: Could not find header colon")


class SourceLines(ABC):
    """Source lines that can be retrieved for a given line range."""

    @abstractmethod
    def span_lines(
        self, start_line: int, end_line: int | None, prefix_lines: int = 0
    ) -> list[str]:
        """Returns source lines between the given one-indexed line numbers."""


@dataclass(frozen=True)
class DirectContent(SourceLines):
    """Source lines provided directly instead of read from a file."""

    lines: list[str]

    def span_lines(
        self, start_line: int, end_line: int | None, prefix_lines: int = 0
    ) -> list[str]:
        return self.lines[start_line - prefix_lines - 1 : end_line]


@dataclass(frozen=True)
class DiskFile(SourceLines):
    """Source lines loaded on demand from a file."""

    file: str

    def span_lines(
        self, start_line: int, end_line: int | None, prefix_lines: int = 0
    ) -> list[str]:
        lines = linecache.getlines(self.file)[start_line - prefix_lines - 1 : end_line]
        return [line.rstrip() for line in lines]


class SourceMap:
    """Map holding the source code for all files accessed by the compiler.

    Can be used to look up the source code associated with a span.
    """

    _sources: dict[str, SourceLines]

    def __init__(self) -> None:
        self._sources = {}

    def add_file(self, file: str, content: str | None = None) -> None:
        """Registers a new source file."""
        if content is None:
            self._sources[file] = DiskFile(file)
        else:
            self._sources[file] = DirectContent(content.splitlines(keepends=False))

    def span_lines(self, span: Span, prefix_lines: int = 0) -> list[str]:
        return self._sources[span.file].span_lines(
            span.start.line, span.end.line, prefix_lines
        )

    def registered(self, file: str) -> bool:
        return file in self._sources

    def all_lines(self, file: str) -> list[str]:
        return self._sources[file].span_lines(1, None)


DUMMY_SPAN = Span(Loc("", 0, 0), Loc("", 0, 0))
