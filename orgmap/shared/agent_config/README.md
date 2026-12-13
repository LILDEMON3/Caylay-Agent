Tier: Shared · Agent configuration

| Edit here | What it controls |
| --- | --- |
| [roles.py](roles.py) | Which specialist owns each question |
| [tools/research.py](tools/research.py) | Research tool names, argument models and descriptions |
| [tools/graph.py](tools/graph.py) and [tools/views.py](tools/views.py) | Graph operations and reviewed DuckDB views |
| [tools/helpers.py](tools/helpers.py) | Delegation and MCP tool descriptions |
| [tools/permissions.py](tools/permissions.py) | Role grants, helper presets and read limits |
| [prompts/](prompts/) | Extraction, verification, research, review, context and optimization instructions |
| [skills/research.py](skills/research.py) | Skill text and caveats served to agents |
| [catalog/organization.py](catalog/organization.py) | Default vocabulary and allowed categories |

These are the live definitions. Tool execution stays with the business services and
the DAL. Add an implementation in `bl/research/service.py` when registering a new
research tool. Role policies can remove grants. Existing runs keep pinned prompts,
skills and catalog versions. Review the research fingerprint before changing a live deployment.
