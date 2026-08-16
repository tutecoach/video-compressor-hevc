---
name: skill-creator
description: >-
  Use this skill when the user wants to create, scaffold, design, update, or validate
  Antigravity skills. Provides step-by-step procedures, directory structures, progressive disclosure
  guidelines, automation scripts, and validation tools following official Antigravity documentation.
---

# Skill Creator for Google Antigravity

This skill acts as an intelligent architect and builder for new Antigravity skills. It guides the creation of modular, high-performance skills that adhere strictly to the Antigravity Customization System standards.

---

## 🛠️ Core Principles of Antigravity Skills

1. **Progressive Disclosure**: Keep the root `SKILL.md` concise and action-oriented. Place exhaustive references, schemas, and extensive manuals into `references/` so they are loaded only on demand.
2. **Deterministic Triggering**: The frontmatter `description` is the only part the agent reads during system discovery. It must clearly state **WHAT** the skill does and **WHEN** it should be activated.
3. **Actionable Automation**: Place reusable CLI scripts, validators, and task helpers inside `scripts/`.
4. **Self-Contained & Verified**: Every skill must include explicit quality-control / verification steps.

---

## 📋 End-to-End Skill Creation Workflow

Follow these 6 steps whenever creating or refining a skill:

### Step 1: Requirements & Scope Definition
- Identify the target domain, task, or tool (e.g., database migration, audio/video encoding, testing pipeline, API integration).
- Define triggering conditions: What specific user requests, keywords, and scenarios should trigger this skill?
- Choose the skill name: Lowercase alphanumeric with hyphens (`kebab-case`, e.g. `docker-deployer`, `hevc-optimizer`).

### Step 2: Scaffold the Skill Directory
Use the bundled helper script to generate the folder structure:

```bash
python .agents/skills/skill-creator/scripts/scaffold_skill.py <skill-name> --desc "<trigger description>"
```

This creates the standard layout in `.agents/skills/<skill-name>/`:
- `SKILL.md` (Main instruction file with YAML frontmatter)
- `scripts/` (Executable helpers)
- `references/` (In-depth manuals, specs, and API docs)
- `examples/` (Reference code and configurations)
- `resources/` (Templates and static assets)

### Step 3: Write the Frontmatter & Instructions (`SKILL.md`)
1. **Frontmatter**:
   ```yaml
   ---
   name: <skill-name>
   description: >-
     Use this skill when [explain scenario, user intent, and keywords].
   ---
   ```
2. **Body Structure**:
   - **Overview**: Brief summary of the skill's purpose.
   - **Prerequisites**: Required tools, environment variables, or CLI binaries.
   - **Step-by-step Workflow**: Clear, numbered instructions with commands and expected outputs.
   - **Verification / Quality Control**: Concrete checks to confirm task success.
   - **References**: Relative links to documents in `references/` and helpers in `scripts/`.

### Step 4: Populate Reference Documentation & Scripts
- If the skill involves complex manuals, choose an archetype from [Skill Templates](./references/templates.md).
- Detailed technical specifications can be found in [Skill Specification](./references/specification.md).
- Place any helper scripts inside `scripts/` (e.g. Python, Bash, or PowerShell).

### Step 5: Validate and Audit the Skill
Run the automated validator to verify frontmatter format, relative link integrity, and naming conventions:

```bash
python .agents/skills/skill-creator/scripts/validate_skill.py .agents/skills/<skill-name>
```

### Step 6: Test Skill Activation
- Verify that the skill is listed in the workspace skills inventory.
- Test by posing a realistic prompt matching the skill's description triggers.

---

## 📚 Bundled Resources & Quick Links

- [Skill Technical Specification](./references/specification.md)
- [Skill Templates & Archetypes](./references/templates.md)
- [Scaffolder CLI Tool](./scripts/scaffold_skill.py)
- [Validator CLI Tool](./scripts/validate_skill.py)
