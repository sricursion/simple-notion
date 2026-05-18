# Simple Notion AI Notes

A small Python GUI MVP for creating, editing, saving, organizing, and querying notes with DigitalOcean's OpenAI-compatible LLM API.

## Features

- Tkinter desktop GUI with a Notion-style layout: note list, editor, and AI assistant panel.
- SQLite storage in `data/notes.db`.
- Create, edit, save, delete, search, and tag notes.
- Ask questions across relevant saved notes, the current note, or all notes.
- DigitalOcean Serverless Inference chat-completions integration.
- No third-party Python packages required.

## Run

```powershell
python app.py
```

The app creates `data/notes.db` automatically.

## Configure DigitalOcean LLM

Create a `.env` file in this folder:

```env
DIGITALOCEAN_LLM_API_KEY=your_model_access_key
DIGITALOCEAN_LLM_MODEL=llama3.3-70b-instruct
```

Optional endpoint override:

```env
DIGITALOCEAN_LLM_ENDPOINT=https://inference.do-ai.run/v1/chat/completions
```

The default endpoint is `https://inference.do-ai.run/v1/chat/completions`. You can also set `MODEL_ACCESS_KEY` or `DIGITALOCEAN_TOKEN` instead of `DIGITALOCEAN_LLM_API_KEY`.

## Verify

```powershell
python app.py --check
python -m unittest discover -s tests
python -m py_compile app.py notion_ai\db.py notion_ai\llm.py notion_ai\search.py notion_ai\ui.py
```

## Notes

DigitalOcean's serverless inference API expects a bearer token, a model ID, and a `messages` array. The app retrieves the most relevant local notes, sends that context with the user's question, and asks the model to answer only from saved notes.
