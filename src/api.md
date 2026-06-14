# 全局函数接口与调用契约
以下定义了系统中各组暴露的所有核心类与函数签名。本契约包含了严格的构造函数（__init__）定义。
前端组（第三组）必须严格按照此处的 __init__ 签名进行对象实例化，各开发组也必须严格按照此签名实现内部逻辑，绝不允许私自更改参数列表或类型定义。

## 全局数据类型：shared_types.py
shared_types.py负责基础数据结构的声明，其他组使用时必须从本文件中调用：

```python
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
```
## 🟢 第一组：核心逻辑组 (core_logic.py) 接口契约
第一组负责提供底层计算模型。前端组在获取到第四组的数据后，必须按照以下签名初始化这些状态机实例。

```Python
import copy
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from shared_types import Evidence, WitnessState, TruthMatrix, ScenarioConfig # type: ignore


class GameMaster:
    def __init__(self, truth: TruthMatrix, max_turns: int):
        """
        [前端组实例化] 
        装载真值与回合上限。前端需从 ScenarioConfig 中提取 config.truth 与 config.max_turns 传入。
        """
        self.truth: TruthMatrix = truth
        self.max_turns: int = max_turns
        self.current_turn: int = 0

    def submit_verdict(self, player_guess: dict) -> bool:
        """
        [前端组调用] 执行起诉书全字段比对。胜利返回 True，失败返回 False。
        """
        ...

    def advance_turn(self) -> None:
        """
        [前端组调用] 回合计数器加一。
        """
        ...

    def is_time_over(self) -> bool:
        """
        [前端组调用] 检查当前回合数是否 >= max_turns。
        """
        ...

class EvidenceSystem:
    def __init__(self, evidence_db: Dict[str, Evidence]):
        """
        [前端组实例化] 
        装载证据库。前端需传入 config.initial_evidence 字典。
        """
        self.evidence_db: Dict[str, Evidence] = evidence_db

    def unlock_evidence(self, evidence_id: str) -> None:
        """
        [前端组调用] 将指定 evidence_id 的 is_unlocked 置为 True。不存在则抛出 KeyError。
        """
        ...

    def get_unlocked_evidence(self) -> List[Evidence]:
        """
        [前端组调用] 返回当前 is_unlocked == True 的证据列表，供 UI 渲染。
        """
        ...

class StateManager:
    def __init__(self, initial_states: Dict[str, WitnessState], v_matrix: Dict[str, Dict[str, int]]):
        """
        [前端组实例化] 
        装载所有证人的初始状态与弱点矩阵。前端需传入 config.initial_witnesses 与 config.vulnerability_matrix。
        """
        self.states: Dict[str, WitnessState] = initial_states
        self.v_matrix: Dict[str, Dict[str, int]] = v_matrix

    def present_evidence(self, witness_id: str, evidence_id: str) -> WitnessState:
        """
        [前端组调用] 核心状态转移函数。依据 v_matrix 计算并更新证人的 stress 与 is_broken 状态，返回更新后的状态。
        注：为基于历史集合 E_{w, t} 的幂等性分段状态转移函数，重复提供相同证据只会让witness的stress升高一次。
            基于数学约束的状态转移计算，返回具备完全不可变性的新状态深拷贝。
        """
        ...

```
## 🔵 第二组：Agent 工程组 (agent_engine.py) 接口契约
第二组提供无状态或仅维护局部队列的语言处理服务。

