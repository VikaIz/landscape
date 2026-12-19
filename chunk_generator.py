"""Детерминированная генерация бесконечного мира чанками."""
import hashlib
import random
from functools import lru_cache
from terrain import height_at, biome_at, WATER_LEVEL, MIN_TREE_HEIGHT

CHUNK_SIZE = 64.0
GRID_STEP = 2.0
WORLD_SEED = 42


def _seed_for_chunk(cx, cz, world_seed=WORLD_SEED):
    raw = f"{world_seed}:{cx}:{cz}".encode()
    return int(hashlib.sha256(raw).hexdigest()[:16], 16)


@lru_cache(maxsize=512)
def _generate_chunk_cached(cx, cz, chunk_size, grid_step, world_seed):
    if chunk_size % grid_step != 0:
        raise ValueError("chunk_size должен делиться на grid_step без остатка")
    # ФИКС ШВА: добавляем по 1 узлу с каждой стороны (HALO)
    HALO = 1
    n = int(chunk_size / grid_step) + 1
    n_ext = n + 2 * HALO
    origin_x = cx * chunk_size - HALO * grid_step
    origin_z = cz * chunk_size - HALO * grid_step

    heights = []
    for iz in range(n_ext):
        row = []
        z = origin_z + iz * grid_step
        for ix in range(n_ext):
            x = origin_x + ix * grid_step
            row.append(round(height_at(x, z), 3))
        heights.append(row)

    rng = random.Random(_seed_for_chunk(cx, cz, world_seed))
    trees = []
    attempts = 0
    MIN_DISTANCE = 2.5

    while len(trees) < 15 and attempts < 300:
        attempts += 1
        x = cx * chunk_size + rng.uniform(1, chunk_size - 1)
        z = cz * chunk_size + rng.uniform(1, chunk_size - 1)
        h = height_at(x, z)

        #используем общий порог MIN_TREE_HEIGHT
        if h < MIN_TREE_HEIGHT:
            continue

        # проверяем биом — деревья не растут на песке и в воде
        biome = biome_at(x, z)
        if biome in ("river", "sand"):
            continue

        too_close = False
        for t in trees:
            if (x - t["x"]) ** 2 + (z - t["z"]) ** 2 < (MIN_DISTANCE * MIN_DISTANCE):
                too_close = True
                break
        if too_close:
            continue

        if biome == "forest_high":
            weights = [("pine", 0.60), ("birch", 0.25), ("oak", 0.15)]
        elif biome == "forest_low":
            weights = [("birch", 0.40), ("oak", 0.40), ("pine", 0.20)]
        else:
            weights = [("oak", 0.33), ("birch", 0.33), ("pine", 0.34)]

        pick = rng.random()
        cumulative = 0
        species = weights[-1][0]
        for kind, weight in weights:
            cumulative += weight
            if pick <= cumulative:
                species = kind
                break

        variation = rng.randint(0, 4)
        trees.append({
            "x": round(x, 3),
            "z": round(z, 3),
            "y": 0.0,
            "species": species,
            "scale": round(rng.uniform(.8, 1.4), 2),
            "biome": biome,
            "variation": variation,
        })

    return {
        "cx": cx, "cz": cz,
        "chunkSize": chunk_size, "gridStep": grid_step,
        "halo": HALO,
        "heights": heights,
        "trees": trees,
    }


def generate_chunk(cx, cz, chunk_size=CHUNK_SIZE, grid_step=GRID_STEP, world_seed=WORLD_SEED):
    return _generate_chunk_cached(cx, cz, chunk_size, grid_step, world_seed)