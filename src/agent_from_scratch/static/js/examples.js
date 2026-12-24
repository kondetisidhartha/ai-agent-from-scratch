// A real run with llama3.2:3b, shown on the public page, where no LLM is available.
// The text is samples/remote-work.txt.

export const EXAMPLE_RUN = {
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
