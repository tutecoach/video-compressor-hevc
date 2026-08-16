# Antigravity Skills Specification & Core Principles

## 1. What is an Antigravity Skill?

A **Skill** in Google Antigravity (AGY) is a modular package of domain knowledge, procedures, and executable helpers designed to extend the agent's capabilities on-demand.

Skills act as expert runbooks or cheatsheets. Rather than relying on general model knowledge, a skill equips the agent with exact, repeatable workflows tailored to a project, service, or tool.

---

## 2. Directory Hierarchy and Discovery

Antigravity discovers skills automatically by walking up the directory tree from the current working directory to the project repository root.

### Standard Locations

1. **Workspace / Project Skills (Recommended)**:
   - `.agents/skills/<skill-name>/`
   - `.agent/skills/<skill-name>/`
   - `_agents/skills/<skill-name>/`
2. **Global User Skills**:
   - `~/.gemini/config/skills/<skill-name>/`
3. **Built-in System Skills**:
   - Bundled with Antigravity.

### Internal Folder Layout

```text
<skill-name>/
├── SKILL.md          # MANDATORY: Main instruction file with YAML frontmatter
├── scripts/          # OPTIONAL: Executable helper scripts (.py, .sh, .bat, etc.)
├── references/       # OPTIONAL: Detailed technical manuals, specs, and docs
├── examples/         # OPTIONAL: Code samples and reference outputs
└── resources/        # OPTIONAL: Static assets, schemas, configs, or templates
```

---

## 3. The Frontmatter Standard (`SKILL.md`)

Every `SKILL.md` must start with a YAML frontmatter block:

```yaml
---
name: lowercase-kebab-case-name
description: >-
  Concise explanation written in third-person detailing WHAT this skill does
  and EXACTLY WHEN the agent should activate it.
---
```

### Critical Rules for Frontmatter
1. **`name`**:
   - Must be unique and in `kebab-case` (e.g. `docker-deploy`, `api-tester`, `data-migrator`).
   - Match the parent folder name.
2. **`description`**:
   - **Crucial**: The agent reads *only* this description during initialization to decide whether to load the skill.
   - Must explicitly list the triggers, keywords, and scenarios (e.g. *"Use this skill when the user asks to debug Kafka consumer lag, inspect partition offsets, or restart pipeline workers."*).
   - Use third-person voice.

---

## 4. Progressive Disclosure Architecture

To keep the agent's context window lightweight and prevent hallucinations:
1. **Lightweight Core (`SKILL.md`)**:
   - Keep the main instruction file concise (~50-200 lines).
   - Define the high-level workflow, decision trees, and validation steps.
2. **On-Demand Depth (`references/`)**:
   - Move large API schemas, extensive documentation, and edge-case lists into `references/*.md`.
   - Link to them relatively in `SKILL.md` (e.g. `[See API Guide](./references/api_reference.md)`).
   - The agent will only view those files if the active task specifically requires it.
3. **Automated Helpers (`scripts/`)**:
   - Encapsulate tedious command sequences, parsing logic, or API queries into helper scripts.
   - Mention them in `SKILL.md` so the agent can execute them directly via `run_command`.

---

## 5. Quality Checklist for Skills

- [ ] Does the `SKILL.md` contain valid YAML frontmatter?
- [ ] Is the `description` specific about triggers and use cases?
- [ ] Are relative links between `SKILL.md`, `references/`, and `scripts/` valid?
- [ ] Does the workflow include explicit validation / verification steps?
- [ ] Does the skill avoid repeating basic generic programming advice?
