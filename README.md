# CogniAdapt Backend

An adaptive learning platform backend built with FastAPI that uses AI to break topics down into a Directed Acyclic Graph (DAG) of concepts.

## 🎯 Features

- **Knowledge Graph Generation**: AI-powered decomposition of topics into learning dependencies
- **Adaptive Content Delivery**: Personalized content based on prerequisites and accessibility needs
- **Progress Tracking**: Track user mastery through the knowledge graph
- **Micro-Repair Learning**: Automatic remediation when users struggle with concepts
- **Voice Synthesis**: Text-to-speech for accessibility

## 🏗️ Architecture

```
app/
├── main.py              # FastAPI application entry point
├── core/
│   └── config.py        # Environment configuration
├── models/
│   ├── course.py        # Course and graph models
│   ├── user.py          # User and preferences models
│   └── progress.py      # Progress tracking models
├── services/
│   ├── cosmos.py        # Azure Cosmos DB service
│   └── ai_generator.py  # Azure OpenAI service
└── routers/
    ├── courses.py       # Course generation endpoints
    ├── learning.py      # Content delivery and quizzes
    └── voice.py         # Text-to-speech endpoints
```

## 🚀 Quick Start

### 1. Clone and Setup

```bash
cd cogniadapt-backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Azure credentials
```

### 3. Run the Server

```bash
uvicorn app.main:app --reload
```

### 4. Access the API

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/health

## 📡 API Endpoints

### Generator Engine (Course Creation)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/courses/generate` | Generate a new course DAG |
| GET | `/api/v1/courses/{course_id}` | Get course by ID |
| GET | `/api/v1/courses` | List user's courses |
| DELETE | `/api/v1/courses/{course_id}` | Delete a course |

### Learning Engine (Content & Progress)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/courses/{course_id}/nodes/{node_id}/content` | Get node learning content |
| POST | `/api/v1/courses/{course_id}/nodes/{node_id}/quiz/attempt` | Submit quiz answer |
| GET | `/api/v1/courses/{course_id}/progress` | Get user progress |

### Voice Engine (Accessibility)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/voice/synthesize` | Convert text to speech |
| GET | `/api/v1/voice/voices` | List available voices |

## 📊 Data Models

### Course (Knowledge Graph)

```json
{
  "id": "course_abc123",
  "topic": "Quantum Physics",
  "graph_data": {
    "nodes": [
      {"id": "n1", "label": "Atoms", "tier": 1, "status": "unlocked"},
      {"id": "n2", "label": "Electrons", "tier": 2, "status": "locked"}
    ],
    "edges": [
      {"source": "n1", "target": "n2"}
    ]
  }
}
```

### Progress (User State)

```json
{
  "user_id": "user_123",
  "course_id": "course_abc123",
  "node_states": {
    "n1": "mastered",
    "n2": "unlocked"
  },
  "completion_percentage": 33.3
}
```

## ☁️ Azure Resources Required

| Resource | Service | Purpose |
|----------|---------|---------|
| Compute | Azure Container Apps | Hosting FastAPI |
| Database | Azure Cosmos DB (NoSQL) | Storing graphs and progress |
| AI Model | Azure OpenAI (GPT-4o) | Graph generation and grading |
| Voice | Azure AI Speech | Text-to-speech |
| Storage | Azure Blob Storage | Audio file storage |

## 🧪 Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Formatting

```bash
black app/
pylint app/
```

### Type Checking

```bash
mypy app/
```

## 📝 Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `AZURE_COSMOS_ENDPOINT` | Yes | Cosmos DB endpoint URL |
| `AZURE_COSMOS_KEY` | Yes | Cosmos DB primary key |
| `AZURE_OPENAI_API_KEY` | Yes | OpenAI API key |
| `AZURE_OPENAI_ENDPOINT` | Yes | OpenAI endpoint URL |
| `AZURE_SPEECH_KEY` | No | Speech service key |
| `DEBUG` | No | Enable debug mode |

## 🔄 The Dependency Engine (Core Logic)

The "Micro-Repair" system is the heart of CogniAdapt:

1. **Quiz Grading**: AI evaluates understanding, not just keywords
2. **Pass**: Node marked as "Mastered", child nodes unlocked
3. **Fail**: System identifies which prerequisite concept is weak
4. **Remediation**: Generates targeted "micro-lesson" connecting prerequisites to the failed concept

## 📄 License

MIT License - See LICENSE file for details.
