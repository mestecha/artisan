# Lightweight Agent Orchestration Framework

Simplified CrewAI-inspired framework for orchestrating AI agents to generate code artifacts.

## 🚀 Quick Start

### 1. Setup

```bash
# Activate virtual environment
source .venv/bin/activate

# Dependencies (if needed)
uv pip install pyyaml pydantic litellm
```

### 2. Configure API

Ensure environment variables are set:
```bash
AZURE_API_KEY=your_key
AZURE_API_BASE=https://your-endpoint.openai.azure.com
AZURE_API_VERSION=2024-02-01
```

### 3. Run Example

```bash
cd server
python run_example.py
```

Generates SQL schema from use case → saves to `categories/web/workflow_1/outputs/`

### 4. Test

```bash
cd server
python tests/test_simple_workflow.py  # Mock test (no API costs)
```

## 📖 How It Works

### Agents (`agents.yaml`)
```yaml
data_architect:
  role: Data Model Architect
  goal: Extract entity models
  backstory: Expert in database design
  max_rpm: 30
  max_execution_time: 120
```

### Tasks (`tasks.yaml`)
```yaml
extract_entities:
  description: "Extract entities from: {use_case}"
  expected_output: "JSON with entities array"
  agent: data_architect
  output_json: outputs/entities.json
  context: []  # Or list of task IDs to use as context
```

### Crew (Python)
```python
from src.crew import Crew

crew = Crew(tasks=[task1, task2], process="sequential")
result = crew.kickoff({"use_case": "Build a blog"})
print(result.final_output)
```

### Flow (Python)
```python
from src.flow import Flow, start, listen

class WebFlow(Flow):
    @start()
    def load_config(self):
        # Load YAML configs
        pass
    
    @listen(load_config)
    def execute_crew(self):
        crew = Crew(...)
        crew.kickoff(...)

flow = WebFlow()
flow.kickoff()
```

## 📁 Structure

```
server/
  src/                    # Framework
  categories/web/workflow_1/  # Example workflow
    main.py               # Flow implementation
    crews/web_generation/
      config/
        agents.yaml       # Agent definitions
        tasks.yaml        # Task definitions
    samples/              # Reference files
    outputs/              # Generated files
  tests/                  # Tests
  README.md               # This file
  CLAUDE.md               # Technical docs
```

## 🎯 Supported Features

**Agent Attributes:**
- `role`, `goal`, `backstory` - Personality
- `llm` - Model override
- `max_rpm` - Rate limiting
- `max_execution_time` - Timeout
- `step_callback` - Monitoring

**Task Attributes:**
- `description`, `expected_output` - Task definition
- `agent` - Agent assignment
- `context` - Task dependencies
- `output_file`, `output_json` - Output paths
- `guardrail` - Validation
- `samples` - Reference files

## 🔧 Troubleshooting

**Imports fail?**
```bash
source .venv/bin/activate
```

**Model not found?**
Use deployment name: `gpt-4o` not `azure/gpt-4o`

**Rate limiting?**
Increase `max_rpm` in agents.yaml

## 📚 Documentation

- **README.md** - This file (user guide)
- **CLAUDE.md** - Full technical specification

---

**Version:** 1.0.0  
**Last Updated:** October 3, 2025
