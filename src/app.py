# app.py
import streamlit as st
import json
from game_scene import load_scenario
from core_logic import GameMaster, EvidenceSystem, StateManager
from agent_engine import PromptCompiler, MemoryManager, WitnessLLMClient
from config import API_KEY, BASE_URL, MODEL_NAME

st.set_page_config(page_title="AI Court - System Demo", layout="wide")

# ==========================================
# 1. 规范依赖注入流
# ==========================================
if "game_started" not in st.session_state:
    st.title("⚖️ AI法庭：多智能体动态证词推理系统")
    st.markdown("### 请选择你想审理的案件：")
    scenario_input = st.number_input("目标案件 ID", min_value=1, step=1)
    
    if st.button("Mission START！", type="primary"):
        config = load_scenario(scenario_id=scenario_input)
        st.session_state.config = config
        
        st.session_state.game_master = GameMaster(truth=config.truth, max_turns=config.max_turns)
        st.session_state.evidence_sys = EvidenceSystem(evidence_db=config.initial_evidence)
        st.session_state.state_mgr = StateManager(initial_states=config.initial_witnesses, v_matrix=config.vulnerability_matrix)
        
        st.session_state.prompt_compiler = PromptCompiler()
        st.session_state.memory_mgr = MemoryManager(max_context_length=10)
        
        # 严格对齐包含 use_mock 的网络句柄初始化
        st.session_state.llm_client = WitnessLLMClient(
            api_key=API_KEY, 
            base_url=BASE_URL, 
            model_name=MODEL_NAME,
            use_mock=False
        )
        
        st.session_state.game_started = True
        st.session_state.verdict_result = None

        # 新增：初始化前端独立的“已阅线索”状态集合。
        # 冷启动时，将初始已经解锁的证据默认加入已阅名单，避免首次进游戏满屏都是 NEW
        st.session_state.viewed_evidence = {
            ev.id for ev in config.initial_evidence.values() if ev.is_unlocked
        }
        st.rerun()

