# ObsidianLinks

ObsidianLinks is a project created to make life easier for people who manually create connections between their notes.

The main goal of ObsidianLinks is to automate this process using local embedding AI models. The application analyzes your Obsidian notes, finds semantically related files, and automatically connects them using standard Obsidian links.

## Features

- Automatic semantic search between notes
- Local embedding AI models
- Automatic creation of Obsidian-compatible links
- TUI interface for easier interaction
- Works with an existing Obsidian vault
- Local SQLite + NumPy vector storage (no external database or Docker needed)
- Automatic pruning of stale paths when notes are moved or deleted
- Local progress checkpoints for interrupted runs

## How It Works

ObsidianLinks uses local embedding models to understand the meaning of your notes.  
Instead of matching only exact words, it searches for notes that are connected by meaning and context.

After finding related notes, ObsidianLinks automatically adds links between them using standard Obsidian link syntax.

This helps create a more connected knowledge base without manually searching through files and adding links one by one.

## Requirements

Before running the project, make sure you have:

- Python installed (with `numpy`)
- A local OpenAI-compatible server for embeddings (configured in `script/others/ai_integr.py`)
- An existing Obsidian vault

## Environment Configuration

Before starting the application, configure the `.env` file.

The most important value is `BASE_DIR`, which should point to the current location of your Obsidian vault.

Example:

```env
BASE_DIR=/path/to/your/obsidian/vault
TARGET_DIR=/path/to/notes/to/process
STORE_FILES=/path/to/notes/used/for/links
EMBEDDING_MODEL=text-embedding-qwen3-embedding-8b
# Optional: custom path for the local SQLite vector store (default: data/vectors.db)
VECTOR_DB_PATH=/path/to/vectors.db
```

In VS Code, open `main.py` and click **Run Python File**. The launcher uses the
local `.venv` when available. You can also run `python main.py` from the project root.

Tasks run locally in file order. Link creation indexes the notes first, then
adds links. The progress bar counts both passes. If interrupted, run the same
operation with the same directories to resume. The `.queue/` directory stores
file paths and progress, and completed runs remove their checkpoints.
