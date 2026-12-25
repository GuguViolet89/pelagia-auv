"""Mission coordinates in metres, east / north / depth. Gazebo uses ENU."""

from math import dist, hypot, isfinite
import random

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
    reefs = []
    for _ in range(500):
        x, y, r, h = (
            round(rng.uniform(a, b), 2)
            for a, b in [(-32, 32), (-25, 25), (1, 3.1), (2, 15)]
        )
        dx, dy = x - start[0], y - start[1]
        f = max(0, min(1, (dx * vx + dy * vy) / max(0.00001, vx * vx + vy * vy)))
        if hypot(dx - f * vx, dy - f * vy) < r + 3.2:
            continue
        if all(hypot(x - a, y - b) > r + c + 1 for a, b, c, _ in reefs):
            reefs.append([x, y, r, h])
        if len(reefs) == 43:
            break
    return dict(start=start, target=goal, seed=seed, reefs=reefs, bottom=BOTTOM)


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
    x, y, d = cfg["start"]
    # A 1.6 x .32 x .28 m displacement envelope at 1000 kg/m³ gives 143.36 kg.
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
  <model name="auv"><pose>{x} {y} {-d} 0 0 0</pose>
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
</world></sdf>"""
