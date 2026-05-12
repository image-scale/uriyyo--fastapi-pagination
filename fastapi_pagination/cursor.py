from __future__ import annotations

import binascii
from base64 import b64decode, b64encode
from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Generic, TypeAlias, TypeVar
from urllib.parse import quote, unquote

from fastapi import HTTPException, Query, status
from pydantic import BaseModel, Field

from .core import (
    Cursor,
    CursorRawParams,
    PageBase,
    PaginationParams,
)

T = TypeVar("T")

CursorEncoderFn: TypeAlias = Callable[[bytes], str]
CursorDecoderFn: TypeAlias = Callable[[str], bytes]


def decode_cursor_value(
    raw: str | None,
    *,
    as_string: bool = True,
    quoted: bool = True,
) -> Cursor | None:
    if not raw:
        return None
    try:
        if quoted:
            raw = unquote(raw)
        decoded = b64decode(raw.encode())
        return decoded.decode() if as_string else decoded
    except (binascii.Error, UnicodeDecodeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid cursor value",
        ) from None


def encode_cursor_value(
    value: Cursor | None,
    *,
    quoted: bool = True,
) -> str | None:
    if not value:
        return None
    raw_bytes = value.encode() if isinstance(value, str) else value
    encoded = b64encode(raw_bytes).decode()
    if quoted:
        encoded = quote(encoded)
    return encoded


class CursorParams(BaseModel, PaginationParams):
    cursor: str | None = Query(None, description="Cursor for the next page")
    size: int = Query(50, ge=0, le=100, description="Page size")

    use_string_cursor: ClassVar[bool] = True
    use_quoted_cursor: ClassVar[bool] = True

    def to_raw_params(self) -> CursorRawParams:
        return CursorRawParams(
            cursor=self.decode_cursor(self.cursor),
            size=self.size,
        )

    def encode_cursor(self, value: Cursor | None) -> str | None:
        return encode_cursor_value(value, quoted=self.use_quoted_cursor)

    def decode_cursor(self, raw: str | None) -> Cursor | None:
        return decode_cursor_value(
            raw,
            as_string=self.use_string_cursor,
            quoted=self.use_quoted_cursor,
        )


class CursorPage(PageBase[T], Generic[T]):
    current_page: str | None = Field(None, description="Cursor for the current page")
    current_page_backwards: str | None = Field(
        None,
        description="Cursor for the current page from the last item",
    )
    previous_page: str | None = Field(None, description="Cursor for the previous page")
    next_page: str | None = Field(None, description="Cursor for the next page")

    __params_type__ = CursorParams

    @classmethod
    def create(
        cls,
        items: Sequence[T],
        params: PaginationParams,
        *,
        current: Cursor | None = None,
        current_backwards: Cursor | None = None,
        next_: Cursor | None = None,
        previous: Cursor | None = None,
        **kwargs: Any,
    ) -> CursorPage[T]:
        if not isinstance(params, CursorParams):
            raise TypeError("CursorPage should be used with CursorParams")

        return cls.model_validate(
            {
                "items": items,
                "current_page": params.encode_cursor(current),
                "current_page_backwards": params.encode_cursor(current_backwards),
                "next_page": params.encode_cursor(next_),
                "previous_page": params.encode_cursor(previous),
                **kwargs,
            },
            from_attributes=True,
        )
