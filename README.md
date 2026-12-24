# 🎙️ College Voice

**Ask your course handbook a question out loud. Hear the answer and the page it came from.**

College Voice turns a Course of Study PDF into a browser-based academic assistant. A student can ask about a course code, interrupt a spoken reply, or follow up about a programme without restating the whole question.

> **Student** · How many graded credits does programme AM1 require?
>
> **Answer from the 2024–25 demo handbook** · 158 graded credits. See PDF page 8.

That lookup was verified with the demo handbook. Bring your own searchable PDF to run the project with your college’s curriculum.

## Inside one conversation

```mermaid
flowchart LR
    A[Browser microphone] -->|WebRTC| B[Groq Whisper]
    B --> C[GPT-OSS 20B]
    C -->|search_course_pdf| D[(Local SQLite FTS5 index)]
    P[Course PDFs] -->|pypdf| D
    D -->|Page-numbered evidence| C
    C --> E[Local Kokoro speech]
    E -->|WebRTC| A
```

- **Course lookup.** The search tool recognizes spaced course codes such as `COL 106`, retrieves up to four ranked passages, and carries the source filename and PDF page into the answer.
- **Semester plans.** For matching B.Tech programme and semester tables, the tool extracts course codes and credit totals so the agent can read the requested list aloud.
- **Follow-ups.** Pipecat manages conversation turns and interruptions. Older context is summarized automatically as a conversation grows.

## Run it on your Mac

You’ll need **uv**, **Python 3.13**, a **Groq API key**, and a **text-searchable course PDF**. From the repository root:

```bash
uv venv --python 3.13
uv pip install -r requirements.txt
```

Create a local `.env` file containing `GROQ_API_KEY=your_key_here`. Place your PDF beside `app.py`, then run:

```bash
.venv/bin/python app.py -t webrtc --port 7861
```

Open [Pipecat Playground](http://localhost:7861/client/), click **Connect**, and allow microphone access. You can also type in the conversation box. After setup, double-click **Start College Voice.command** to launch it again. **Disconnect** ends the conversation. **Ctrl+C** in Terminal stops the server.

## Try a question

| Ask | What to listen for |
| --- | --- |
| “What does COL106 cover?” | A short description grounded in the course entry |
| “What courses are listed for semester three of B.Tech in Computer Science and Engineering?” | Course codes for the matching semester table |
| “Where in the handbook can I check that?” | The PDF page behind the answer |

Use programme names and course codes from the edition you supply.

## Where the data goes

The PDF and SQLite index stay on your machine. Groq receives audio for transcription, then conversation context and retrieved excerpts for generation. Kokoro synthesizes the reply locally and may download voice assets on first use. No MOSS account or upload is required.

| If you encounter… | Try this |
| --- | --- |
| Whisper quota reached | Type your question in Playground while transcription quota resets. Chat quota still applies. |
| A scanned handbook or garbled table | Use an OCR-processed copy and check the cited page for table alignment. |
| Stale results after changing documents | Run `.venv/bin/python knowledge.py` from the project folder to rebuild the index. |

## Source map

[`app.py`](app.py) wires together WebRTC, transcription, tool calling and speech playback. [`knowledge.py`](knowledge.py) builds the page index and searches passages and semester tables. The voice pipeline was inspired by [Rupinder Singh’s Pipecat workshop](https://github.com/RupinderSingh1313/AI_Voice_Agents_using_Pipecat).
