import pytest
from fastapi import Depends, FastAPI, status
from fastapi.testclient import TestClient

from fastapi_pagination import add_pagination, paginate, pagination_ctx
from fastapi_pagination.customization import CustomizedPage
from fastapi_pagination.links import (
    LinksLimitOffsetPage,
    LinksPage,
    UseHeaderLinks,
    UseLimitOffsetHeaderLinks,
)

app = FastAPI()
client = TestClient(app)

PageWithHeaderLinks = CustomizedPage[
    LinksPage,
    UseHeaderLinks(),
]

LOPageWithHeaderLinks = CustomizedPage[
    LinksLimitOffsetPage,
    UseLimitOffsetHeaderLinks(),
]


@app.get("/default", response_model=LinksPage[int])
@app.get("/limit-offset", response_model=LinksLimitOffsetPage[int])
@app.get("/default-header-links", response_model=PageWithHeaderLinks[int])
@app.get("/limit-offset-header-links", response_model=LOPageWithHeaderLinks[int])
async def paginated_route():
    return paginate([*range(200)])


@app.get("/default-empty", response_model=LinksPage[int])
@app.get("/default-header-links-empty", response_model=PageWithHeaderLinks[int])
async def empty_route():
    return paginate([])


add_pagination(app)


@pytest.mark.parametrize(
    ("url", "prev_link", "next_link", "first_link", "last_link"),
    [
        (
            "/default",
            None,
            "/default?page=2",
            "/default?page=1",
            "/default?page=4",
        ),
        (
            "/default?page=2",
            "/default?page=1",
            "/default?page=3",
            "/default?page=1",
            "/default?page=4",
        ),
        (
            "/default?page=4",
            "/default?page=3",
            None,
            "/default?page=1",
            "/default?page=4",
        ),
        (
            "/default-empty",
            None,
            None,
            "/default-empty?page=1",
            "/default-empty?page=1",
        ),
        (
            "/limit-offset",
            None,
            "/limit-offset?offset=50",
            "/limit-offset?offset=0",
            "/limit-offset?offset=150",
        ),
        (
            "/limit-offset?offset=100",
            "/limit-offset?offset=50",
            "/limit-offset?offset=150",
            "/limit-offset?offset=0",
            "/limit-offset?offset=150",
        ),
        (
            "/limit-offset?offset=150",
            "/limit-offset?offset=100",
            None,
            "/limit-offset?offset=0",
            "/limit-offset?offset=150",
        ),
    ],
    ids=[
        "default-first",
        "default-middle",
        "default-last",
        "default-empty",
        "lo-first",
        "lo-middle",
        "lo-last",
    ],
)
def test_body_links(url, prev_link, next_link, first_link, last_link):
    resp = client.get(url)
    assert resp.status_code == status.HTTP_200_OK
    links = resp.json()["links"]
    assert links["self"] == url
    assert links["prev"] == prev_link
    assert links["next"] == next_link
    assert links["first"] == first_link
    assert links["last"] == last_link


@pytest.mark.parametrize(
    ("url", "prev_link", "next_link", "first_link", "last_link"),
    [
        (
            "/default-header-links",
            None,
            "/default-header-links?page=2",
            "/default-header-links?page=1",
            "/default-header-links?page=4",
        ),
        (
            "/default-header-links?page=2",
            "/default-header-links?page=1",
            "/default-header-links?page=3",
            "/default-header-links?page=1",
            "/default-header-links?page=4",
        ),
        (
            "/default-header-links?page=4",
            "/default-header-links?page=3",
            None,
            "/default-header-links?page=1",
            "/default-header-links?page=4",
        ),
        (
            "/default-header-links-empty",
            None,
            None,
            "/default-header-links-empty?page=1",
            "/default-header-links-empty?page=1",
        ),
        (
            "/limit-offset-header-links",
            None,
            "/limit-offset-header-links?offset=50",
            "/limit-offset-header-links?offset=0",
            "/limit-offset-header-links?offset=150",
        ),
    ],
    ids=[
        "header-default-first",
        "header-default-middle",
        "header-default-last",
        "header-default-empty",
        "header-lo-first",
    ],
)
def test_header_links(url, prev_link, next_link, first_link, last_link):
    resp = client.get(url)
    assert resp.status_code == status.HTTP_200_OK

    parts = []
    if first_link:
        parts.append(f'<{first_link}>; rel="first"')
    if last_link:
        parts.append(f'<{last_link}>; rel="last"')
    if next_link:
        parts.append(f'<{next_link}>; rel="next"')
    if prev_link:
        parts.append(f'<{prev_link}>; rel="prev"')

    assert resp.headers.get("link") is not None
    assert resp.headers.get("link") == ", ".join(parts)
