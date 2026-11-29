from dataclasses import dataclass, field

CABLES = [
    (35, 170, 900, 0.868, 0.100), (50, 220, 1100, 0.607, 0.090),
    (70, 270, 1300, 0.434, 0.090), (95, 320, 1600, 0.320, 0.085),
    (120, 360, 1900, 0.254, 0.085), (150, 405, 2300, 0.203, 0.080),
    (185, 460, 2800, 0.164, 0.080), (240, 530, 3400, 0.127, 0.080),
]

@dataclass
class Config:
    W: int = 20
    H: int = 20
    cell_km: float = 0.5
    obstacles: list = field(default_factory=lambda:
    [(r, c) for r in range(8, 12) for c in range(8, 12)])
    source: tuple = (2, 2)
    tps: list = field(default_factory=lambda:
        [(2, 18, 630), (18, 2, 400), (18, 18, 630), (10, 2, 250), (10, 18, 400)])
    topology: str = "mst"
    reserve_check: bool = True
    du_limit: float = 5.0
    cos_phi: float = 0.92
    U_nom: float = 10.0
    econ: bool = False
    j_ec: float = 1.0
    lambda_km: float = 0.05
    t_repair: float = 24.0
    t_switch: float = 1.0
    trench_price: float = 1000.0