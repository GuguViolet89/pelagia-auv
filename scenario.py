"""Mission coordinates in metres, east / north / depth. Gazebo uses ENU."""

from math import dist, hypot, isfinite
import random
from radio import settings

DEFAULT = dict(start=[-12, -6, 5], target=[14, 7, 11], seed=42)
BOTTOM = 18
DT = 0.01


def mission(data):
    def point(key):
        p = list(map(float, data[key]))
        if (
            len(p) != 3
            or not all(map(isfinite, p))
            or abs(p[0]) > 30
            or abs(p[1]) > 23
            or not 1 <= p[2] <= 16
        ):
            raise ValueError("坐标范围为 X ±30、Y ±23、深度 1 至 16 米")
        return p

    start, goal = point("start"), point("target")
    seed = int(data["seed"])
    if not 0 <= seed <= 999999 or dist(start, goal) < 1:
        raise ValueError("种子应为 0 至 999999，起终点至少相隔 1 米")
    rng = random.Random(seed)
    # Keep a clear corridor for the baseline controller. Reefs are vertical cylinders.
    vx, vy = goal[0] - start[0], goal[1] - start[1]
    opts = settings(data)
    span = hypot(vx, vy)
    ux, uy = (vx / span, vy / span) if span > 0.0001 else (1.0, 0.0)
    fleet = []
    for g in range(opts["groups"]):
        for j in range(opts["members"]):
            row = (j + 1) // 2
            lateral = ((opts["groups"] - 1) / 2 - g) * 8.5 + (
                0 if not j else (1 if j % 2 else -1) * 2.35
            )
            dx, dy = -row * 3.1 * ux - lateral * uy, -row * 3.1 * uy + lateral * ux
            fleet.append(
                dict(
                    id=chr(65 + g) + str(j + 1),
                    leader=j == 0,
                    group=g,
                    start=[start[0] + dx, start[1] + dy, start[2]],
                    target=[goal[0] + dx, goal[1] + dy, goal[2]],
                )
            )
    kind = data.get("terrain", "survey")
    if kind not in ("survey", "random", "clear"):
        raise ValueError("未知地形设置")
    reefs = []
    # A repeatable obstacle on the middle flagship's nominal route.
    if kind == "survey" and span >= 18:
        a = fleet[((opts["groups"] - 1) // 2) * opts["members"]]["start"]
        reefs.append([a[0] + vx * 0.49, a[1] + vy * 0.49, 1.9, 13.4])
        for frac, side in [(0.32, 5.8), (0.73, -5.5)]:
            x, y = a[0] + vx * frac - uy * side, a[1] + vy * frac + ux * side
            for r, h in [(4.2, 0.5), (3.4, 1.1), (2.6, 1.7)]:
                if max(start[2], goal[2]) < 14:
                    reefs.append([x, y, r, h])
    for _ in range(500):
        x, y, r, h = (
            round(rng.uniform(a, b), 2)
            for a, b in [(-32, 32), (-25, 25), (1, 3.1), (2, 15)]
        )

        def blocked(a):
            dx, dy = x - a["start"][0], y - a["start"][1]
            f = max(0, min(1, (dx * vx + dy * vy) / max(0.00001, vx * vx + vy * vy)))
            return hypot(dx - f * vx, dy - f * vy) < r + 3.2

        if any(
            hypot(x - p[0], y - p[1]) < r + 2.8
            for a in fleet
            for p in (a["start"], a["target"])
        ):
            continue
        if kind == "clear" and any(blocked(a) for a in fleet):
            continue
        if all(hypot(x - a, y - b) > r + c + 1 for a, b, c, _ in reefs):
            reefs.append([x, y, r, h])
        if len(reefs) == 43:
            break
    return dict(
        start=start,
        target=goal,
        seed=seed,
        terrain=kind,
        share=bool(data.get("share", True)),
        reefs=reefs,
        bottom=BOTTOM,
        fleet=fleet,
        **opts,
    )


def world(cfg):
    def geom(shape, color):
        return f"""<collision name="collision"><geometry>{shape}</geometry></collision>
        <visual name="visual"><geometry>{shape}</geometry><material><ambient>{color} 1</ambient>
        <diffuse>{color} 1</diffuse></material></visual>"""

    def fixed(name, x, y, z, shape):
        return f'''<model name="{name}"><static>true</static><pose>{x} {y} {z} 0 0 0</pose>
        <link name="link">{geom(shape, "0.21 0.37 0.38")}</link></model>'''

    env = fixed("bottom", 0, 0, -BOTTOM - 0.5, "<box><size>500 500 1</size></box>")
    for i, (x, y, r, h) in enumerate(cfg["reefs"]):
        env += fixed(
            "reef" + str(i),
            x,
            y,
            -BOTTOM + h / 2,
            f"<cylinder><radius>{r}</radius><length>{h}</length></cylinder>",
        )

    def hull(a):
        x, y, d = a["start"]
        return f"""  <model name="{a["id"]}"><pose>{x} {y} {-d} 0 0 0</pose>
    <link name="hull">
      <inertial><pose>0 0 -0.025 0 0 0</pose><mass>143.36</mass>
      <inertia><ixx>2.2</ixx><iyy>32</iyy><izz>32</izz></inertia></inertial>
      {geom("<box><size>1.6 0.32 0.28</size></box>", "1 0.52 0.04")}
    </link>
    <plugin filename="gz-sim-hydrodynamics-system" name="gz::sim::systems::Hydrodynamics">
      <link_name>hull</link_name>
      <xDotU>-8</xDotU><yDotV>-78</yDotV><zDotW>-82</zDotW>
      <kDotP>-0.15</kDotP><mDotQ>-7</mDotQ><nDotR>-7</nDotR>
      <xU>-25</xU><yV>-80</yV><zW>-90</zW><kP>-4</kP><mQ>-28</mQ><nR>-28</nR>
      <xUabsU>-18</xUabsU><yVabsV>-145</yVabsV><zWabsW>-160</zWabsW>
      <kPabsP>-1</kPabsP><mQabsQ>-18</mQabsQ><nRabsR>-18</nRabsR>
    </plugin>
  </model>
"""

    env += "".join(hull(a) for a in cfg["fleet"])
    return f"""<?xml version="1.0"?>
<sdf version="1.9"><world name="pelagia">
  <physics name="dart" type="ignored"><max_step_size>{DT}</max_step_size><real_time_factor>0</real_time_factor></physics>
  <gravity>0 0 -9.81</gravity>
  <scene><ambient>0.35 0.65 0.74 1</ambient><background>0.02 0.25 0.35 1</background></scene>
  <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"/>
  <plugin filename="gz-sim-scene-broadcaster-system" name="gz::sim::systems::SceneBroadcaster"/>
  <plugin filename="gz-sim-buoyancy-system" name="gz::sim::systems::Buoyancy">
    <uniform_fluid_density>1000</uniform_fluid_density></plugin>
  {env}
</world></sdf>"""
