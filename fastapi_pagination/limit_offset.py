from __future__ import annotations

from collections.abc import Sequence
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


class LimitOffsetParams(BaseModel, PaginationParams):
    limit: int = Query(50, ge=1, le=100, description="Page size limit")
    offset: int = Query(0, ge=0, description="Page offset")

    def to_raw_params(self) -> LimitOffsetRawParams:
        return LimitOffsetRawParams(
            limit=self.limit,
            offset=self.offset,
        )


class LimitOffsetPage(PageBase[T], Generic[T]):
    limit: GreaterEqualOne
    offset: GreaterEqualZero

    __params_type__ = LimitOffsetParams

    @classmethod
    def create(
        cls,
        items: Sequence[T],
        params: PaginationParams,
        *,
        total: int | None = None,
        **kwargs: Any,
    ) -> LimitOffsetPage[T]:
        raw = params.to_raw_params().as_limit_offset()

        return cls.model_validate(
            {
                "total": total,
                "items": items,
                "limit": raw.limit,
                "offset": raw.offset,
                **kwargs,
            },
            from_attributes=True,
        )
