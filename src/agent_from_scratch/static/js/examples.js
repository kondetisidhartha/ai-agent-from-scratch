// Real runs with llama3.2:3b, shown on the public page, where no LLM is available.
// The text of the first one is samples/remote-work.txt.

export const EXAMPLE_PRIMITIVE = {
  "request": "Summarize this text and save the summary as a PDF",
  "text": "a support team that tried working from home",
  "events": [
    {
      "type": "model",
      "title": "The model replied",
      "text": "{\"tool\": \"summarize_text\", \"arguments\": {\"text_name\": \"source\"}}",
      "at": 1.2,
      "summaries": [],
      "files": []
    },
    {
      "type": "tool",
      "title": "Python ran summarize_text",
      "text": "Saved the summary as the text 'summary_1':\nA support team of twelve people worked from home for three months, with mixed results.\n\n- The team answered customer emails faster, with an average response time falling from nine hours to six hours.\n- Sick days also decreased, from fourteen to nine in the same period.\n- However, some team members struggled with learning the job due to limited face-to-face interaction, and a few experienced poor internet connections.\n- The team lead proposes maintaining the current three days at home setup, with new colleagues spending their first two months in the office and receiving better internet connections.",
      "at": 6.0,
      "summaries": [],
      "files": []
    },
    {
      "type": "model",
      "title": "The model replied",
      "text": "{\"tool\": \"create_pdf\", \"arguments\": {\"title\": \"Summary\", \"text_name\": \"summary_1\"}}",
      "at": 7.7,
      "summaries": [],
      "files": []
    },
    {
      "type": "tool",
      "title": "Python ran create_pdf",
      "text": "Created the PDF 'summary-20261224-142421-bdbb.pdf' from the text 'summary_1'.",
      "at": 7.8,
      "summaries": [],
      "files": []
    },
    {
      "type": "model",
      "title": "The model replied",
      "text": "{\"final_answer\": \"A support team of twelve people worked from home for three months, with mixed results. The team answered customer emails faster, with an average response time falling from nine hours to six hours. Sick days also decreased, from fourteen to nine in the same period. However, some team members struggled with learning the job due to limited face-to-face interaction, and a few experienced poor internet connections. The team lead proposes maintaining the current three days at home setup, with new colleagues spending their first two months in the office and receiving better internet connections.\"}",
      "at": 12.7,
      "summaries": [],
      "files": []
    },
    {
      "type": "answer",
      "title": "Answer",
      "text": "A support team of twelve people worked from home for three months, with mixed results. The team answered customer emails faster, with an average response time falling from nine hours to six hours. Sick days also decreased, from fourteen to nine in the same period. However, some team members struggled with learning the job due to limited face-to-face interaction, and a few experienced poor internet connections. The team lead proposes maintaining the current three days at home setup, with new colleagues spending their first two months in the office and receiving better internet connections.",
      "at": 12.7,
      "summaries": [
        "A support team of twelve people worked from home for three months, with mixed results.\n\n- The team answered customer emails faster, with an average response time falling from nine hours to six hours.\n- Sick days also decreased, from fourteen to nine in the same period.\n- However, some team members struggled with learning the job due to limited face-to-face interaction, and a few experienced poor internet connections.\n- The team lead proposes maintaining the current three days at home setup, with new colleagues spending their first two months in the office and receiving better internet connections."
      ],
      "files": [
        "summary-20261224-142421-bdbb.pdf"
      ]
    }
  ]
};

export const EXAMPLE_GENERIC = {
  "request": "How many lines does sales.csv have?",
  "events": [
    {
      "type": "context",
      "title": "Python prepared the instructions",
      "text": "You are a helpful agent that works with the files in one folder. Use a tool when the request needs\none. Only make the changes the user asked for. When the request is done, answer the user in one or\ntwo sentences.\n\n\nFiles: notes.txt, sales.csv, tasks.md\n\nMemories from earlier. Read one if it can answer the question:\n- memory/office-days.md\n\nRules from the user:\n- Write dates like 2026-03-31.\n- Keep answers short.",
      "at": 0.0,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "model",
      "title": "The model called run_command",
      "text": "{\"command\":\"wc -l \\u003c sales.csv\"}",
      "at": 0.9,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "rejected",
      "title": "Not done",
      "text": "You had not read sales.csv yet. This is what it contains:\nmonth,product,amount\nJanuary,Notebook,1200\nJanuary,Pen,300\nFebruary,Notebook,900\nFebruary,Pen,450\nMarch,Notebook,1500\nMarch,Pen,250\n\n\nIf the answer is written there, answer now. To count or calculate, call run_command again with a command that fits this file. Never calculate yourself.",
      "at": 0.9,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "model",
      "title": "The model answered",
      "text": "The sales.csv file has 6 lines.",
      "at": 1.4,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "rejected",
      "title": "Python rejected this",
      "text": "The number 6 is in no tool result. Get it with run_command. Do not calculate yourself.",
      "at": 1.4,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "model",
      "title": "The model called run_command",
      "text": "{\"command\":\"wc -l \\u003c sales.csv\"}",
      "at": 4.3,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "approval",
      "title": "Allow this command? The user said yes.",
      "text": "wc -l < sales.csv",
      "at": 4.3,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "tool",
      "title": "Python ran run_command",
      "text": "Exit code 0\n7",
      "at": 4.4,
      "approval_id": null,
      "changes": []
    },
    {
      "type": "answer",
      "title": "Answer",
      "text": "The sales.csv file has 7 lines.",
      "at": 4.8,
      "approval_id": null,
      "changes": []
    }
  ],
  "files": [
    {
      "path": "AGENTS.md",
      "text": "- Write dates like 2026-03-31.\n- Keep answers short.\n"
    },
    {
      "path": "memory/office-days.md",
      "text": "# Office days\n\nThe team is in the office on Tuesday and Thursday.\n"
    },
    {
      "path": "notes.txt",
      "text": "call with Anna and Ben, 2026-03-12\nAnna wants the new price list before the workshop. Ben will update it by 2026-03-18.\nworkshop moves to 2026-04-02, everyone agreed\nAnna books the room\nstill open: who pays for lunch\n"
    },
    {
      "path": "sales.csv",
      "text": "month,product,amount\nJanuary,Notebook,1200\nJanuary,Pen,300\nFebruary,Notebook,900\nFebruary,Pen,450\nMarch,Notebook,1500\nMarch,Pen,250\n"
    },
    {
      "path": "tasks.md",
      "text": "# Tasks\n\n- Send the invoice to Anna by Friday\n- Book a room for the workshop\n- Update the price list\n"
    }
  ]
};
