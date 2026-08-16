#!/usr/bin/env python3
"""
Antigravity Skill Scaffolder Utility
Automates the creation of standard-compliant Antigravity skills.
"""

import os
import sys
import argparse

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

SKILL_TEMPLATE = """---
name: {name}
description: >-
  {description}
---

# {title}

{overview}

## Prerequisites

- [List any required dependencies, tools, or permissions]

## Step-by-Step Workflow

1. **Step 1: Preparation**
   - Describe preparation step.

2. **Step 2: Execution**
   - Describe primary action.

3. **Step 3: Verification & Quality Check**
   - Detail how to verify that the task was completed successfully.

## Additional References

- [Technical Details](./references/guide.md)
"""

REFERENCE_TEMPLATE = """# Technical Reference: {title}

Detailed background information, edge cases, parameters, and manual procedures.
This file is read on demand via progressive disclosure.
"""

def create_skill(name, description, title=None, target_dir=None, with_subdirs=True):
    name = name.strip().lower().replace(" ", "-").replace("_", "-")
    title = title or name.replace("-", " ").title()
    description = description.strip()
    overview = f"Expert guide and procedures for {title}."

    if not target_dir:
        # Default to .agents/skills in current repository
        target_dir = os.path.join(os.getcwd(), ".agents", "skills", name)
    else:
        target_dir = os.path.join(target_dir, name)

    os.makedirs(target_dir, exist_ok=True)

    if with_subdirs:
        for sub in ["scripts", "references", "examples", "resources"]:
            os.makedirs(os.path.join(target_dir, sub), exist_ok=True)

    skill_file = os.path.join(target_dir, "SKILL.md")
    content = SKILL_TEMPLATE.format(
        name=name,
        description=description,
        title=title,
        overview=overview
    )

    with open(skill_file, "w", encoding="utf-8") as f:
        f.write(content)

    if with_subdirs:
        ref_file = os.path.join(target_dir, "references", "guide.md")
        with open(ref_file, "w", encoding="utf-8") as f:
            f.write(REFERENCE_TEMPLATE.format(title=title))

    print(f"Skill '{name}' created successfully at: {target_dir}")
    print(f"Main instruction file: {skill_file}")
    return target_dir

def main():
    parser = argparse.ArgumentParser(description="Scaffold a new Antigravity Skill")
    parser.add_argument("name", help="Name of the skill (lowercase-with-hyphens)")
    parser.add_argument("--desc", required=True, help="Description explaining when to use this skill")
    parser.add_argument("--title", help="Human-readable title (defaults to capitalized name)")
    parser.add_argument("--dir", help="Base directory (defaults to ./.agents/skills/)")
    parser.add_argument("--minimal", action="store_true", help="Do not create optional subdirectories")

    args = parser.parse_args()
    create_skill(
        name=args.name,
        description=args.desc,
        title=args.title,
        target_dir=args.dir,
        with_subdirs=not args.minimal
    )

if __name__ == "__main__":
    main()
