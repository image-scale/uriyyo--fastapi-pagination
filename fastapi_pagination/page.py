from __future__ import annotations

from collections.abc import Sequence
from math import ceil
from typing import Any, Generic, TypeVar

from fastapi import Query

from pydantic import BaseModel

from .core import (
    GreaterEqualOne,
    GreaterEqualZero,
    LimitOffsetRawParams,
    PageBase,
    PaginationParams,
)

T = TypeVar("T")


class Params(BaseModel, PaginationParams):
    page: int = Query(1, ge=1, description="Page number")
    size: int = Query(50, ge=1, le=100, description="Page size")

    def to_raw_params(self) -> LimitOffsetRawParams:
        return LimitOffsetRawParams(
            limit=self.size if self.size is not None else None,
            offset=(
                self.size * (self.page - 1)
                if self.page is not None and self.size is not None
                else None
            ),
        )


class Page(PageBase[T], Generic[T]):
    page: GreaterEqualOne
    size: GreaterEqualOne
    pages: GreaterEqualZero

    __params_type__ = Params

    @classmethod
    def create(
        cls,
        items: Sequence[T],
        params: PaginationParams,
        *,
        total: int | None = None,
        **kwargs: Any,
    ) -> Page[T]:
        if not isinstance(params, Params):
            raise TypeError("Page requires Params")

        size = params.size if params.size is not None else (total or None)
        page_num = params.page if params.page is not None else 1

        if size in {0, None}:
            pages = 0
        elif total is not None:
            pages = ceil(total / size)
        else:
            pages = None

        return cls.model_validate(
            {
                "total": total,
                "items": items,
                "page": page_num,
                "size": size,
                "pages": pages,
                **kwargs,
            },
            from_attributes=True,
        )
