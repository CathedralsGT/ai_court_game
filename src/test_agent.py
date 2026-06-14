import json
from unittest.mock import patch
from typing import List, Dict, Any

# 导入核心层模块与全局契约结构
from agent_engine import PromptCompiler, MemoryManager, WitnessLLMClient
from shared_types import WitnessState

def run_acceptance_tests():
    print("============================================================")
    print("执行 Agent 工程组模块集成验证测试 (Test Suite Integration)...")
    print("============================================================\n")

    # ---------------------------------------------------------
    # 模块环境初始化 (Fixture Setup)
    # ---------------------------------------------------------
    compiler = PromptCompiler()
    client = WitnessLLMClient(
        api_key="mock_key", 
        base_url="mock_url", 
        model_name="mock_model", 
        use_mock=True
    )
    
    # 定义基础对照组状态
    base_witness_id = "agent_sigma"

    # =========================================================
    # [Test 1] 验证已出示证据的幂等性响应约束 (Anti-Hallucination)
    # =========================================================
    print("[Test 1] 验证叙事层幂等性约束与逻辑防漂移...")
    clean_memory_mgr_t1 = MemoryManager(max_context_length=10)
    
    mock_state_idempotent = WitnessState(
        witness_id=base_witness_id,
        memory="案发当晚在仓库销毁了作案工具。",
        personality="缺乏耐心，极度谨慎。",
        hidden_goal="掩盖凶器的去向。",
        stress=3,
        trust=1,
        is_broken=False,
        presented_evidence=["E01", "E03"]  # 定义已出示证据向量
    )

    response_t1 = client.chat(
        witness_id=base_witness_id,
        user_input="我们再来看看这个 E01 证据，这上面的指纹你怎么解释？！",
        state=mock_state_idempotent,
        memory_mgr=clean_memory_mgr_t1,
        compiler=compiler
    )

    assert "看过了" in response_t1["dialogue"] or "证明不了" in response_t1["dialogue"], \
        "AssertionError [Test 1]: LLM 未能正确遵循已出示证据的防漂移约束。"
    assert response_t1["dropped_evidence_ids"] == [], \
        "AssertionError [Test 1]: 触发幂等性拦截时，掉落线索数组应严格为空。"
    print("  -> 状态幂等性防漂移约束 [校验通过]")

    # =========================================================
    # [Test 2] 验证 MemoryManager 的 FIFO 截断算法
    # =========================================================
    print("[Test 2] 验证 MemoryManager 队列边界与 FIFO 截断算法...")
    memory_mgr_t2 = MemoryManager(max_context_length=10)
    
    # 连续压入 15 条输入数据，迫使队列发生截断
    for i in range(15):
        memory_mgr_t2.add_message(base_witness_id, "user", f"质询序列号_{i}")
    
    current_context = memory_mgr_t2.get_context(base_witness_id)
    
    assert len(current_context) == 10, \
        f"AssertionError [Test 2]: 记忆队列长度越界，期望值: 10, 实际值: {len(current_context)}"
    assert current_context[0]["content"] == "质询序列号_5", \
        "AssertionError [Test 2]: 队列头节点溢出逻辑错误，未正确执行 FIFO 算法。"
    print("  -> 记忆队列滑动窗口截断 [校验通过]")

    # =========================================================
    # [Test 3] 验证 LLM 端点交互及 JSON 防御与降级策略
    # =========================================================
    print("[Test 3] 验证 JSON 反序列化防御机制与降级控制流 (Fallback)...")
    clean_memory_mgr_t3 = MemoryManager(max_context_length=10)
    mock_state_standard = WitnessState(
        witness_id=base_witness_id,
        memory="...", personality="...", hidden_goal="...", stress=0
    )

    # 利用 unittest.mock.patch 显式抛出 JSONDecodeError，模拟 LLM 输出乱码
    with patch('json.loads', side_effect=json.JSONDecodeError("Expecting value", "", 0)):
        response_t3 = client.chat(
            witness_id=base_witness_id,
            user_input="请告诉我那天发生了什么？",
            state=mock_state_standard,
            memory_mgr=clean_memory_mgr_t3,
            compiler=compiler
        )

    assert "沉默" in response_t3["dialogue"], \
        "AssertionError [Test 3]: 降级策略未生效，预期输出沉默的防崩溃占位符。"
    assert isinstance(response_t3["dropped_evidence_ids"], list) and len(response_t3["dropped_evidence_ids"]) == 0, \
        "AssertionError [Test 3]: 降级策略未能保证结构化数据的类型安全性 (预期为空列表)。"
    print("  -> 异常隔离与安全降级策略 [校验通过]")

    # =========================================================
    # [Test 4] 单次对话掉落多个线索的读取检查
    # =========================================================
    print("[Test 4] 验证系统防线崩溃状态下多向量线索的结构化解析...")
    clean_memory_mgr_t4 = MemoryManager(max_context_length=10)
    
    # 构造压力超越阈值的边界状态
    mock_state_broken = WitnessState(
        witness_id=base_witness_id,
        memory="案发当晚在仓库销毁了作案工具。",
        personality="...", hidden_goal="...",
        stress=9, # 定义超越崩溃临界点的标量
        trust=1,
        is_broken=True
    )

    response_t4 = client.chat(
        witness_id=base_witness_id,
        user_input="你的供词满是漏洞！你到底把作案工具藏在哪里了？！",
        state=mock_state_broken,
        memory_mgr=clean_memory_mgr_t4,
        compiler=compiler
    )

    # 断言结构性约束
    assert isinstance(response_t4["dropped_evidence_ids"], list), \
        "AssertionError [Test 4]: 返回值 'dropped_evidence_ids' 类型错误，必须为 List[str]。"
    assert len(response_t4["dropped_evidence_ids"]) == 2, \
        f"AssertionError [Test 4]: 多线索解析失败，期望数组长度 2，实际长度 {len(response_t4['dropped_evidence_ids'])}。"
    assert "ev_knife_01" in response_t4["dropped_evidence_ids"] and "ev_blood_02" in response_t4["dropped_evidence_ids"], \
        "AssertionError [Test 4]: 数组未能精确映射底层 Mock 定义的多个线索 ID。"
    print("  -> 崩溃状态多线索数组重构 [校验通过]")

    print("\n============================================================")
    print("模块验收结论：全部功能断言通过 (All Test Cases Passed)。")
    print("系统状态域的映射具备数学严格性，交付物符合最新契约标准。")
    print("============================================================")

if __name__ == "__main__":
    run_acceptance_tests()