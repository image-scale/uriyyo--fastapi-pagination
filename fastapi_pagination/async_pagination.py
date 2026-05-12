from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, TypeVar

from .context import (
    apply_items_transformer,
    create_page,
    resolve_params,
)
from .core import ExtraData, PaginationParams, is_limit_offset_raw

T = TypeVar("T")


async def async_paginate(
    sequence: Sequence[T],
    params: PaginationParams | None = None,
    length_function: Callable[[Sequence[T]], int | Awaitable[int]] | None = None,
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
        result = length_function(sequence)
        if inspect.isawaitable(result):
            total = await result
        else:
            total = result

    items = sequence[raw.to_slice()]

    if transformer is not None:
        result = transformer(items)
        if inspect.isawaitable(result):
            items = await result
        else:
            items = result

    transformed = apply_items_transformer(items)
    if inspect.isawaitable(transformed):
        items = await transformed
    else:
        items = transformed

    return create_page(
        items,
        total=total,
        params=params,
        **(additional_data or {}),
    )
