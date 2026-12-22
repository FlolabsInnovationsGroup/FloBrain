"""Paste-in prompts, word for word from docs/research-brief.md."""

PASTE_IN_PROMPTS = {
    "chatgpt": """\
I want to copy what you remember about me into my own memory store, using the import_memories tool I connected.
1. List every saved memory and everything in your memory summary about me: response preferences, personal details, projects, goals, tools, corrections. Use my wording. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers.
2. Show me the numbered list and total, and wait for my OK.
3. Call import_memories with source "chatgpt", at most 25 memories per call, until all are sent. Each has content (one fact, with date if known), title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
4. Report: listed, sent, created, duplicates, rejected with reasons. Say whether the list is complete or what you could not access. If a call fails or is blocked, tell me and print the unsent items in a code block.""",
    "claude": """\
Write out your memories of me verbatim, exactly as they appear in your memory, covering every topic. Number them and give the total. Do not summarize, merge, skip or invent. Leave out passwords and ID or payment numbers. Wait for my OK.
Then call import_memories with source "claude", at most 25 memories per call, until all are sent. Split long topics into single facts. Each has content, title (under 10 words), type ("chunk" for facts, "summary" for overviews, "interaction" for events, "workflow" for how I do things) and importance (0 to 1).
Finish with: listed, sent, created, duplicates, rejected with reasons, and whether anything was left out. Print any unsent items in a code block.""",
}
