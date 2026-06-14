import unittest
from core_logic import (
    Evidence, WitnessState, TruthMatrix, 
    GameMaster, EvidenceSystem, StateManager
)

class TestCoreLogic(unittest.TestCase):
    def setUp(self) -> None:
        """初始化测试基线数据，构建受控的上下文环境。"""
        # 1. TruthMatrix 初始化
        self.truth = TruthMatrix(murderer="Alice", weapon="Poison", time="22:00")
        
        # 2. EvidenceSystem 初始化
        self.evidence_db = {
            "ev_001": Evidence(id="ev_001", name="Bloody Knife", description="A sharp knife.", is_unlocked=False),
            "ev_002": Evidence(id="ev_002", name="Receipt", description="Store receipt.", is_unlocked=True)
        }
        
        # 3. StateManager 初始化
        # 注意：这里需要传入 presented_evidence 的初始空列表以符合新的 shared_types 定义
        self.initial_states = {
            "wit_A": WitnessState(
                witness_id="wit_A", memory="Blank", personality="Calm", 
                hidden_goal="Survive", stress=5, trust=5, is_broken=False,
                presented_evidence=[] 
            )
        }
        
        # 映射矩阵设计覆盖了下界、上界及阈值测试需求
        self.v_matrix = {
            "wit_A": {
                "ev_soothing": -10,  # 极端负向增量，用于测试下界 0 的截断
                "ev_lethal": 10,     # 极端正向增量，用于测试上界 10 的截断与 is_broken 跃迁
                "ev_minor_pos": 2,    # 中等正向增量，用于测试幂等性截断
                "ev_minor": -1    # 常规负向增量
            }
        }

    # ==========================================
    # GameMaster 测试集
    # ==========================================

    # ==========================================
    # StateManager 追加的幂等性拦截测试
    # ==========================================
    def test_present_evidence_idempotence(self) -> None:
        """
        断言证据只产生一次作用：
        第一次调用后，Stress 增加且 presented_evidence 长度为 1。
        第二次调用传入相同的 ID，Stress 不应发生任何变化，且历史集合长度维持为 1。
        """
        manager = StateManager(self.initial_states, self.v_matrix)
        
        # 第一次调用 (e ∉ E_{w, t})
        # 初始 Stress = 5, Δ = 2, 预期 S_new = 7
        state_first_call = manager.present_evidence("wit_A", "ev_minor_pos")
        
        self.assertEqual(state_first_call.stress, 7, "First presentation should apply delta.")
        self.assertEqual(len(state_first_call.presented_evidence), 1, "Evidence ID should be appended.")
        self.assertIn("ev_minor_pos", state_first_call.presented_evidence)
        
        # 第二次调用 (e ∈ E_{w, t+1})
        # 预期 Stress = 7 维持不变
        state_second_call = manager.present_evidence("wit_A", "ev_minor_pos")
        
        self.assertEqual(state_second_call.stress, 7, "Second presentation should NOT apply delta.")
        self.assertEqual(len(state_second_call.presented_evidence), 1, "Evidence list length should not duplicate.")
        self.assertFalse(state_second_call.is_broken, "Should not trigger breakdown incorrectly.")
        
    def test_gamemaster_submit_verdict(self) -> None:
        """验证提交起诉书时的全字段哈希比对逻辑。"""
        gm = GameMaster(truth=self.truth, max_turns=20)
        
        # 完全匹配
        self.assertTrue(gm.submit_verdict({"murderer": "Alice", "weapon": "Poison", "time": "22:00"}))
        # 局部不匹配 (少字段或错字段)
        self.assertFalse(gm.submit_verdict({"murderer": "Alice", "weapon": "Gun", "time": "22:00"}))
        self.assertFalse(gm.submit_verdict({"murderer": "Alice"}))

    def test_gamemaster_time_progression(self) -> None:
        """验证时间推进与超时阻断阈值。"""
        gm = GameMaster(truth=self.truth, max_turns=2)
        self.assertFalse(gm.is_time_over())
        
        gm.advance_turn()
        self.assertFalse(gm.is_time_over()) # Turn 1
        
        gm.advance_turn()
        self.assertTrue(gm.is_time_over())  # Turn 2, 触及 max_turns 阈值

    # ==========================================
    # EvidenceSystem 测试集
    # ==========================================
    def test_evidence_unlock_success_and_filter(self) -> None:
        """验证合法证据的状态翻转以及解锁视图的正确过滤。"""
        es = EvidenceSystem(self.evidence_db)
        
        # 初始状态下只有 ev_002 是 True
        unlocked = es.get_unlocked_evidence()
        self.assertEqual(len(unlocked), 1)
        self.assertEqual(unlocked[0].id, "ev_002")
        
        # 执行翻转操作
        es.unlock_evidence("ev_001")
        unlocked_after = es.get_unlocked_evidence()
        self.assertEqual(len(unlocked_after), 2)
        self.assertTrue(all(ev.is_unlocked for ev in unlocked_after))

    def test_evidence_unlock_keyerror(self) -> None:
        """验证越界访问不存在证据时严格抛出 KeyError。"""
        es = EvidenceSystem(self.evidence_db)
        with self.assertRaises(KeyError):
            es.unlock_evidence("ev_invalid_999")

    # ==========================================
    # StateManager 测试集
    # ==========================================
    def test_present_evidence_boundary_min(self) -> None:
        """验证下界钳制：Stress 不能低于 0。"""
        manager = StateManager(self.initial_states, self.v_matrix)
        new_state = manager.present_evidence("wit_A", "ev_soothing")
        
        # 5 - 10 = -5 -> 截断至 0
        self.assertEqual(new_state.stress, 0)
        self.assertFalse(new_state.is_broken)

    def test_present_evidence_boundary_max_and_broken(self) -> None:
        """验证上界钳制 (Stress不能超过10) 与布尔跃迁 (>=8 触发 is_broken)。"""
        manager = StateManager(self.initial_states, self.v_matrix)
        new_state = manager.present_evidence("wit_A", "ev_lethal")
        
        # 5 + 10 = 15 -> 截断至 10
        self.assertEqual(new_state.stress, 10)
        self.assertTrue(new_state.is_broken)

    def test_present_evidence_neutral_mapping(self) -> None:
        """验证正交集合的稳定性：若证据不在漏洞矩阵中，默认 Δ = 0。"""
        manager = StateManager(self.initial_states, self.v_matrix)
        new_state = manager.present_evidence("wit_A", "ev_not_in_matrix")
        
        self.assertEqual(new_state.stress, 5) # 维持初始值
        self.assertFalse(new_state.is_broken)

    def test_present_evidence_invalid_witness(self) -> None:
        """验证向不存在的证人出示证据时，应拒绝处理并抛出异常。"""
        manager = StateManager(self.initial_states, self.v_matrix)
        with self.assertRaises(KeyError):
            manager.present_evidence("wit_invalid_999", "ev_minor")

    def test_present_evidence_immutability(self) -> None:
        """验证函数式编程原则：确保原始状态对象不被污染。"""
        manager = StateManager(self.initial_states, self.v_matrix)
        original_state_ref = self.initial_states["wit_A"]
        
        # 执行出示操作
        new_state = manager.present_evidence("wit_A", "ev_minor")
        
        # 确保新状态的数值正确计算 (5 - 1 = 4)
        self.assertEqual(new_state.stress, 4)
        
        # 确保旧引用的数值未被修改，从而隔离副作用
        self.assertEqual(original_state_ref.stress, 5)


if __name__ == '__main__':
    unittest.main()