#!/usr/bin/env python3
"""
Antigravity Skill Validator Utility
Validates that a skill adheres to Antigravity guidelines, YAML frontmatter standards,
and progressive disclosure principles.
"""

import os
import sys
import re
import argparse

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

def parse_frontmatter(content):
    if not content.startswith("---"):
        return None, "File does not start with YAML frontmatter delimiter '---'."
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None, "Malformed YAML frontmatter: missing closing '---'."
    
    yaml_text = parts[1].strip()
    body_text = parts[2]

    # Simple regex parse for name & description
    name_match = re.search(r"^name:\s*([^\r\n]+)", yaml_text, re.MULTILINE)
    name = name_match.group(1).strip() if name_match else None

    # Multi-line description support
    desc_match = re.search(r"^description:\s*(?:>-\s*|>\s*|\|\s*)?\r?\n?([\s\S]+?)(?=\n[a-zA-Z0-9_-]+:|$)", yaml_text, re.MULTILINE)
    if desc_match:
        desc = " ".join([line.strip() for line in desc_match.group(1).strip().splitlines() if line.strip()])
    else:
        desc_single = re.search(r"^description:\s*([^\r\n]+)", yaml_text, re.MULTILINE)
        desc = desc_single.group(1).strip() if desc_single else None

    return {
        "name": name,
        "description": desc,
        "raw_yaml": yaml_text,
        "body": body_text
    }, None

def validate_skill_dir(skill_dir):
    errors = []
    warnings = []

    if not os.path.isdir(skill_dir):
        return [f"Directory not found: {skill_dir}"], []

    skill_md = os.path.join(skill_dir, "SKILL.md")
    if not os.path.exists(skill_md):
        return [f"Missing required 'SKILL.md' in {skill_dir}"], []

    try:
        with open(skill_md, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return [f"Failed to read SKILL.md: {e}"], []

    frontmatter, err = parse_frontmatter(content)
    if err:
        errors.append(err)
        return errors, warnings

    name = frontmatter.get("name")
    desc = frontmatter.get("description")

    # Name checks
    if not name:
        errors.append("Frontmatter missing required 'name' field.")
    else:
        name_clean = name.strip("\"'")
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", name_clean):
            warnings.append(f"Skill name '{name}' should be lowercase alphanumeric with hyphens (kebab-case).")
        folder_name = os.path.basename(os.path.abspath(skill_dir))
        if folder_name != name_clean:
            warnings.append(f"Folder name '{folder_name}' differs from skill name '{name_clean}'.")

    # Description checks
    if not desc:
        errors.append("Frontmatter missing required 'description' field.")
    else:
        if len(desc) < 20:
            warnings.append("Description is very short. Describe clearly WHAT the skill does and WHEN to trigger it.")
        if "you" in desc.lower()[:30]:
            warnings.append("Description should ideally be written in third-person (e.g. 'Use this skill when...', 'Provides workflows for...').")

    # Body checks
    body = frontmatter.get("body", "")
    if len(body.strip()) < 50:
        warnings.append("Skill body appears very short. Include clear step-by-step instructions.")

    # Check relative links
    links = re.findall(r"\[([^\]]+)\]\(([^)]+)\)", body)
    for text, link in links:
        if not link.startswith(("http://", "https://", "mailto:", "#", "file://", "conversation://")):
            # Local link
            target_path = os.path.normpath(os.path.join(skill_dir, link.split("#")[0]))
            if not os.path.exists(target_path):
                warnings.append(f"Broken relative link in SKILL.md: '{link}' -> '{target_path}' not found.")

    return errors, warnings

def main():
    parser = argparse.ArgumentParser(description="Validate an Antigravity Skill")
    parser.add_argument("path", help="Path to the skill directory or SKILL.md file")
    args = parser.parse_args()

    target = args.path
    if os.path.isfile(target):
        target = os.path.dirname(target)

    print(f"Validating skill at: {target} ...")
    errors, warnings = validate_skill_dir(target)

    if errors:
        print("\n[FAIL] ERRORS:")
        for e in errors:
            print(f"  - {e}")
    else:
        print("\n[PASS] Frontmatter & Structure: OK")

    if warnings:
        print("\n[WARN] WARNINGS / SUGGESTIONS:")
        for w in warnings:
            print(f"  - {w}")
    else:
        print("[PASS] No warnings found. Skill is ready!")

    if errors:
        sys.exit(1)

if __name__ == "__main__":
    main()
