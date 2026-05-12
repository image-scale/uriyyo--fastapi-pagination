from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypeVar

from .context import (
    apply_items_transformer,
    create_page,
    resolve_params,
    set_page,
)
from .core import ExtraData, PaginationParams, is_limit_offset_raw

T = TypeVar("T")


def paginate(
    sequence: Sequence[T],
    params: PaginationParams | None = None,
    length_function: Callable[[Sequence[T]], int] | None = None,
    *,
    transformer: Callable | None = None,
    additional_data: ExtraData | None = None,
) -> Any:
    if length_function is None:
        length_function = len

    params = resolve_params(params)
    raw = params.to_raw_params()

    if not is_limit_offset_raw(raw):
        raise ValueError(f"'{raw.kind}' params not supported")

    total = None
    if raw.include_total:
        total = length_function(sequence)

    items = sequence[raw.to_slice()]

    if transformer is not None:
        items = transformer(items)

    items = apply_items_transformer(items)

    return create_page(
        items,
        total=total,
        params=params,
        **(additional_data or {}),
    )