# ==========================================
# 2. 事件驱动与视图渲染
# ==========================================
else:
    config = st.session_state.config
    gm: GameMaster = st.session_state.game_master
    ev_sys: EvidenceSystem = st.session_state.evidence_sys
    sm: StateManager = st.session_state.state_mgr
    mm: MemoryManager = st.session_state.memory_mgr
    llm: WitnessLLMClient = st.session_state.llm_client
    compiler: PromptCompiler = st.session_state.prompt_compiler
    
    st.title(f"案卷编号：{config.title}")

    # 渲染案件背景信息
    with st.expander("📜 案卷背景 (Background Story)", expanded=True):
        st.write(config.background_story)
    
    if gm.is_time_over() and st.session_state.verdict_result is None:
        st.warning("⏳ 警告：你的侦查时间已到，无法继续获取新线索或向嫌疑人提问。请立即在右侧【真相矩阵判决】面板提交最终起诉书。")

    if st.session_state.verdict_result is not None:
        if st.session_state.verdict_result:
            st.success("✅ 真相重构成功。起诉逻辑链与底层客观事实达成完全同构。")
            st.balloons()
        else:
            st.error("❌ 真相重构失败。起诉逻辑链与底层客观事实间存在出入。")

            # === 新增：查看正确答案的交互逻辑 ===
            if st.button("👁️ 解密客观真相 (Show Objective Truth)"):
                truth = gm.truth
                st.warning(
                    f"**系统底层的真实日志记录如下：**\n\n"
                    f"- 🎯 **凶手 (Murderer):** `{truth.murderer}`\n"
                    f"- 🔪 **凶器 (Weapon):** `{truth.weapon}`\n"
                    f"- ⏱️ **作案时间 (Time):** `{truth.time}`"
                )
            # ==================================
        if st.button("清空上下文并返回"):
            st.session_state.clear()
            st.rerun()
        st.stop()

    col_left, col_mid, col_right = st.columns([1, 2.5, 1])
    
    with col_left:
        st.subheader("🔍 已发现证据汇总")
        st.metric("行动次数消耗 (Turns)", f"{gm.current_turn} / {gm.max_turns}")
        st.progress(gm.current_turn / gm.max_turns)
        st.divider()
        st.markdown("**已获得的证据链：**")
        
        unlocked_evs = ev_sys.get_unlocked_evidence()
        if not unlocked_evs:
            st.caption("暂无已获取证据")
        for ev in unlocked_evs:
            # with st.expander(f"📦 {ev.name}"):
            #     st.write(ev.description)
            #     st.caption(f"ID: `{ev.id}`")
            # 状态推导：判断该线索 ID 是否在已阅集合中
            is_new = ev.id not in st.session_state.viewed_evidence
            
            # 动态编译 UI 标签
            expander_label = f"📦 {ev.name} :red[**NEW!**]" if is_new else f"📦 {ev.name}"
            
            with st.expander(expander_label):
                st.write(ev.description)
                st.caption(f"ID: `{ev.id}`")
                
                # 若为新线索，提供消除状态的交互入口
                if is_new:
                    if st.button("标记为已读 (Mark as Read)", key=f"read_{ev.id}"):
                        # 将 ID 压入已阅集合，并触发全局视图重绘
                        st.session_state.viewed_evidence.add(ev.id)
                        st.rerun()

    with col_mid:
        st.subheader("🗣️ 交互审讯 (Cross-Examination)")
        witness_ids = list(config.initial_witnesses.keys())
        tabs = st.tabs([f"嫌疑人: {wid}" for wid in witness_ids])
        
        for idx, w_id in enumerate(witness_ids):
            with tabs[idx]:
                current_w_state = sm.states[w_id]
                
                stress_ratio = min(current_w_state.stress / 10.0, 1.0)
                st.markdown(f"**心理压力 (Stress):** {current_w_state.stress}/10")
                st.progress(stress_ratio)
                
                if current_w_state.is_broken:
                    st.error("对方的心理防线已崩溃！他会如实交待所有你向他提出的问题。")
                
                chat_container = st.container(height=350)
                history = mm.get_context(w_id)
                with chat_container:
                    for msg in history:
                        with st.chat_message(msg['role']):
                            raw_content = msg['content']

                            if isinstance(raw_content, dict):
                                # 存入的是字典对象
                                st.write(raw_content.get("dialogue", str(raw_content)))
                            elif isinstance(raw_content, str) and raw_content.strip().startswith("{"):
                                # 存入的是 JSON 格式的字符串
                                try:
                                    parsed_data = json.loads(raw_content)
                                    st.write(parsed_data.get("dialogue", raw_content))
                                except json.JSONDecodeError:
                                    st.write(raw_content)
                            else:
                                # 正常的纯文本字符串
                                st.write(raw_content)

                st.markdown("---")
                
                # ==========================================
                # UI 表现层逻辑：硬过滤 (Hard Filter)
                # ==========================================
                # 通过差集运算过滤已呈现证据，避免系统冗余操作
                available_evs = [ev for ev in unlocked_evs if ev.id not in current_w_state.presented_evidence]
                
                if not available_evs and unlocked_evs:
                    st.info("📭 当前所有已获得证据均已向该嫌疑人出示完毕。")
                else:
                    ev_options = {ev.name: ev.id for ev in available_evs}
                    selected_ev_name = st.selectbox(
                        "向此嫌疑人出示证据：", 
                        options=["(不执行)"] + list(ev_options.keys()), 
                        key=f"ev_sel_{w_id}",
                        disabled=gm.is_time_over()
                    )
                    
                    if st.button("执行出示命令", key=f"btn_ev_{w_id}", disabled=gm.is_time_over()):
                        if selected_ev_name != "(不执行)":
                            target_ev_id = ev_options[selected_ev_name]
                            sm.present_evidence(w_id, target_ev_id)
                            gm.advance_turn()
                            st.rerun()
                
                if user_input := st.chat_input(f"发起审讯至 {w_id}...", key=f"chat_{w_id}", disabled=gm.is_time_over()):
                    response = llm.chat(w_id, user_input, current_w_state, mm, compiler)
                    gm.advance_turn()

                    dropped_ids = response.get("dropped_evidence_ids", [])
                    
                    # 鲁棒性校验：确保 LLM 返回的是数组结构
                    if isinstance(dropped_ids, list) and len(dropped_ids) > 0:
                        for eid in dropped_ids:
                            try:
                                # 原子化解锁线索
                                ev_sys.unlock_evidence(eid)
                                # 提取具体线索名以渲染精准的 Toast 提示
                                evidence_name = ev_sys.evidence_db[eid].name
                                st.toast(f"获得新线索：{evidence_name}！", icon="🔍")
                            except KeyError:
                                # 强隔离：静默过滤大语言模型产生的幻觉 ID
                                pass
                    st.rerun()

    with col_right:
        st.subheader("⚖️ 真相矩阵判决")
        guess_murderer = st.text_input("凶手 (Murderer)")
        guess_weapon = st.text_input("凶器 (Weapon)")
        guess_time = st.text_input("作案时间 (Time)")
        
        if st.button("提交最终校验", type="primary", use_container_width=True):
            player_guess = {'murderer': guess_murderer, 'weapon': guess_weapon, 'time': guess_time}
            st.session_state.verdict_result = gm.submit_verdict(player_guess)
            st.rerun()