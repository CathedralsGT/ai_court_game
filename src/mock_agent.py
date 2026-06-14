# mock_agent.py
import logging
from typing import List, Dict
from shared_types import WitnessState

class PromptCompiler:
    def __init__(self):
        pass

    def build_system_prompt(self, state: WitnessState) -> str:
        return f"System: Persona={state.personality} | Goal={state.hidden_goal} | Stress={state.stress}/10"

    def build_output_format_instruction(self) -> str:
        return "Constraint: Output JSON with 'dialogue' and 'dropped_evidence_id'."

class MemoryManager:
    def __init__(self, max_context_length: int = 10):
        self.max_context_length = max_context_length
        self._history: Dict[str, List[Dict[str, str]]] = {}

    def add_message(self, witness_id: str, role: str, content: str) -> None:
        if witness_id not in self._history:
            self._history[witness_id] = []
        
        self._history[witness_id].append({'role': role, 'content': content})
        if len(self._history[witness_id]) > self.max_context_length:
            self._history[witness_id].pop(0)

    def get_context(self, witness_id: str) -> List[dict]:
        return self._history.get(witness_id, [])

class WitnessLLMClient:
    def __init__(self, api_key: str, base_url: str, model_name: str, use_mock: bool = True):
        self.api_key = api_key
        self.base_url = base_url
        self.model_name = model_name
        self.use_mock = use_mock
        
        if not self.use_mock:
            # 生产环境下实例化真实客户端
            # self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            logging.info(f"LLM 客户端已初始化: [Production 模式] (Model: {self.model_name})")
        else:
            logging.info("LLM 客户端已初始化: [Mock 测试模式]")

    def chat(self, witness_id: str, user_input: str, state: WitnessState, memory_mgr: MemoryManager, compiler: PromptCompiler) -> dict:
        memory_mgr.add_message(witness_id, 'user', user_input)
        
        # 本地 Mock 响应逻辑
        if state.is_broken:
            response_text = "（防线崩溃）...数据溢出..."
        else:
            response_text = f"（{state.personality}）收到输入：'{user_input}'。"
            
        dropped_ev = "ev_002" if "日志" in user_input and state.stress >= 3 else None
        memory_mgr.add_message(witness_id, 'assistant', response_text)
        
        return {
            'dialogue': response_text,
            'dropped_evidence_id': dropped_ev
        }