```Python
import json
import logging
from typing import List, Dict, Optional, Any
from shared_types import WitnessState # type: ignore

class PromptCompiler:
    def __init__(self):
        """
        [前端组实例化] 
        无参数初始化，准备用于编译系统提示词的字符串模板引擎。
        """
        ...

    def build_system_prompt(self, state: WitnessState) -> str:
        """
        [Agent组内部 / 前端组按需调用] 
        解析传入的 state 数值（特别是 stress），动态生成包含特定语气指令的 System Prompt。
        """
        ...

    def build_output_format_instruction(self) -> str:
        """
        [Agent组内部调用] 
        生成强制 LLM 输出 JSON 格式（含 dialogue 和 dropped_evidence_id）的指令。
        """
        ...

class MemoryManager:
    def __init__(self, max_context_length: int = 10):
        """
        [前端组实例化] 
        初始化对话历史队列管理器，设定单证人最大记忆轮数，防止 Token 溢出。
        """
        self.max_context_length = max_context_length
        self._history: Dict[str, List[Dict[str, str]]] = {}

    def add_message(self, witness_id: str, role: str, content: str) -> None:
        """
        [Agent组内部调用] 
        将对话追加到特定证人的上下文中，并执行队列截断策略 (FIFO)。
        """
        ...

    def get_context(self, witness_id: str) -> List[dict]:
        """
        [前端组 / Agent组内部调用] 
        获取符合 OpenAI 标准的消息数组格式。
        """
        ...

class WitnessLLMClient:
    def __init__(self, api_key: str, base_url: str, model_name: str，use_mock: bool = True):
        """
        [前端组实例化] 
        网络句柄初始化。前端需从环境变量或配置文件中读取这三个参数注入。
        注：处理网络交互、状态同步与 JSON 反序列化的核心客户端。
            支持在真实大模型 API 与本地 Mock 逻辑间热切换。
        """
        self.api_key = api_key
        self.base_url = base_url
        self.model_name = model_name
        self.use_mock = use_mock
        
        # 仅在非 Mock 模式下实例化真实的 HTTP Client，节省本地测试开销
        if not self.use_mock:
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            logging.info(f"LLM 客户端已初始化: [Production 模式] (Model: {self.model_name})")
        else:
            logging.info("LLM 客户端已初始化: [Mock 测试模式]")

    def chat(self, witness_id: str, user_input: str, state: WitnessState, memory_mgr: MemoryManager, compiler: PromptCompiler) -> Dict[str, Any]:
        """
        [前端组调用] 
        执行单次审讯对话。由本函数内部统筹 Prompt 编译、API 请求、JSON 解析及记忆保存。
        返回包含 'dialogue' 与 'dropped_evidence_ids' 的字典，'dropped_evidence_ids'为存储str的数组（可能为空），例如["ev_02", "ev_07"]。
        如果self.use_mock=True,则使用本地mock逻辑；否则用API调用真实LLM。
        """
        ...
```

## 🟣 第四组：剧本与关卡设计组 (game_scene.py) 接口契约
第四组提供纯函数入口，输出不可变的静态配置大类。

```Python
from shared_types import Evidence, WitnessState, TruthMatrix, ScenarioConfig

def load_scenario(scenario_id: int) -> ScenarioConfig:
    """
    [前端组调用]
    系统冷启动的数据源。内部硬编码实例化所有 TruthMatrix、Evidence、WitnessState 与 vulnerability_matrix。
    前端调用此函数后，将返回的 ScenarioConfig 作为依赖注入给第一组和第二组的 __init__ 函数。
    """
    ...
```
## 🟠 第三组：前端与用户体验组 (app.py) 依赖集成流（无导出接口）
前端组作为 Controller，其系统初始化（Initialization Phase）的伪代码执行流必须如下，以确保各组模块被正确挂载且无冲突：

```Python
# 伪代码：前端初始化的规范依赖注入流程
if "game_started" not in st.session_state:
    # 1. 调用第四组获取配置实体
    config = load_scenario(scenario_id=1)
    
    # 2. 依据配置，实例化第一组 (Core Logic)
    st.session_state.game_master = GameMaster(truth=config.truth, max_turns=config.max_turns)
    st.session_state.evidence_sys = EvidenceSystem(evidence_db=config.initial_evidence)
    st.session_state.state_mgr = StateManager(initial_states=config.initial_witnesses, v_matrix=config.vulnerability_matrix)
    
    # 3. 实例化第二组 (Agent Engine)
    st.session_state.prompt_compiler = PromptCompiler()
    st.session_state.memory_mgr = MemoryManager(max_context_length=10)
    st.session_state.llm_client = WitnessLLMClient(api_key=..., base_url=..., model_name=...)
    
    st.session_state.game_started = True
```