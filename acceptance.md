# Acceptance Criteria

## Task 1: Core page-based pagination with FastAPI integration

### Acceptance Criteria
- [ ] Params accepts page (default 1, min 1) and size (default 50, max 100, min 1) query parameters
- [ ] Params.to_raw_params() returns limit=size, offset=size*(page-1)
- [ ] Page[T] is a generic Pydantic model with items (list of T), total (int >= 0), page (int), size (int), pages (int = ceil(total/size))
- [ ] Page.create(items, total, params) constructs a Page from raw data
- [ ] paginate(sequence) slices a list using limit/offset from params and returns a Page
- [ ] paginate(sequence, params) works with explicit params without needing context
- [ ] paginate with custom length_function uses that function instead of len()
- [ ] pagination_ctx(params_type) returns a FastAPI dependency that injects params from query string
- [ ] add_pagination(app) automatically patches routes with Page response models to inject pagination dependency
- [ ] UninitializedError is raised when resolving params without context setup
- [x] A FastAPI GET route returning Page[int] with paginate([0..99]) returns correct page/size/total/pages/items for page=1,size=10 and page=2,size=20

## Task 2: Limit-offset pagination

### Acceptance Criteria
- [ ] LimitOffsetParams accepts limit (default 50, max 100, min 1) and offset (default 0, min 0) query parameters
- [ ] LimitOffsetParams.to_raw_params() returns limit=limit, offset=offset directly
- [ ] LimitOffsetPage[T] is a generic Pydantic model with items (list of T), total (int >= 0), limit (int), offset (int)
- [ ] LimitOffsetPage.create(items, total, params) constructs a LimitOffsetPage from raw data
- [ ] paginate(sequence) works with LimitOffsetParams and returns a LimitOffsetPage
- [ ] A FastAPI GET route returning LimitOffsetPage[int] with paginate([0..99]) returns correct limit/offset/total/items for limit=10&offset=20
- [ ] add_pagination(app) also works with routes that use LimitOffsetPage response models

## Task 4: Cursor-based pagination

### Acceptance Criteria
- [ ] CursorParams accepts cursor (optional string, default None) and size (default 50, max 100, min 1) query parameters
- [ ] CursorParams.to_raw_params() returns CursorRawParams with the cursor value and size
- [ ] CursorPage[T] is a generic Pydantic model with items, total, current_page (cursor str), current_page_backwards (cursor str), previous_page (cursor str or None), next_page (cursor str or None)
- [ ] Cursor values are base64-encoded position markers that encode the current offset
- [ ] CursorPage.create() properly encodes cursors for next/previous navigation
- [ ] An invalid cursor value in a request returns a 400 error
- [ ] A FastAPI GET route returning CursorPage[int] with cursor pagination navigates forward through data correctly

## Task 5: Page customization framework

### Acceptance Criteria
- [ ] CustomizedPage[Page, UseName("MyPage")] creates a new page class with name "MyPage"
- [ ] CustomizedPage[Page, UseModule("my_module")] creates a new page class with module "my_module"
- [ ] CustomizedPage[Page] with no customizers returns the original page class
- [ ] CustomizedPage raises TypeError for invalid customizer objects
- [ ] UseParams(CustomParams) replaces the params class on the customized page
- [ ] UseParamsFields(page=10, size=20) creates page with modified default params values
- [ ] UseParamsFields raises ValueError for unknown field names
- [ ] UseIncludeTotal(False) creates params that don't request total count
- [ ] UseAdditionalFields(name=int, other=(str, "default")) adds fields to the page model
- [ ] UseExcludedFields("total") excludes the total field from serialization
- [ ] UseFieldsAliases(total="count") adds serialization alias to the total field
- [ ] UseOptionalParams() makes all params fields optional (default None)
- [ ] UseModelConfig(populate_by_name=False) applies pydantic config to the page
- [ ] Double customization works: CustomizedPage[CustomizedPage[Page, X], Y]
- [ ] Custom PageCustomizer subclass can modify the page namespace

## Task 6: Navigation links pagination

### Acceptance Criteria
- [ ] LinksPage (page-based) includes a "links" computed field with first/last/self/next/prev URLs
- [ ] LinksLimitOffsetPage (limit-offset based) includes a "links" computed field with offset-based navigation URLs
- [ ] Links are path-only by default (e.g., "/items?page=2" not "http://localhost/items?page=2")
- [ ] UseHeaderLinks adds RFC 5988 Link headers to the HTTP response instead of body links
- [ ] First page has no "prev" link, last page has no "next" link
- [ ] Empty result sets have correct links (first=last=page 1, no next/prev)
- [ ] LinksPage works with add_pagination() and returns correct links for page 1, middle, and last pages of a 200-item dataset with default size 50

## Task 7: Async pagination

### Acceptance Criteria
- [x] async_paginate(sequence) works the same as paginate() but is an async function
- [x] async_paginate supports async length_function (async def len_func(seq): return len(seq))
- [x] async_paginate supports async transformer function
- [x] async_paginate returns correct pagination results matching the sync version
- [x] async_paginate works with explicit params
- [x] async_paginate raises for unsupported cursor params like sync paginate
