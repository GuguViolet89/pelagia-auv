"""Run the closed-loop tests in independent Gazebo worlds."""

import subprocess
import json
import sys
from pathlib import Path
from scenario import DEFAULT

if __name__ == "__main__":
    for target in [DEFAULT["target"], [-20, -17, 2], [3, -9, 14], [-12, -6, 2]]:
        cfg = dict(DEFAULT, target=target, terrain="clear")
        output = subprocess.check_output(
            [
                sys.executable,
                str(Path(__file__).with_name("engine.py")),
                json.dumps(cfg),
            ],
            text=True,
            timeout=45,
        )
        report = json.loads(output.strip().splitlines()[-1])
        print(json.dumps(report), flush=True)
        low, high = report["depth_range_m"]
        assert report["arrived"] and report["error_m"] < 0.25
        assert low >= min(5, target[2]) - 0.5 and high <= max(5, target[2]) + 0.5
