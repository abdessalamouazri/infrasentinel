"""InfraSentinel: an agent that watches a water network through IoT sensors."""
from infrasentinel.agent import AgentResult, run_agent
from infrasentinel.bridge import BridgeResult, run_bridge
from infrasentinel.config import Settings
from infrasentinel.repository import CsvRepository

__version__ = "0.2.0"
__all__ = ["AgentResult", "BridgeResult", "CsvRepository", "Settings", "run_agent", "run_bridge"]
