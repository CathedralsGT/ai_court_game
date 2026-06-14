import copy
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from shared_types import Evidence, WitnessState, TruthMatrix # type: ignore

# ==========================================
# 第一组核心组件 (Group 1 Core Components)
# ==========================================

class GameMaster:
    """维护游戏真值约束与生命周期的时间轴控制器。"""
    
    def __init__(self, truth: TruthMatrix, max_turns: int) -> None:
        self.truth: TruthMatrix = truth
        self.max_turns: int = max_turns
        self.current_turn: int = 0

    def submit_verdict(self, player_guess: dict) -> bool:
        """执行严格的全字段 O(1) 哈希值/属性比对。"""
        return (
            player_guess.get("murderer") == self.truth.murderer and
            player_guess.get("weapon") == self.truth.weapon and
            player_guess.get("time") == self.truth.time
        )

    def advance_turn(self) -> None:
        """回合计数器单调递增。"""
        self.current_turn += 1

    def is_time_over(self) -> bool:
        """回合溢出判定。"""
        return self.current_turn >= self.max_turns


class EvidenceSystem:
    """处理客观证据域状态翻转的单例管理器。"""
    
    def __init__(self, evidence_db: Dict[str, Evidence]) -> None:
        self.evidence_db: Dict[str, Evidence] = evidence_db

    def unlock_evidence(self, evidence_id: str) -> None:
        """翻转证据解锁状态。维持确定性抛出异常而非静默失败。"""
        if evidence_id not in self.evidence_db:
            raise KeyError(f"Evidence ID '{evidence_id}' does not exist in the database.")
        self.evidence_db[evidence_id].is_unlocked = True

    def get_unlocked_evidence(self) -> List[Evidence]:
        """提取布尔状态为 True 的可用证据。"""
        return [ev for ev in self.evidence_db.values() if ev.is_unlocked]


class StateManager:
    """执行状态转移方程与记忆突变的纯数学核心模块。"""
    
    def __init__(self, initial_states: Dict[str, WitnessState], v_matrix: Dict[str, Dict[str, int]]) -> None:
        self.states: Dict[str, WitnessState] = initial_states
        self.v_matrix: Dict[str, Dict[str, int]] = v_matrix

    def present_evidence(self, witness_id: str, evidence_id: str) -> WitnessState:
        """
        基于历史集合 E_{w, t} 的幂等性分段状态转移函数。
        基于数学约束的状态转移计算，返回具备完全不可变性的新状态深拷贝。
        """
        if witness_id not in self.states:
            raise KeyError(f"Witness ID '{witness_id}' not found.")

        current_state: WitnessState = self.states[witness_id]
        if evidence_id in current_state.presented_evidence:
            # 若证据已出示过，直接返回深拷贝，跳过所有 Δ 计算与突变
            return copy.deepcopy(current_state)
        
        # 提取 Δ 值。若输入空间不存在该映射，默认 Δ = 0，即正交无效证据
        delta: int = self.v_matrix.get(witness_id, {}).get(evidence_id, 0)
        
        # 为了保证函数式编程思想，确保外部变量不被污染，执行深度拷贝
        updated_state: WitnessState = copy.deepcopy(current_state)
        
        # 计算 S_new
        s_old: int = updated_state.stress
        s_new: int = min(max(s_old + delta, 0), 10)
        updated_state.stress = s_new
        
        # 计算 B(S_new) 并执行离散状态跃迁
        if s_new >= 8:
            updated_state.is_broken = True
            
        # 同步系统主状态表并返回隔离状态
        updated_state.presented_evidence.append(evidence_id)
        self.states[witness_id] = updated_state
        return updated_state