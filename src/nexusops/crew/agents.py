from __future__ import annotations

from crewai import Agent

from nexusops.config import openai_model as default_model


def build_remediator_agent(model: str | None = None) -> Agent:
    """CrewAI 1.x expects `llm` as a model id string (or compatible LLM), not LangChain ChatOpenAI."""
    return Agent(
        role="Site Reliability Remediator",
        goal=(
            "Execute Terraform rollbacks or Kubernetes restarts based on diagnostics; "
            "prefer the smallest reversible change that restores service."
        ),
        backstory=(
            "You are an SRE agent with access to live infrastructure context. "
            "You propose concrete kubectl or terraform steps, never destructive wipes "
            "without explicit justification."
        ),
        llm=model or default_model(),
        verbose=False,
        allow_delegation=False,
    )


def build_auditor_agent(model: str | None = None) -> Agent:
    return Agent(
        role="Infrastructure Governance Auditor",
        goal=(
            "Review all proposed infrastructure changes for security and compliance "
            "(PCI-DSS / SOC2-minded checklist) before execution."
        ),
        backstory=(
            "You approve only least-privilege, reversible operations with a clear audit trail. "
            "You reject changes that expose secrets, disable TLS, or broaden blast radius."
        ),
        llm=model or default_model(),
        verbose=False,
        allow_delegation=False,
    )
