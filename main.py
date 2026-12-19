from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.shaders import lit_with_shadows_shader
from functools import lru_cache
import os
import math
from terrain import (
    height_at as _raw_height_at,
    biome_at as _raw_biome_at,
    MIN_TREE_HEIGHT,  
)
from chunk_generator import generate_chunk, CHUNK_SIZE, GRID_STEP


def rgb255(r, g, b, a=255):
    return color.rgba(r / 255.0, g / 255.0, b / 255.0, a / 255.0)


@lru_cache(maxsize=65536)
def height_at(x: float, z: float) -> float:
    return _raw_height_at(round(x, 3), round(z, 3))


@lru_cache(maxsize=65536)
def biome_at(x: float, z: float) -> str:
    return _raw_biome_at(round(x, 3), round(z, 3))


app = Ursina(title="Построение бесконечного процедурного леса", borderless=False, fullscreen=True)
window.fullscreen = True
window.color = rgb255(159, 199, 215)
window.fps_counter.enabled = True


#МОДЕЛИ ДЕРЕВЬЕВ (.glb) 
SPECIES_LIST = ["pine", "oak", "birch"]
TREE_PATHS = {}
TREE_STYLES = {
    "pine": {
        "trunk": rgb255(95, 60, 30),
        "crown": rgb255(42, 115, 48),
    },
    "oak": {
        "trunk": rgb255(90, 55, 28),
        "crown": rgb255(82, 162, 60),
    },
    "birch": {
        "trunk": rgb255(238, 234, 222),
        "crown": rgb255(150, 208, 102),
    },
}

for species in SPECIES_LIST:
    TREE_PATHS[species] = []
    for i in range(5):
        rel_with_assets = f"assets/trees/{species}/{species}_{i}.glb"
        if os.path.exists(rel_with_assets):
            TREE_PATHS[species].append(rel_with_assets)

if not any(TREE_PATHS.values()):
    raise SystemExit("Модели не найдены! Сначала выполните: py generate_tree_models.py")

TREE_BASE_SCALE = 7.5
TREE_SINK = 0.03
MAX_TREES_PER_CHUNK = 15
TREE_TRUNK_BASE_RADIUS = 0.24

RENDER_DISTANCE = 1
CHUNKS_PER_FRAME = 1

WALK_SPEED = 8.0
SPRINT_SPEED = 18.0
EYE_HEIGHT = 1.65

# НЕБО И 3D-ОСВЕЩЕНИЕ 
Sky(color=rgb255(159, 199, 215))
al = AmbientLight(color=rgb255(180, 190, 180))
sun = DirectionalLight(position=(-60, 110, 50), rotation=(45, -35, 0))
sun.color = rgb255(235, 225, 205)
sun.shadows = True

# ИГРОК 
player = FirstPersonController(speed=WALK_SPEED, collider='capsule', enabled=False)
player.gravity = 0
player.jump_height = 0
player.camera_pivot.y = 1.35


def reset_camera_straight():
    player.rotation_x = 0
    player.camera_pivot.rotation_x = 0
    if hasattr(player, "cursor") and player.cursor:
        player.cursor.enabled = True


def find_safe_spawn(start_x=0.0, start_z=0.0, min_clearance=4.0):
    chunk0 = generate_chunk(0, 0)
    trees0 = chunk0.get("trees", [])

    candidates = [(start_x, start_z)]
    for radius in (3.0, 6.0, 9.0, 12.0):
        for angle_deg in range(0, 360, 30):
            rad = math.radians(angle_deg)
            candidates.append((start_x + math.cos(rad) * radius, start_z + math.sin(rad) * radius))

    for cx, cz in candidates:
        clear = True
        for t in trees0:
            if (cx - t["x"]) ** 2 + (cz - t["z"]) ** 2 < min_clearance ** 2:
                clear = False
                break
        if clear:
            return cx, height_at(cx, cz) + EYE_HEIGHT + 0.2, cz

    return start_x, height_at(start_x, start_z) + EYE_HEIGHT + 0.2, start_z


#  МЕНЮ И ПАУЗА
game_started = False
is_paused = False
menu_panel = Entity(parent=camera.ui, model='quad', scale=(2, 2), color=rgb255(16, 37, 29, 215))

title_text = Text("Построение бесконечного процедурного леса", parent=camera.ui, y=0.32, scale=2.0, origin=(0, 0), color=rgb255(255, 255, 255))
subtitle_text = Text("L-системы · бесконечные чанки · биомы", parent=camera.ui, y=0.20, scale=1.1, origin=(0, 0), color=rgb255(217, 237, 181))
hint_text = Text("WASD — движение · Shift — быстрее · Esc — пауза", parent=camera.ui, y=-0.36, scale=0.9, origin=(0, 0), color=rgb255(215, 225, 215))


