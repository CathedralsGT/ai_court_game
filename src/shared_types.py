from dataclasses import dataclass, field
from typing import Dict, List, Optional

# ==========================================
# 全局数据契约声明 (Global Data Contracts)
# ==========================================

@dataclass
class Evidence:
    id: str
    name: str
    description: str
    is_unlocked: bool = False

@dataclass
class WitnessState:
    witness_id: str
    memory: str
    personality: str
    hidden_goal: str
    stress: int = 0
    trust: int = 5
    is_broken: bool = False
    presented_evidence: List[str] = field(default_factory=list)

@dataclass
class TruthMatrix:
    murderer: str
    weapon: str
    time: str

@dataclass
class ScenarioConfig:
    scenario_id: int
    title: str
    background_story: str
    truth: TruthMatrix
    initial_evidence: Dict[str, Evidence]
    initial_witnesses: Dict[str, WitnessState]
    vulnerability_matrix: Dict[str, Dict[str, int]]
    max_turns: int = 20