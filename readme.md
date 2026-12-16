# WhoAmI — Personal Time Intelligence App

## Overview
WhoAmI is a self-reflection and time-tracking system.

It lets you log how your day is split between roles (DevOps, Family, Health, etc.)
through a Telegram bot, stores the data in a database, and uses an AI service
to talk about your entries.

## Tech Stack
- Python, FastAPI
- SQLite (WAL mode, foreign keys) + JSON files on a persistent Docker volume
- Telegram Bot (python-telegram-bot)
- AI service (Groq API, Llama 3.3 70B)
- Docker, Docker Compose

## Architecture
```text
User → Telegram Bot → FastAPI API → SQLite / JSON (Docker volume)
                    ↘ AI Service ↗
```

Three containers managed by Docker Compose:

| Service     | Role                                          |
|-------------|-----------------------------------------------|
| `api`       | FastAPI backend, REST API, HTML test page      |
| `bot`       | Telegram bot: `/start`, `/today`, `/add`, chat |
| `whoami-ai` | AI layer that reads data from the API          |

## Features implemented
- Dockerized multi-service setup with Docker Compose
- Persistent volume storage (SQLite + JSON)
- Environment-based configuration (`.env`)
- REST API with CRUD for roles and daily time segments
- Telegram bot interface
- AI assistant layer
- HTML test interface

## Run
Create a `.env` file:
```bash
APP_PORT=8000
TELEGRAM_BOT_TOKEN=your-telegram-bot-token
GROQ_API_KEY=your-groq-api-key
```
Then start everything:
```bash
docker compose up -d --build
```

## Roadmap
- Dashboard visualization
- CI/CD pipeline (GitHub Actions)
- Monitoring and logging (Prometheus, Grafana)
