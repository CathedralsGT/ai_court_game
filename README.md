# AI法庭：多智能体动态证词推理系统 (AI Court: Multi-Agent Dynamic Testimony Inference System)

本系统是一款基于大语言模型（LLM）与确定性状态机混合架构的对话解谜游戏 Demo。玩家扮演检察官，在一场错综复杂的案件审判中，通过与多个具备独立认知、动态心理变化和隐藏目标的证人（Agent）进行自然语言审问，配合物理证据链的比对，层层击破证人的心理防线，最终重构客观真相。

---

## 一、 项目架构 (Project Architecture)

为了克服纯大模型系统在长文本对话中易产生的“逻辑漂移（Hallucination）”与“因随机性导致谜题无解（Solvability Breaking）”的工程痛点，本系统采用 **Truth Layer（真相层）** 与 **Narrative Layer（叙事层）** 严格解耦的二元混合架构：

```text
                      +-------------------+
                      |      Frontend     |
                      |    (Streamlit)    |
                      +---------+---------+
                                | 自然语言 / 证据提交
                                v
                      +-------------------+
                      |   State Manager   | <---> [ Evidence System ]
                      +---------+---------+       (确定性 JSON 证据库)
                                |
                 +--------------+--------------+
                 | 动态系统提示词编译 (Compile)  |
                 v                             v
        +-----------------+           +-----------------+
        |   Witness A     |           |   Witness B     |  ...
        | (Narrative Layer|           | (Narrative Layer|
        |  LLM Roleplay)  |           |  LLM Roleplay)  |
        +--------+--------+           +--------+--------+
                 |                             |
                 +--------------+--------------+
                                | 访问受限的认知视图 (Belief View)
                                v
                      +-------------------+
                      |    Game Master    |
                      |   (Truth Layer)   |
                      +-------------------+
```

### 1. 真相层 (Truth Layer - Game Master)
* **本质**：纯确定性 Python 对象，维护全局唯一不变量（客观事实拓扑图）。
* **核心数据结构**：
  ```json
  {
    "truth_matrix": {
      "murderer": "Alice",
      "weapon": "Scalpel",
      "time": "23:14"
    }
  }
  ```
* **作用**：确保无论玩家如何诱导、LLM 如何发挥，底层的逻辑闭环绝不崩坏，案件具备绝对的可解性。

### 2. 叙事层 (Narrative Layer - Witness Agents)
* **本质**：由 LLM 驱动的角色扮演实例，它无法直接访问 `truth_matrix` 存储的客观结果，只能访问其特定的主观信念子集（Belief View）。
* **证人形式化定义**：每个证人由一个状态变量集合唯一确定：
  `Witness_State = {Memory, Personality, Relationship, Hidden_Goal, Stress, Trust, Presented_evidence}`
  - `Memory` (记忆)：证人所知晓的局部事实片段。
  - `Personality` (性格)：决定其语言风格与对抗强度的文本前置条件。
  - `Relationship` (社会关系)：对其他 NPC 及玩家的初始倾向。
  - `Hidden_Goal` (隐藏目标)：证人说谎或隐瞒的底层动机（例如：掩盖自身出轨事实）。
  - `Stress` (压力值)：度量证人心理防线的确定性离散变量（0-10）。
  - `Trust` (信任值)：度量证人对玩家配合意愿的确定性离散变量（0-10）。
  - `Presented_Evidence` （已展示过的证据）：用于表征证人对检方提出的证据的记忆。

### 3. 状态管理器 (State Manager & Evidence System)
* **本质**：完全由硬编码（Python 逻辑）控制的中间件，负责规避多重 LLM 嵌套带来的高延迟与错误传递。
* **状态转移控制**：
  - 当玩家向特定证人出示与其矛盾的证据时，状态管理器直接捕获该布尔判定，执行状态更新：
    `Stress_new = min(Stress_current + delta_Stress, 10)`
  - 状态管理器根据当前的压力值和信任值所在的区间，**动态热替换（Hot-Swap）** 编译该 Witness 的 System Prompt（例如：从“死硬隐瞒”切换为“防线动摇”或“彻底招供”）。

---

## 二、 玩法与操作说明 (Gameplay & Controls)

### 1. 玩家操作方式
游戏界面基于 **Streamlit** 构建，分为三大功能面板：
* **调查面板（左侧）**：展示当前玩家已解锁的物理线索与时间线日志（如：实验室门禁记录、监控录像碎片、尸检报告）。
* **审讯对话框（中央）**：玩家可通过多标签页切换不同的证人（Witness A, B, C）。支持自由输入自然语言进行质询，同时可以通过下拉菜单或按钮选择**向该证人出示特定证据**进行对质。
* **指控结案面板（右侧）**：玩家在此输入最终的起诉书，以结构化的形式提交判定结果。

### 2. 胜利条件
**若玩家提交的指控数据结构（JSON）与 `Game Master` 中的 `truth_matrix` 完全等价，则判定为成功还原完整的犯罪因果链条，游戏胜利；否则失败。**

*注：每局游戏具有最大行动回合数，向嫌疑人出示证据或用自然语言向嫌疑人提问均会消耗行动次数；如果行动次数被用完（达到最大回合数），玩家将无法再与嫌疑人进行交互，必须根据先前行动获得的信息推断案件真相，并在右端的指控结案面板进行提交。*

---

## 三、 AI 技术选型与适配深度剖析

### 1. 使用了什么 AI 技术？
本系统采用 **单层大语言模型（LLM API）动态提示词路由** 技术，底层的认知流变与真值校验则由传统的**确定性状态机（FSM）**控管。

### 2. 为什么该技术高度适配本玩法？
* **非确定性语言生成模拟“防御机制”**：传统行为树或固定文本难以表现人类在说谎时的微妙语意、含糊其辞（遗漏、误导）以及被激怒后的语调转变。LLM 能够完美生成丰富的 Narrative Layer 语言表象。
* **有限状态机确保“系统刚性”**：如果让 LLM 独自承担证据匹配与矛盾判断，极易由于 Prompt 注入攻击（Prompt Injection）被玩家直接“越狱”套出真相。通过 Python 状态机将压力值数值化，使得审讯过程具备了极强的游戏性与硬性的策略深度——玩家必须像解开一把密码锁一样，按照逻辑顺序出示证据，才能一步步打开证人的 Prompt 限制。

---

## 四、 环境依赖与运行方法 (Installation & Running)

为确保评审顺利，本系统已将所有 API Key 配置项和全局变量外部化，评委无需配置复杂的本地环境变量，可直接一键运行。

### 1. 安装依赖环境
请确保你的系统已安装 Python 3.9+。在项目根目录下执行以下命令安装必要依赖：
```bash
pip install -r requirements.txt
```
> *注：`requirements.txt` 中包含的核心依赖为 `streamlit`、`openai` (或适用于对应大模型 API 的 SDK) 以及 `pydantic`。*

### 2. 配置 API Key（若需要）
本 Demo 默认已内置作业专用测试 Key。如需自行更改，请打开根目录下的 `src/config.py` 文件进行修改：
```python
  "API_KEY" = "YOUR_API_KEY",
  "BASE_URL" = "YOUR_URL",
  "MODEL_NAME" = "YOUR_MODEL_NAME"
```
*(注意：评审结束后，此 Key 将自动做停用处理)*

### 3. 启动游戏 Demo
在终端中执行以下命令启动 Web 交互界面：
```bash
streamlit run src/app.py
```
程序启动后，系统会自动在浏览器中打开游戏页面（默认地址为 `http://localhost:8501`）。
