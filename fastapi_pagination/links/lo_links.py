from __future__ import annotations

from abc import ABC
from math import floor, inf
from typing import Any, cast

from fastapi_pagination.customization import CustomizedPage
from fastapi_pagination.limit_offset import LimitOffsetPage as BaseLOPage

from .core import (
    BaseLinksCustomizer,
    BodyLinksCustomizer,
    HeaderLinksCustomizer,
    NavigationLinks,
    build_links,
)


class LimitOffsetLinksBase(BaseLinksCustomizer, ABC):
    def compute_links(self, page: Any) -> NavigationLinks:
        offset = page.offset if page.offset is not None else 0
        limit = page.limit if page.limit is not None else cast(int, inf)
        total = page.total if page.total is not None else cast(int, inf)

        start_offset = offset % limit
        last = start_offset + floor((total - start_offset) / limit) * limit
        if last == total:
            last = total - limit

        return build_links(
            first={"offset": 0},
            last={"offset": last},
            next_params={"offset": offset + limit} if offset + limit < total else None,
            prev_params={"offset": offset - limit} if offset - limit >= 0 else None,
            path_only=self.path_only,
        )


class UseLimitOffsetLinks(LimitOffsetLinksBase, BodyLinksCustomizer):
    pass


class UseLimitOffsetHeaderLinks(LimitOffsetLinksBase, HeaderLinksCustomizer):
    pass


LinksLimitOffsetPage = CustomizedPage[BaseLOPage, UseLimitOffsetLinks()]
