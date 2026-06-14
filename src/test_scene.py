# test_scene.py
import unittest
from game_scene import load_scenario

class TestScenarioTopology(unittest.TestCase):
    
    def setUp(self):
        # 初始化阶段加载剧本，测试基础加载逻辑
        self.scenario = load_scenario(1)
        self.matrix = self.scenario.vulnerability_matrix
        self.evidence = self.scenario.initial_evidence
        self.witnesses = self.scenario.initial_witnesses
        self.truth = self.scenario.truth

    def test_load_invalid_scenario_raises_error(self):
        """测试越界请求是否准确抛出异常"""
        with self.assertRaises(ValueError):
            load_scenario(999)

    def test_witness_completeness_in_matrix(self):
        """证明：Vulnerability Matrix 的所有一级键必须且只能存在于 initial_witnesses 中"""
        matrix_witness_ids = set(self.matrix.keys())
        actual_witness_ids = set(self.witnesses.keys())
        
        self.assertEqual(
            matrix_witness_ids, actual_witness_ids, 
            "矩阵中的证人 ID 与实体库中的证人 ID 集合不匹配，存在悬空引用或数据缺失。"
        )

    def test_evidence_completeness_in_matrix(self):
        """证明：Vulnerability Matrix 的所有二级键必须存在于 initial_evidence 中"""
        actual_evidence_ids = set(self.evidence.keys())
        
        for witness_id, evidence_mapping in self.matrix.items():
            mapped_evidence_ids = set(evidence_mapping.keys())
            # 使用 subset 断言，确保矩阵中映射的每一个证据都是合法存在的证据
            self.assertTrue(
                mapped_evidence_ids.issubset(actual_evidence_ids),
                f"证人 {witness_id} 的反应矩阵中包含了不存在的 evidence_id。"
            )

    def test_truth_matrix_logical_chain(self):
        """
        证明：TruthMatrix 中定义的核心事实，必须能够在现存的物理证据描述中找到依据。
        杜绝真相游离于证据链之外的逻辑断链（Solvability Breaking）。
        """
        all_evidence_text = "".join([ev.description for ev in self.evidence.values()])
        all_evidence_names = "".join([ev.name for ev in self.evidence.values()])
        combined_text_pool = all_evidence_text + all_evidence_names

        # 1. 验证凶手姓名必须在证据链中被提及（如指纹或监控）
        self.assertIn(
            self.truth.murderer, combined_text_pool,
            f"逻辑断链：真凶 '{self.truth.murderer}' 的名字未在任何证据描述中出现！"
        )
        
        # 2. 验证凶器特征提取子集必须在证据中出现（提取关键名词避免字符串全等匹配失败）
        # 这里提取 "氰化物" 与 "咖啡杯" 作为校验子集
        self.assertIn("氰化物", combined_text_pool)
        self.assertIn("咖啡杯", combined_text_pool)
        
        # 3. 验证案发时间必须被证据锚定
        self.assertIn(
            self.truth.time, combined_text_pool,
            f"逻辑断链：案发时间 '{self.truth.time}' 未被任何物理证据锚定！"
        )

if __name__ == '__main__':
    unittest.main()