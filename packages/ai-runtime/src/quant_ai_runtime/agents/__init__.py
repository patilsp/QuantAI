"""Six specialized strictly advisory agents for Quant AI."""

from quant_ai_runtime.agents.chief_analyst import ChiefMarketAnalystAgent
from quant_ai_runtime.agents.engineering_agent import EngineeringMaintenanceAgent
from quant_ai_runtime.agents.news_agent import NewsIntelligenceAgent
from quant_ai_runtime.agents.options_agent import OptionsAnalystAgent
from quant_ai_runtime.agents.research_agent import StrategyResearchAgent
from quant_ai_runtime.agents.technical_agent import TechnicalAnalystAgent
from quant_ai_runtime.runtime import AdvisoryAgent, AgentName


def build_default_agents() -> dict[AgentName, AdvisoryAgent]:
    """Return the canonical registry of all 6 specialized advisory agents."""
    return {
        AgentName.CHIEF_MARKET_ANALYST: ChiefMarketAnalystAgent(),
        AgentName.NEWS_INTELLIGENCE_AGENT: NewsIntelligenceAgent(),
        AgentName.TECHNICAL_ANALYST_AGENT: TechnicalAnalystAgent(),
        AgentName.OPTIONS_ANALYST_AGENT: OptionsAnalystAgent(),
        AgentName.STRATEGY_RESEARCH_AGENT: StrategyResearchAgent(),
        AgentName.ENGINEERING_MAINTENANCE_AGENT: EngineeringMaintenanceAgent(),
    }


__all__ = [
    "ChiefMarketAnalystAgent",
    "EngineeringMaintenanceAgent",
    "NewsIntelligenceAgent",
    "OptionsAnalystAgent",
    "StrategyResearchAgent",
    "TechnicalAnalystAgent",
    "build_default_agents",
]
