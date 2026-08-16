# Skill Templates & Archetypes

Use these blueprints when designing specialized skills for different domains.

---

## 1. Runbook / Workflow Archetype

Best for deployment, releases, migrations, database management, and maintenance runbooks.

```markdown
---
name: service-deployer
description: >-
  Use this skill when the user wants to deploy, roll back, or verify the status of
  the production or staging microservices.
---

# Microservice Deployment Runbook

Standardized workflow for executing safe and zero-downtime service deployments.

## Pre-Flight Checklist
1. Verify git working tree is clean: `git status`
2. Check current cluster health: `python ./scripts/check_health.py --env prod`

## Deployment Execution Steps
1. **Build Artifacts**:
   - Run `./scripts/build.sh`
2. **Deploy to Target Environment**:
   - Staging: `kubectl apply -f k8s/staging/`
   - Production: Follow [Production Deployment Guide](./references/production_guide.md)
3. **Health Verification**:
   - Verify pods: `kubectl get pods -l app=service`
   - Test endpoints: `curl -f http://api.internal/health`

## Rollback Procedure
If verification fails, execute the rollback instructions in [Rollback Manual](./references/rollback.md).
```

---

## 2. Tool / Integration Archetype

Best for integrating with custom internal CLI tools, APIs, or specialized SDKs.

```markdown
---
name: ffmpeg-video-pipeline
description: >-
  Use this skill when processing, converting, analyzing, or compressing audio/video files
  using FFmpeg and custom media pipelines.
---

# FFmpeg Video Processing Pipeline

Procedures for inspecting and optimizing media assets.

## Quick Reference Commands
- **Probe media**: `ffprobe -v error -show_entries stream=codec_name,width,height,duration -of json <file>`
- **Convert to HEVC**: `ffmpeg -i <in> -c:v libx265 -crf 24 -c:a copy <out>`

## Detailed Procedures
- [Encoding Presets and Codec Matrix](./references/codec_matrix.md)
- [Quality Control Verification Script](./scripts/qc_probe.py)
```

---

## 3. Code Quality & Audit Archetype

Best for linting, security audits, architecture reviews, and test suites.

```markdown
---
name: security-audit
description: >-
  Use this skill when performing security reviews, dependency vulnerability scanning,
  or secret leak detection on the repository.
---

# Security & Compliance Audit

## Audit Sequence
1. Scan for leaked secrets: `python ./scripts/scan_secrets.py`
2. Audit third-party packages: `npm audit` / `pip audit`
3. Static code analysis: [Security Checklist](./references/security_checklist.md)
```
