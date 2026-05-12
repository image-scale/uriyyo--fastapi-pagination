import pytest

from fastapi_pagination import (
    Page,
    Params,
    async_paginate,
    set_page,
    set_params,
)
from fastapi_pagination.context import set_page
from fastapi_pagination.core import LimitOffsetRawParams
from fastapi_pagination.cursor import CursorParams
from fastapi_pagination.limit_offset import LimitOffsetPage, LimitOffsetParams


class TestAsyncPaginateBasic:
    @pytest.mark.anyio
    async def test_paginate_first_page(self):
        data = list(range(100))
        params = Params(page=1, size=10)
        with set_page(Page):
            result = await async_paginate(data, params)
        assert result.items == list(range(10))
        assert result.total == 100
        assert result.page == 1
        assert result.size == 10
        assert result.pages == 10

    @pytest.mark.anyio
    async def test_paginate_second_page(self):
        data = list(range(100))
        params = Params(page=2, size=10)
        with set_page(Page):
            result = await async_paginate(data, params)
        assert result.items == list(range(10, 20))
        assert result.total == 100
        assert result.page == 2

    @pytest.mark.anyio
    async def test_paginate_last_page_partial(self):
        data = list(range(25))
        params = Params(page=3, size=10)
        with set_page(Page):
            result = await async_paginate(data, params)
        assert result.items == [20, 21, 22, 23, 24]
        assert result.total == 25
        assert result.pages == 3

    @pytest.mark.anyio
    async def test_paginate_empty(self):
        params = Params(page=1, size=10)
        with set_page(Page):
            result = await async_paginate([], params)
        assert result.items == []
        assert result.total == 0

    @pytest.mark.anyio
    async def test_matches_sync_paginate(self):
        from fastapi_pagination import paginate

        data = list(range(80))
        params = Params(page=2, size=15)
        with set_page(Page):
            sync_result = paginate(data, params)
        with set_page(Page):
            async_result = await async_paginate(data, params)
        assert sync_result.items == async_result.items
        assert sync_result.total == async_result.total
        assert sync_result.page == async_result.page
        assert sync_result.size == async_result.size
        assert sync_result.pages == async_result.pages


class TestAsyncLengthFunction:
    @pytest.mark.anyio
    async def test_sync_length_function(self):
        data = list(range(50))
        params = Params(page=1, size=10)
        with set_page(Page):
            result = await async_paginate(
                data,
                params,
                length_function=lambda seq: 999,
            )
        assert result.total == 999
        assert result.items == list(range(10))

    @pytest.mark.anyio
    async def test_async_length_function(self):
        data = list(range(50))
        params = Params(page=1, size=10)

        async def async_len(seq):
            return len(seq) + 100

        with set_page(Page):
            result = await async_paginate(
                data,
                params,
                length_function=async_len,
            )
        assert result.total == 150
        assert result.items == list(range(10))


class TestAsyncTransformer:
    @pytest.mark.anyio
    async def test_sync_transformer(self):
        data = list(range(20))
        params = Params(page=1, size=5)
        with set_page(Page):
            result = await async_paginate(
                data,
                params,
                transformer=lambda items: [x * 10 for x in items],
            )
        assert result.items == [0, 10, 20, 30, 40]

    @pytest.mark.anyio
    async def test_async_transformer(self):
        data = list(range(20))
        params = Params(page=1, size=5)

        async def double_items(items):
            return [x * 2 for x in items]

        with set_page(Page):
            result = await async_paginate(
                data,
                params,
                transformer=double_items,
            )
        assert result.items == [0, 2, 4, 6, 8]


class TestAsyncExplicitParams:
    @pytest.mark.anyio
    async def test_explicit_params(self):
        data = list(range(30))
        params = Params(page=2, size=5)
        with set_page(Page):
            result = await async_paginate(data, params)
        assert result.items == [5, 6, 7, 8, 9]
        assert result.page == 2
        assert result.size == 5

    @pytest.mark.anyio
    async def test_limit_offset_params(self):
        data = list(range(60))
        params = LimitOffsetParams(limit=10, offset=20)
        with set_page(LimitOffsetPage):
            result = await async_paginate(data, params)
        assert result.items == list(range(20, 30))
        assert result.total == 60
        assert result.limit == 10
        assert result.offset == 20

    @pytest.mark.anyio
    async def test_with_additional_data(self):
        data = list(range(30))
        params = Params(page=1, size=10)
        with set_page(Page):
            result = await async_paginate(data, params)
        assert result.items == list(range(10))
        assert result.total == 30


class TestAsyncCursorRaises:
    @pytest.mark.anyio
    async def test_cursor_params_raises(self):
        data = list(range(50))
        params = CursorParams(size=10)
        with set_page(Page):
            with pytest.raises(ValueError, match="params not supported"):
                await async_paginate(data, params)
