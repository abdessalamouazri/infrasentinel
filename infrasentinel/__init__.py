"""InfraSentinel: an agent that watches a water network through IoT sensors."""
from infrasentinel.agent import AgentResult, run_agent
from infrasentinel.config import Settings
from infrasentinel.repository import CsvRepository

__version__ = "0.1.0"
__all__ = ["AgentResult", "CsvRepository", "Settings", "run_agent"]
