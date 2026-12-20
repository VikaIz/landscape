import math

WORLD_SEED = 42
BASE_HEIGHT = 210.0      # База для высот
HEIGHT_RANGE = 55.0      # Диапазон (примерно высоты 210..265)
WATER_LEVEL = 228.0      # Уровень воды — выше базы рельефа

# Параметры реки
RIVER_WIDTH = 8.0        # Ширина русла (где гарантированно вода)
RIVER_BANK  = 35.0       # Ширина поймы (песчаный берег)
RIVER_DEPTH = 2.0        # Насколько ниже WATER_LEVEL опускается дно


MIN_TREE_HEIGHT = WATER_LEVEL + 1.5  # 229.5


# Perlin noise 
def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)

def _lerp(a, b, t):
    return a + (b - a) * t

def _gradient(ix, iz, seed):
    h = (ix * 374761393 + iz * 668265263 + seed * 1442695041) & 0xffffffff
    h = (h ^ (h >> 13)) * 1274126177 & 0xffffffff
    angle = (h / 4294967295.0) * 2 * math.pi
    return math.cos(angle), math.sin(angle)

def perlin2(x, z, seed=0):
    x0 = math.floor(x)
    z0 = math.floor(z)
    x1 = x0 + 1
    z1 = z0 + 1
    tx = x - x0
    tz = z - z0
    g00 = _gradient(x0, z0, seed)
    g10 = _gradient(x1, z0, seed)
    g01 = _gradient(x0, z1, seed)
    g11 = _gradient(x1, z1, seed)
    n00 = g00[0] * tx + g00[1] * tz
    n10 = g10[0] * (tx - 1) + g10[1] * tz
    n01 = g01[0] * tx + g01[1] * (tz - 1)
    n11 = g11[0] * (tx - 1) + g11[1] * (tz - 1)
    u = _fade(tx)
    v = _fade(tz)
    return _lerp(_lerp(n00, n10, u), _lerp(n01, n11, u), v) * 1.4142

def fbm(x, z, octaves=6, persistence=0.5, lacunarity=2.0, seed=0):
    total = 0.0
    amplitude = 1.0
    frequency = 1.0
    norm = 0.0
    for octave in range(octaves):
        total += perlin2(x * frequency, z * frequency, seed + octave * 1013) * amplitude
        norm += amplitude
        amplitude *= persistence
        frequency *= lacunarity
    return total / (norm or 1.0)


# Река 
def _distance_to_polyline(x, z, points):
    best = float("inf")
    for (x1, z1), (x2, z2) in zip(points, points[1:]):
        dx, dz = x2 - x1, z2 - z1
        denom = dx * dx + dz * dz
        t = 0.0 if denom == 0 else max(0.0, min(1.0, ((x - x1) * dx + (z - z1) * dz) / denom))
        best = min(best, math.hypot(x - (x1 + t * dx), z - (z1 + t * dz)))
    return best

RIVER = [(-1200, 700), (-900, 400), (-600, 180), (-300, -20), (0, 110),
         (300, 70), (600, 220), (900, 480), (1200, 720)]

def _smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def height_at(x, z):
    n = fbm(x / 80.0, z / 80.0, octaves=6, persistence=0.5, seed=WORLD_SEED)
    base_h = (n + 1.0) * 0.5
    raw = BASE_HEIGHT + base_h * HEIGHT_RANGE

    river_dist = _distance_to_polyline(x, z, RIVER)

    if river_dist < RIVER_WIDTH:
        raw = WATER_LEVEL - RIVER_DEPTH
    elif river_dist < RIVER_BANK:
        t = _smoothstep(RIVER_WIDTH, RIVER_BANK, river_dist)
        river_floor = WATER_LEVEL - RIVER_DEPTH
        raw = river_floor + (raw - river_floor) * t

    return max(BASE_HEIGHT - 10.0, min(BASE_HEIGHT + HEIGHT_RANGE, raw))


def biome_at(x, z):
    h = height_at(x, z)
    if h < WATER_LEVEL:
        return "river"
    
    river_dist = _distance_to_polyline(x, z, RIVER)
    if river_dist < RIVER_BANK:
        return "sand"

    if h < WATER_LEVEL + 2.0:
        return "sand"
    
    # Остальные биомы по высоте
    norm_h = (h - BASE_HEIGHT) / HEIGHT_RANGE
    if norm_h < 0.10:
        return "sand"
    if norm_h < 0.60:
        return "forest_low"
    return "forest_high"
