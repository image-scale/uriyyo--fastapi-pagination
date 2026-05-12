from __future__ import annotations

from abc import ABC
from math import ceil
from typing import Any

from fastapi_pagination.customization import CustomizedPage
from fastapi_pagination.page import Page as BasePage

from .core import (
    BaseLinksCustomizer,
    BodyLinksCustomizer,
    HeaderLinksCustomizer,
    NavigationLinks,
    build_links,
)


class PageLinksBase(BaseLinksCustomizer, ABC):
    def compute_links(self, page: Any) -> NavigationLinks:
        pg = page.page
        sz = page.size
        total = page.total

        return build_links(
            first={"page": 1},
            last={"page": ceil(total / sz) if total and sz else 1},
            next_params=(
                {"page": pg + 1}
                if pg is not None and sz is not None and total is not None and pg * sz < total
                else None
            ),
            prev_params={"page": pg - 1} if pg is not None and pg - 1 >= 1 else None,
            path_only=self.path_only,
        )


class UseLinks(PageLinksBase, BodyLinksCustomizer):
    pass


class UseHeaderLinks(PageLinksBase, HeaderLinksCustomizer):
    pass


LinksPage = CustomizedPage[BasePage, UseLinks()]
