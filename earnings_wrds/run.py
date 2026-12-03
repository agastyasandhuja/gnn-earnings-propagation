"""Run the pipeline.

python run.py pull    WRDS pulls with one connection (one Duo push): idmap, step1_pull, step1_options, step2_edges
python run.py build   step2_clean, step3_event_returns, step3_surprise
python run.py test    step4_event_level, step5_robustness
python run.py all     pull, then build, then test

Review data/edge_names.csv and the idmap/coverage flags after `pull` before trusting `test`.
"""
import runpy, sys, time

STAGES = {
    "build": ["step2_clean", "step3_event_returns", "step3_surprise", "step8_snapshots", "step9_panel", "step3_options_surprise"],
    "test": ["step4_event_level", "step5_robustness", "step6_segments", "step7_same_group", "step10_baseline", "step11_options_tests", "step12_info_transfer", "step13_graph_momentum", "step14_reversal_replication", "step15_vol_spillover", "step16_vol_graph", "step17_vol_vs_options", "step18_gnn_vol", "step19_short_lag"],
}


def pull():
    import idmap, step1_pull, step1_options, step2_edges
    from common import connect
    db = connect()
    for mod in (idmap, step1_pull, step1_options, step2_edges):
        print(f"\n######## {mod.__name__}")
        mod.main(db)
    db.close()


def run(stage):
    for name in STAGES[stage]:
        print(f"\n######## {name}")
        t = time.time()
        try:
            runpy.run_path(f"{name}.py", run_name="__main__")
        except SystemExit as e:
            if name == "step3_surprise":   # optional; needs ajexq from a fresh pull
                print(f"skipped: {e}")
                continue
            raise
        print(f"({time.time() - t:.0f}s)")


if __name__ == "__main__":
    import os
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    stage = sys.argv[1] if len(sys.argv) > 1 else "help"
    if stage == "pull":
        pull()
    elif stage in STAGES:
        run(stage)
    elif stage == "all":
        pull(); run("build"); run("test")
    else:
        print(__doc__)
