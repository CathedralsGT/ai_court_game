import json
import logging
from typing import List, Dict, Optional, Any
from shared_types import WitnessState # type: ignore
from openai import OpenAI, APIConnectionError, RateLimitError

class PromptCompiler:
    """
    负责基于客观状态（WitnessState）动态编织 LLM 的系统指令。
    """
    def build_system_prompt(self, state: WitnessState) -> str:
        # 基础认知视图构建
        base_prompt = (
            f"你扮演的证人标识为：{state.witness_id}。\n"
            f"性格特征：{state.personality}\n"
            f"背景记忆：{state.memory}\n"
            f"你的核心隐藏目标：{state.hidden_goal}\n"
            f"当前心理压力值：{state.stress}/10，对检察官的信任值：{state.trust}/10。\n"
        )
        
        # 1. 压力阈值与防线崩溃的分支约束
        if state.stress >= 8 or state.is_broken:
            if state.stress < 10:
                base_prompt += (
                    "\n[关键状态指令]：你的心理防线已彻底崩溃。由于极度的恐慌与压力，"
                    "你的回复必须包含大量结巴、无逻辑的重复或恐惧的语气词。"
                    "你无法再掩饰真相，必须表现出妥协，并可能在此刻泄露关键的隐藏信息。"
                )
            else:
                base_prompt += (
                f"\n【已失效的隐藏目标】：你原本试图“{state.hidden_goal}”，但现在这一切已经毫无意义。\n"
                "\n[关键状态指令]：你的心理防线已彻底崩溃！由于极度的恐慌与检方的绝对压制，你现在处于全盘托出的状态。"
                "你的回复必须包含大量结巴、无逻辑的重复或恐惧的语气词。"
                "你必须直接放弃抵抗，如实且详细地交代背景记忆中发生的所有事实（如果你是凶手，必须直接承认自己是如何作案的），绝不允许再进行任何狡辩、转移视线或保留秘密！"
            )
        else:
            base_prompt += (
                "\n[状态指令]：你目前具备理智。请维持你的性格特征，并采取策略性回答以保护你的隐藏目标。"
            )

        # 2. 状态幂等性（防逻辑漂移）的硬性约束
        if state.presented_evidence:
            base_prompt += (
                f"\n【系统强制指令】：玩家已经向你展示过以下证据的内部编号或相关内容：{state.presented_evidence}。"
                f"如果玩家在对话中反复提及或再次出示这些已知证据，你必须表现出不耐烦，明确表示‘你已经给我看过了，这证明不了更多东西’，并且绝对禁止因此产生额外的恐慌表现。"
            )
            
        return base_prompt

    def build_output_format_instruction(self) -> str:
        # 强制结构化输出规范
        return (
            "\n你必须严格按照以下 JSON 格式进行回复，禁止包含任何 Markdown 语法（如 ```json）或附加的解释性文本。\n"
            "{\n"
            "  \"dialogue\": \"(string) 你回答检察官的具体自然语言台词\",\n"
            "  \"dropped_evidence_ids\": [\"(string)\", \"...\"] 若提供新线索，在此数组中填写对应证据的内部 ID；若无任何线索泄露，严格返回空数组 []\n"
            "}"
        )

class MemoryManager:
    """
    基于队列数据结构实现的滑动窗口记忆管理器，严格遵循 FIFO 原则截断上下文。
    """
    def __init__(self, max_context_length: int = 30):
        self.max_context_length = max_context_length
        self._history: Dict[str, List[Dict[str, str]]] = {}

    def add_message(self, witness_id: str, role: str, content: str) -> None:
        if witness_id not in self._history:
            self._history[witness_id] = []
            
        self._history[witness_id].append({"role": role, "content": content})
        
        # 执行队列截断操作 (FIFO)
        if len(self._history[witness_id]) > self.max_context_length:
            # 切片取序列尾部的 max_context_length 个元素
            self._history[witness_id] = self._history[witness_id][-self.max_context_length:]

    def get_context(self, witness_id: str) -> List[Dict[str, str]]:
        """
        从 Dict[str, List[Dict[str,str]]]的memory里找出witness_id所对应的witness的对话历史，并进行加载。
        """
        return self._history.get(witness_id, [])