def set_menu_visible(visible: bool):
    menu_panel.enabled = visible
    title_text.enabled = visible
    subtitle_text.enabled = visible
    hint_text.enabled = visible
    btn_play.enabled = visible
    btn_exit.enabled = visible
    btn_play.text = "Продолжить" if is_paused else "Начать"


def start_or_resume_game():
    global game_started, is_paused
    first_start = not game_started
    set_menu_visible(False)
    game_started = True
    is_paused = False
    player.enabled = True
    mouse.locked = True
    if first_start:
        player.position = find_safe_spawn(0.0, 0.0, min_clearance=4.5)
        reset_camera_straight()


def pause_game():
    global is_paused
    if not game_started or is_paused:
        return
    is_paused = True
    mouse.locked = False
    player.enabled = False
    set_menu_visible(True)


def exit_game():
    application.quit()


btn_play = Button(text="Начать", parent=camera.ui, y=-0.04, scale=(0.32, 0.09), color=rgb255(85, 155, 75), highlight_color=rgb255(105, 180, 90), pressed_color=rgb255(60, 120, 55), text_color=rgb255(255, 255, 255), on_click=start_or_resume_game)
btn_exit = Button(text="Выход", parent=camera.ui, y=-0.18, scale=(0.32, 0.09), color=rgb255(175, 55, 55), highlight_color=rgb255(205, 75, 75), pressed_color=rgb255(135, 35, 35), text_color=rgb255(255, 255, 255), on_click=exit_game)

#  ЧАНКИ 
active_chunks = {}
load_queue = []
tree_load_queue = []
TREES_PER_FRAME = 2


def _det_hash(x, z):
    ix = int(round(x * 1000))
    iz = int(round(z * 1000))
    return int(abs(ix * 73856093) ^ abs(iz * 19349663))


def biome_color(biome):
    if biome == "river":
        return rgb255(38, 102, 191)
    if biome == "sand":
        return rgb255(166, 153, 128)
    if biome == "forest_high":
        return rgb255(38, 102, 38)
    return rgb255(64, 128, 51)


def _apply_tree_3d_style(tree_entity, species):
    style = TREE_STYLES.get(species, TREE_STYLES["oak"])
    trunk_col = style["trunk"]  # Color (rgba), передаём как есть
    crown_col = style["crown"]

    try:
        trunk_matches = tree_entity.findAllMatches("**/trunk*") or []
        crown_matches = tree_entity.findAllMatches("**/crown*") or []
    except Exception:
        trunk_matches, crown_matches = [], []

    for np_ in trunk_matches:
        try:
            np_.setTwoSided(False)
            np_.setColor(trunk_col)
            np_.setShader(lit_with_shadows_shader)
        except Exception:
            pass

    for np_ in crown_matches:
        try:
            np_.setTwoSided(False)
            np_.setColor(crown_col)
            np_.setShader(lit_with_shadows_shader)
        except Exception:
            pass


class Chunk:
    def __init__(self, cx, cz):
        self.cx, self.cz = cx, cz
        self.entities = []
        self.colliders_xz = []
        self.pending_trees = []
        self._build()

    def _build(self):
        data = generate_chunk(self.cx, self.cz)
        halo = data.get("halo", 0)
        ox = self.cx * CHUNK_SIZE - halo * GRID_STEP
        oz = self.cz * CHUNK_SIZE - halo * GRID_STEP
        n = len(data["heights"])

        verts, cols, uvs, tris = [], [], [], []
        for iz in range(n):
            for ix in range(n):
                wx = ox + ix * GRID_STEP
                wz = oz + iz * GRID_STEP
                wy = data["heights"][iz][ix]
                verts.append(Vec3(wx, wy, wz))
                cols.append(biome_color(biome_at(wx, wz)))
                uvs.append(Vec2(ix / max(1, n - 1), iz / max(1, n - 1)))

        for iz in range(n - 1):
            for ix in range(n - 1):
                i = iz * n + ix
                tris.append((i, i + n, i + 1))
                tris.append((i + 1, i + n, i + n + 1))

        mesh = Mesh(vertices=verts, colors=cols, uvs=uvs, triangles=tris, mode='triangle')
        terrain = Entity(model=mesh, double_sided=True, shader=lit_with_shadows_shader)
        terrain.color = color.white  # не перекрывать vertex colors
        self.entities.append(terrain)

        eligible = 0
        for t in data["trees"]:
            if eligible >= MAX_TREES_PER_CHUNK:
                break
            if height_at(t["x"], t["z"]) < MIN_TREE_HEIGHT:
                continue
            if biome_at(t["x"], t["z"]) in ("river", "sand"):
                continue
            paths = TREE_PATHS.get(t["species"], TREE_PATHS["oak"])
            if not paths:
                continue
            self.pending_trees.append(t)
            eligible += 1

    def spawn_tree(self, t):
        ground_y = height_at(t["x"], t["z"])
        paths = TREE_PATHS.get(t["species"], TREE_PATHS["oak"])
        if not paths:
            return

        h = _det_hash(t["x"], t["z"])
        model_path = paths[h % len(paths)]
        rot = (math.sin(t["x"] * 12.3 + t["z"] * 4.1) + 1.0) * 180.0
        tree_scale = t["scale"] * TREE_BASE_SCALE

        tree = Entity(
            model=model_path,
            position=(t["x"], ground_y, t["z"]),
            rotation_y=rot,
            scale=tree_scale,
            double_sided=False,
        )

        try:
            bounds = tree.getTightBounds(render)
            if bounds:
                tree.y += (ground_y - TREE_SINK - 0.08) - bounds[0].y
            else:
                tree.y = ground_y - TREE_SINK
        except Exception as error:
            print(f"Не удалось определить основание дерева {model_path}: {error}")
            tree.y = ground_y - TREE_SINK

        tree.shader = lit_with_shadows_shader
        # tree.texture = 'white_cube'
        _apply_tree_3d_style(tree, t["species"])

        self.entities.append(tree)
        self.colliders_xz.append(
            (t["x"], t["z"], TREE_TRUNK_BASE_RADIUS * tree_scale)
        )

    def destroy(self):
        for e in self.entities:
            destroy(e)
        self.entities.clear()
        self.colliders_xz.clear()
        self.pending_trees.clear()


