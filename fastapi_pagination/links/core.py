from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field, computed_field
from starlette.requests import URL

from fastapi_pagination.context import get_request, get_response
from fastapi_pagination.core import PageBase
from fastapi_pagination.customization import ClsNamespace, PageCustomizer

_link_example = Field(default=None, examples=["/api/v1/items?limit=1&offset=1"])


class NavigationLinks(BaseModel):
    first: str | None = _link_example
    last: str | None = _link_example
    self: str | None = _link_example
    next: str | None = _link_example
    prev: str | None = _link_example


def _url_path(url: URL, *, path_only: bool | None = None) -> str:
    if path_only is None:
        path_only = True
    if not path_only:
        return str(url)
    if not url.query:
        return str(url.path)
    return f"{url.path}?{url.query}"


def _url_with_params(
    url: URL,
    params: Mapping[str, Any] | None,
    *,
    path_only: bool | None = None,
) -> str | None:
    if params is None:
        return None
    return _url_path(url.include_query_params(**params), path_only=path_only)


def build_links(
    first: Mapping[str, Any],
    last: Mapping[str, Any],
    next_params: Mapping[str, Any] | None,
    prev_params: Mapping[str, Any] | None,
    *,
    path_only: bool | None = None,
) -> NavigationLinks:
    req = get_request()
    url = req.url

    return NavigationLinks(
        self=_url_path(url, path_only=path_only),
        first=_url_with_params(url, first, path_only=path_only),
        last=_url_with_params(url, last, path_only=path_only),
        next=_url_with_params(url, next_params, path_only=path_only),
        prev=_url_with_params(url, prev_params, path_only=path_only),
    )


T = TypeVar("T")


@dataclass
class BaseLinksCustomizer(PageCustomizer, ABC, Generic[T]):
    path_only: bool = True

    @abstractmethod
    def compute_links(self, page: Any) -> NavigationLinks:
        pass


@dataclass
class BodyLinksCustomizer(BaseLinksCustomizer[T], ABC):
    field_name: str = "links"

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        ns[self.field_name] = computed_field(return_type=NavigationLinks)(
            lambda _self: self.compute_links(_self)
        )


@dataclass
class HeaderLinksCustomizer(BaseLinksCustomizer[T], ABC):
    def _set_link_header(self, links: NavigationLinks) -> None:
        parts = []
        for rel, link in [
            ("first", links.first),
            ("last", links.last),
            ("next", links.next),
            ("prev", links.prev),
        ]:
            if link is not None:
                parts.append(f'<{link}>; rel="{rel}"')

        if parts:
            rsp = get_response()
            rsp.headers["Link"] = ", ".join(parts)

    def customize_page_ns(self, page_cls: type, ns: ClsNamespace) -> None:
        def model_post_init(page_self: Any, _: Any) -> None:
            links = self.compute_links(page_self)
            self._set_link_header(links)

        ns["model_post_init"] = model_post_init
