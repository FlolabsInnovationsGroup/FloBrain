# Change request: named memory spaces (2026-12-30, corrected 2026-12-31)

Status: **built by M1 (data) and M3 (jobs, review, retrieval) in the stacked PRs; contracts not yet updated.** Written by M3. The lead (or M1) copies the contract text in section 4 into `00-shared/03-CONTRACTS.md` and `04-INTERFACES.md`; `00-shared/*` is not edited from a seat PR.

**Correction (2026-12-31).** The first version of this note proposed several `MemorySpace` rows per user. M1 built it differently, and this note now describes what was built:
- A user still has **one** `MemorySpace` (the owner's container that every permission check uses).
- The "spaces" the user sees are **`MemoryCategory`** rows (`um_memory_categories`) inside it: areas of life such as Work or Health. In code they are called *categories*; in the app and the API they are called *spaces*.
- `CanonicalMemory.category` points at one of them. A candidate keeps the suggested name as text (`category`, `space_is_new`) until the user approves.

## 1. What it means, in plain words

- Every new personal space starts with seven areas: **About me**, Academics, Work, Home, Health, Money and **Other** (`services/spaces.py`, M1). The user can add more by approving a suggestion marked new.
- When a user imports text, the worker sends the owner's areas (name and description, at most 100) to extraction (M4) with the text. M4 suggests an area for each candidate, or a new name with `space_is_new: true`.
- In review the user keeps the suggestion, picks another area, or types a new name and marks it new. **A new area is created only when the user approves**, in the same transaction (M1's domain service).
- A suggested name that does not exist and is not marked new falls back to **Other** at approval. A name the user typed that does not exist and is not marked new is refused (400).
- The user can rename an area or change its description. **About me** and **Other** keep their names.
- When an AI reader asks for memory, the orchestrator picks areas whose name or description matches the question, always adds **About me** and **Other**, and searches again over every area when the first round finds fewer than `RETRIEVAL_SPACE_WIDEN_MIN_HITS`.

## 2. Who built what

| Item | Owner | Where |
|---|---|---|
| `MemoryCategory` table, the seven starter areas, `CanonicalMemory.category`, candidate `category` and `space_is_new` | M1 | #419, `models/categories.py`, `services/spaces.py` |
| Approval puts the memory in the chosen area; a new one is created only then | M1 | `services/domain.py` `_category` |
| Send the owner's areas to M4 with the text | M3 | S1.3 PR 2, `tasks/imports.py` `owner_spaces` |
| Suggested area in extraction output | M4 | S1.4 |
| Review: keep, change or type a new area (`PATCH` candidate) | M3 | S1.5, `services/review.py` |
| `GET {p}/spaces/`, `PATCH {p}/spaces/{id}/` (rename, description) | M3 | S1.5, `api/views/spaces.py`, `services/categories.py` |
| Orchestrator picks areas, always About me and Other, widens when too little is found | M3 | R6 / R8, `retrieval/spaces.py`, `retrieval/orchestrator.py` |
| The area filter in the search SQL | M3 (in M2's filter) | R5 wiring, `core/access/filters.py` `in_spaces` |
| Which areas a buddy may see (`BuddyGrant.spaces`) | M2 with the buddy platform owner | R9 |

## 3. Rules that stay true

1. **The backend still decides ownership.** The user chooses an area only inside their own `MemorySpace`; owner, space and sensitivity are never taken from a request. An area id from another owner is 404.
2. **Extraction only suggests.** The suggested area is a candidate field like any other; it never creates an area and never moves a memory.
3. **About me and Other always exist** in a new personal space and keep their names.
4. **The area filter is in the SQL.** Choosing areas narrows the `WHERE`; widening is a second search, never filtering results afterwards.
5. **No new area without a yes.** A typed name is held on the candidate until approval.

## 4. Contract text for the lead to copy

### 4.1 `04-INTERFACES.md`: `/memory/extract` request

The request gains `"spaces": [{"key": str, "description": str}]`, the owner's areas, at most 100. Without it, M4 uses its own seven starter areas.

### 4.2 `03-CONTRACTS.md` section 5: candidate schema

Each candidate draft may carry `"space": str` (1 to 64 characters) and `"space_is_new": bool`. Stored on the candidate as `category` and `space_is_new`. A bad or missing name is stored as "" and becomes Other at approval.

### 4.3 `03-CONTRACTS.md` 2.2: candidate review

- The `Candidate` representation includes `category` and `space_is_new`.
- `PATCH {p}/candidates/{id}/` accepts `tags`, `category` and `space_is_new`. A `category` that is not one of the owner's areas needs `space_is_new: true`, otherwise 400.
- `approve` (single and batch) puts the memory in the chosen area, creating it first when it is marked new.
- New routes: `GET {p}/spaces/` (the owner's areas, for the review screen) and `PATCH {p}/spaces/{id}/` (`name` and or `description`; About me and Other keep their names; a duplicate name is 400; another owner's id is 404).

### 4.4 `10-RETRIEVAL-PLAN.md` section 6: new setting

| Setting | Start value | Purpose |
|---|---|---|
| `RETRIEVAL_SPACE_WIDEN_MIN_HITS` | 3 (PROPOSED, tune with the R2 question set) | if the chosen areas give fewer memory results than this, search again over every area the reader may see |

## 5. Open points

| Question | Who answers |
|---|---|
| An audit event for an area rename (none is recorded today) | lead or M1 |
| Do team spaces get named areas too? The tables allow it; no starter areas are created for teams | lead |
| Which areas a buddy may see by default (all, or only those the user shares)? | M2 with the buddy platform owner |
| Can a user delete or merge areas, and what happens to their memories? | lead (not this cycle unless decided) |
