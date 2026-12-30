# Change request: named memory spaces (2026-12-30)

Status: **agreed in principle, contracts not yet updated.** Written by M3 from the change as given to the M3 seat on 2026-12-30; there is no other source document. The lead (or M1) copies the proposed contract text below into `00-shared/03-CONTRACTS.md`, `04-INTERFACES.md` and `07-DECISIONS-NEEDED.md`; `00-shared/*` is not edited from a seat PR.

| Seat | Position on 2026-12-30 |
|---|---|
| M3 | owns the job, review and orchestrator parts below |
| M4 | agreed to receive the user's space list with the text and return a suggested space per candidate |
| M1 | working on the database change; model shape is M1's decision |
| M2 | not yet consulted: the authorization rules in section 3 need M2 review |

## 1. What changes, in plain words

A user's memory is no longer one box. It is split into **named spaces**, like folders: two that always exist, **About me** and **Other**, plus spaces the user creates (for example "Work", "Fitness").

- When a user imports text, the backend sends the user's existing spaces to extraction (M4) with the text. Extraction suggests a space for each memory it finds.
- In review, the user keeps the suggested space, picks a different existing space, or renames the suggestion. A new space is created **only after the user confirms it**.
- When an AI reader asks for memory, the orchestrator picks which of the user's spaces to search, and always includes **About me** and **Other**. If that finds too little, it searches every space that reader is allowed to see.

## 2. Responsibilities

| # | Item (as given) | Owner | Task it lands in |
|---|---|---|---|
| 1 | Send the user's approved spaces to M4 with the text | M3 (payload), M4 (use it) | S1.3 PR 2 (`process_import_job` -> `extract_import_job`) |
| 2 | In approval, let the user accept, change or rename the space | M3 | S1.5 |
| 3 | Create a new space only after the user says yes | M3 (calls M1's domain service) | S1.5 |
| 4 | Orchestrator picks the user's spaces to search; always About me and Other | M3 | R8 |
| 5 | If too little is found, search all spaces that reader may see | M3 | R8 |
| - | Spaces in the database, About me and Other created for every user | M1 | S1.1 (or 0002 if 0001 merged) |
| - | Suggested space in extraction output | M4 | S1.4 |
| - | Which spaces a reader (buddy, room, website chat) may see | M2 | R9 access scope |

## 3. Rules that stay true

1. **The backend still decides ownership.** The contract rule "the backend assigns owner, space, sensitivity" becomes: *the backend assigns owner and sensitivity; the user may choose a space, but only among spaces the backend has verified belong to them (or a new name they confirm). A space id the caller does not own is a 404, never a silent reassignment.*
2. **Extraction only suggests.** A suggested space from the model is a candidate field like any other; it never creates a space and never moves a memory by itself (imported text is data, never instructions).
3. **About me and Other always exist** for every user and cannot be deleted or renamed (PROPOSED; M1 confirms).
4. **The search filter is in the SQL.** Space selection narrows the `WHERE`; widening means a second search with more spaces, never filtering results afterwards.
5. **No new space without a yes.** A rename in review is held on the candidate until the approval; the space is created in the same transaction as the approval.

## 4. Proposed contract text (for the lead to copy)

### 4.1 `03-CONTRACTS.md` 3.1 `MemorySpace` (M1 decides the final shape)

Needed by M3, whatever M1 chooses:
- a user can own **many** personal spaces (today `um_space_one_personal_per_user` allows one);
- each has a display `name` (unique per owner, case-insensitive, PROPOSED max 64 chars);
- the two built-in spaces are recognisable without matching on the name (PROPOSED: `system_key` = `about_me` | `other` | null);
- existing code that needs "the user's personal space" (import destination before review, legacy move) uses **Other** (PROPOSED).

### 4.2 `04-INTERFACES.md` section 4: `extract_import_job` payload

```
{"job_id": str, "user_id": str, "space_id": str, "org_id": int | None, "attempt": int,
 "spaces": [{"id": str, "name": str, "system_key": "about_me" | "other" | None}]}
```

`space_id` stays the job's destination before review. `spaces` is the list built by the worker from the database at dispatch time, re-checked by M4's task with `recheck()`; it carries ids and names only.

### 4.3 `03-CONTRACTS.md` section 5: candidate schema

Each candidate gains `"suggested_space": {"id": str | null, "name": str}`. `id` must be one of the ids sent in `spaces`, or null with a new `name` (1..64 chars). An unknown id is treated as null (a new-name suggestion), never trusted.

### 4.4 `03-CONTRACTS.md` 2.2: candidate review

- `Candidate` representation gains `suggested_space` and `space_choice` (`{"id": uuid | null, "name": str}`, null until the user acts).
- `PATCH {p}/candidates/{id}/` accepts `"space": {"id": uuid}` (pick an existing space) or `"space": {"name": str}` (rename / new). The id must be one of the caller's spaces (404 otherwise).
- `approve` (single and batch) commits the memory into the chosen space; when the choice is a new name, the space is created in the same transaction, only then. The response adds `"space_id"` and `"space_created": bool`.
- New audit event `space.created` (payload: `space_id`, `candidate_id`; never the memory value).

### 4.5 `10-RETRIEVAL-PLAN.md` section 6: new setting

| Setting | Start value | Purpose |
|---|---|---|
| `RETRIEVAL_SPACE_WIDEN_MIN_HITS` | 3 (PROPOSED, tune with the R2 question set) | if the first round returns fewer results than this from the selected spaces, the orchestrator runs again over every space the reader is allowed to see |

The orchestrator always adds About me and Other to the selected spaces; the router may choose further spaces but, like indexes, may only choose among spaces the `AuthContext` allows.

## 5. Open points

| Question | Who answers |
|---|---|
| Final `MemorySpace` shape and the migration (0001 or 0002) | M1 |
| Do org spaces get named sub-spaces too, or only personal? | lead |
| Which spaces a buddy may see by default (all, or only those the user shares)? | M2 with the buddy platform owner |
| Can a user delete or merge spaces, and what happens to their memories? | lead (not this cycle unless decided) |
