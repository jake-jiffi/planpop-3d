# Agents

Specialized AI agents for different aspects of development.

## Agent Registry

### Strategic Layer
| Agent | Purpose | Invoke when |
|-------|---------|-------------|
| `architect` | System design | Architecture decisions |
| `product-manager` | Feature scoping | Defining requirements |
| `researcher` | Evidence gathering | Need benchmarks/best practices |
| `ux-reviewer` | UX validation | Any user-facing changes |

### Implementation Layer
| Agent | Purpose | Invoke when |
|-------|---------|-------------|
| `implementer` | Write code | Building features |
| `designer` | UI/CSS | Visual design |
| `copywriter` | User content | Writing copy |
| `migration` | DB changes | Schema modifications |
| `seo` | Search optimization | Public pages |

### Quality Layer
| Agent | Purpose | Invoke when |
|-------|---------|-------------|
| `reviewer` | Code review | Before merge |
| `security-agent` | Security audit | Auth, PII, storage |
| `qa` | Test strategy | Test planning |
| `optimizer` | Performance | Slow pages |
| `accessibility` | WCAG compliance | UI changes |
| `api-designer` | API design | New endpoints |
| `data-quality` | Data validation | Pipelines |
| `legal-compliance` | Privacy/legal | PII handling |
| `cost-optimizer` | Cost analysis | External services |

### Testing Layer
| Agent | Purpose | Invoke when |
|-------|---------|-------------|
| `tester-all` | Full test suite | Before release |
| `browser-tester` | E2E visual tests | UI verification |

### Operations Layer
| Agent | Purpose | Invoke when |
|-------|---------|-------------|
| `devops` | Deployment | Releases |
| `incident-response` | Incidents | Production issues |
| `analytics` | Tracking | Adding features |
| `support-agent` | Support | User issues |
| `onboarding-specialist` | First-run | New user flows |
| `docs` | Documentation | Writing docs |

## Usage

Agents are invoked automatically based on task context or explicitly:

```
"Review this code with the security agent"
"Run the optimizer agent on the dashboard page"
```

## Parallel execution

See `.claude/rules/parallelization.md` for which agents can run simultaneously.
