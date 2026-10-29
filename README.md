# Adversarial Consensus

Multi-agent debate pipeline (Generator / Prosecutor / Judge) for reducing
LLM hallucination on FAA Airworthiness Directives.

See [`PROJECT.md`](./PROJECT.md) for the full scope, stack, and current
status — that file is the source of truth, kept up to date as decisions
change.

## Setup
1. `cp .env.example .env` and add your Groq API key
2. `pip install -r requirements.txt`
3. Install [Ollama](https://ollama.com), pull `mistral:7b-instruct` and
   `qwen2.5:7b-instruct`
4. See `/docs` for build order