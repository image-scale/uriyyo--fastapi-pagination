# Todo

## Plan
Build the pagination library feature-by-feature starting with the most fundamental user-facing capability (page-based pagination with FastAPI integration), then add alternative strategies (limit-offset, cursor), then enhancement features (customization, links, async). Each task delivers a complete working capability.

## Tasks
- [ ] Task 1: Implement page-based pagination with FastAPI integration — the core feature: Page/Params models, a paginate() function for sequences, context management for dependency injection, add_pagination() for automatic route patching, and pagination_ctx() for manual dependency setup (core module files + tests)
- [ ] Task 2: Implement limit-offset pagination as an alternative to page-based — LimitOffsetPage/LimitOffsetParams that use direct limit and offset values instead of page numbers (limit_offset module + tests)
- [ ] Task 3: Implement items transformation and additional data support — allow users to transform paginated items via sync/async callables and pass extra fields to page responses, plus request/response context access (api enhancements + tests)
- [ ] Task 4: Implement cursor-based pagination — CursorPage/CursorParams with base64-encoded cursor tokens for efficient forward/backward navigation through large datasets (cursor module + tests)
- [ ] Task 5: Implement the page customization framework — a generic CustomizedPage system that applies modifier classes to alter page/params behavior including field visibility, aliases, custom params, and total inclusion control (customization module + tests)
- [ ] Task 6: Implement navigation links pagination — page types that include first/prev/next/last navigation URLs in the response body and optionally as RFC 5988 Link headers (links module + tests)
- [ ] Task 7: Implement async pagination — an async version of paginate that supports awaitable data sources and async items transformers (async paginate + tests)
