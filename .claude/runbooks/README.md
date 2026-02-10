# Runbooks

Incident response procedures for common failure scenarios.

## Severity levels

| Level | Response time | Examples |
|-------|--------------|----------|
| P1 | Immediate | Service down |
| P2 | < 1 hour | Major feature broken |
| P3 | < 4 hours | Minor feature broken |

## Contents

| Runbook | Severity | Scenario |
|---------|----------|----------|
| `service-down.md` | P1 | Main service unavailable |
| `database-issues.md` | P1-P2 | Database problems |
| `external-api-down.md` | P2 | Third-party API unavailable |
| `high-error-rate.md` | P2 | Elevated error rates |
| `performance-degradation.md` | P3 | Slow responses |

## Usage

1. Identify the incident type
2. Open the relevant runbook
3. Follow the steps
4. Document in post-mortem