class WitnessLLMClient:
    """
    处理网络交互、状态同步与 JSON 反序列化的核心客户端。
    支持在真实大模型 API 与本地 Mock 逻辑间热切换。
    """
    def __init__(self, api_key: str, base_url: str, model_name: str, use_mock: bool = True):
        """
        初始化大模型客户端。
        参数:
            api_key: 你的 API 密钥 (如 sk-...)
            base_url: 接口地址 (如 [https://api.openai.com/v1](https://api.openai.com/v1))
            model_name: 调用的模型版本 (如 gpt-4-turbo, gpt-3.5-turbo)
            use_mock: 核心开关。设为 True 时走本地测试桩，False 时发起真实网络请求。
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

    def chat(self, witness_id: str, user_input: str, state: "WitnessState", 
             memory_mgr: "MemoryManager", compiler: "PromptCompiler") -> Dict[str, Any]:
        """
        [前端组调用] 
        执行单次审讯对话。由本函数内部统筹 Prompt 编译、API 请求、JSON 解析及记忆保存。
        返回包含 'dialogue' 与 'dropped_evidence_ids' 的字典，例如 {"dialogue": "...", "dropped_evidence_ids": ["ev_02", "ev_07"]}。
        """
        
        # 1. 记忆压栈
        memory_mgr.add_message(witness_id, "user", user_input)
        
        # 2. 编译上下文与多线索输出指令
        system_instruction = compiler.build_system_prompt(state) + compiler.build_output_format_instruction()
        messages = [{"role": "system", "content": system_instruction}]
        messages.extend(memory_mgr.get_context(witness_id))

        try:
            # ==============================================================
            # 路由分支 A：本地断言测试模式 (Mock Logic)
            # ==============================================================
            if self.use_mock:
                # 计算输入集合与已出示集合的交集
                presented_overlap = any(ev in user_input for ev in state.presented_evidence)

                if presented_overlap:
                    # 幂等性命中：不掉落任何线索
                    raw_output = '{"dialogue": "这个证据你已经给我看过了，证明不了什么！", "dropped_evidence_ids": []}'
                elif state.stress >= 8:
                    # 崩溃阈值命中：模拟同时掉落两个关联证据
                    raw_output = '{"dialogue": "我全说！刀在后备箱，而且那件带血的衣服我也藏起来了！", "dropped_evidence_ids": ["ev_knife_01", "ev_blood_02"]}'
                else:
                    # 常规状态：不掉落线索
                    raw_output = '{"dialogue": "关于那天的事情，我已经交代清楚了吗？", "dropped_evidence_ids": ["ev_01", "ev_07"]}'
            
            # ==============================================================
            # 路由分支 B：生产环境网络请求 (Production Logic)
            # ==============================================================
            else:
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    temperature=0.7, 
                    response_format={"type": "json_object"} 
                )
                
                raw_output = response.choices[0].message.content
                if not raw_output:
                    raise ValueError("LLM 返回了空内容。")
            # ==============================================================

            # 3. 结构化清洗与反序列化
            cleaned_output = raw_output.strip('` \n').removeprefix('json')
            parsed_data = json.loads(cleaned_output)
            
            # 4. 严格类型约束与完整性断言
            if "dialogue" not in parsed_data:
                raise KeyError("缺失 'dialogue' 核心键。")
                
            # 兼容性清洗：若 LLM 未返回 dropped_evidence_ids 或返回了 null，强制规整为空数组
            if "dropped_evidence_ids" not in parsed_data or parsed_data["dropped_evidence_ids"] is None:
                parsed_data["dropped_evidence_ids"] = []
            
            # 类型断言：确保返回的确实是可迭代的 List，防止 LLM 退化返回字符串
            if not isinstance(parsed_data["dropped_evidence_ids"], list):
                logging.warning(f"检测到非预期的类型：{type(parsed_data['dropped_evidence_ids'])}，正在执行类型强制转换。")
                if isinstance(parsed_data["dropped_evidence_ids"], str):
                    # 如果 LLM 错误地输出了单个字符串，将其打包入数组
                    parsed_data["dropped_evidence_ids"] = [parsed_data["dropped_evidence_ids"]]
                else:
                    parsed_data["dropped_evidence_ids"] = []

        # 5. 异常控制流 (Fallback Logic) 确保返回一致的契约格式
        except (APIConnectionError, RateLimitError) as net_err:
            logging.error(f"网络层异常: {str(net_err)}")
            parsed_data = {"dialogue": "（当前信号不佳，法庭通讯暂时中断...）", "dropped_evidence_ids": []}
            
        except (json.JSONDecodeError, KeyError, ValueError) as parse_err:
            logging.error(f"解析层异常: {str(parse_err)} \n原始输出: {repr(raw_output) if 'raw_output' in locals() else 'None'}")
            parsed_data = {"dialogue": "（该证人陷入了长久的沉默，似乎不愿意回答你的问题...）", "dropped_evidence_ids": []}
            
        except Exception as e:
            logging.error(f"Agent Engine 发生未知异常: {str(e)}")
            parsed_data = {"dialogue": "（系统发生未处理异常...）", "dropped_evidence_ids": []}

        # 6. 记忆持久化
        # memory_mgr.add_message(witness_id, "assistant", parsed_data["dialogue"])

        # 将结构化字典转换回确保不乱码的 JSON 字符串
        assistant_memory_string = json.dumps(parsed_data, ensure_ascii=False)
        memory_mgr.add_message(witness_id, "assistant", assistant_memory_string)
        
        return parsed_data