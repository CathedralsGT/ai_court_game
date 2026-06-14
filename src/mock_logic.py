# mock_logic.py
import copy
from typing import Dict, List
from shared_types import Evidence, WitnessState, TruthMatrix

class GameMaster:
    def __init__(self, truth: TruthMatrix, max_turns: int):
        self.truth: TruthMatrix = truth
        self.max_turns: int = max_turns
        self.current_turn: int = 0

    def submit_verdict(self, player_guess: dict) -> bool:
        return (player_guess.get('murderer') == self.truth.murderer and 
                player_guess.get('weapon') == self.truth.weapon and 
                player_guess.get('time') == self.truth.time)

    def advance_turn(self) -> None:
        self.current_turn += 1

    def is_time_over(self) -> bool:
        return self.current_turn >= self.max_turns

class EvidenceSystem:
    def __init__(self, evidence_db: Dict[str, Evidence]):
        self.evidence_db: Dict[str, Evidence] = copy.deepcopy(evidence_db)

    def unlock_evidence(self, evidence_id: str) -> None:
        if evidence_id not in self.evidence_db:
            raise KeyError(f"Evidence ID '{evidence_id}' does not exist.")
        self.evidence_db[evidence_id].is_unlocked = True

    def get_unlocked_evidence(self) -> List[Evidence]:
        return [ev for ev in self.evidence_db.values() if ev.is_unlocked]

class StateManager:
    def __init__(self, initial_states: Dict[str, WitnessState], v_matrix: Dict[str, Dict[str, int]]):
        self.states: Dict[str, WitnessState] = copy.deepcopy(initial_states)
        self.v_matrix: Dict[str, Dict[str, int]] = copy.deepcopy(v_matrix)

    def present_evidence(self, witness_id: str, evidence_id: str) -> WitnessState:
        state = self.states[witness_id]
        
        # 幂等性约束：验证证据是否已存在于历史集合中
        if evidence_id in state.presented_evidence:
            return copy.deepcopy(state)
            
        # 状态转移
        state.presented_evidence.append(evidence_id)
        damage = self.v_matrix.get(witness_id, {}).get(evidence_id, 0)
        
        if damage > 0:
            state.stress += damage
            if state.stress >= 10:
                state.stress = 10
                state.is_broken = True
                
        return copy.deepcopy(state)