def is_blocked_by_tree(x, z, player_radius=0.45):
    pcx = int(math.floor(x / CHUNK_SIZE))
    pcz = int(math.floor(z / CHUNK_SIZE))
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            chunk = active_chunks.get((pcx + dx, pcz + dz))
            if not chunk:
                continue
            for tx, tz, trunk_r in chunk.colliders_xz:
                min_dist = trunk_r + player_radius
                if (x - tx) ** 2 + (z - tz) ** 2 < min_dist ** 2:
                    return True
    return False


def update_chunks():
    pcx = int(math.floor(player.x / CHUNK_SIZE))
    pcz = int(math.floor(player.z / CHUNK_SIZE))
    needed = set()
    for dx in range(-RENDER_DISTANCE, RENDER_DISTANCE + 1):
        for dz in range(-RENDER_DISTANCE, RENDER_DISTANCE + 1):
            needed.add((pcx + dx, pcz + dz))

    for key in list(active_chunks.keys()):
        if key not in needed:
            active_chunks[key].destroy()
            del active_chunks[key]
    if tree_load_queue:
        tree_load_queue[:] = [item for item in tree_load_queue if item[0] in active_chunks]

    load_queue[:] = [k for k in load_queue if k in needed and k not in active_chunks]

    new_needed = [k for k in needed if k not in active_chunks and k not in load_queue]
    new_needed.sort(key=lambda k: (k[0] - pcx) ** 2 + (k[1] - pcz) ** 2)
    for k in new_needed:
        load_queue.append(k)

    for _ in range(CHUNKS_PER_FRAME):
        if not load_queue:
            break
        cx, cz = load_queue.pop(0)
        if (cx, cz) not in active_chunks:
            chunk = Chunk(cx, cz)
            active_chunks[(cx, cz)] = chunk
            for tree_data in chunk.pending_trees:
                tree_load_queue.append(((cx, cz), tree_data))
            chunk.pending_trees.clear()

    for _ in range(TREES_PER_FRAME):
        if not tree_load_queue:
            break
        chunk_key, tree_data = tree_load_queue.pop(0)
        chunk = active_chunks.get(chunk_key)
        if chunk is not None:
            chunk.spawn_tree(tree_data)


prev_player_x = 0.0
prev_player_z = 0.0
has_prev_pos = False


def input(key):
    if key == 'escape' and game_started and not is_paused:
        pause_game()


def update():
    global prev_player_x, prev_player_z, has_prev_pos
    if not game_started or is_paused:
        has_prev_pos = False
        return

    player.speed = SPRINT_SPEED if (held_keys['shift'] or held_keys['left shift']) else WALK_SPEED
    update_chunks()

    if not has_prev_pos:
        prev_player_x, prev_player_z = player.x, player.z
        has_prev_pos = True
    else:
        if is_blocked_by_tree(player.x, player.z):
            if not is_blocked_by_tree(player.x, prev_player_z):
                player.z = prev_player_z
            elif not is_blocked_by_tree(prev_player_x, player.z):
                player.x = prev_player_x
            else:
                player.x, player.z = prev_player_x, prev_player_z
        prev_player_x, prev_player_z = player.x, player.z

    target_y = height_at(player.x, player.z) + EYE_HEIGHT
    player.y = lerp(player.y, target_y, time.dt * 12)


app.run()