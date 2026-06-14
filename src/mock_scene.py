# mock_scene.py
from shared_types import ScenarioConfig, TruthMatrix, Evidence, WitnessState

def load_scenario(scenario_id: int) -> ScenarioConfig:
    if scenario_id != 1:
        raise ValueError(f"Scenario {scenario_id} not found. Defaulting to 1 for demo.")
        
    return ScenarioConfig(
        scenario_id=1,
        title="硅基之影",
        background_story="科研中心发生了一起离奇的宕机事件，核心数据被抹除。三台仿生人助理成为了唯一在场的嫌疑目标...",
        truth=TruthMatrix(murderer="Nexus-7", weapon="电磁脉冲发生器", time="23:45"),
        initial_evidence={
            "ev_001": Evidence(id="ev_001", name="烧焦的电路板", description="散发着臭氧的气味。", is_unlocked=True),
            "ev_002": Evidence(id="ev_002", name="休眠日志", description="记录了系统强制关机的时间。"),
        },
        initial_witnesses={
            "Nexus-7": WitnessState(witness_id="Nexus-7", memory="我在待机。", personality="冷漠", hidden_goal="掩盖脉冲记录"),
            "Echo-3": WitnessState(witness_id="Echo-3", memory="我听到了电流声。", personality="胆小", hidden_goal="自保"),
        },
        vulnerability_matrix={
            "Nexus-7": {"ev_001": 5},
            "Echo-3": {"ev_002": 8}
        },
        max_turns=10
    )