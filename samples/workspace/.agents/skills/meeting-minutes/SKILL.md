---
name: meeting-minutes
description: Turn rough meeting notes into clean minutes.
---

1. Call read_file with the path of the notes file.
2. Call write_file with the path minutes.md. Write normal Markdown text, not JSON.
   Use the headings # Decisions, # Tasks and # Open questions, each on its own line.
   Under Tasks, write one line per task: person, task, due date.
3. Do not add anything that is not in the notes.
