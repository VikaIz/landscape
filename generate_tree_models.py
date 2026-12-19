"""Генератор деревьев (L-системы) с экспортом в GLB."""
import os
import random
import numpy as np
import trimesh
from trimesh import creation as tc

from lsystem import expand_lsystem, interpret_3d

SPECIES = {
    "pine": {
        "axiom": "F", "rules": {"F": "F[+F][-F][&F][^F]F"},
        "iterations": 3, "length": 0.48, "radius": 0.060,
        "angle": 34, "shrink": 0.74, "radius_shrink": 0.58,
        "height_scale": 0.90, "width_scale": 0.88,
        "sphere_size": (0.05, 0.12), "spheres_per_tip": (2, 8),
        "leaf_color": (0.075, 0.20, 0.045),
        "trunk_color": (0.30, 0.19, 0.10),
        "seed_base": 100,
    },
    "oak": {
        "axiom": "F", "rules": {"F": "F[+F][-F][&F]F[^F]"},
        "iterations": 3, "length": 0.43, "radius": 0.075,
        "angle": 40, "shrink": 0.76, "radius_shrink": 0.60,
        "height_scale": 0.88, "width_scale": 1.05,
        "sphere_size": (0.15, 0.20), "spheres_per_tip": (3, 6),
        "leaf_color": (0.13, 0.34, 0.075),
        "trunk_color": (0.29, 0.17, 0.09),
        "seed_base": 200,
    },
    "birch": {
        "axiom": "F", "rules": {"F": "F[+F][-F][&F]F[^F]"},
        "iterations": 3, "length": 0.46, "radius": 0.043,
        "angle": 35, "shrink": 0.78, "radius_shrink": 0.52,
        "height_scale": 0.92, "width_scale": 0.78,
        "sphere_size": (0.05, 0.08), "spheres_per_tip": (2, 5),
        "leaf_color": (0.19, 0.39, 0.10),
        "trunk_color": (0.72, 0.70, 0.62),
        "seed_base": 300,
    },
}


def transform_point(p, spec):
    x, y, z = map(float, p)
    return np.array([x * spec["width_scale"],
                     y * spec["height_scale"],
                     z * spec["width_scale"]], dtype=float)


def make_cylinder(p1, p2, radius, sides=6):
    p1, p2 = np.asarray(p1, dtype=float), np.asarray(p2, dtype=float)
    height = float(np.linalg.norm(p2 - p1))
    if height < 1e-6:
        return None

    cyl = tc.cylinder(radius=radius, height=height, sections=sides)
    direction = (p2 - p1) / height
    z_axis = np.array([0.0, 0.0, 1.0])

    v = np.cross(z_axis, direction)
    c = float(np.dot(z_axis, direction))
    v_norm = np.linalg.norm(v)

    if v_norm < 1e-6:
        R = np.eye(3) if c > 0 else np.diag([1.0, -1.0, -1.0])
    else:
        vx = np.array([
            [0.0,   -v[2],  v[1]],
            [v[2],   0.0,  -v[0]],
            [-v[1],  v[0],  0.0]
        ])
        R = np.eye(3) + vx + vx @ vx * ((1.0 - c) / (v_norm * v_norm))

    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = (p1 + p2) / 2.0
    cyl.apply_transform(T)
    return cyl


def make_sphere(center, radius, subdivisions=1):
    s = tc.icosphere(subdivisions=subdivisions, radius=radius)
    s.apply_translation(np.asarray(center, dtype=float))
    return s


def add_sphere_cluster(center, spec, rng, meshes):
    x, y, z = center
    min_size, max_size = spec["sphere_size"]
    avg_size = (min_size + max_size) / 2
    spread = avg_size * 0.6
    amount = rng.randint(*spec["spheres_per_tip"])
    for _ in range(amount):
        ox = rng.uniform(-spread, spread)
        oz = rng.uniform(-spread, spread)
        oy = rng.uniform(-spread * 0.6, spread * 0.6)
        size = rng.uniform(min_size, max_size)
        meshes.append(make_sphere([x + ox, y + oy, z + oz], size, subdivisions=1))


def generate_one(name, variation_idx):
    spec = SPECIES[name]
    seed = spec["seed_base"] + variation_idx * 37
    rng = random.Random(seed)

    np_rng = np.random.default_rng(seed)

    angle_var = rng.uniform(-12, 12)
    length_var = rng.uniform(0.85, 1.15)
    shrink_var = rng.uniform(0.9, 1.1)

    commands = expand_lsystem(spec["axiom"], spec["rules"], spec["iterations"])
    segments, tips = interpret_3d(
        commands,
        start_pos=np.array([0.0, 0.0, 0.0]),
        length=spec["length"] * length_var,
        radius=spec["radius"],
        angle=spec["angle"] + angle_var,
        shrink=spec["shrink"] * shrink_var,
        radius_shrink=spec["radius_shrink"],
        rng=np_rng,  
    )

    converted_segments = [
        (transform_point(p1, spec), transform_point(p2, spec),
         r * (0.92 ** max(0, d)), d)
        for p1, p2, r, d in segments
    ]
    converted_tips = [(transform_point(pos, spec), r) for pos, r in tips]

    trunk_meshes = []
    crown_meshes = []

    for p1, p2, radius, depth in converted_segments:
        cyl = make_cylinder(p1, p2, radius, sides=6)
        if cyl is not None:
            trunk_meshes.append(cyl)


    for pos, _ in converted_tips:
        add_sphere_cluster(pos, spec, rng, crown_meshes)

    trunk = trimesh.util.concatenate(trunk_meshes) if trunk_meshes else trimesh.Trimesh()
    crown = trimesh.util.concatenate(crown_meshes) if crown_meshes else trimesh.Trimesh()

    def rgba(color):
        return tuple(int(c * 255) for c in color) + (255,)


    trunk.visual.material = trimesh.visual.material.SimpleMaterial(
        diffuse=rgba(spec["trunk_color"]), alphaMode="OPAQUE"
    )
    crown.visual.material = trimesh.visual.material.SimpleMaterial(
        diffuse=rgba(spec["leaf_color"]), alphaMode="OPAQUE"
    )

    trunk.process(validate=True)
    crown.process(validate=True)

    scene = trimesh.Scene()
    scene.add_geometry(trunk, node_name="trunk", geom_name="trunk")
    scene.add_geometry(crown, node_name="crown", geom_name="crown")

    out_dir = os.path.join("assets", "trees", name)
    os.makedirs(out_dir, exist_ok=True)
    glb_path = os.path.join(out_dir, f"{name}_{variation_idx}.glb")

    scene.export(glb_path, include_normals=True)

    return glb_path, len(converted_segments), len(trunk.vertices) + len(crown.vertices)


def main():
    for species in ("pine", "oak", "birch"):
        for i in range(5):
            path, branches, vertices = generate_one(species, i)
            print(f"{species}_{i}: {branches} ветвей, {vertices} вершин -> {path}")


if __name__ == "__main__":
    main()