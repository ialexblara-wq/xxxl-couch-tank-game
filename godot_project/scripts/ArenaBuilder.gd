class_name ArenaBuilder
extends Node3D
## Asymmetric, lived-in 48m x 36m XXXL Battlefield Maps (no sterile geometric mirroring!):
##   0. INDUSTRIAL YARD — Contested factory outpost w/ angled depots, culverts, breached walls,
##      diagonal sandbag pockets facing both sides, and 2 smoked-out tank wrecks.
##   1. SCORCHED BATTLEFIELD — Real country-vs-country no-man's-land w/ organic dirt craters,
##      angled earthen berms, opposing trench lines, minefield signs, and 5 smoking broken tanks.

const ARENA_W := 48.0
const ARENA_D := 36.0
const HALF_W := 24.0
const HALF_D := 18.0
const PROP_BASE := "res://assets/props/"
const LM_BASE := "res://assets/xxxxl_landmarks/"
const HR_BASE := "res://assets/hyperreal/"
const HR_TEX_BASE := "res://assets/textures/hyperreal/"
const BIOME_BASE := "res://assets/biome_pack/"
const BIOME_TEX_BASE := "res://assets/textures/biome2k/"

var arena_half_w: float = 40.0
var arena_half_d: float = 30.0
var spawn_points: Array[Transform3D] = []
var team_spawns: Dictionary = {}  # team_id (0..3) -> Array[Transform3D]
var supply_pad_positions: Array[Vector3] = []
var repair_pad_positions: Array[Vector3] = []
var current_map_id: int = -1

var _floor_root: Node3D
var _props_root: Node3D
var _decor_root: Node3D
var _world_env: WorldEnvironment
var _procedural_sky: Sky
var _outpost_hdri_sky: Sky


func _ready() -> void:
	_build_environment_and_lights()
	rebuild_map(GameManager.map_id)


func rebuild_map(map_id: int) -> void:
	if map_id == current_map_id and _props_root != null:
		return
	current_map_id = map_id

	for root_node in [_floor_root, _props_root, _decor_root]:
		if root_node != null and is_instance_valid(root_node):
			remove_child(root_node)
			root_node.queue_free()

	_floor_root = Node3D.new()
	_floor_root.name = "FloorRoot"
	add_child(_floor_root)

	_props_root = Node3D.new()
	_props_root.name = "Props"
	add_child(_props_root)

	_decor_root = Node3D.new()
	_decor_root.name = "DecorRoot"
	add_child(_decor_root)

	supply_pad_positions.clear()
	repair_pad_positions.clear()

	if map_id == GameManager.MapId.FOREST_SAWMILL:
		arena_half_w = 40.0
		arena_half_d = 30.0
		_apply_map_sky(true, "meadow_2_2k.hdr")
		_build_floor_forest_xxxxl()
		_build_forest_sawmill_xxxxl()
	elif map_id == GameManager.MapId.OUTPOST_BASTION:
		arena_half_w = 42.0
		arena_half_d = 32.0
		_apply_map_sky(true, "meadow_2_2k.hdr")
		_build_floor_outpost_xxxxl()
		_build_outpost_bastion_xxxxl()
	elif map_id == GameManager.MapId.RAIL_YARD:
		arena_half_w = 42.0
		arena_half_d = 32.0
		_apply_map_sky(true, "abandoned_hopper_2k.hdr")
		_build_floor_railyard_xxxxl()
		_build_rail_yard_xxxxl()
	elif map_id == GameManager.MapId.BAYOU_SWAMP:
		arena_half_w = 42.0
		arena_half_d = 32.0
		_apply_map_sky(true, "meadow_2_2k.hdr")
		_build_floor_bayou_swamp()
		_build_bayou_swamp_xxxxl()
	elif map_id == GameManager.MapId.ALPINE_SNOW:
		arena_half_w = 42.0
		arena_half_d = 32.0
		_apply_map_sky(true, "meadow_2_2k.hdr")
		_build_floor_alpine_snow()
		_build_alpine_snow_xxxxl()
	else:
		arena_half_w = 24.0
		arena_half_d = 18.0
		_apply_map_sky(false)
		_build_floor_industrial()
		_build_perimeter()
		_build_industrial_yard_asymmetric()

	_build_ground_clutter(map_id)
	_define_spawn_points()
	GraphicsSettings.apply_current_settings()
	# Apply per-biome sun/fog colors AFTER GraphicsSettings so Bayou mist & Alpine snow light stick cleanly!
	if map_id == GameManager.MapId.BAYOU_SWAMP:
		_apply_biome_atmosphere(Color("#f4dca4"), 2.95, Color("#5b6852"), 0.0058, Color("#5e8064"), 0.56)
	elif map_id == GameManager.MapId.ALPINE_SNOW:
		_apply_biome_atmosphere(Color("#fff0d6"), 3.30, Color("#b9cce0"), 0.0032, Color("#7aa8e8"), 0.62)
	else:
		_apply_biome_atmosphere(Color("#ffd294"), 3.20, Color("#7a766d"), 0.0032, Color("#6c92cf"), 0.42)
	call_deferred("rebuild_nav_grid")


const NAV_CELL := 2.0
var _astar: AStarGrid2D
var _nav_origin := Vector2.ZERO
var _nav_size := Vector2i.ZERO
var _nav_dirty := false


func mark_nav_dirty() -> void:
	_nav_dirty = true


func rebuild_nav_grid() -> void:
	_nav_dirty = false
	var w_cells := int(ceilf((arena_half_w * 2.0) / NAV_CELL))
	var d_cells := int(ceilf((arena_half_d * 2.0) / NAV_CELL))
	_nav_origin = Vector2(-arena_half_w, -arena_half_d)
	_nav_size = Vector2i(w_cells, d_cells)
	_astar = AStarGrid2D.new()
	_astar.region = Rect2i(Vector2i.ZERO, _nav_size)
	_astar.cell_size = Vector2(NAV_CELL, NAV_CELL)
	_astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	_astar.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	_astar.update()
	# Mark outer ring slightly unwalkable so bots stay clean of perimeter walls
	for ix in range(w_cells):
		_astar.set_point_solid(Vector2i(ix, 0), true)
		_astar.set_point_solid(Vector2i(ix, d_cells - 1), true)
	for iz in range(d_cells):
		_astar.set_point_solid(Vector2i(0, iz), true)
		_astar.set_point_solid(Vector2i(w_cells - 1, iz), true)
	if _props_root == null:
		return
	for ch in _props_root.get_children():
		if not (ch is DestructibleProp):
			continue
		var dp := ch as DestructibleProp
		if dp.is_floor_pad or (dp.is_destructible and dp.state == 2):
			continue
		# Skip decorative non-colliding foliage/trees (collider_size == Vector3.ONE & is_floor_pad already skipped)
		var ext := dp.collider_size * dp.scale * 0.5
		if dp.prop_id in ["ph_tree_small", "ph_fir_tree", "ph_pine_tree", "ph_fir_sapling", "ph_shrub_02", "ph_shrub_04", "ph_grass_clump", "ph_moss_rock_b", "ph_moss_rock_c"]:
			if dp.is_floor_pad:
				continue
		if not dp.custom_colliders.is_empty():
			for cdef in dp.custom_colliders:
				var csz: Vector3 = cdef.get("size", Vector3.ONE) * dp.scale
				var coff: Vector3 = (cdef.get("offset", Vector3.ZERO) as Vector3) * dp.scale
				var wc := dp.position + coff.rotated(Vector3.UP, dp.rotation.y)
				_mark_rect_solid(wc, Vector2(csz.x, csz.z) * 0.5, dp.rotation.y)
		elif ext.y > 0.35 and (ext.x > 0.25 or ext.z > 0.25):
			_mark_rect_solid(dp.position, Vector2(ext.x, ext.z), dp.rotation.y)


func _mark_rect_solid(center: Vector3, half_xz: Vector2, yaw: float) -> void:
	# Slightly padded footprint (0.7m) so tank hulls clear corners cleanly!
	var pad := 0.72
	var ca := absf(cos(yaw))
	var sa := absf(sin(yaw))
	var rx := half_xz.x * ca + half_xz.y * sa + pad
	var rz := half_xz.x * sa + half_xz.y * ca + pad
	var x0 := clampi(int(floorf((center.x - rx - _nav_origin.x) / NAV_CELL)), 1, _nav_size.x - 2)
	var x1 := clampi(int(floorf((center.x + rx - _nav_origin.x) / NAV_CELL)), 1, _nav_size.x - 2)
	var z0 := clampi(int(floorf((center.z - rz - _nav_origin.y) / NAV_CELL)), 1, _nav_size.y - 2)
	var z1 := clampi(int(floorf((center.z + rz - _nav_origin.y) / NAV_CELL)), 1, _nav_size.y - 2)
	for ix in range(x0, x1 + 1):
		for iz in range(z0, z1 + 1):
			_astar.set_point_solid(Vector2i(ix, iz), true)


func _pos_to_cell(p: Vector3) -> Vector2i:
	return Vector2i(
		clampi(int(floorf((p.x - _nav_origin.x) / NAV_CELL)), 1, maxi(1, _nav_size.x - 2)),
		clampi(int(floorf((p.z - _nav_origin.y) / NAV_CELL)), 1, maxi(1, _nav_size.y - 2))
	)


func _nearest_walkable(cell: Vector2i) -> Vector2i:
	if _astar == null or not _astar.is_point_solid(cell):
		return cell
	for rad in range(1, 5):
		for dx in range(-rad, rad + 1):
			for dz in range(-rad, rad + 1):
				var c := Vector2i(clampi(cell.x + dx, 1, _nav_size.x - 2), clampi(cell.y + dz, 1, _nav_size.y - 2))
				if not _astar.is_point_solid(c):
					return c
	return cell


func find_path(from_pos: Vector3, to_pos: Vector3) -> PackedVector3Array:
	var out := PackedVector3Array()
	if _nav_dirty:
		rebuild_nav_grid()
	if _astar == null or _nav_size.x < 4:
		return out
	var c0 := _nearest_walkable(_pos_to_cell(from_pos))
	var c1 := _nearest_walkable(_pos_to_cell(to_pos))
	var id_path := _astar.get_id_path(c0, c1)
	for pt in id_path:
		out.append(Vector3(_nav_origin.x + (float(pt.x) + 0.5) * NAV_CELL, 0.0, _nav_origin.y + (float(pt.y) + 0.5) * NAV_CELL))
	return out


static func _seg_dist_2d(p: Vector2, a: Vector2, b: Vector2) -> float:
	var pa := p - a
	var ba := b - a
	var h := clampf(pa.dot(ba) / maxf(0.0001, ba.dot(ba)), 0.0, 1.0)
	return (pa - ba * h).length()


func is_point_in_water(pos: Vector3) -> bool:
	var wp := Vector2(pos.x, pos.z)
	# Interactive shallow creeks on Forest Sawmill (driving over the 2 wooden bridges stays DRY!)
	if current_map_id == GameManager.MapId.FOREST_SAWMILL:
		if wp.distance_to(Vector2(-22.5, 11.2)) <= 3.6 or wp.distance_to(Vector2(21.5, -10.2)) <= 3.6:
			return false
		var qc := wp + Vector2(sin(wp.y * 0.14) * 1.6, cos(wp.x * 0.11) * 1.4)
		var d1 := _seg_dist_2d(qc, Vector2(-44.0, 19.0), Vector2(-12.0, 8.5))
		var d2 := _seg_dist_2d(qc, Vector2(12.0, -6.5), Vector2(44.0, -19.0))
		return minf(d1, d2) <= 2.65
	# Broad Bayou Swamp lagoon + dual winding channels (3 wooden bridges stay DRY!)
	if current_map_id == GameManager.MapId.BAYOU_SWAMP:
		if wp.distance_to(Vector2(-15.5, 9.5)) <= 3.9 or wp.distance_to(Vector2(15.5, -9.5)) <= 3.9 or wp.distance_to(Vector2(0.0, 0.0)) <= 5.2:
			return false
		var qb := wp + Vector2(sin(wp.y * 0.11) * 2.4, cos(wp.x * 0.09) * 2.1)
		var d_lag := qb.length() - 10.6
		var d_c1 := _seg_dist_2d(qb, Vector2(-44.0, 22.0), Vector2(44.0, -22.0)) - 3.4
		var d_c2 := _seg_dist_2d(qb, Vector2(-36.0, -20.0), Vector2(36.0, 20.0)) - 2.6
		return minf(d_lag, minf(d_c1, d_c2)) <= 0.0
	# Alpine Snow frozen pond edge / icy meltwater pool
	if current_map_id == GameManager.MapId.ALPINE_SNOW:
		var d_pond := wp.distance_to(Vector2(-10.5, -9.0))
		var d_melt := wp.distance_to(Vector2(16.0, 12.0))
		return d_pond <= 6.2 or d_melt <= 4.6
	return false


func get_team_spawn_points(team_id: int) -> Array[Transform3D]:
	if team_spawns.has(team_id):
		return team_spawns[team_id]
	return spawn_points


func reset_destructibles() -> int:
	if _props_root == null:
		return 0
	var count := 0
	for child in _props_root.get_children():
		if child is DestructibleProp and (child as DestructibleProp).is_destructible:
			(child as DestructibleProp).reset_prop()
			count += 1
	return count


func _build_environment_and_lights() -> void:
	var we := WorldEnvironment.new()
	we.name = "ArenaWorldEnv"
	var env := Environment.new()
	# Real procedural overcast battlefield sky (replaces flat solid background color!)
	var sky := Sky.new()
	var smat := ProceduralSkyMaterial.new()
	smat.sky_top_color = Color("#4a5d73")
	smat.sky_horizon_color = Color("#8f8a7f")
	smat.ground_bottom_color = Color("#24201c")
	smat.ground_horizon_color = Color("#5d564c")
	smat.sun_angle_max = 18.0
	sky.sky_material = smat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.72
	env.ambient_light_color = Color("#7c8ea3")
	env.ambient_light_energy = 0.42
	# Subtle atmospheric depth haze for real outdoor battlefield scale
	env.fog_enabled = true
	env.fog_light_color = Color("#7a766d")
	env.fog_light_energy = 0.55
	env.fog_density = 0.0042
	env.fog_aerial_perspective = 0.35
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.02
	env.glow_enabled = true
	env.glow_intensity = 0.22
	env.glow_bloom = 0.06
	we.environment = env
	we.add_to_group("graphics_env")
	_world_env = we
	_procedural_sky = sky
	add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "SunLight"
	# Warm bright 4 PM golden-hour angle for long, dramatic, grounded shadows!
	sun.rotation_degrees = Vector3(-23.5, -48.0, 0.0)
	sun.light_color = Color("#ffd294")
	sun.light_energy = 3.20
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 72.0
	sun.directional_shadow_fade_start = 0.88
	sun.shadow_blur = 0.82
	sun.add_to_group("graphics_sun")
	add_child(sun)

	var rim := DirectionalLight3D.new()
	rim.name = "RimFill"
	rim.rotation_degrees = Vector3(-30.0, 134.0, 0.0)
	rim.light_color = Color("#6c92cf")
	rim.light_energy = 0.42
	rim.shadow_enabled = false
	rim.add_to_group("graphics_rim")
	add_child(rim)

	# Full-arena ReflectionProbe for real PBR sky/metal/glass/wet-puddle reflections
	var rp := ReflectionProbe.new()
	rp.name = "ArenaReflectionProbe"
	rp.position = Vector3(0.0, 5.5, 0.0)
	rp.size = Vector3(ARENA_W + 10.0, 18.0, ARENA_D + 10.0)
	rp.box_projection = true
	rp.intensity = 0.85
	rp.max_distance = 75.0
	rp.update_mode = ReflectionProbe.UPDATE_ONCE
	rp.add_to_group("graphics_refl_probe")
	add_child(rp)

	GraphicsSettings.apply_current_settings()


# ---------------------------------------------------------------------------
# Floors & Ground Storytelling Marks
# ---------------------------------------------------------------------------

func _build_floor_base(img: Image, roughness: float, metallic: float) -> void:
	var tex := ImageTexture.create_from_image(img)
	var floor_body := StaticBody3D.new()
	floor_body.name = "Floor"
	floor_body.collision_layer = 1
	floor_body.collision_mask = 0
	_floor_root.add_child(floor_body)

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(ARENA_W + 6.0, 1.0, ARENA_D + 6.0)
	col.shape = box
	col.position = Vector3(0.0, -0.5, 0.0)
	floor_body.add_child(col)

	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(ARENA_W + 2.0, ARENA_D + 2.0)
	mi.mesh = pm
	var fmat := StandardMaterial3D.new()
	fmat.albedo_texture = tex
	fmat.uv1_scale = Vector3(ARENA_W / 4.0, ARENA_D / 4.0, 1.0)
	fmat.roughness = roughness
	fmat.metallic = metallic
	mi.material_override = fmat
	floor_body.add_child(mi)


static var _macro_ground_shader: Shader
static var _puddle_shader: Shader


static func _get_macro_ground_shader() -> Shader:
	if _macro_ground_shader != null:
		return _macro_ground_shader
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;

uniform sampler2D tex_albedo_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_normal_a : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rough_a  : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_albedo_b : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_normal_b : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rough_b  : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float tile_scale = 0.12;
uniform float macro_scale = 0.032;
uniform float normal_depth = 1.45;
uniform float blend_strength = 0.42;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.03;
		a *= 0.5;
	}
	return v;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec2 uv_fine = wp * tile_scale;
	// 37-degree rotated macro UV layer kills repeating tile seams completely!
	mat2 r37 = mat2(vec2(0.7986, -0.6018), vec2(0.6018, 0.7986));
	vec2 uv_macro = (r37 * wp) * macro_scale;

	float macro_n = fbm(wp * 0.075);
	float damp_n = smoothstep(0.56, 0.80, fbm(wp * 0.14 + vec2(11.3, -7.1)));
	float mix_b = smoothstep(0.32, 0.74, macro_n) * blend_strength;

	vec3 alb_a = mix(texture(tex_albedo_a, uv_fine).rgb, texture(tex_albedo_a, uv_macro * 1.9).rgb, 0.34);
	vec3 alb_b = texture(tex_albedo_b, uv_macro * 2.6 + vec2(0.17, 0.43)).rgb;
	vec3 alb = mix(alb_a, alb_b, mix_b);
	// Macro tonal breakup + subtle darkening in damp depressions
	alb *= mix(0.84, 1.10, macro_n);
	alb *= mix(1.0, 0.72, damp_n * 0.65);

	vec3 n_a = mix(texture(tex_normal_a, uv_fine).rgb, texture(tex_normal_a, uv_macro * 1.9).rgb, 0.30);
	vec3 n_b = texture(tex_normal_b, uv_macro * 2.6 + vec2(0.17, 0.43)).rgb;
	vec3 n_blended = mix(n_a, n_b, mix_b * 0.75);

	float r_a = mix(texture(tex_rough_a, uv_fine).r, texture(tex_rough_a, uv_macro * 1.9).r, 0.30);
	float r_b = texture(tex_rough_b, uv_macro * 2.6 + vec2(0.17, 0.43)).r;
	float rgh = mix(r_a, r_b, mix_b);
	rgh = clamp(mix(rgh, 0.48, damp_n * 0.55), 0.38, 0.96);

	ALBEDO = alb;
	NORMAL_MAP = n_blended;
	NORMAL_MAP_DEPTH = normal_depth;
	ROUGHNESS = rgh;
	METALLIC = 0.03;
	SPECULAR = mix(0.24, 0.48, damp_n);
}
"""
	_macro_ground_shader = sh
	return _macro_ground_shader


static func _get_puddle_shader() -> Shader:
	if _puddle_shader != null:
		return _puddle_shader
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode blend_mix, cull_back;

uniform vec4 water_tint : source_color = vec4(0.14, 0.16, 0.17, 1.0);
uniform float seed_offset = 0.0;

float hash21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
	           mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x), u.y);
}

void fragment() {
	vec2 c = (UV - 0.5) * 2.0;
	float ang = atan(c.y, c.x);
	float n = vnoise(vec2(cos(ang) * 2.2 + seed_offset, sin(ang) * 2.2 - seed_offset));
	float n2 = vnoise(UV * 6.5 + vec2(seed_offset, -seed_offset));
	float warp_r = length(c) + (n - 0.5) * 0.48 + (n2 - 0.5) * 0.20;
	// Soft feathered irregular shoreline - zero hard dark oval edges!
	float alpha_mask = 1.0 - smoothstep(0.42, 0.90, warp_r);
	float core_mask = 1.0 - smoothstep(0.20, 0.62, warp_r);
	vec3 col = mix(water_tint.rgb * 0.72, water_tint.rgb * 1.12, core_mask);
	ALBEDO = col;
	ROUGHNESS = mix(0.42, 0.035, core_mask);
	METALLIC = mix(0.04, 0.22, core_mask);
	SPECULAR = mix(0.40, 0.98, core_mask);
	ALPHA = alpha_mask * 0.66;
}
"""
	_puddle_shader = sh
	return _puddle_shader


func _build_floor_pbr(alb_path: String, nrm_path: String, rg_path: String, nrm_scale: float, uv_tile: float, displace_terrain: bool = false, sec_prefix: String = "asphalt") -> void:
	var floor_body := StaticBody3D.new()
	floor_body.name = "Floor"
	floor_body.collision_layer = 1
	floor_body.collision_mask = 0
	_floor_root.add_child(floor_body)

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(ARENA_W + 6.0, 1.0, ARENA_D + 6.0)
	col.shape = box
	col.position = Vector3(0.0, -0.5, 0.0)
	floor_body.add_child(col)

	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(ARENA_W + 4.0, ARENA_D + 4.0)
	if displace_terrain:
		# Subtle organic battlefield undulation (keeps driving smooth while breaking flat CGI slab!)
		pm.subdivide_width = 48
		pm.subdivide_depth = 36
		var st := SurfaceTool.new()
		st.create_from(pm, 0)
		var arr_m := ArrayMesh.new()
		var arrays := pm.get_mesh_arrays()
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		for i in range(verts.size()):
			var v: Vector3 = verts[i]
			var edge_fade := clampf(1.0 - maxf(absf(v.x) / HALF_W, absf(v.z) / HALF_D) * 0.85, 0.0, 1.0)
			var h := (sin(v.x * 0.24) * cos(v.z * 0.28) * 0.14 + sin(v.x * 0.55 + v.z * 0.42) * 0.06) * edge_fade
			verts[i] = Vector3(v.x, h - 0.04, v.z)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arr_m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var st2 := SurfaceTool.new()
		st2.create_from(arr_m, 0)
		st2.generate_normals()
		st2.generate_tangents()
		mi.mesh = st2.commit()
	else:
		mi.mesh = pm

	var sec_alb := "res://assets/textures/realism/" + sec_prefix + "_albedo.png"
	var sec_nrm := "res://assets/textures/realism/" + sec_prefix + "_normal.png"
	var sec_rg := "res://assets/textures/realism/" + sec_prefix + "_roughness.png"
	if ResourceLoader.exists(alb_path) and ResourceLoader.exists(sec_alb):
		var sm := ShaderMaterial.new()
		sm.shader = _get_macro_ground_shader()
		sm.set_shader_parameter("tex_albedo_a", load(alb_path) as Texture2D)
		sm.set_shader_parameter("tex_normal_a", load(nrm_path) as Texture2D)
		sm.set_shader_parameter("tex_rough_a", load(rg_path) as Texture2D)
		sm.set_shader_parameter("tex_albedo_b", load(sec_alb) as Texture2D)
		sm.set_shader_parameter("tex_normal_b", load(sec_nrm) as Texture2D)
		sm.set_shader_parameter("tex_rough_b", load(sec_rg) as Texture2D)
		sm.set_shader_parameter("tile_scale", 1.0 / maxf(2.0, uv_tile))
		sm.set_shader_parameter("macro_scale", 1.0 / maxf(8.0, uv_tile * 3.7))
		sm.set_shader_parameter("normal_depth", nrm_scale)
		sm.set_shader_parameter("blend_strength", 0.42 if sec_prefix == "dirt" else 0.34)
		mi.material_override = sm
	else:
		var fmat := StandardMaterial3D.new()
		if ResourceLoader.exists(alb_path):
			fmat.albedo_texture = load(alb_path) as Texture2D
		fmat.roughness = 0.92
		fmat.uv1_scale = Vector3(ARENA_W / uv_tile, ARENA_D / uv_tile, 1.0)
		mi.material_override = fmat
	floor_body.add_child(mi)


func _build_floor_industrial() -> void:
	_build_floor_pbr(
		"res://assets/textures/realism/asphalt_albedo.png",
		"res://assets/textures/realism/asphalt_normal.png",
		"res://assets/textures/realism/asphalt_roughness.png",
		1.45, 7.5, false, "dirt"
	)
	# Weathered painted lane markings & subtle feathered soot marks
	var line_mat := StandardMaterial3D.new()
	line_mat.albedo_color = Color(0.76, 0.62, 0.24, 0.54)
	line_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	line_mat.roughness = 0.90
	_add_floor_strip(Vector3(-8.5, 0.015, -1.5), Vector2(18.0, 0.16), line_mat, 8.0)
	_add_floor_strip(Vector3(7.5, 0.015, 2.8), Vector2(15.0, 0.16), line_mat, -11.0)
	_add_crater_stain(Vector3(-3.2, 0.018, 4.4), 2.5, Color(0.14, 0.12, 0.11, 0.56))
	_add_crater_stain(Vector3(9.4, 0.018, -6.2), 2.3, Color(0.14, 0.12, 0.11, 0.52))
	_add_crater_stain(Vector3(-12.5, 0.018, 8.1), 1.9, Color(0.14, 0.12, 0.11, 0.50))


func _build_floor_dirt() -> void:
	_build_floor_pbr(
		"res://assets/textures/realism/dirt_albedo.png",
		"res://assets/textures/realism/dirt_normal.png",
		"res://assets/textures/realism/dirt_roughness.png",
		1.95, 8.0, true, "asphalt"
	)
	# Softer, smaller organic blast soot marks across no-man's-land (no oversized dark ovals!)
	for c in [
		[Vector3(0.4, 0.02, -0.5), 4.2, Color(0.18, 0.14, 0.10, 0.56)],
		[Vector3(-8.2, 0.02, -3.5), 2.6, Color(0.20, 0.15, 0.10, 0.50)],
		[Vector3(6.8, 0.02, 5.1), 2.9, Color(0.19, 0.14, 0.10, 0.52)],
		[Vector3(-13.4, 0.02, 6.4), 2.2, Color(0.21, 0.16, 0.11, 0.48)],
		[Vector3(12.2, 0.02, -8.3), 2.4, Color(0.20, 0.15, 0.10, 0.50)],
		[Vector3(1.8, 0.02, 10.6), 2.0, Color(0.21, 0.16, 0.11, 0.46)],
		[Vector3(-4.5, 0.02, -11.4), 2.1, Color(0.19, 0.14, 0.10, 0.48)],
	]:
		_add_crater_stain(c[0], float(c[1]), c[2])

	# Subtle muddy tank-track scars
	var mud_mat := StandardMaterial3D.new()
	mud_mat.albedo_color = Color(0.18, 0.13, 0.08, 0.44)
	mud_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mud_mat.roughness = 0.78
	_add_floor_strip(Vector3(-6.0, 0.017, 1.5), Vector2(16.0, 0.58), mud_mat, -21.0)
	_add_floor_strip(Vector3(6.5, 0.017, -2.0), Vector2(15.0, 0.54), mud_mat, 18.0)


func _add_crater_stain(pos: Vector3, rad: float, col: Color) -> void:
	var m := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(rad * 2.1, rad * 2.1)
	m.mesh = pm
	m.position = pos
	m.rotation_degrees = Vector3(0.0, randf_range(0.0, 360.0), 0.0)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = ExplosionFactory.get_scorch_texture()
	mat.albedo_color = col
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.roughness = 0.96
	m.material_override = mat
	_floor_root.add_child(m)


func _add_floor_strip(pos: Vector3, sz: Vector2, mat: Material, yaw_deg: float = 0.0) -> void:
	var m := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = sz
	m.mesh = pm
	m.position = pos
	m.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	m.material_override = mat
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_floor_root.add_child(m)


func _place(
	prop_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(1.0, 1.0, 1.0),
	destructible: bool = false,
	hp: float = 3.0,
	floor_pad: bool = false,
	has_cracked: bool = false,
	has_rubble: bool = false,
	custom_cols: Array[Dictionary] = [],
	is_direct_name: bool = false
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = prop_id
	if is_direct_name or (not has_cracked and not has_rubble):
		p.intact_glb = PROP_BASE + prop_id + ".glb"
	else:
		p.intact_glb = PROP_BASE + prop_id + "_intact.glb"
	if has_cracked:
		p.cracked_glb = PROP_BASE + prop_id + "_cracked.glb"
	if has_rubble:
		p.rubble_glb = PROP_BASE + prop_id + "_rubble.glb"
	p.is_destructible = destructible
	p.max_hp = DestructibleProp.get_rebalanced_hp(prop_id, hp) if destructible else hp
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.custom_colliders = custom_cols
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	_props_root.add_child(p)
	return p


func _build_perimeter() -> void:
	for x in range(-21, 22, 3):
		_place("perimeter_blast_wall", Vector3(float(x), 0, -HALF_D), 0.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(float(x), 0, HALF_D), 180.0, Vector3(3.0, 2.0, 0.9))
	for z in range(-15, 16, 3):
		_place("perimeter_blast_wall", Vector3(-HALF_W, 0, float(z)), 90.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(HALF_W, 0, float(z)), -90.0, Vector3(3.0, 2.0, 0.9))
	_place("curved_bastion_wall", Vector3(-HALF_W + 1.0, 0, -HALF_D + 1.0), 180.0, Vector3(1.8, 1.1, 1.8))
	_place("curved_bastion_wall", Vector3(HALF_W - 1.0, 0, -HALF_D + 1.0), 90.0, Vector3(1.8, 1.1, 1.8))
	_place("curved_bastion_wall", Vector3(-HALF_W + 1.0, 0, HALF_D - 1.0), -90.0, Vector3(1.8, 1.1, 1.8))
	_place("curved_bastion_wall", Vector3(HALF_W - 1.0, 0, HALF_D - 1.0), 0.0, Vector3(1.8, 1.1, 1.8))


# ---------------------------------------------------------------------------
# MAP 0: INDUSTRIAL YARD (Asymmetric Contested Factory Conflict)
# ---------------------------------------------------------------------------

func _build_industrial_yard_asymmetric() -> void:
	# Slightly offset central courtyard pads for KOTH / Repair / Special Ammo
	_place("repair_bay_pad", Vector3(0.0, 0, 0.0), 12.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0, 0.0)]
	_place("supply_drop_pad", Vector3(-12.0, 0, 0.0), -8.0, Vector3.ONE, false, 1.0, true)
	_place("supply_drop_pad", Vector3(12.0, 0, 0.0), 14.0, Vector3.ONE, false, 1.0, true)
	supply_pad_positions = [Vector3(-12.0, 0, 0.0), Vector3(12.0, 0, 0.0)]
	_place("hazard_floor_grate", Vector3(-5.0, 0, -10.2), 0.0, Vector3.ONE, false, 1.0, true)
	_place("hazard_floor_grate", Vector3(6.8, 0, 10.6), 22.0, Vector3.ONE, false, 1.0, true)

	# --- WEST FACTION: Steel Logistics Depot (angled outward facing East) ---
	_place("depot_building", Vector3(-17.8, 0, -11.4), 14.0, Vector3(4.0, 2.5, 3.0))
	_place("generator_unit", Vector3(-13.6, 0, -13.8), -8.0, Vector3(2.0, 1.3, 1.0))
	_place("cable_spool_giant", Vector3(-19.5, 0, -6.2), 34.0, Vector3(1.5, 1.3, 1.0))
	_place("roadblock_gate_arm", Vector3(-12.6, 0, -6.8), -22.0, Vector3(2.0, 1.0, 0.6), true, 2.0, false, true, true)
	# Peek-through rust open container angled diagonally toward mid
	var open_cols: Array[Dictionary] = [
		{"size": Vector3(2.96, 1.5, 0.16), "offset": Vector3(0.0, 0.75, -0.68)},
		{"size": Vector3(2.96, 1.5, 0.16), "offset": Vector3(0.0, 0.75, 0.68)},
		{"size": Vector3(0.16, 1.5, 1.44), "offset": Vector3(-1.43, 0.75, 0.0)},
	]
	_place("shipping_container_open", Vector3(-10.2, 0, 5.8), 32.0, Vector3.ONE, false, 1.0, false, false, false, open_cols)
	_place("forklift_parked", Vector3(-16.2, 0, 9.6), -48.0, Vector3(1.1, 1.4, 1.7), true, 3.0, false, true, true, [], true)
	_place("crate_metal_ammo", Vector3(-15.0, 0, 12.2), 18.0, Vector3(1.0, 0.85, 1.0), true, 2.0, false, true, true, [], true)
	_place("pallet_stack", Vector3(-13.8, 0, 11.4), -12.0, Vector3(1.0, 1.0, 1.0), true, 2.0, false, true, true)
	_place("water_tank_tower", Vector3(-20.4, 0, 13.0), 0.0, Vector3(2.0, 3.2, 2.0))
	_place("sandbag_barricade", Vector3(-7.4, 0, -4.6), 36.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("wall_concrete_straight", Vector3(-6.2, 0, 1.8), 106.0, Vector3(2.0, 1.0, 0.55), true, 4.0, false, true, true)
	_place("barrel_fuel_red", Vector3(-7.2, 0, 3.0), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("hazard_gas_tank_tall", Vector3(-11.2, 0, -2.8), 0.0, Vector3(0.82, 1.82, 0.82), true, 2.0, false, false, true, [], true)
	_place("toxic_barrel_cluster", Vector3(-4.8, 0, -8.8), 24.0, Vector3(1.32, 1.0, 1.24), true, 2.5, false, false, true, [], true)
	_place("fortress_hesco_barrier", Vector3(-9.8, 0, -10.8), 16.0, Vector3(2.1, 1.1, 1.02), true, 7.0, false, true, true, [], true)
	_place("tire_stack_barrier", Vector3(-18.4, 0, 3.2), 28.0, Vector3(1.6, 0.9, 1.0))

	# --- EAST FACTION: Fortified Bunker Outpost (angled outward facing West) ---
	_place("bunker_small", Vector3(17.2, 0, -10.8), -18.0, Vector3(3.0, 1.9, 3.0))
	_place("watchtower_base", Vector3(20.6, 0, -14.0), 22.0, Vector3(2.0, 2.8, 2.0))
	_place("fuel_storage_tank", Vector3(16.8, 0, -3.4), 68.0, Vector3(3.0, 1.6, 1.5), true, 6.0, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(14.8, 0, -4.6), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("shipping_container", Vector3(9.6, 0, -10.4), -24.0, Vector3(3.0, 1.5, 1.5))
	_place("wall_concrete_corner", Vector3(6.4, 0, -2.6), -145.0, Vector3(1.8, 1.0, 1.8), true, 4.0, false, true, true, [], true)
	_place("sandbag_barricade", Vector3(8.2, 0, 4.8), -42.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("barrel_acid_green", Vector3(9.6, 0, 5.4), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("toxic_vat_large", Vector3(12.8, 0, 6.2), 0.0, Vector3(1.8, 1.62, 1.8), true, 3.5, false, true, true, [], true)
	_place("hazard_fuel_pallet", Vector3(11.4, 0, -1.8), -18.0, Vector3(1.28, 0.95, 1.28), true, 2.5, false, false, true, [], true)
	_place("foundry_slag_cauldron", Vector3(14.8, 0, -12.6), 0.0, Vector3(1.92, 1.36, 1.88))
	_place("harbor_crate_steel", Vector3(4.8, 0, 12.2), 14.0, Vector3(1.3, 1.04, 1.16), true, 5.0, false, true, true, [], true)
	_place("cargo_flatbed_wreck", Vector3(17.6, 0, 7.6), -26.0, Vector3(3.0, 1.1, 1.5))
	_place("chain_link_fence", Vector3(13.2, 0, 11.4), 16.0, Vector3(2.0, 1.0, 0.3), true, 2.0, false, true, true)
	_place("crate_wood_supply", Vector3(14.4, 0, 13.0), -30.0, Vector3(1.0, 0.92, 1.0), true, 1.5, false, true, true, [], true)
	_place("comms_tower_mast", Vector3(20.6, 0, 12.6), 0.0, Vector3(1.0, 4.0, 1.0))

	# --- CONTESTED NO-MAN'S-LAND MIDDLE (diagonal cross-fire & varied cover angles!) ---
	var bridge_cols: Array[Dictionary] = [
		{"size": Vector3(0.60, 2.6, 1.15), "offset": Vector3(-1.92, 1.3, 0.0)},
		{"size": Vector3(0.60, 2.6, 1.15), "offset": Vector3(1.92, 1.3, 0.0)},
	]
	_place("pipe_rack_bridge", Vector3(-1.8, 0, -6.2), 14.0, Vector3.ONE, false, 1.0, false, false, false, bridge_cols)
	_place("concrete_arch_pipe", Vector3(3.2, 0, 6.2), -28.0, Vector3(2.0, 1.4, 1.5))
	_place("jersey_barrier", Vector3(-2.4, 0, 8.8), 42.0, Vector3(1.5, 0.9, 0.6))
	_place("jersey_barrier", Vector3(4.2, 0, -8.8), -36.0, Vector3(1.5, 0.9, 0.6))
	_place("czech_hedgehog", Vector3(1.4, 0, -4.4), 22.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("czech_hedgehog", Vector3(-3.6, 0, 4.8), -52.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("wall_concrete_straight", Vector3(2.6, 0, -13.0), -12.0, Vector3(2.0, 1.0, 0.55), true, 4.0, false, true, true)
	_place("sandbag_barricade", Vector3(-3.6, 0, 12.6), 19.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("radar_dish_pad", Vector3(-7.6, 0, -14.8), 38.0, Vector3(1.5, 1.6, 1.5))
	_place("concrete_planter_box", Vector3(8.0, 0, 14.6), -14.0, Vector3(2.0, 0.7, 1.0))

	# 2 Smoking Broken Tank Wrecks telling a battlefield story in the yard!
	var berm_mat := StandardMaterial3D.new()
	berm_mat.albedo_color = Color("#2e2b28")
	berm_mat.roughness = 0.95
	_add_smoking_tank_wreck("res://assets/tanks/cowboy.glb", Vector3(-2.6, 0.0, 3.6), 124.0, berm_mat, false)
	_add_smoking_tank_wreck("res://assets/tanks/artillery.glb", Vector3(10.8, 0.0, -5.8), -62.0, berm_mat, false)

	# Perimeter lights & warm/reactive bounce glow pools (shadows enabled on ULTRA / PC KILLER!)
	_place("floodlight_tower_quad", Vector3(-21.8, 0, -1.8), 15.0, Vector3(0.9, 3.1, 0.9))
	_place("floodlight_tower_quad", Vector3(21.8, 0, 3.2), -20.0, Vector3(0.9, 3.1, 0.9))
	_add_warm_lamp_pool(Vector3(-19.5, 3.8, -1.5), Color("#ffdfa8"), 3.2, 16.0, true)
	_add_warm_lamp_pool(Vector3(19.5, 3.8, 2.5), Color("#ffdfa8"), 3.2, 16.0, true)
	_place("streetlamp_industrial", Vector3(-9.2, 0, 15.0), 170.0, Vector3(0.8, 3.8, 0.8))
	_place("streetlamp_industrial", Vector3(6.4, 0, -15.2), -10.0, Vector3(0.8, 3.8, 0.8))
	_add_warm_lamp_pool(Vector3(-9.2, 3.6, 14.3), Color("#ffd89b"), 2.1, 11.0, false)
	_add_warm_lamp_pool(Vector3(6.4, 3.6, -14.5), Color("#ffd89b"), 2.1, 11.0, false)
	# SDFGI emissive bounce lights at molten slag cauldron & toxic vat
	_add_warm_lamp_pool(Vector3(14.8, 1.8, -12.6), Color("#ff6e1e"), 2.8, 10.5, false)
	_add_warm_lamp_pool(Vector3(12.8, 1.7, 6.2), Color("#52ff6e"), 1.8, 9.0, false)


# ---------------------------------------------------------------------------
# MAP 1: SCORCHED BATTLEFIELD (Asymmetric Country-vs-Country Dirt Conflict)
# ---------------------------------------------------------------------------

func _build_scorched_battlefield() -> void:
	_place("repair_bay_pad", Vector3(0.4, 0, -0.5), -14.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.4, 0, -0.5)]
	_place("supply_drop_pad", Vector3(-12.0, 0, -1.2), 18.0, Vector3.ONE, false, 1.0, true)
	_place("supply_drop_pad", Vector3(11.6, 0, 1.4), -22.0, Vector3.ONE, false, 1.0, true)
	supply_pad_positions = [Vector3(-12.0, 0, -1.2), Vector3(11.6, 0, 1.4)]

	var berm_mat := StandardMaterial3D.new()
	berm_mat.albedo_color = Color("#5d442d")
	berm_mat.roughness = 0.95

	# Organic angled earthen ridges / foxhole berms (NO grid symmetry!)
	_add_dirt_berm(Vector3(-9.6, 0.0, -7.8), Vector3(7.2, 1.35, 2.2), berm_mat, 18.0)
	_add_dirt_berm(Vector3(7.4, 0.0, -9.2), Vector3(6.6, 1.30, 2.1), berm_mat, -22.0)
	_add_dirt_berm(Vector3(-6.8, 0.0, 8.6), Vector3(7.8, 1.35, 2.3), berm_mat, -14.0)
	_add_dirt_berm(Vector3(9.8, 0.0, 7.6), Vector3(6.4, 1.30, 2.2), berm_mat, 26.0)

	# Opposing sandbag trenches facing BOTH factions at natural combat angles!
	_place("sandbag_barricade", Vector3(-4.2, 0, -3.4), 52.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("sandbag_barricade", Vector3(3.8, 0, -4.6), -34.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("sandbag_barricade", Vector3(-3.0, 0, 4.2), 144.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("sandbag_barricade", Vector3(4.8, 0, 3.2), -122.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("sandbag_barricade", Vector3(-0.8, 0, -12.4), -12.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)
	_place("sandbag_barricade", Vector3(2.2, 0, 12.6), 16.0, Vector3(2.0, 0.72, 0.65), true, 2.5, false, true, true)

	# Jagged anti-tank traps, breached concrete remnants & battle debris clusters
	_place("czech_hedgehog", Vector3(-5.8, 0, -7.2), 28.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("czech_hedgehog", Vector3(5.6, 0, -5.8), -44.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("czech_hedgehog", Vector3(-11.4, 0, 4.4), 62.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("czech_hedgehog", Vector3(12.8, 0, 5.2), 15.0, Vector3(1.1, 1.0, 1.1), true, 3.0, false, true, true)
	_place("wall_concrete_straight", Vector3(-14.6, 0, -5.0), 74.0, Vector3(2.0, 1.0, 0.55), true, 4.0, false, true, true)
	_place("wall_concrete_straight", Vector3(14.8, 0, -3.6), 112.0, Vector3(2.0, 1.0, 0.55), true, 4.0, false, true, true)
	_place("jersey_barrier", Vector3(1.4, 0, -7.2), -26.0, Vector3(1.5, 0.9, 0.6))
	_place("jersey_barrier", Vector3(-1.2, 0, 7.6), 34.0, Vector3(1.5, 0.9, 0.6))
	_place("concrete_arch_pipe", Vector3(-14.2, 0, 7.2), -36.0, Vector3(2.0, 1.4, 1.5))
	_place("cargo_flatbed_wreck", Vector3(15.2, 0, -8.8), 24.0, Vector3(3.0, 1.1, 1.5))

	# Natural supply caches + volatile barrel traps tucked beside ridges
	_place("crate_wood_supply", Vector3(-8.2, 0, -5.2), 26.0, Vector3(1.0, 0.92, 1.0), true, 1.5, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(-7.0, 0, -5.6), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("pallet_stack", Vector3(9.4, 0, -6.8), -18.0, Vector3(1.0, 1.0, 1.0), true, 2.0, false, true, true)
	_place("barrel_acid_green", Vector3(10.6, 0, -6.4), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("crate_metal_ammo", Vector3(7.4, 0, 9.8), -32.0, Vector3(1.0, 0.85, 1.0), true, 2.0, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(8.6, 0, 9.6), 0.0, Vector3(0.75, 1.0, 0.75), true, 1.0, false, true, true, [], true)
	_place("mine_field_sign", Vector3(-3.6, 0, -9.8), 18.0, Vector3(0.6, 1.0, 0.6))
	_place("toxic_warning_sign", Vector3(11.4, 0, -5.2), -28.0, Vector3(0.55, 1.45, 0.55), true, 1.5, false, false, true, [], true)
	_place("toxic_barrel_cluster", Vector3(-11.2, 0, 9.8), 14.0, Vector3(1.32, 1.0, 1.24), true, 2.5, false, false, true, [], true)
	_place("hazard_gas_tank_tall", Vector3(2.4, 0, -3.6), 0.0, Vector3(0.82, 1.82, 0.82), true, 2.0, false, false, true, [], true)
	_place("fortress_hesco_barrier", Vector3(-6.4, 0, 0.8), 96.0, Vector3(2.1, 1.1, 1.02), true, 7.0, false, true, true, [], true)
	_place("mine_field_sign", Vector3(5.2, 0, 11.4), -145.0, Vector3(0.6, 1.0, 0.6))

	# 5 Smoked-Out Broken Tank Wrecks scattered organically across contested warzone!
	var wrecks := [
		["res://assets/tanks/slugger.glb",   Vector3(-2.8, 0.0, -0.8),  138.0, false], # Knocked out near center crater!
		["res://assets/tanks/cowboy.glb",    Vector3(-18.6, 0.0, -11.2), 42.0, true],
		["res://assets/tanks/burster.glb",   Vector3(17.4, 0.0, -12.6), -128.0, true],
		["res://assets/tanks/toxic.glb",     Vector3(-17.8, 0.0, 12.4), -54.0, true],
		["res://assets/tanks/artillery.glb", Vector3(18.8, 0.0, 10.2),  162.0, true],
	]
	for w in wrecks:
		_add_smoking_tank_wreck(str(w[0]), w[1], float(w[2]), berm_mat, bool(w[3]))


func _add_dirt_berm(pos: Vector3, sz: Vector3, _mat: Material, yaw_deg: float = 0.0) -> void:
	# Organic sculpted earthen berm (replaces blocky BoxMesh stacks!) with dirt PBR maps + edge rocks
	var body := StaticBody3D.new()
	body.position = pos
	body.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	body.collision_layer = 1
	body.collision_mask = 0
	_floor_root.add_child(body)

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(sz.x * 0.92, sz.y, sz.z * 0.88)
	col.shape = box
	col.position = Vector3(0.0, sz.y * 0.5, 0.0)
	body.add_child(col)

	var dmat := StandardMaterial3D.new()
	if ResourceLoader.exists("res://assets/textures/realism/dirt_albedo.png"):
		dmat.albedo_texture = load("res://assets/textures/realism/dirt_albedo.png") as Texture2D
	if ResourceLoader.exists("res://assets/textures/realism/dirt_normal.png"):
		dmat.normal_enabled = true
		dmat.normal_texture = load("res://assets/textures/realism/dirt_normal.png") as Texture2D
		dmat.normal_scale = 2.0
	if ResourceLoader.exists("res://assets/textures/realism/dirt_roughness.png"):
		dmat.roughness_texture = load("res://assets/textures/realism/dirt_roughness.png") as Texture2D
	dmat.roughness = 1.0
	dmat.albedo_color = Color(0.86, 0.82, 0.78)
	dmat.uv1_scale = Vector3(2.4, 1.2, 1.0)

	# Smooth organic elongated mound mesh (3 overlapping stretched domes)
	for ox in [-sz.x * 0.24, 0.0, sz.x * 0.24]:
		var mound := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radius = 1.0
		sp.height = 2.0
		sp.radial_segments = 18
		sp.rings = 10
		mound.mesh = sp
		var w_s := sz.x * (0.34 if absf(ox) > 0.1 else 0.40)
		var h_s := sz.y * (0.86 if absf(ox) > 0.1 else 1.02)
		mound.scale = Vector3(w_s, h_s, sz.z * 0.62)
		mound.position = Vector3(ox, -0.14, randf_range(-0.12, 0.12))
		mound.material_override = dmat
		body.add_child(mound)

	# Scattered dark rock fragments embedded along berm edge
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color("#3b3733")
	rmat.roughness = 0.92
	for i in range(4):
		var rk := MeshInstance3D.new()
		var rm := SphereMesh.new()
		rm.radius = randf_range(0.18, 0.34)
		rm.height = rm.radius * 1.4
		rm.radial_segments = 7
		rm.rings = 5
		rk.mesh = rm
		rk.position = Vector3(randf_range(-sz.x * 0.42, sz.x * 0.42), 0.10, randf_range(-sz.z * 0.52, sz.z * 0.52))
		rk.scale = Vector3(randf_range(0.8, 1.3), randf_range(0.5, 0.85), randf_range(0.8, 1.3))
		rk.material_override = rmat
		body.add_child(rk)


func _add_smoking_tank_wreck(glb_path: String, pos: Vector3, yaw_deg: float, mound_mat: Material, with_mound: bool = true) -> void:
	var body := StaticBody3D.new()
	body.position = pos
	body.collision_layer = 1
	body.collision_mask = 0
	_decor_root.add_child(body)

	var col := CollisionShape3D.new()
	var cyl := CylinderShape3D.new()
	cyl.radius = 2.05 if with_mound else 1.45
	cyl.height = 1.6
	col.shape = cyl
	col.position = Vector3(0.0, 0.8, 0.0)
	body.add_child(col)

	if with_mound:
		var mound := MeshInstance3D.new()
		var mcm := CylinderMesh.new()
		mcm.top_radius = 2.0
		mcm.bottom_radius = 2.9
		mcm.height = 0.52
		mcm.radial_segments = 16
		mound.mesh = mcm
		mound.position = Vector3(0.0, 0.26, 0.0)
		mound.material_override = mound_mat
		body.add_child(mound)

	if ResourceLoader.exists(glb_path):
		var sc := load(glb_path) as PackedScene
		if sc != null:
			var hull := sc.instantiate() as Node3D
			hull.scale = Vector3.ONE * (0.80 if with_mound else 0.72)
			hull.position = Vector3(0.0, 0.34 if with_mound else -0.06, 0.0)
			hull.rotation_degrees = Vector3(randf_range(6.0, 12.0), yaw_deg, randf_range(-14.0, -7.0))
			var charred := StandardMaterial3D.new()
			charred.albedo_color = Color("#201c18")
			charred.roughness = 0.88
			charred.metallic = 0.36
			_override_materials_recursive(hull, charred)
			body.add_child(hull)

	var smoke := GPUParticles3D.new()
	smoke.position = Vector3(0.0, 1.05, 0.0)
	smoke.amount = 18
	smoke.lifetime = 3.2
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0.18, 1.0, 0.06)
	pm.spread = 24.0
	pm.initial_velocity_min = 0.95
	pm.initial_velocity_max = 1.95
	pm.gravity = Vector3(0.28, 0.35, 0.0)
	pm.scale_min = 0.85
	pm.scale_max = 2.15
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -18.0
	pm.angular_velocity_max = 18.0
	pm.color = Color(0.18, 0.16, 0.15, 0.56)
	smoke.process_material = pm
	var qm := QuadMesh.new()
	qm.size = Vector2(1.4, 1.4)
	var smat := StandardMaterial3D.new()
	smat.albedo_texture = ExplosionFactory.get_smoke_texture()
	smat.vertex_color_use_as_albedo = true
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	smat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	smat.billboard_keep_scale = true
	smat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	qm.material = smat
	smoke.draw_pass_1 = qm
	body.add_child(smoke)

	var ember := OmniLight3D.new()
	ember.position = Vector3(0.0, 0.95, 0.0)
	ember.light_color = Color("#ff6a1a")
	ember.light_energy = 1.85
	ember.omni_range = 7.0
	ember.shadow_enabled = false
	ember.add_to_group("graphics_local_light")
	body.add_child(ember)


func _override_materials_recursive(node: Node, mat: Material) -> void:
	if node is MeshInstance3D:
		(node as MeshInstance3D).material_override = mat
	for ch in node.get_children():
		_override_materials_recursive(ch, mat)


func _add_warm_lamp_pool(pos: Vector3, col: Color, energy: float, rng: float, is_key: bool = false) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.light_energy = energy
	l.omni_range = rng
	l.omni_attenuation = 1.25
	l.shadow_enabled = false
	l.add_to_group("graphics_key_light" if is_key else "graphics_local_light")
	_decor_root.add_child(l)


# ---------------------------------------------------------------------------
# MAP 2: RAIL YARD (Diagonal Tracks, Boxcars, Rain Puddles, Blue vs Red Bases)
# ---------------------------------------------------------------------------

const RY_BASE := "res://assets/props/railyard/"


func _place_ry(
	ry_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(1.0, 1.0, 1.0),
	floor_pad: bool = false
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = ry_id
	p.intact_glb = RY_BASE + ry_id + ".glb"
	p.is_destructible = false
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	_props_root.add_child(p)
	_apply_bridge_and_rail_pbr(p, ry_id)
	return p


func _apply_bridge_and_rail_pbr(root: Node, ry_id: String) -> void:
	# Gives concrete_bridge_span real weathered concrete/asphalt PBR maps + sharp metal glints on rails & train frames
	var asp_alb: Texture2D = load("res://assets/textures/realism/asphalt_albedo.png") as Texture2D if ResourceLoader.exists("res://assets/textures/realism/asphalt_albedo.png") else null
	var asp_nrm: Texture2D = load("res://assets/textures/realism/asphalt_normal.png") as Texture2D if ResourceLoader.exists("res://assets/textures/realism/asphalt_normal.png") else null
	var asp_rg: Texture2D = load("res://assets/textures/realism/asphalt_roughness.png") as Texture2D if ResourceLoader.exists("res://assets/textures/realism/asphalt_roughness.png") else null
	var wood_alb: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_albedo.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_albedo.png") else null
	var wood_nrm: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_normal.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_normal.png") else null
	var wood_rg: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_roughness.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_roughness.png") else null
	var stk: Array[Node] = [root]
	while stk.size() > 0:
		var cur: Node = stk.pop_back()
		if cur is MeshInstance3D:
			var mi: MeshInstance3D = cur as MeshInstance3D
			if mi.mesh != null:
				for s_idx in range(mi.mesh.get_surface_count()):
					var mat := mi.get_active_material(s_idx)
					if not (mat is StandardMaterial3D):
						continue
					var sm := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
					var mlow := sm.resource_name.to_lower()
					if ry_id == "concrete_bridge_span" and ("concrete" in mlow) and asp_alb != null:
						sm.albedo_texture = asp_alb
						sm.normal_enabled = (asp_nrm != null)
						sm.normal_texture = asp_nrm
						sm.normal_scale = 1.45
						sm.roughness_texture = asp_rg
						sm.roughness = 0.96
						sm.uv1_scale = Vector3(1.8, 1.8, 1.0)
						sm.albedo_color = Color(0.86, 0.84, 0.80) if ("dk" not in mlow) else Color(0.56, 0.54, 0.51)
						mi.set_surface_override_material(s_idx, sm)
					elif ("steelrail" in mlow) or ("iron" in mlow) or ("steel" in mlow):
						sm.metallic = maxf(sm.metallic, 0.82)
						sm.roughness = clampf(sm.roughness, 0.35, 0.46)
						sm.metallic_specular = 0.86
						mi.set_surface_override_material(s_idx, sm)
					elif ("rustdark" in mlow) and ("boxcar" in ry_id or "gondola" in ry_id):
						sm.roughness = clampf(sm.roughness, 0.46, 0.62)
						sm.metallic = maxf(sm.metallic, 0.42)
						mi.set_surface_override_material(s_idx, sm)
		for ch in cur.get_children():
			stk.append(ch)


func _build_floor_railyard() -> void:
	_build_floor_pbr(
		"res://assets/textures/realism/railyard_albedo.png",
		"res://assets/textures/realism/railyard_normal.png",
		"res://assets/textures/realism/railyard_roughness.png",
		1.75, 9.0, false, "asphalt"
	)
	# Sweeping mud tank-track drift ring & cross-lane ruts matching concept art
	var mud_mat := StandardMaterial3D.new()
	mud_mat.albedo_color = Color(0.22, 0.17, 0.12, 0.34)
	mud_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mud_mat.roughness = 0.66
	for i in range(16):
		var a: float = float(i) * (TAU / 16.0)
		var px: float = cos(a) * 14.5
		var pz: float = sin(a) * 11.2
		_add_floor_strip(Vector3(px, 0.013, pz), Vector2(6.4, 1.15), mud_mat, rad_to_deg(-a) + 90.0)

	# Feathered organic rainwater puddles (replaces hard-edged dark oval CylinderMeshes!)
	var psh := _get_puddle_shader()
	var idx := 0
	for pd in [
		[Vector3(-1.4, 0.015, 1.2), Vector2(2.6, 1.7), 18.0],
		[Vector3(3.2, 0.015, -2.8), Vector2(2.3, 1.5), -24.0],
		[Vector3(-8.2, 0.015, -4.6), Vector2(2.2, 1.4), 42.0],
		[Vector3(7.6, 0.015, 4.8), Vector2(2.2, 1.4), -32.0],
		[Vector3(-2.4, 0.015, -10.8), Vector2(2.0, 1.3), 8.0],
		[Vector3(2.6, 0.015, 10.6), Vector2(2.0, 1.3), -14.0],
	]:
		var pm := MeshInstance3D.new()
		var plane := PlaneMesh.new()
		plane.size = pd[1]
		pm.mesh = plane
		pm.position = pd[0]
		pm.rotation_degrees = Vector3(0.0, float(pd[2]), 0.0)
		var pmat := ShaderMaterial.new()
		pmat.shader = psh
		pmat.set_shader_parameter("seed_offset", float(idx) * 3.7 + 1.1)
		pm.material_override = pmat
		pm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_floor_root.add_child(pm)
		idx += 1


func _build_perimeter_railyard() -> void:
	# Outer circular/octagonal blast-wall + dragon's teeth + Czech hedgehog defense ring!
	for x in [-10.0, -5.0, 0.0, 5.0, 10.0]:
		_place_ry("dragons_teeth_row", Vector3(x, 0.0, -16.8), 0.0, Vector3(4.2, 0.9, 0.95))
		_place_ry("dragons_teeth_row", Vector3(x, 0.0, 16.8), 180.0, Vector3(4.2, 0.9, 0.95))
	for x in [-14.0, -2.5, 7.5, 14.0]:
		_place("czech_hedgehog", Vector3(x, 0.0, -15.4), 18.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)
		_place("czech_hedgehog", Vector3(-x, 0.0, 15.4), -24.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)

	# Curved/angled outer blast walls framing the arena octagon
	for item in [
		[Vector3(-19.5, 0.0, -14.2), -36.0],
		[Vector3(-15.5, 0.0, -16.6), -14.0],
		[Vector3(15.5, 0.0, -16.6), 14.0],
		[Vector3(19.5, 0.0, -14.2), 36.0],
		[Vector3(-19.5, 0.0, 14.2), 36.0],
		[Vector3(-15.5, 0.0, 16.6), 14.0],
		[Vector3(15.5, 0.0, 16.6), -14.0],
		[Vector3(19.5, 0.0, 14.2), -36.0],
		[Vector3(-23.2, 0.0, -9.2), 82.0],
		[Vector3(-23.2, 0.0, 9.2), -82.0],
		[Vector3(23.2, 0.0, -9.2), -82.0],
		[Vector3(23.2, 0.0, 9.2), 82.0],
	]:
		_place("perimeter_blast_wall", item[0], float(item[1]), Vector3(3.0, 2.0, 0.9))

	# Outer battleground rim scrub tufts & hard safety perimeter blockers (invisible rails)
	var rng := RandomNumberGenerator.new()
	rng.seed = 4401
	for i in range(18):
		var a: float = float(i) * (TAU / 18.0) + rng.randf_range(-0.1, 0.1)
		var sx: float = clampf(cos(a) * 21.8, -22.2, 22.2)
		var sz: float = clampf(sin(a) * 16.4, -16.6, 16.6)
		_place_ry("scrub_bush_cluster", Vector3(sx, 0.0, sz), rng.randf_range(0.0, 360.0), Vector3.ONE, true)

	# Solid outer arena boundary wall colliders so tanks stay inside the 48x36 bowl
	var bbody := StaticBody3D.new()
	bbody.name = "RailYardBounds"
	bbody.collision_layer = 1
	bbody.collision_mask = 0
	_floor_root.add_child(bbody)
	for bdef in [
		[Vector3(0.0, 1.5, -HALF_D - 0.5), Vector3(ARENA_W + 4.0, 3.0, 1.0)],
		[Vector3(0.0, 1.5, HALF_D + 0.5), Vector3(ARENA_W + 4.0, 3.0, 1.0)],
		[Vector3(-HALF_W - 0.5, 1.5, 0.0), Vector3(1.0, 3.0, ARENA_D + 4.0)],
		[Vector3(HALF_W + 0.5, 1.5, 0.0), Vector3(1.0, 3.0, ARENA_D + 4.0)],
	]:
		var cs := CollisionShape3D.new()
		var bx := BoxShape3D.new()
		bx.size = bdef[1]
		cs.shape = bx
		cs.position = bdef[0]
		bbody.add_child(cs)


func _build_team_base(center: Vector3, team_color: Color, facing_x: float) -> void:
	# Concrete compound floor slab
	var pad := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(7.6, 8.8)
	pad.mesh = pm
	pad.position = Vector3(center.x, 0.017, center.z)
	pad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var pmat := StandardMaterial3D.new()
	pmat.albedo_color = Color("#6f6c66")
	pmat.roughness = 0.90
	pad.material_override = pmat
	_floor_root.add_child(pad)

	# Glowing emissive capture/spawn outline square (bounces real color in SDFGI!)
	var gmat := StandardMaterial3D.new()
	gmat.albedo_color = team_color
	gmat.emission_enabled = true
	gmat.emission = team_color
	gmat.emission_energy_multiplier = 3.2
	for strip in [
		[Vector3(center.x, 0.025, center.z - 1.5), Vector2(3.1, 0.16)],
		[Vector3(center.x, 0.025, center.z + 1.5), Vector2(3.1, 0.16)],
		[Vector3(center.x - 1.5, 0.025, center.z), Vector2(0.16, 3.1)],
		[Vector3(center.x + 1.5, 0.025, center.z), Vector2(0.16, 3.1)],
	]:
		_add_floor_strip(strip[0], strip[1], gmat, 0.0)

	# Two glowing corner beacons on the open front gateway
	var front_x := center.x + facing_x * 3.6
	for sz in [-3.4, 3.4]:
		var post := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.16
		cm.bottom_radius = 0.22
		cm.height = 1.15
		post.mesh = cm
		post.position = Vector3(front_x, 0.575, center.z + sz)
		post.material_override = gmat
		_decor_root.add_child(post)
	_add_warm_lamp_pool(Vector3(front_x - facing_x * 0.8, 2.2, center.z), team_color, 3.2, 12.0, true)

	# Fortified concrete side walls leaving wide open front gateway
	_place("perimeter_blast_wall", Vector3(center.x, 0.0, center.z - 4.4), 0.0, Vector3(3.0, 2.0, 0.9))
	_place("perimeter_blast_wall", Vector3(center.x, 0.0, center.z + 4.4), 180.0, Vector3(3.0, 2.0, 0.9))
	_place("wall_concrete_straight", Vector3(front_x, 0.0, center.z - 3.9), 90.0, Vector3(2.0, 1.0, 0.55), true, 20.0, false, true, true)
	_place("wall_concrete_straight", Vector3(front_x, 0.0, center.z + 3.9), 90.0, Vector3(2.0, 1.0, 0.55), true, 20.0, false, true, true)
	_place("sandbag_barricade", Vector3(front_x + facing_x * 0.9, 0.0, center.z - 4.9), -24.0 * facing_x, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place("sandbag_barricade", Vector3(front_x + facing_x * 0.9, 0.0, center.z + 4.9), 24.0 * facing_x, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)

	# Back container & base tactical supplies
	var back_x := center.x - facing_x * 2.9
	if facing_x > 0.0:
		_place("shipping_container", Vector3(back_x, 0.0, center.z), 90.0, Vector3(1.5, 1.5, 3.0))
	else:
		_place("shipping_container_open", Vector3(back_x, 0.0, center.z), 90.0, Vector3(1.5, 1.5, 3.0))
	_place("supply_drop_pad", Vector3(center.x + facing_x * 0.6, 0.0, center.z), 0.0, Vector3.ONE, false, 1.0, true)
	supply_pad_positions.append(Vector3(center.x + facing_x * 0.6, 0.0, center.z))
	_place("crate_wood_supply", Vector3(center.x + facing_x * 1.4, 0.0, center.z - 3.2), 14.0, Vector3(1.0, 0.92, 1.0), true, 20.0, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(center.x + facing_x * 2.1, 0.0, center.z + 3.0), 0.0, Vector3(0.75, 1.0, 0.75), true, 20.0, false, true, true, [], true)


func _build_rail_yard() -> void:
	# Central contested repair courtyard
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.0), 14.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.0)]

	# --- WEST BLUE BASE & EAST RED BASE ---
	_build_team_base(Vector3(-19.2, 0.0, 0.0), Color("#38bdf8"), 1.0)
	_build_team_base(Vector3(19.2, 0.0, 0.0), Color("#ef4444"), -1.0)

	# --- TWO DIAGONAL RAILWAY LINES (drive-over tracks + rusted boxcar & gondola wrecks!) ---
	# SW line (-11.6, 2.2) -> (-0.8, 11.4), angle ~ -40 deg
	for i in range(4):
		var t: float = float(i) * 3.95
		var ang := deg_to_rad(39.0)
		var pos := Vector3(-11.8 + cos(ang) * t, 0.0, 2.6 + sin(ang) * t)
		_place_ry("rail_track_segment", pos, -39.0, Vector3.ONE, true)
	_place_ry("rail_boxcar_wreck", Vector3(-9.6, 0.0, 4.4), -39.0, Vector3(5.0, 2.15, 1.95))
	_place_ry("rail_gondola_open", Vector3(-3.6, 0.0, 9.2), -39.0, Vector3(4.6, 1.50, 1.90))

	# NE line (0.8, -11.4) -> (11.8, -2.6), angle ~ -39 deg
	for i in range(4):
		var t: float = float(i) * 3.95
		var ang := deg_to_rad(39.0)
		var pos := Vector3(1.2 + cos(ang) * t, 0.0, -10.8 + sin(ang) * t)
		_place_ry("rail_track_segment", pos, -39.0, Vector3.ONE, true)
	_place_ry("rail_boxcar_wreck", Vector3(3.4, 0.0, -9.0), -39.0, Vector3(5.0, 2.15, 1.95))
	_place_ry("rail_gondola_open", Vector3(9.4, 0.0, -4.2), -39.0, Vector3(4.6, 1.50, 1.90))

	# --- TWO CONCRETE TRENCH OVERPASS BRIDGES (drive-over!) ---
	_place_ry("concrete_bridge_span", Vector3(-7.4, 0.0, -7.8), 34.0, Vector3.ONE, true)
	_place_ry("concrete_bridge_span", Vector3(7.4, 0.0, 7.8), 34.0, Vector3.ONE, true)

	# --- CENTRAL RUINED PILLBOX COMPLEX (figure-S blast walls + tall pillars!) ---
	_place("bunker_small", Vector3(-2.6, 0.0, -2.6), 36.0, Vector3(3.0, 1.9, 3.0))
	_place("bunker_small", Vector3(2.6, 0.0, 2.6), -144.0, Vector3(3.0, 1.9, 3.0))
	_place("pillar_structural", Vector3(-0.6, 0.0, 4.4), 0.0, Vector3(1.0, 2.4, 1.0))
	_place("pillar_structural", Vector3(0.6, 0.0, -4.4), 0.0, Vector3(1.0, 2.4, 1.0))
	_place("fortress_bunker_wall", Vector3(-3.8, 0.0, 0.6), 112.0, Vector3(2.4, 1.55, 0.9), true, 20.0, false, true, true, [], true)
	_place("fortress_bunker_wall", Vector3(3.8, 0.0, -0.6), -68.0, Vector3(2.4, 1.55, 0.9), true, 20.0, false, true, true, [], true)
	_place("sandbag_barricade", Vector3(-5.8, 0.0, -3.2), 48.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place("sandbag_barricade", Vector3(5.8, 0.0, 3.2), -132.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)

	# --- OUTER TACTICAL POCKETS (Hesco bunkers, crates & red barrel clusters!) ---
	_place("fortress_hesco_barrier", Vector3(-11.4, 0.0, -8.8), -22.0, Vector3(2.1, 1.1, 1.02), true, 20.0, false, true, true, [], true)
	_place("fortress_hesco_barrier", Vector3(11.4, 0.0, 8.8), 158.0, Vector3(2.1, 1.1, 1.02), true, 20.0, false, true, true, [], true)
	_place("crate_metal_ammo", Vector3(-9.8, 0.0, -1.8), 22.0, Vector3(1.0, 0.85, 1.0), true, 20.0, false, true, true, [], true)
	_place("crate_metal_ammo", Vector3(9.8, 0.0, 1.8), -18.0, Vector3(1.0, 0.85, 1.0), true, 20.0, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(-9.2, 0.0, -0.6), 0.0, Vector3(0.75, 1.0, 0.75), true, 20.0, false, true, true, [], true)
	_place("barrel_fuel_red", Vector3(9.2, 0.0, 0.6), 0.0, Vector3(0.75, 1.0, 0.75), true, 20.0, false, true, true, [], true)
	_place("hazard_fuel_pallet", Vector3(-8.4, 0.0, 11.4), 16.0, Vector3(1.28, 0.95, 1.28), true, 20.0, false, false, true, [], true)
	_place("hazard_fuel_pallet", Vector3(8.4, 0.0, -11.4), -16.0, Vector3(1.28, 0.95, 1.28), true, 20.0, false, false, true, [], true)
	_place("wall_concrete_corner", Vector3(-12.8, 0.0, 10.6), 25.0, Vector3(1.8, 1.0, 1.8), true, 20.0, false, true, true, [], true)
	_place("wall_concrete_corner", Vector3(12.8, 0.0, -10.6), -155.0, Vector3(1.8, 1.0, 1.8), true, 20.0, false, true, true, [], true)

	# --- 2 SMOKING BROKEN TANK WRECKS IN RINGED EARTHEN FOXHOLE BERMS ---
	var berm_mat := StandardMaterial3D.new()
	berm_mat.albedo_color = Color("#5a4733")
	berm_mat.roughness = 0.95
	_add_smoking_tank_wreck("res://assets/tanks/slugger.glb", Vector3(-4.8, 0.0, -12.6), 148.0, berm_mat, true)
	_add_smoking_tank_wreck("res://assets/tanks/cowboy.glb", Vector3(4.8, 0.0, 12.6), -34.0, berm_mat, true)

	# Soft overhead warm battlefield lamp near center pit
	_add_warm_lamp_pool(Vector3(0.0, 5.2, 0.0), Color("#ffdfa8"), 2.1, 16.0, false)


# ---------------------------------------------------------------------------
# MAP 3: FORWARD OUTPOST (Real CC0/MIT Scanned Models, Poly Haven PBR & HDRI)
# ---------------------------------------------------------------------------

const EXT_BASE := "res://assets/external_mit/"
const WW_BASE := "res://assets/ww_pack/"
const PH_TEX_BASE := "res://assets/textures/polyhaven/"


func _place_ww(
	ww_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(1.0, 1.0, 1.0),
	destructible: bool = false,
	hp: float = 20.0,
	floor_pad: bool = false,
	scale_mul: float = 1.0
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = ww_id
	p.intact_glb = WW_BASE + ww_id + ".glb"
	p.is_destructible = destructible
	p.skip_realism_override = true
	p.max_hp = DestructibleProp.get_rebalanced_hp(ww_id, hp) if destructible else hp
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	p.scale = Vector3.ONE * scale_mul
	_props_root.add_child(p)
	return p


var _sky_cache: Dictionary = {}


func _apply_map_sky(use_hdri: bool, hdr_name: String = "meadow_2_2k.hdr") -> void:
	if _world_env == null or _world_env.environment == null:
		return
	if use_hdri:
		if not _sky_cache.has(hdr_name):
			var hdr_path := PH_TEX_BASE + hdr_name
			if ResourceLoader.exists(hdr_path):
				var ptex := load(hdr_path) as Texture2D
				if ptex != null:
					var ps := Sky.new()
					var pmat := PanoramaSkyMaterial.new()
					pmat.panorama = ptex
					ps.sky_material = pmat
					_sky_cache[hdr_name] = ps
		if _sky_cache.has(hdr_name):
			_world_env.environment.sky = _sky_cache[hdr_name]
			return
	if _procedural_sky != null:
		_world_env.environment.sky = _procedural_sky


func _place_ext(
	ext_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(1.0, 1.0, 1.0),
	destructible: bool = false,
	hp: float = 20.0,
	floor_pad: bool = false,
	scale_mul: float = 1.0
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = ext_id
	p.intact_glb = EXT_BASE + ext_id + ".glb"
	p.is_destructible = destructible
	p.skip_realism_override = true
	p.max_hp = DestructibleProp.get_rebalanced_hp(ext_id, hp) if destructible else hp
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	p.scale = Vector3.ONE * scale_mul
	_props_root.add_child(p)
	return p


static var _outpost_terrain_shader: Shader


static func _get_outpost_terrain_shader() -> Shader:
	if _outpost_terrain_shader != null:
		return _outpost_terrain_shader
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;

uniform sampler2D tex_grass_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass_rgh : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

uniform sampler2D tex_road_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_road_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_road_rgh : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

uniform sampler2D tex_conc_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_conc_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_conc_rgh : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

uniform sampler2D tex_rock_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rock_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rock_rgh : hint_roughness_r, filter_linear_mipmap_anisotropic, repeat_enable;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
	           mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x), u.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.03;
		a *= 0.5;
	}
	return v;
}

float sd_segment(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a, ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	mat2 r37 = mat2(vec2(0.7986, -0.6018), vec2(0.6018, 0.7986));
	vec2 uv_f = wp * 0.16;
	vec2 uv_m = (r37 * wp) * 0.048;

	float macro_n = fbm(wp * 0.08);
	float patch_n = fbm(wp * 0.19 + vec2(4.1, -9.2));
	float edge_warp = (patch_n - 0.5) * 1.9 + (macro_n - 0.5) * 1.3;

	// Lush meadow base (grass_path_2/3 blended with realistic European olive-green grass patches!)
	vec3 g_raw = mix(texture(tex_grass_alb, uv_f).rgb, texture(tex_grass_alb, uv_m * 1.8).rgb, 0.36);
	vec3 grass_green = g_raw * vec3(0.70, 0.94, 0.54);
	vec3 grass_lush = mix(g_raw * vec3(0.88, 0.90, 0.72), grass_green, smoothstep(0.28, 0.72, macro_n) * 0.85 + 0.15);
	// Even richer full-grown green outside the worn inner town square
	float outer_d = max(abs(wp.x) - 18.0, abs(wp.y) - 12.5);
	float meadow_boost = smoothstep(-4.0, 6.0, outer_d + edge_warp * 0.9);
	grass_lush = mix(grass_lush, g_raw * vec3(0.56, 0.86, 0.44), meadow_boost * 0.65);

	vec3 g_nrm = mix(texture(tex_grass_nrm, uv_f).rgb, texture(tex_grass_nrm, uv_m * 1.8).rgb, 0.30);
	float g_rgh = clamp(texture(tex_grass_rgh, uv_f).r * 0.98, 0.62, 0.96);

	// Damaged cracked asphalt town road (desaturated realistic charcoal-brown)
	vec3 rd_raw = texture(tex_road_alb, uv_f * 1.15).rgb;
	float rlum = dot(rd_raw, vec3(0.299, 0.587, 0.114));
	vec3 rd_a = mix(vec3(rlum), rd_raw, 0.25) * vec3(0.95, 0.94, 0.90);
	vec3 rd_n = texture(tex_road_nrm, uv_f * 1.15).rgb;
	float rd_r = clamp(texture(tex_road_rgh, uv_f * 1.15).r, 0.48, 0.92);

	// Worn courtyard dirty concrete
	vec3 conc_a = texture(tex_conc_alb, uv_f * 0.95).rgb * vec3(0.88, 0.86, 0.80);
	vec3 conc_n = texture(tex_conc_nrm, uv_f * 0.95).rgb;
	float conc_r = texture(tex_conc_rgh, uv_f * 0.95).r;

	// Crushed stone rail ballast
	vec3 rock_a = texture(tex_rock_alb, wp * 0.20).rgb * vec3(0.90, 0.89, 0.84);
	vec3 rock_n = texture(tex_rock_nrm, wp * 0.20).rgb;
	float rock_r = texture(tex_rock_rgh, wp * 0.20).r;

	// Main East-West damaged asphalt village street + North-South lane
	float d_ew = sd_segment(wp, vec2(-25.0, -0.5), vec2(25.0, 0.5));
	float d_ns = sd_segment(wp, vec2(-0.8, -19.0), vec2(0.8, 19.0));
	float d_road = min(d_ew, d_ns);
	float road_mask = 1.0 - smoothstep(2.2, 4.1, d_road + edge_warp * 0.45);

	// Worn concrete town plaza & West HQ apron
	float d_plaza = length(wp * vec2(0.85, 1.05));
	float conc_mask = (1.0 - smoothstep(3.8, 7.6, d_plaza + edge_warp * 0.85)) * 0.68;
	float d_west_yard = length((wp - vec2(-16.0, -7.8)) * vec2(0.75, 0.85));
	conc_mask = max(conc_mask, (1.0 - smoothstep(3.0, 6.2, d_west_yard + edge_warp * 0.7)) * 0.58);

	// Diagonal crushed-stone railway ballast bed across East yard
	float d_rail = sd_segment(wp, vec2(6.5, 17.5), vec2(26.5, -2.5));
	float rail_mask = 1.0 - smoothstep(1.5, 4.0, d_rail + edge_warp * 0.60);

	// Composite naturally!
	vec3 alb = grass_lush * mix(0.88, 1.08, macro_n);
	vec3 nrm = g_nrm;
	float rgh = g_rgh;

	alb = mix(alb, conc_a, conc_mask);
	nrm = mix(nrm, conc_n, conc_mask * 0.65);
	rgh = mix(rgh, conc_r, conc_mask * 0.65);

	alb = mix(alb, rd_a, road_mask * 0.86);
	nrm = mix(nrm, rd_n, road_mask * 0.75);
	rgh = mix(rgh, rd_r, road_mask * 0.75);

	alb = mix(alb, rock_a, rail_mask * 0.90);
	nrm = mix(nrm, rock_n, rail_mask * 0.80);
	rgh = mix(rgh, rock_r, rail_mask * 0.70);

	// Subtle dirt darkening inside the worn center square
	float damp_n = smoothstep(0.60, 0.84, fbm(wp * 0.16 + vec2(-6.2, 8.4)));
	alb *= mix(1.0, 0.78, damp_n * road_mask * 0.7);
	rgh = clamp(mix(rgh, 0.44, damp_n * road_mask * 0.55), 0.40, 0.96);

	ALBEDO = alb;
	NORMAL_MAP = nrm;
	NORMAL_MAP_DEPTH = 1.55;
	ROUGHNESS = rgh;
	METALLIC = 0.02;
	SPECULAR = mix(0.24, 0.44, road_mask * 0.7);
}
"""
	_outpost_terrain_shader = sh
	return _outpost_terrain_shader


func _build_floor_outpost() -> void:
	# Playable flat collision slab (48x36 + margin)
	var floor_body := StaticBody3D.new()
	floor_body.name = "Floor"
	floor_body.collision_layer = 1
	floor_body.collision_mask = 0
	_floor_root.add_child(floor_body)

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(ARENA_W + 6.0, 1.0, ARENA_D + 6.0)
	col.shape = box
	col.position = Vector3(0.0, -0.5, 0.0)
	floor_body.add_child(col)

	# Huge seamless 190m x 160m grassy hillside ground extending into horizon fog
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(190.0, 160.0)
	pm.subdivide_width = 72
	pm.subdivide_depth = 60
	var arrays := pm.get_mesh_arrays()
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for i in range(verts.size()):
		var v: Vector3 = verts[i]
		var ox := maxf(0.0, absf(v.x) - (HALF_W + 1.5))
		var oz := maxf(0.0, absf(v.z) - (HALF_D + 1.5))
		var od := sqrt(ox * ox + oz * oz)
		var hill := 0.0
		if od > 0.01:
			hill = clampf(od * 0.14, 0.0, 6.2) + sin(v.x * 0.13 + v.z * 0.09) * minf(od * 0.07, 1.6)
		verts[i] = Vector3(v.x, hill, v.z)
	arrays[Mesh.ARRAY_VERTEX] = verts
	var arr_m := ArrayMesh.new()
	arr_m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var st := SurfaceTool.new()
	st.create_from(arr_m, 0)
	st.generate_normals()
	st.generate_tangents()
	mi.mesh = st.commit()

	var g_alb := PH_TEX_BASE + "grass_path_2_albedo.jpg"
	var r_alb := PH_TEX_BASE + "road_damaged_albedo.jpg"
	var c_alb := PH_TEX_BASE + "dirty_concrete_albedo.jpg"
	var k_alb := PH_TEX_BASE + "rocks_ground_02_albedo.jpg"
	if ResourceLoader.exists(g_alb) and ResourceLoader.exists(r_alb) and ResourceLoader.exists(c_alb) and ResourceLoader.exists(k_alb):
		var sm := ShaderMaterial.new()
		sm.shader = _get_outpost_terrain_shader()
		sm.set_shader_parameter("tex_grass_alb", load(g_alb) as Texture2D)
		sm.set_shader_parameter("tex_grass_nrm", load(PH_TEX_BASE + "grass_path_2_normal.png") as Texture2D)
		sm.set_shader_parameter("tex_grass_rgh", load(PH_TEX_BASE + "grass_path_2_roughness.png") as Texture2D)
		sm.set_shader_parameter("tex_road_alb", load(r_alb) as Texture2D)
		sm.set_shader_parameter("tex_road_nrm", load(PH_TEX_BASE + "road_damaged_normal.png") as Texture2D)
		sm.set_shader_parameter("tex_road_rgh", load(PH_TEX_BASE + "road_damaged_roughness.png") as Texture2D)
		sm.set_shader_parameter("tex_conc_alb", load(c_alb) as Texture2D)
		sm.set_shader_parameter("tex_conc_nrm", load(PH_TEX_BASE + "dirty_concrete_normal.png") as Texture2D)
		sm.set_shader_parameter("tex_conc_rgh", load(PH_TEX_BASE + "dirty_concrete_roughness.png") as Texture2D)
		sm.set_shader_parameter("tex_rock_alb", load(k_alb) as Texture2D)
		sm.set_shader_parameter("tex_rock_nrm", load(PH_TEX_BASE + "rocks_ground_02_normal.png") as Texture2D)
		sm.set_shader_parameter("tex_rock_rgh", load(PH_TEX_BASE + "rocks_ground_02_roughness.png") as Texture2D)
		mi.material_override = sm
	floor_body.add_child(mi)

	# Subtle blast scorches near the bombed bus, T-34 wreck, and ruins
	_add_crater_stain(Vector3(-1.8, 0.017, -3.2), 2.8, Color(0.12, 0.11, 0.10, 0.62))
	_add_crater_stain(Vector3(1.8, 0.017, 3.8), 2.6, Color(0.12, 0.11, 0.10, 0.58))
	_add_crater_stain(Vector3(-11.8, 0.017, -2.6), 2.1, Color(0.14, 0.12, 0.11, 0.48))

	# Rainwater puddles reflecting the meadow HDRI sky along the road curb
	var psh := _get_puddle_shader()
	var pidx := 0
	for pd in [
		[Vector3(-6.4, 0.015, 1.4), Vector2(2.4, 1.4), 14.0],
		[Vector3(5.8, 0.015, -1.6), Vector2(2.2, 1.3), -18.0],
		[Vector3(-2.6, 0.015, 7.2), Vector2(2.0, 1.2), 28.0],
	]:
		var pl := MeshInstance3D.new()
		var ppm := PlaneMesh.new()
		ppm.size = pd[1]
		pl.mesh = ppm
		pl.position = pd[0]
		pl.rotation_degrees = Vector3(0.0, float(pd[2]), 0.0)
		var pmat := ShaderMaterial.new()
		pmat.shader = psh
		pmat.set_shader_parameter("seed_offset", float(pidx) * 4.3 + 2.7)
		pl.material_override = pmat
		pl.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_floor_root.add_child(pl)
		pidx += 1


static var _pine_bough_tex: Texture2D
static var _bark_mat_cached: StandardMaterial3D


static func _get_pine_bough_tex() -> Texture2D:
	if _pine_bough_tex != null:
		return _pine_bough_tex
	var sz := 256
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	var rng := RandomNumberGenerator.new()
	rng.seed = 4207
	# Paint an organic layered evergreen bough spray (zero flat geometric cone look!)
	var cx := float(sz) * 0.5
	var cy := float(sz) * 0.5
	for _i in range(460):
		var ang := rng.randf_range(0.0, TAU)
		var r := pow(rng.randf(), 0.65) * (float(sz) * 0.44)
		var px := cx + cos(ang) * r
		var py := cy + sin(ang) * r
		var frond_len := rng.randf_range(12.0, 28.0) * (1.0 - r / (float(sz) * 0.55) * 0.4)
		var fang := ang + rng.randf_range(-0.55, 0.55)
		var shade := rng.randf_range(0.68, 1.18)
		var col := Color(0.14 * shade, 0.21 * shade, 0.11 * shade, 1.0)
		var steps := int(frond_len)
		for s in range(steps):
			var t := float(s) / maxf(1.0, float(steps))
			var bx := px + cos(fang) * float(s)
			var by := py + sin(fang) * float(s)
			var w := int(lerpf(3.0, 1.0, t))
			for ox in range(-w, w + 1):
				for oy in range(-w, w + 1):
					var ix := int(bx) + ox
					var iy := int(by) + oy
					if ix >= 0 and ix < sz and iy >= 0 and iy < sz:
						img.set_pixel(ix, iy, col)
	img.generate_mipmaps()
	_pine_bough_tex = ImageTexture.create_from_image(img)
	return _pine_bough_tex


func _add_forest_pine(pos: Vector3, scale_mul: float, yaw_deg: float) -> void:
	# Realistic layered evergreen tree built from jagged alpha-cutout pine needle bough cards
	# + rough tapered bark trunk (replaces blocky low-poly cones!)
	var tree := Node3D.new()
	tree.position = pos
	tree.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	tree.scale = Vector3.ONE * scale_mul
	_decor_root.add_child(tree)

	if _bark_mat_cached == null:
		_bark_mat_cached = StandardMaterial3D.new()
		_bark_mat_cached.albedo_color = Color("#34271c")
		_bark_mat_cached.roughness = 0.96
	var trunk := MeshInstance3D.new()
	var tcyl := CylinderMesh.new()
	tcyl.top_radius = 0.09
	tcyl.bottom_radius = 0.25
	tcyl.height = 4.6
	tcyl.radial_segments = 7
	trunk.mesh = tcyl
	trunk.position = Vector3(0.0, 2.25, 0.0)
	trunk.material_override = _bark_mat_cached
	tree.add_child(trunk)

	var btex := _get_pine_bough_tex()
	var rng := RandomNumberGenerator.new()
	rng.seed = int(absf(pos.x * 73.0 + pos.z * 131.0 + yaw_deg))
	for tier in range(8):
		var ty := 1.45 + float(tier) * 0.52
		var sz := lerpf(4.8, 1.45, float(tier) / 7.0) * rng.randf_range(0.92, 1.12)
		var card_mat := StandardMaterial3D.new()
		card_mat.albedo_texture = btex
		var bright := lerpf(0.74, 1.24, float(tier) / 7.0)
		card_mat.albedo_color = Color(bright, bright * 1.03, bright * 0.92)
		card_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		card_mat.alpha_scissor_threshold = 0.42
		card_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		card_mat.roughness = 0.92
		# Two crossed drooping bough planes per tier so silhouettes stay full even at low camera angles
		for sub in range(2):
			var plane := MeshInstance3D.new()
			var pm := PlaneMesh.new()
			pm.size = Vector2(sz, sz)
			plane.mesh = pm
			plane.position = Vector3(rng.randf_range(-0.14, 0.14), ty + float(sub) * 0.18, rng.randf_range(-0.14, 0.14))
			plane.rotation_degrees = Vector3(rng.randf_range(-28.0, 28.0), float(tier) * 37.0 + float(sub) * 52.0 + rng.randf_range(-10.0, 10.0), rng.randf_range(-28.0, 28.0))
			plane.material_override = card_mat
			tree.add_child(plane)


func _build_perimeter_outpost() -> void:
	# Edge-to-edge low ruined concrete/blast perimeter framing a REAL bombed-out village!
	for x in range(-21, 22, 3):
		_place("perimeter_blast_wall", Vector3(float(x), 0.0, -HALF_D), 0.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(float(x), 0.0, HALF_D), 180.0, Vector3(3.0, 2.0, 0.9))
	for z in range(-15, 16, 3):
		_place("perimeter_blast_wall", Vector3(-HALF_W, 0.0, float(z)), 90.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(HALF_W, 0.0, float(z)), -90.0, Vector3(3.0, 2.0, 0.9))

	for cp in [
		[Vector3(-HALF_W, 0.0, -HALF_D), 180.0],
		[Vector3(HALF_W, 0.0, -HALF_D), 90.0],
		[Vector3(-HALF_W, 0.0, HALF_D), -90.0],
		[Vector3(HALF_W, 0.0, HALF_D), 0.0],
	]:
		_place("pillar_structural", cp[0], float(cp[1]), Vector3(1.4, 2.4, 1.4))

	# Outer rolling-hill background skyline: real WW ruins + REAL photograph-quality trees!
	var bg_ruins := [
		["ww_ruin_tall", Vector3(-28.5, 0.4, -14.0), 14.0, 1.25],
		["ww_ruin_wide", Vector3(29.0, 0.4, -11.5), -22.0, 1.20],
		["ww_ruin_tower", Vector3(-11.0, 0.7, -23.0), 8.0, 1.25],
		["ww_ruin_narrow", Vector3(12.5, 0.7, -22.5), -16.0, 1.25],
		["ww_wood_house", Vector3(-29.5, 0.5, 8.5), 42.0, 1.15],
	]
	for br in bg_ruins:
		_place_ww(br[0], br[1], float(br[2]), Vector3.ONE, false, 1.0, true, float(br[3]))

	# Real Poly Haven tree_small_02 foliage ring on the grassy hills (zero procedural cones!)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9182
	for i in range(28):
		var ang := float(i) * (TAU / 28.0) + rng.randf_range(-0.07, 0.07)
		var ring_d := rng.randf_range(0.0, 1.0)
		var tx := cos(ang) * lerpf(26.8, 36.0, ring_d)
		var tz := sin(ang) * lerpf(20.2, 28.5, ring_d)
		if tz > 18.8 and absf(tx) < 20.0:
			continue
		var ox := maxf(0.0, absf(tx) - (HALF_W + 1.5))
		var oz := maxf(0.0, absf(tz) - (HALF_D + 1.5))
		var od := sqrt(ox * ox + oz * oz)
		var ty := clampf(od * 0.14, 0.0, 6.2) + sin(tx * 0.13 + tz * 0.09) * minf(od * 0.07, 1.6) - 0.12
		_place_ww("ph_tree_small", Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(1.15, 1.65))

	# Lush grass clumps, shrubs & mossy boulders tucked naturally along all 4 walls!
	for x in range(-20, 21, 5):
		_place_ww("ph_shrub_04", Vector3(float(x), 0.0, -16.6), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, 1.65)
		_place_ww("ph_shrub_02", Vector3(float(x) + 2.2, 0.0, 16.5), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, 0.85)
	for z in range(-14, 15, 6):
		_place_ww("ph_shrub_04", Vector3(-22.6, 0.0, float(z)), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, 1.7)
		_place_ww("ph_shrub_04", Vector3(22.6, 0.0, float(z)), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, 1.7)

	# Hard safety outer collider box
	var bbody := StaticBody3D.new()
	bbody.name = "OutpostBounds"
	bbody.collision_layer = 1
	bbody.collision_mask = 0
	_floor_root.add_child(bbody)
	for bdef in [
		[Vector3(0.0, 1.5, -HALF_D - 0.5), Vector3(ARENA_W + 4.0, 3.0, 1.0)],
		[Vector3(0.0, 1.5, HALF_D + 0.5), Vector3(ARENA_W + 4.0, 3.0, 1.0)],
		[Vector3(-HALF_W - 0.5, 1.5, 0.0), Vector3(1.0, 3.0, ARENA_D + 4.0)],
		[Vector3(HALF_W + 0.5, 1.5, 0.0), Vector3(1.0, 3.0, ARENA_D + 4.0)],
	]:
		var cs := CollisionShape3D.new()
		var bx := BoxShape3D.new()
		bx.size = bdef[1]
		cs.shape = bx
		cs.position = bdef[0]
		bbody.add_child(cs)


func _build_forward_outpost() -> void:
	# Tactical objective pads grounded smoothly inside street plaza & flanks
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.2), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.2)]
	_place("supply_drop_pad", Vector3(-11.2, 0.0, 1.8), -8.0, Vector3.ONE, false, 1.0, true)
	_place("supply_drop_pad", Vector3(10.6, 0.0, -1.6), 14.0, Vector3.ONE, false, 1.0, true)
	supply_pad_positions = [Vector3(-11.2, 0.0, 1.8), Vector3(10.6, 0.0, -1.6)]

	# =========================================================================
	# WEST QUARTER: Bombed Corner Town, Wood House & Roadblock Street Fight
	# =========================================================================
	_place_ww("ww_ruin_corner", Vector3(-18.6, 0.0, -10.8), 10.0, Vector3(6.4, 5.2, 5.6))
	_place_ww("ww_brick_ruin", Vector3(-6.4, 0.0, -11.4), 6.0, Vector3(6.8, 3.6, 5.4))
	_place_ww("ww_wood_house", Vector3(-18.6, 0.0, 10.2), 26.0, Vector3(5.8, 4.2, 5.2))
	_place_ext("ph_flood_lights", Vector3(-13.8, 0.0, -13.0), -28.0, Vector3(1.2, 2.34, 1.2))
	_add_warm_lamp_pool(Vector3(-13.0, 2.6, -11.8), Color("#ffdfa8"), 3.2, 14.0, true)
	_place_ext("ph_barrel_stove", Vector3(-14.2, 0.0, 8.6), 0.0, Vector3(0.62, 0.86, 0.62), true, 20.0)
	_add_warm_lamp_pool(Vector3(-14.2, 0.65, 8.6), Color("#ff7a22"), 1.2, 7.0, false)
	_place_ext("ph_military_crate", Vector3(-14.8, 0.0, -6.2), 16.0, Vector3(1.82, 0.35, 0.98), false, 1.0, true)
	_place_ext("ph_barrel_rust", Vector3(-13.2, 0.0, -5.6), 0.0, Vector3(0.65, 0.93, 0.65), true, 20.0)
	_place_ww("ww_car_wreck", Vector3(-11.4, 0.0, -3.2), 26.0, Vector3(3.3, 1.05, 1.75))
	_place_ext("ph_concrete_barrier_b", Vector3(-8.4, 0.0, 4.8), 96.0, Vector3(1.57, 1.11, 0.44), true, 20.0)
	_place_ext("ph_concrete_barrier_a", Vector3(-8.2, 0.0, -4.6), 80.0, Vector3(1.55, 0.83, 0.64), true, 20.0)
	_place("sandbag_barricade", Vector3(-12.6, 0.0, 5.2), 42.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place("czech_hedgehog", Vector3(-9.4, 0.0, 10.6), 28.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)

	# =========================================================================
	# CENTER CROSSROADS: Bombed-Out Bus & T-34-85 Mine-Clearing Wreck!
	# =========================================================================
	_place_ww("ww_bus_wreck", Vector3(-1.8, 0.0, -3.6), 16.0, Vector3(6.8, 1.8, 2.0))
	_place_ww("ww_t34_wreck", Vector3(2.0, 0.0, 4.2), -148.0, Vector3(4.2, 1.05, 1.65))
	_place_ww("ww_ruin_pillar", Vector3(-4.2, 0.0, 3.6), 14.0, Vector3(1.2, 2.4, 1.2))
	_place_ww("ww_ruin_pillar", Vector3(4.2, 0.0, -3.4), -32.0, Vector3(1.2, 2.4, 1.2))
	_place_ww("ww_ruin_low", Vector3(5.6, 0.0, 11.4), -162.0, Vector3(4.6, 4.5, 6.2))
	_place("sandbag_barricade", Vector3(-2.6, 0.0, 4.6), 132.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place("sandbag_barricade", Vector3(2.8, 0.0, -4.4), -48.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place_ext("ph_concrete_barrier_a", Vector3(-6.8, 0.0, -1.8), 78.0, Vector3(1.55, 0.83, 0.64), true, 20.0)
	_place_ext("ph_concrete_barrier_a", Vector3(5.4, 0.0, 1.8), -102.0, Vector3(1.55, 0.83, 0.64), true, 20.0)

	# =========================================================================
	# EAST RAIL DEPOT: Bombed Village Corner + Tanker & Boxcar Crossing
	# =========================================================================
	_place_ww("ww_ruin_wide", Vector3(18.6, 0.0, -10.8), -16.0, Vector3(6.8, 6.4, 4.8))
	_place_ww("ww_car_wreck", Vector3(10.8, 0.0, -6.2), -34.0, Vector3(3.3, 1.05, 1.75))
	_place_ext("crates_and_barrels", Vector3(12.2, 0.0, 2.2), 28.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ext("ph_barrel_rust", Vector3(13.6, 0.0, -0.4), 0.0, Vector3(0.65, 0.93, 0.65), true, 20.0)
	_place_ext("ph_barrel_stove", Vector3(13.4, 0.0, -9.2), 0.0, Vector3(0.62, 0.86, 0.62), true, 20.0)
	_add_warm_lamp_pool(Vector3(13.4, 0.65, -9.2), Color("#ff7a22"), 1.2, 7.0, false)
	_place_ext("ph_flood_lights", Vector3(14.8, 0.0, 13.8), -138.0, Vector3(1.2, 2.34, 1.2))
	_add_warm_lamp_pool(Vector3(13.8, 2.6, 12.6), Color("#ffdfa8"), 3.2, 15.0, true)

	# Seamless diagonal railway tracks running edge-to-edge on feathered ballast!
	for i in range(6):
		var t: float = float(i) * 3.95
		var ang := deg_to_rad(-45.0)
		var pos := Vector3(7.4 + cos(ang) * t, 0.0, 16.6 + sin(ang) * t)
		_place_ry("rail_track_segment", pos, 45.0, Vector3.ONE, true)
	_place_ext("train_tanker_wagon", Vector3(11.6, 0.0, 12.4), 45.0, Vector3(7.2, 1.85, 1.4))
	_place_ext("train_boxcar_mit", Vector3(19.6, 0.0, 4.4), 45.0, Vector3(7.8, 2.40, 1.5))

	# =========================================================================
	# LUSH NATURAL GRASS, SHRUBS & MOSSY ROCKS (Kills barren wasteland feel!)
	# =========================================================================
	_place_ww("ph_tree_small", Vector3(-11.2, 0.0, 12.6), 44.0, Vector3.ONE, false, 1.0, true, 1.15)
	_place_ww("ph_tree_small", Vector3(2.8, 0.0, -12.8), -32.0, Vector3.ONE, false, 1.0, true, 1.25)
	_place_ww("ph_moss_rock_b", Vector3(-2.4, 0.0, 10.6), 34.0, Vector3(2.1, 1.2, 1.2))
	_place_ww("ph_moss_rock_c", Vector3(6.8, 0.0, -9.8), -62.0, Vector3(1.5, 0.75, 1.8))
	_place_ext("ph_moss_rock", Vector3(-11.8, 0.0, -10.8), 112.0, Vector3(1.26, 0.83, 1.90))
	_place_ww("ph_shrub_04", Vector3(-4.2, 0.0, 9.6), 18.0, Vector3.ONE, false, 1.0, true, 1.6)
	_place_ww("ph_shrub_04", Vector3(7.8, 0.0, -8.2), 120.0, Vector3.ONE, false, 1.0, true, 1.6)
	_place_ww("ph_shrub_04", Vector3(-10.4, 0.0, -9.2), 62.0, Vector3.ONE, false, 1.0, true, 1.5)
	_place_ww("ph_shrub_02", Vector3(-7.2, 0.0, 12.8), 88.0, Vector3.ONE, false, 1.0, true, 0.8)

	# Dense non-colliding lush grass tufts scattered organically along roadsides, walls & ruins!
	var rng := RandomNumberGenerator.new()
	rng.seed = 6612
	for _i in range(44):
		var gx := rng.randf_range(-22.0, 22.0)
		var gz := rng.randf_range(-16.0, 16.0)
		if absf(gz) < 2.3 and absf(gx) < 20.0:
			continue
		if absf(gx) < 2.3 and absf(gz) < 16.0:
			continue
		_place_ww("ph_grass_clump", Vector3(gx, 0.0, gz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(1.1, 1.95))


func _build_ground_clutter(map_id: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 8001 + map_id * 313

	var anchors: Array[Vector3] = []
	if _props_root != null:
		for ch in _props_root.get_children():
			if ch is DestructibleProp and not (ch as DestructibleProp).is_floor_pad:
				anchors.append((ch as Node3D).position)
	if anchors.is_empty():
		return

	# 1. Pebbles & gravel stones
	var peb_mm := MultiMesh.new()
	peb_mm.transform_format = MultiMesh.TRANSFORM_3D
	peb_mm.instance_count = 240
	var sp := SphereMesh.new()
	sp.radius = 0.085
	sp.height = 0.11
	sp.radial_segments = 6
	sp.rings = 4
	peb_mm.mesh = sp
	var peb_mat := StandardMaterial3D.new()
	peb_mat.albedo_color = Color("#4a453f")
	peb_mat.roughness = 0.92
	for i in range(peb_mm.instance_count):
		var a: Vector3 = anchors[rng.randi() % anchors.size()]
		var ang := rng.randf_range(0.0, TAU)
		var r := rng.randf_range(0.65, 2.65)
		var px := clampf(a.x + cos(ang) * r, -arena_half_w + 1.0, arena_half_w - 1.0)
		var pz := clampf(a.z + sin(ang) * r, -arena_half_d + 1.0, arena_half_d - 1.0)
		var bs := Basis.from_euler(Vector3(0.0, rng.randf_range(0.0, TAU), 0.0))
		bs = bs.scaled(Vector3(rng.randf_range(0.6, 1.5), rng.randf_range(0.45, 0.95), rng.randf_range(0.6, 1.4)))
		peb_mm.set_instance_transform(i, Transform3D(bs, Vector3(px, 0.025, pz)))
	var peb_node := MultiMeshInstance3D.new()
	peb_node.name = "ClutterPebbles"
	peb_node.multimesh = peb_mm
	peb_node.material_override = peb_mat
	peb_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_decor_root.add_child(peb_node)

	# 2. Chipped concrete rubble shards
	var chip_mm := MultiMesh.new()
	chip_mm.transform_format = MultiMesh.TRANSFORM_3D
	chip_mm.instance_count = 140
	var bx := BoxMesh.new()
	bx.size = Vector3(0.18, 0.08, 0.14)
	chip_mm.mesh = bx
	var chip_mat := StandardMaterial3D.new()
	chip_mat.albedo_color = Color("#6a665f")
	chip_mat.roughness = 0.90
	for i in range(chip_mm.instance_count):
		var a: Vector3 = anchors[rng.randi() % anchors.size()]
		var ang := rng.randf_range(0.0, TAU)
		var r := rng.randf_range(0.55, 2.25)
		var px := clampf(a.x + cos(ang) * r, -arena_half_w + 1.0, arena_half_w - 1.0)
		var pz := clampf(a.z + sin(ang) * r, -arena_half_d + 1.0, arena_half_d - 1.0)
		var bs := Basis.from_euler(Vector3(rng.randf_range(-0.22, 0.22), rng.randf_range(0.0, TAU), rng.randf_range(-0.22, 0.22)))
		bs = bs.scaled(Vector3(rng.randf_range(0.65, 1.45), rng.randf_range(0.6, 1.25), rng.randf_range(0.65, 1.35)))
		chip_mm.set_instance_transform(i, Transform3D(bs, Vector3(px, 0.028, pz)))
	var chip_node := MultiMeshInstance3D.new()
	chip_node.name = "ClutterChips"
	chip_node.multimesh = chip_mm
	chip_node.material_override = chip_mat
	chip_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_decor_root.add_child(chip_node)

	# 3. Tiny dry grass blades tucked along walls & berms (skip on snow!)
	if map_id != GameManager.MapId.INDUSTRIAL_YARD and map_id != GameManager.MapId.ALPINE_SNOW:
		var gr_mm := MultiMesh.new()
		gr_mm.transform_format = MultiMesh.TRANSFORM_3D
		gr_mm.instance_count = 180
		var gb := BoxMesh.new()
		gb.size = Vector3(0.06, 0.28, 0.025)
		gr_mm.mesh = gb
		var gr_mat := StandardMaterial3D.new()
		if map_id == GameManager.MapId.BAYOU_SWAMP:
			gr_mat.albedo_color = Color("#3a4d29")
		elif map_id == GameManager.MapId.FOREST_SAWMILL:
			gr_mat.albedo_color = Color("#546134")
		else:
			gr_mat.albedo_color = Color("#5d5836")
		gr_mat.roughness = 0.90
		for i in range(gr_mm.instance_count):
			var a: Vector3 = anchors[rng.randi() % anchors.size()]
			var ang := rng.randf_range(0.0, TAU)
			var r := rng.randf_range(0.65, 2.85)
			var px := clampf(a.x + cos(ang) * r, -arena_half_w + 1.0, arena_half_w - 1.0)
			var pz := clampf(a.z + sin(ang) * r, -arena_half_d + 1.0, arena_half_d - 1.0)
			var bs := Basis.from_euler(Vector3(rng.randf_range(-0.38, 0.38), rng.randf_range(0.0, TAU), rng.randf_range(-0.28, 0.28)))
			bs = bs.scaled(Vector3(rng.randf_range(0.7, 1.3), rng.randf_range(0.65, 1.35), 1.0))
			gr_mm.set_instance_transform(i, Transform3D(bs, Vector3(px, 0.09, pz)))
		var gr_node := MultiMeshInstance3D.new()
		gr_node.name = "ClutterGrass"
		gr_node.multimesh = gr_mm
		gr_node.material_override = gr_mat
		gr_node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_decor_root.add_child(gr_node)


func _define_spawn_points() -> void:
	spawn_points.clear()
	team_spawns.clear()
	var wx := arena_half_w - 8.5
	var wz := arena_half_d - 7.5
	# 6 well-spaced spawn markers per team (>= 4.0m apart!) so large matches never spawn on top of each other!
	var red_pts: Array[Transform3D] = [
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx, 0, -4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx, 0, 4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx + 4.2, 0, 0.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx, 0, -9.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx, 0, 9.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(-90.0), 0)), Vector3(-wx + 4.2, 0, -6.5)),
	]
	var blue_pts: Array[Transform3D] = [
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx, 0, 4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx, 0, -4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx - 4.2, 0, 0.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx, 0, 9.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx, 0, -9.0)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(90.0), 0)), Vector3(wx - 4.2, 0, 6.5)),
	]
	var purple_pts: Array[Transform3D] = [
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(-4.5, 0, -wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(4.5, 0, -wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(0.0, 0, -wz + 4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(-10.0, 0, -wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(10.0, 0, -wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(180.0), 0)), Vector3(5.0, 0, -wz + 4.2)),
	]
	var yellow_pts: Array[Transform3D] = [
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(4.5, 0, wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(-4.5, 0, wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(0.0, 0, wz - 4.2)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(10.0, 0, wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(-10.0, 0, wz)),
		Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(0.0), 0)), Vector3(-5.0, 0, wz - 4.2)),
	]
	team_spawns[0] = red_pts     # SpawnRed
	team_spawns[1] = blue_pts    # SpawnBlue
	team_spawns[2] = purple_pts  # SpawnPurple
	team_spawns[3] = yellow_pts  # SpawnYellow
	for i in range(6):
		spawn_points.append(red_pts[i])
		spawn_points.append(blue_pts[i])
		spawn_points.append(purple_pts[i])
		spawn_points.append(yellow_pts[i])


# ===========================================================================
# XXXXL LANDMARK HELPER + REAL PBR TEXTURING
# ===========================================================================

func _place_hr(
	hr_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(2.0, 2.0, 2.0),
	floor_pad: bool = false,
	scale_mul: float = 1.0,
	custom_cols: Array[Dictionary] = []
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = hr_id
	p.intact_glb = HR_BASE + hr_id + ".glb"
	p.is_destructible = false
	p.skip_realism_override = true
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.custom_colliders = custom_cols
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	p.scale = Vector3.ONE * scale_mul
	_props_root.add_child(p)
	return p


func _tint_desert_rock(root: Node) -> void:
	var sand_alb: Texture2D = load(HR_TEX_BASE + "desert_sand_arid_dirt_albedo.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "desert_sand_arid_dirt_albedo.png") else null
	var stk: Array[Node] = [root]
	while stk.size() > 0:
		var cur: Node = stk.pop_back()
		if cur is MeshInstance3D and (cur as MeshInstance3D).mesh != null:
			var mi := cur as MeshInstance3D
			for s_idx in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s_idx)
				if mat is StandardMaterial3D:
					var sm := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
					if sand_alb != null:
						sm.albedo_texture = sand_alb
					sm.albedo_color = Color("#b9956c")
					sm.roughness = 0.94
					sm.metallic = 0.0
					mi.set_surface_override_material(s_idx, sm)
		for ch in cur.get_children():
			stk.append(ch)


func _place_lm(
	lm_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(1.0, 1.0, 1.0),
	floor_pad: bool = false,
	scale_mul: float = 1.0,
	custom_cols: Array[Dictionary] = []
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = lm_id
	p.intact_glb = LM_BASE + lm_id + ".glb"
	p.is_destructible = false
	p.skip_realism_override = true
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.custom_colliders = custom_cols
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	p.scale = Vector3.ONE * scale_mul
	_props_root.add_child(p)
	_apply_landmark_pbr(p)
	return p


func _apply_landmark_pbr(root: Node) -> void:
	var conc_alb: Texture2D = load(PH_TEX_BASE + "dirty_concrete_albedo.jpg") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "dirty_concrete_albedo.jpg") else null
	var conc_nrm: Texture2D = load(PH_TEX_BASE + "dirty_concrete_normal.png") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "dirty_concrete_normal.png") else null
	var conc_rg: Texture2D = load(PH_TEX_BASE + "dirty_concrete_roughness.png") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "dirty_concrete_roughness.png") else null
	var rd_nrm: Texture2D = load(PH_TEX_BASE + "road_damaged_normal.png") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "road_damaged_normal.png") else null
	var mud_nrm: Texture2D = load(PH_TEX_BASE + "muddy_tracks_normal.png") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "muddy_tracks_normal.png") else null
	var metal_alb: Texture2D = load(PH_TEX_BASE + "rusty_metal_grid_albedo.jpg") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "rusty_metal_grid_albedo.jpg") else null
	var metal_nrm: Texture2D = load(PH_TEX_BASE + "rusty_metal_grid_normal.png") as Texture2D if ResourceLoader.exists(PH_TEX_BASE + "rusty_metal_grid_normal.png") else null
	var wood_alb: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_albedo.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_albedo.png") else null
	var wood_nrm: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_normal.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_normal.png") else null
	var wood_rg: Texture2D = load(HR_TEX_BASE + "aged_weathered_wood_roughness.png") as Texture2D if ResourceLoader.exists(HR_TEX_BASE + "aged_weathered_wood_roughness.png") else null
	var stk: Array[Node] = [root]
	while stk.size() > 0:
		var cur: Node = stk.pop_back()
		if cur is MeshInstance3D and (cur as MeshInstance3D).mesh != null:
			var mi := cur as MeshInstance3D
			for s_idx in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s_idx)
				if not (mat is StandardMaterial3D):
					continue
				var sm := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
				var mlow := sm.resource_name.to_lower()
				if "rooftin" in mlow:
					# Weathered dark-slate corrugated steel instead of flat beige slab
					sm.albedo_color = Color("#4d5357")
					if metal_alb != null:
						sm.albedo_texture = metal_alb
					if metal_nrm != null:
						sm.normal_enabled = true
						sm.normal_texture = metal_nrm
						sm.normal_scale = 1.8
					sm.metallic = 0.58
					sm.roughness = 0.62
					sm.uv1_scale = Vector3(3.5, 3.5, 1.0)
					mi.set_surface_override_material(s_idx, sm)
				elif "trussrust" in mlow or "rustiron" in mlow:
					sm.albedo_color = Color("#5d3c2c")
					sm.metallic = 0.62
					sm.roughness = 0.58
					mi.set_surface_override_material(s_idx, sm)
				elif "shedbrickdk" in mlow:
					sm.albedo_color = Color("#502c22")
					if rd_nrm != null:
						sm.normal_enabled = true
						sm.normal_texture = rd_nrm
						sm.normal_scale = 1.75
					sm.roughness = 0.94
					sm.uv1_scale = Vector3(2.8, 2.8, 1.0)
					mi.set_surface_override_material(s_idx, sm)
				elif "brick" in mlow or "rubble" in mlow:
					# Rich aged dark terracotta red-brick matching Rail Yard concept art
					sm.albedo_color = Color("#6c3a2d")
					if rd_nrm != null:
						sm.normal_enabled = true
						sm.normal_texture = rd_nrm
						sm.normal_scale = 1.7
					sm.roughness = 0.93
					sm.uv1_scale = Vector3(2.6, 2.6, 1.0)
					mi.set_surface_override_material(s_idx, sm)
				elif "wood" in mlow or "logbark" in mlow or "sawnplank" in mlow or "logend" in mlow:
					# Real 2K aged weathered wood planks PBR!
					if wood_alb != null and ("wood" in mlow or "sawnplank" in mlow):
						sm.albedo_texture = wood_alb
						sm.albedo_color = Color(0.92, 0.86, 0.80) if "woodmid" in mlow or "sawnplank" in mlow else Color(0.68, 0.62, 0.56)
						if wood_nrm != null:
							sm.normal_enabled = true
							sm.normal_texture = wood_nrm
							sm.normal_scale = 1.65
						if wood_rg != null:
							sm.roughness_texture = wood_rg
					else:
						if "wooddark" in mlow or "logbark" in mlow:
							sm.albedo_color = Color("#4d3826")
						elif "logend" in mlow:
							sm.albedo_color = Color("#8f6d4a")
						else:
							sm.albedo_color = Color("#6c5138")
						if mud_nrm != null:
							sm.normal_enabled = true
							sm.normal_texture = mud_nrm
							sm.normal_scale = 1.25
					sm.roughness = 0.90
					sm.metallic = 0.0
					sm.uv1_scale = Vector3(1.0, 1.0, 1.0)
					mi.set_surface_override_material(s_idx, sm)
				elif ("conc" in mlow or "sand" in mlow) and conc_alb != null:
					sm.albedo_texture = conc_alb
					sm.normal_enabled = (conc_nrm != null)
					sm.normal_texture = conc_nrm
					sm.normal_scale = 1.4
					sm.roughness_texture = conc_rg
					sm.roughness = 0.96
					sm.uv1_scale = Vector3(2.2, 2.2, 1.0)
					mi.set_surface_override_material(s_idx, sm)
		for ch in cur.get_children():
			stk.append(ch)


func _build_xxxxl_terrain_mesh(hw: float, hd: float, shader_mat: ShaderMaterial) -> void:
	var floor_body := StaticBody3D.new()
	floor_body.name = "Floor"
	floor_body.collision_layer = 1
	floor_body.collision_mask = 0
	_floor_root.add_child(floor_body)

	var col := CollisionShape3D.new()
	var bx := BoxShape3D.new()
	bx.size = Vector3(hw * 2.0 + 10.0, 1.0, hd * 2.0 + 10.0)
	col.shape = bx
	col.position = Vector3(0.0, -0.5, 0.0)
	floor_body.add_child(col)

	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(hw * 2.0 + 140.0, hd * 2.0 + 120.0)
	pm.subdivide_width = 76
	pm.subdivide_depth = 60
	var arrays := pm.get_mesh_arrays()
	var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for i in range(verts.size()):
		var v: Vector3 = verts[i]
		var ox := maxf(0.0, absf(v.x) - (hw + 2.0))
		var oz := maxf(0.0, absf(v.z) - (hd + 2.0))
		var od := sqrt(ox * ox + oz * oz)
		var hill := 0.0
		if od > 0.01:
			hill = clampf(od * 0.16, 0.0, 8.0) + sin(v.x * 0.11 + v.z * 0.09) * minf(od * 0.08, 2.2)
		verts[i] = Vector3(v.x, hill, v.z)
	arrays[Mesh.ARRAY_VERTEX] = verts
	var arr_m := ArrayMesh.new()
	arr_m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var st := SurfaceTool.new()
	st.create_from(arr_m, 0)
	st.generate_normals()
	st.generate_tangents()
	mi.mesh = st.commit()
	mi.material_override = shader_mat
	floor_body.add_child(mi)

	# Hard invisible outer boundary box matching exact XXXXL bounds
	var bbody := StaticBody3D.new()
	bbody.name = "XXXXLBounds"
	bbody.collision_layer = 1
	bbody.collision_mask = 0
	_floor_root.add_child(bbody)
	for bdef in [
		[Vector3(0.0, 2.0, -hd - 0.5), Vector3(hw * 2.0 + 4.0, 4.0, 1.0)],
		[Vector3(0.0, 2.0, hd + 0.5), Vector3(hw * 2.0 + 4.0, 4.0, 1.0)],
		[Vector3(-hw - 0.5, 2.0, 0.0), Vector3(1.0, 4.0, hd * 2.0 + 4.0)],
		[Vector3(hw + 0.5, 2.0, 0.0), Vector3(1.0, 4.0, hd * 2.0 + 4.0)],
	]:
		var cs := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = bdef[1]
		cs.shape = box
		cs.position = bdef[0]
		bbody.add_child(cs)


func _outer_hill_y(tx: float, tz: float, hw: float, hd: float) -> float:
	var ox := maxf(0.0, absf(tx) - (hw + 2.0))
	var oz := maxf(0.0, absf(tz) - (hd + 2.0))
	var od := sqrt(ox * ox + oz * oz)
	return clampf(od * 0.16, 0.0, 8.0) + sin(tx * 0.11 + tz * 0.09) * minf(od * 0.08, 2.2)


# ===========================================================================
# MAP 0: FOREST SAWMILL (XXXXL 80m x 60m — Concept Art #1)
# ===========================================================================

func _build_floor_forest_xxxxl() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;
uniform sampler2D tex_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_mud : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_mud_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 v_wp;
float h21(vec2 p){p=fract(p*vec2(127.1,311.7));p+=dot(p,p+34.23);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1,0)),u.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;mat2 r=mat2(vec2(0.8,-0.6),vec2(0.6,0.8));for(int i=0;i<4;i++){v+=a*vn(p);p=r*p*2.02;a*=0.5;}return v;}
float sds(vec2 p,vec2 a,vec2 b){vec2 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);return length(pa-ba*h);}
void vertex(){v_wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 wp=v_wp.xz;
	float n=fbm(wp*0.06), n2=fbm(wp*0.18+vec2(5.1,-3.7));
	float w=(n2-0.5)*2.4+(n-0.5)*1.8;
	vec3 g=texture(tex_grass,wp*0.13).rgb*mix(vec3(0.56,0.86,0.42),vec3(0.76,0.94,0.56),n);
	vec3 mraw=texture(tex_mud,wp*0.14).rgb;
	float ml=dot(mraw,vec3(0.299,0.587,0.114));
	vec3 mud=mix(vec3(ml),mraw,0.42)*vec3(0.88,0.80,0.68);
	// Organic curving logging dirt trails (no sterile crosshair/target pattern!)
	vec2 q = wp + vec2(sin(wp.y * 0.085) * 4.2, cos(wp.x * 0.075) * 3.4);
	float d_sw = sds(q, vec2(-38.0, 4.0), vec2(-18.0, 12.0));
	float d_mid_w = sds(q, vec2(-18.0, 12.0), vec2(-4.0, 1.0));
	float d_mid_e = sds(q, vec2(-4.0, 1.0), vec2(14.0, -4.0));
	float d_ne = sds(q, vec2(14.0, -4.0), vec2(36.0, -14.0));
	float d_nw = sds(q, vec2(-34.0, -12.0), vec2(-8.0, -4.0));
	float d_se = sds(q, vec2(6.0, 5.0), vec2(34.0, 15.0));
	float d_n_loop = sds(q, vec2(-16.0, -17.0), vec2(16.0, -19.0));
	float d_s_loop = sds(q, vec2(-18.0, 18.0), vec2(18.0, 16.0));
	float d_rd = min(min(min(d_sw, d_mid_w), min(d_mid_e, d_ne)), min(min(d_nw, d_se), min(d_n_loop, d_s_loop)));
	float road_m = 1.0 - smoothstep(1.9, 5.2, d_rd + w * 0.85);
	// Winding shallow creek carving SW & SE flanks with muddy dark olive banks
	vec2 qc = wp + vec2(sin(wp.y * 0.14) * 1.6, cos(wp.x * 0.11) * 1.4);
	float d_cr1 = sds(qc, vec2(-44.0, 19.0), vec2(-12.0, 8.5));
	float d_cr2 = sds(qc, vec2(12.0, -6.5), vec2(44.0, -19.0));
	float d_creek = min(d_cr1, d_cr2) + w * 0.65;
	float bank_m = 1.0 - smoothstep(2.4, 5.2, d_creek);
	float creek_m = 1.0 - smoothstep(1.4, 3.0, d_creek);
	float yard_m = (1.0 - smoothstep(6.5, 16.5, length(wp * vec2(0.78, 1.08)) + w * 1.6)) * 0.72;
	float patch_g = smoothstep(0.32, 0.72, n);
	vec3 g_rich = mix(g * vec3(0.72, 0.86, 0.62), g * vec3(0.95, 0.92, 0.76), patch_g);
	vec3 alb = mix(g_rich, mud, clamp(max(road_m * 0.85, yard_m), 0.0, 1.0));
	// Dark wet mud along creek edge + animated flowing shallow stream water w/ smooth shoreline foam & 4 PM sun glint!
	float flow = sin(wp.x * 0.92 - wp.y * 0.58 - TIME * 1.9) * 0.5 + cos(wp.x * 1.35 + wp.y * 0.85 - TIME * 1.4) * 0.5;
	float foam_edge = (1.0 - smoothstep(0.05, 0.42, abs(d_creek - 2.48))) * smoothstep(0.25, 0.85, n2) * 0.34;
	float depth_m = 1.0 - smoothstep(0.3, 2.3, d_creek);
	vec3 water_col = mix(vec3(0.14, 0.22, 0.19), vec3(0.06, 0.13, 0.14), depth_m) + vec3(0.03, 0.05, 0.05) * flow;
	alb = mix(alb, vec3(0.18, 0.15, 0.11), bank_m * 0.78);
	alb = mix(alb, water_col, creek_m * 0.94);
	alb = mix(alb, vec3(0.76, 0.84, 0.82), foam_edge);
	vec3 wnrm = normalize(vec3(flow * 0.10, sin(wp.y * 1.1 + TIME * 1.3) * 0.08, 1.0)) * 0.5 + 0.5;
	vec3 nrm = mix(texture(tex_grass_n, wp * 0.13).rgb, texture(tex_mud_n, wp * 0.14).rgb, road_m * 0.65);
	nrm = mix(nrm, wnrm, creek_m * 0.92);
	ALBEDO = alb * mix(0.84, 1.08, n);
	NORMAL_MAP = nrm; NORMAL_MAP_DEPTH = 1.5;
	ROUGHNESS = mix(0.92, 0.64, max(road_m * 0.65, bank_m * 0.5));
	ROUGHNESS = mix(ROUGHNESS, 0.11, creek_m * 0.90);
	SPECULAR = mix(0.22, 0.82, creek_m);
	METALLIC = 0.0;
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.set_shader_parameter("tex_grass", load(PH_TEX_BASE + "grass_path_2_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_grass_n", load(PH_TEX_BASE + "grass_path_2_normal.png") as Texture2D)
	sm.set_shader_parameter("tex_mud", load(PH_TEX_BASE + "muddy_tracks_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_mud_n", load(PH_TEX_BASE + "muddy_tracks_normal.png") as Texture2D)
	_build_xxxxl_terrain_mesh(arena_half_w, arena_half_d, sm)


func _build_forest_sawmill_xxxxl() -> void:
	# Objective & pickup pads
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.0), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.0)]
	supply_pad_positions = [Vector3(-18.0, 0.0, 0.0), Vector3(18.0, 0.0, 0.0)]
	for sp in supply_pad_positions:
		_place("supply_drop_pad", sp, 0.0, Vector3.ONE, false, 1.0, true)

	# Centerpiece Sawmill Compound (Concept Art #1!)
	_place_ww("ww_wood_house", Vector3(-3.6, 0.0, -5.8), 18.0, Vector3(5.8, 4.2, 5.2), false, 1.0, false, 1.18)
	_place_ww("ww_wood_house", Vector3(5.2, 0.0, 6.2), -12.0, Vector3(5.6, 4.2, 5.0), false, 1.0, false, 1.02)
	_place_ww("ww_brick_ruin", Vector3(11.8, 0.0, -4.4), -18.0, Vector3(6.8, 3.6, 5.4))
	# Lumber stacks clustered naturally around the sawmill yard!
	for ls in [
		[Vector3(-7.6, 0.0, -1.8), 22.0], [Vector3(2.2, 0.0, -9.2), -16.0],
		[Vector3(-2.6, 0.0, 4.8), 78.0], [Vector3(8.6, 0.0, 1.6), 12.0],
		[Vector3(-10.8, 0.0, -7.2), -34.0], [Vector3(10.2, 0.0, 9.4), 28.0],
	]:
		_place_lm("lumber_stack_pile", ls[0], float(ls[1]), Vector3(3.2, 1.05, 1.5))

	# Wooden Tank Bridges spanning the West & East shallow creeks!
	_place_lm("wooden_bridge_span", Vector3(-22.5, 0.0, 11.2), 18.0, Vector3.ONE, true, 1.18)
	_place_lm("wooden_bridge_span", Vector3(21.5, 0.0, -10.2), -16.0, Vector3.ONE, true, 1.18)

	# Concrete Pillbox Bunkers guarding North / South / West approaches
	_place("bunker_small", Vector3(0.0, 0.0, -15.6), 0.0, Vector3(3.0, 1.9, 3.0))
	_place("bunker_small", Vector3(-11.4, 0.0, 14.8), 160.0, Vector3(3.0, 1.9, 3.0))
	_place("bunker_small", Vector3(-24.8, 0.0, -5.8), 96.0, Vector3(3.0, 1.9, 3.0))

	# Team base camps (Red West, Blue East, Purple North, Yellow South!)
	_place_ext("tent_military", Vector3(-31.0, 0.0, -11.4), 24.0, Vector3(4.8, 1.92, 4.4))
	_place_ext("tent_military", Vector3(31.2, 0.0, 11.2), -155.0, Vector3(4.8, 1.92, 4.4))
	_place_hr("wooden_guard_tower", Vector3(24.5, 0.0, -21.5), -28.0, Vector3(2.8, 5.2, 2.8), false, 0.95)
	_place_hr("wooden_guard_tower", Vector3(-28.5, 0.0, 20.5), 145.0, Vector3(2.8, 5.2, 2.8), false, 0.90)
	_place_ww("ww_t34_wreck", Vector3(-13.8, 0.0, -11.6), 34.0, Vector3(4.2, 1.05, 1.65))
	_place_ww("ww_car_wreck", Vector3(17.6, 0.0, 12.2), -42.0, Vector3(3.3, 1.05, 1.75))
	_place_ext("crates_and_barrels", Vector3(-16.2, 0.0, 3.8), 14.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ext("ph_barrel_stove", Vector3(-26.2, 0.0, -8.8), 0.0, Vector3(0.62, 0.86, 0.62), true, 20.0)
	_add_warm_lamp_pool(Vector3(-26.2, 0.65, -8.8), Color("#ff7a22"), 1.25, 8.0, false)

	# Curved sandbag & Czech hedgehog trench nests
	for sb in [
		[Vector3(-19.2, 0.0, -8.2), 68.0], [Vector3(19.0, 0.0, 8.2), -112.0],
		[Vector3(-5.2, 0.0, 12.4), -18.0], [Vector3(6.4, 0.0, -13.2), 16.0],
		[Vector3(-14.6, 0.0, -1.2), 86.0], [Vector3(14.6, 0.0, 2.2), -82.0],
	]:
		_place("sandbag_barricade", sb[0], float(sb[1]), Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	for hz in [Vector3(-26.5, 0.0, 13.8), Vector3(-20.2, 0.0, 15.2), Vector3(24.8, 0.0, -14.2), Vector3(17.8, 0.0, -15.4)]:
		_place("czech_hedgehog", hz, 24.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)

	# Dense lush evergreen conifer forest (Poly Haven Pine, Fir & Saplings!) + shrubs & mossy rocks
	var rng := RandomNumberGenerator.new()
	rng.seed = 20261
	for i in range(96):
		var a := float(i) * (TAU / 96.0) + rng.randf_range(-0.08, 0.08)
		var rd := rng.randf_range(0.0, 1.0)
		var tx := cos(a) * lerpf(arena_half_w - 2.0, arena_half_w + 18.0, rd)
		var tz := sin(a) * lerpf(arena_half_d - 1.0, arena_half_d + 14.0, rd)
		# Keep spawn zones & south camera view lane clear
		if absf(tx) < 33.0 and absf(tz) < 22.0:
			continue
		if tz > arena_half_d + 0.5 and absf(tx) < 28.0:
			continue
		var ty := _outer_hill_y(tx, tz, arena_half_w, arena_half_d) - 0.25
		var pick_t: String = "ph_fir_tree"
		var sc_t: float = rng.randf_range(0.95, 1.45)
		var roll: int = i % 10
		if roll < 4:
			pick_t = "ph_fir_tree"
			sc_t = rng.randf_range(0.90, 1.38)
		elif roll < 7:
			pick_t = "ph_pine_tree"
			sc_t = rng.randf_range(0.85, 1.28)
		elif roll < 9:
			pick_t = "ph_fir_sapling"
			sc_t = rng.randf_range(0.95, 1.40)
		else:
			pick_t = "ph_tree_small"
			sc_t = rng.randf_range(1.45, 2.05)
		_place_ww(pick_t, Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, sc_t)
	for sh_i in range(28):
		var sa := rng.randf_range(0.0, TAU)
		var sx := cos(sa) * rng.randf_range(16.0, 36.0)
		var sz := sin(sa) * rng.randf_range(12.0, 26.0)
		_place_ww("ph_shrub_02" if (sh_i % 2 == 0) else "ph_shrub_04", Vector3(sx, 0.0, sz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(1.1, 1.85))
	for r in [
		[Vector3(-19.6, 0.0, -18.2), 24.0, 1.45], [Vector3(16.8, 0.0, -17.4), -36.0, 1.4],
		[Vector3(-18.8, 0.0, 19.6), 72.0, 1.4], [Vector3(19.4, 0.0, 18.8), -18.0, 1.5],
		[Vector3(-31.2, 0.0, 18.4), 48.0, 1.65], [Vector3(31.8, 0.0, -18.2), -62.0, 1.55],
	]:
		_place_ww("ph_moss_rock_b", r[0], float(r[1]), Vector3(2.1, 1.2, 1.2), false, 1.0, false, float(r[2]))
	for _i in range(64):
		var gx := rng.randf_range(-arena_half_w + 3.0, arena_half_w - 3.0)
		var gz := rng.randf_range(-arena_half_d + 3.0, arena_half_d - 3.0)
		if absf(gz) < 3.5 or absf(gx) < 3.5:
			continue
		_place_ww("ph_grass_clump", Vector3(gx, 0.0, gz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(1.2, 2.2))


# ===========================================================================
# MAP 1: OUTPOST BASTION (XXXXL 84m x 64m — Concept Art #2!)
# ===========================================================================

func _build_floor_outpost_xxxxl() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;
uniform sampler2D tex_dirt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_dirt_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_conc : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 v_wp;
float h21(vec2 p){p=fract(p*vec2(127.1,311.7));p+=dot(p,p+34.23);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1,0)),u.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;mat2 r=mat2(vec2(0.8,-0.6),vec2(0.6,0.8));for(int i=0;i<4;i++){v+=a*vn(p);p=r*p*2.02;a*=0.5;}return v;}
void vertex(){v_wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 wp=v_wp.xz;
	float n=fbm(wp*0.055), n2=fbm(wp*0.16+vec2(4.2,-7.3));
	float w=(n2-0.5)*2.0;
	// Warm arid sandstone-desert earth matching Outpost Bastion concept art (dual-scale anti-tiling!)
	vec3 base_a=texture(tex_dirt,wp*0.062).rgb;
	vec3 base_b=texture(tex_dirt,wp*0.145+vec2(0.37,0.61)).rgb;
	vec3 base=mix(base_a,base_b,smoothstep(0.28,0.72,n2))*vec3(1.08,1.02,0.92);
	vec3 rock=texture(tex_rock,wp*0.16).rgb*vec3(1.12,0.98,0.80);
	vec3 conc=texture(tex_conc,wp*0.12).rgb*vec3(1.06,1.00,0.90);
	// Concentric ring roads + 4 radial spokes meeting the central bastion (high readability!)
	float r_len=length(wp*vec2(0.84,1.06));
	float ring1=1.0-smoothstep(1.9,4.5,abs(r_len-12.5)+w*0.55);
	float ring2=1.0-smoothstep(2.2,5.0,abs(r_len-24.5)+w*0.65);
	float spoke=1.0-smoothstep(1.9,4.3,min(abs(wp.x),abs(wp.y))+w*0.45);
	float road_m=clamp(max(max(ring1,ring2),spoke*step(r_len,31.0)),0.0,1.0);
	float rut=smoothstep(0.42,0.58,sin(r_len*2.1))*ring2*0.35;
	float depot_pad=(1.0-smoothstep(6.5,12.0,length(wp-vec2(24.0,-15.0))+w*0.6))*0.82;
	vec3 alb=mix(base,rock,smoothstep(0.35,0.75,n)*0.48);
	// Clear worn dark-tan packed tracks so lanes read immediately on XXXL projector!
	alb=mix(alb,base*vec3(0.56,0.50,0.42),road_m*0.78+rut*0.25);
	alb=mix(alb,conc*vec3(0.86,0.82,0.76),depot_pad);
	ALBEDO=alb*mix(0.86,1.08,n);
	NORMAL_MAP=texture(tex_dirt_n,wp*0.11).rgb;
	NORMAL_MAP_DEPTH=1.55;
	ROUGHNESS=mix(0.92,0.68,road_m*0.58);
	SPECULAR=0.28;
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	var desert_alb: String = HR_TEX_BASE + "desert_sand_arid_dirt_albedo.png"
	var desert_nrm: String = HR_TEX_BASE + "desert_sand_arid_dirt_normal.png"
	sm.set_shader_parameter("tex_dirt", load(desert_alb if ResourceLoader.exists(desert_alb) else PH_TEX_BASE + "forest_ground_04_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_dirt_n", load(desert_nrm if ResourceLoader.exists(desert_nrm) else PH_TEX_BASE + "forest_ground_04_normal.png") as Texture2D)
	sm.set_shader_parameter("tex_rock", load(PH_TEX_BASE + "rocks_ground_02_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_conc", load(PH_TEX_BASE + "concrete_floor_worn_02_albedo.jpg") as Texture2D)
	_build_xxxxl_terrain_mesh(arena_half_w, arena_half_d, sm)


func _build_outpost_bastion_xxxxl() -> void:
	_place("repair_bay_pad", Vector3(0.0, 0.0, 10.6), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 10.6)]
	supply_pad_positions = [Vector3(-19.0, 0.0, 0.0), Vector3(19.0, 0.0, 0.0)]
	for sp in supply_pad_positions:
		_place("supply_drop_pad", sp, 0.0, Vector3.ONE, false, 1.0, true)

	# ICONIC CENTERPIECE: Octagonal concrete command bunker + tall steel comms tower!
	_place_lm("outpost_central_bastion", Vector3(0.0, 0.0, 0.0), 0.0, Vector3(9.4, 3.3, 9.4), false, 1.15)
	for i in range(8):
		var a := float(i) * (TAU / 8.0)
		if i % 2 == 0:
			_place("sandbag_barricade", Vector3(cos(a) * 8.2, 0.0, sin(a) * 8.2), rad_to_deg(-a) + 90.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
		else:
			_place("wall_concrete_straight", Vector3(cos(a) * 8.6, 0.0, sin(a) * 8.6), rad_to_deg(-a) + 90.0, Vector3(2.0, 1.0, 0.5), true, 20.0, false, true, true)

	# Fortified perimeter blast walls (exact symmetric sealed corners!) + 4 corner watchtowers!
	for i in range(28):
		var wx := -40.5 + float(i) * 3.0
		_place("perimeter_blast_wall", Vector3(wx, 0.0, -arena_half_d), 0.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(wx, 0.0, arena_half_d), 180.0, Vector3(3.0, 2.0, 0.9))
	for i in range(21):
		var wz := -30.0 + float(i) * 3.0
		_place("perimeter_blast_wall", Vector3(-arena_half_w, 0.0, wz), 90.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(arena_half_w, 0.0, wz), -90.0, Vector3(3.0, 2.0, 0.9))
	for cp in [
		Vector3(-arena_half_w, 0.0, -arena_half_d),
		Vector3(arena_half_w, 0.0, -arena_half_d),
		Vector3(-arena_half_w, 0.0, arena_half_d),
		Vector3(arena_half_w, 0.0, arena_half_d),
	]:
		_place("pillar_structural", cp, 0.0, Vector3(2.6, 3.2, 2.6), false, 1.0, false, false, false)
	for wt in [
		Vector3(-arena_half_w + 3.0, 0.0, -arena_half_d + 3.0),
		Vector3(arena_half_w - 3.0, 0.0, -arena_half_d + 3.0),
		Vector3(-arena_half_w + 3.0, 0.0, arena_half_d - 3.0),
		Vector3(arena_half_w - 3.0, 0.0, arena_half_d - 3.0),
	]:
		_place("watchtower_base", wt, 0.0, Vector3(2.0, 2.8, 2.0))

	# NE Motor Pool Depot (hangar + fuel silos, straight from Concept Art #2!)
	_place_ext("military_hq_building", Vector3(25.5, 0.0, -18.5), 18.0, Vector3(4.5, 3.35, 8.6), false, 1.0, false, 1.15)
	_place("fuel_storage_tank", Vector3(33.0, 0.0, -13.0), 82.0, Vector3(3.0, 1.6, 1.5))
	_place("fuel_storage_tank", Vector3(35.8, 0.0, -13.5), 82.0, Vector3(3.0, 1.6, 1.5))
	_place_ext("army_base_outpost", Vector3(-25.5, 0.0, -18.0), -18.0, Vector3(4.8, 3.21, 5.1), false, 1.0, false, 1.45)

	# 4 Symmetric Container Staging Pockets (NW / NE / SW / SE) framing radial lanes!
	for p in [
		[Vector3(-18.5, 0.0, -13.5), 24.0], [Vector3(16.5, 0.0, -10.5), -22.0],
		[Vector3(-18.5, 0.0, 13.5), -24.0], [Vector3(18.5, 0.0, 13.5), 24.0],
	]:
		var pos: Vector3 = p[0]
		var ang: float = float(p[1])
		_place("shipping_container", pos, ang, Vector3(3.0, 1.5, 1.5))
		_place("shipping_container_open", pos + Vector3(2.6, 0.0, 2.2), ang + 12.0, Vector3(3.0, 1.5, 1.5))
		_place("sandbag_barricade", pos + Vector3(-2.4, 0.0, 2.0), ang + 70.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
		_place_ext("ph_barrel_rust", pos + Vector3(3.8, 0.0, -1.8), 0.0, Vector3(0.65, 0.93, 0.65), true, 20.0)

	# Field wrecks, fortified flank bunkers, trenches & outer desert dressing!
	_place_ww("ww_t34_wreck", Vector3(24.5, 0.0, 8.5), -48.0, Vector3(4.2, 1.05, 1.65))
	_place_ww("ww_t34_wreck", Vector3(-11.5, 0.0, -21.5), 112.0, Vector3(4.2, 1.05, 1.65))
	_place_ww("ww_car_wreck", Vector3(-26.0, 0.0, 10.5), 32.0, Vector3(3.3, 1.05, 1.75))
	_place_ext("tent_military", Vector3(-29.5, 0.0, 20.5), 140.0, Vector3(4.8, 1.92, 4.4))
	_place_ext("tent_military", Vector3(2.0, 0.0, -24.5), 6.0, Vector3(4.8, 1.92, 4.4))
	_place_ext("crates_and_barrels", Vector3(26.5, 0.0, 19.5), -26.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ext("crates_and_barrels", Vector3(-31.0, 0.0, -4.5), 14.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place("bunker_small", Vector3(-30.0, 0.0, 4.5), 88.0, Vector3(3.0, 1.9, 3.0))
	_place("bunker_small", Vector3(31.5, 0.0, -2.5), -92.0, Vector3(3.0, 1.9, 3.0))
	_place("shipping_container", Vector3(-1.5, 0.0, 22.5), 8.0, Vector3(3.0, 1.5, 1.5))
	_place("jersey_barrier", Vector3(-11.5, 0.0, 2.5), 82.0, Vector3(1.5, 0.85, 0.55), true, 20.0)
	_place("jersey_barrier", Vector3(11.5, 0.0, -2.5), -98.0, Vector3(1.5, 0.85, 0.55), true, 20.0)
	for hz in [
		Vector3(-12.5, 0.0, 15.5), Vector3(12.5, 0.0, 15.5),
		Vector3(-12.5, 0.0, -15.5), Vector3(12.5, 0.0, -15.5),
		Vector3(-33.0, 0.0, 15.5), Vector3(33.5, 0.0, 15.5),
	]:
		_place("czech_hedgehog", hz, 22.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)
	for sb in [
		[Vector3(-3.5, 0.0, -18.5), 12.0], [Vector3(4.5, 0.0, 18.5), -14.0],
		[Vector3(29.5, 0.0, 4.5), -84.0], [Vector3(-29.5, 0.0, -11.5), 76.0],
	]:
		_place("sandbag_barricade", sb[0], float(sb[1]), Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place_ext("ph_flood_lights", Vector3(-12.0, 0.0, -24.0), -20.0, Vector3(1.2, 2.34, 1.2))
	_place_ext("ph_flood_lights", Vector3(12.0, 0.0, 24.0), 160.0, Vector3(1.2, 2.34, 1.2))
	_add_warm_lamp_pool(Vector3(0.0, 11.0, 0.0), Color("#ffdfa8"), 2.4, 24.0, false)
	for hz_p in [
		[Vector3(-12.5, 0.0, 10.5), 140.0], [Vector3(12.5, 0.0, 10.5), 220.0],
		[Vector3(-12.5, 0.0, -10.5), 50.0], [Vector3(12.5, 0.0, -10.5), -50.0],
	]:
		_place_hr("hesco_barriers", hz_p[0], float(hz_p[1]), Vector3(3.2, 1.45, 3.2), false, 1.0)
	for rk in [
		[Vector3(-48.0, 2.0, -24.0), 18.0, 2.4], [Vector3(48.0, 2.0, -22.0), -44.0, 2.6],
		[Vector3(-47.0, 2.0, 22.0), 66.0, 2.3], [Vector3(48.0, 2.0, 24.0), -28.0, 2.5],
		[Vector3(-22.0, 0.0, 26.5), 14.0, 1.4], [Vector3(22.0, 0.0, -26.5), -32.0, 1.5],
	]:
		var drk := _place_ww("ph_moss_rock_b", rk[0], float(rk[1]), Vector3.ONE, false, 1.0, true, float(rk[2]))
		_tint_desert_rock(drk)


# ===========================================================================
# MAP 2: RAIL YARD (XXXXL 84m x 64m — Concept Art #3!)
# ===========================================================================

func _build_floor_railyard_xxxxl() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;
uniform sampler2D tex_conc : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_conc_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_mud : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 v_wp;
float h21(vec2 p){p=fract(p*vec2(127.1,311.7));p+=dot(p,p+34.23);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1,0)),u.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;mat2 r=mat2(vec2(0.8,-0.6),vec2(0.6,0.8));for(int i=0;i<4;i++){v+=a*vn(p);p=r*p*2.02;a*=0.5;}return v;}
void vertex(){v_wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 wp=v_wp.xz;
	float n=fbm(wp*0.065), n2=fbm(wp*0.18+vec2(8.3,-2.4));
	float w=(n2-0.5)*1.8;
	vec3 conc=texture(tex_conc,wp*0.14).rgb*vec3(0.90,0.88,0.84);
	vec3 rock=texture(tex_rock,wp*0.19).rgb*vec3(0.84,0.80,0.74);
	vec3 mud=texture(tex_mud,wp*0.14).rgb*vec3(0.76,0.74,0.70);
	// Rotated parallel railway corridors flanking the central ruined brick locomotive shed!
	float a=0.50; // ~29 deg diagonal matching ang = -29 deg
	vec2 rp=vec2(wp.x*cos(a)-wp.y*sin(a),wp.x*sin(a)+wp.y*cos(a));
	float track_n=1.0-smoothstep(1.9,3.8,abs(rp.y+13.2)+w*0.35);
	float track_s=1.0-smoothstep(1.9,3.8,abs(rp.y-13.2)+w*0.35);
	float track_c=1.0-smoothstep(1.7,3.4,abs(rp.y)+w*0.35);
	float bal=clamp(max(max(track_n,track_s),track_c*0.65),0.0,1.0);
	float damp=smoothstep(0.62,0.86,fbm(wp*0.15+vec2(-4.0,9.0)));
	vec3 alb=mix(mud,conc,smoothstep(0.30,0.72,n)*0.75);
	alb=mix(alb,rock,bal*0.88);
	alb*=mix(1.0,0.74,damp*0.6);
	ALBEDO=alb;
	NORMAL_MAP=texture(tex_conc_n,wp*0.14).rgb;
	NORMAL_MAP_DEPTH=1.45;
	ROUGHNESS=clamp(mix(0.88,0.34,damp*0.65),0.32,0.96);
	SPECULAR=mix(0.28,0.68,damp);
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	var bal_alb: String = HR_TEX_BASE + "railway_gravel_ballast_albedo.png"
	sm.set_shader_parameter("tex_conc", load(PH_TEX_BASE + "dirty_concrete_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_conc_n", load(PH_TEX_BASE + "dirty_concrete_normal.png") as Texture2D)
	sm.set_shader_parameter("tex_rock", load(bal_alb if ResourceLoader.exists(bal_alb) else PH_TEX_BASE + "rocks_ground_02_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_mud", load(PH_TEX_BASE + "muddy_tracks_albedo.jpg") as Texture2D)
	_build_xxxxl_terrain_mesh(arena_half_w, arena_half_d, sm)


func _build_rail_yard_xxxxl() -> void:
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.0), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.0)]
	supply_pad_positions = [Vector3(-19.5, 0.0, 0.0), Vector3(19.5, 0.0, 0.0)]
	for sp in supply_pad_positions:
		_place("supply_drop_pad", sp, 0.0, Vector3.ONE, false, 1.0, true)

	# Perimeter blast walls framing the industrial yard (exact symmetric sealed corners!)
	for i in range(28):
		var wx := -40.5 + float(i) * 3.0
		_place("perimeter_blast_wall", Vector3(wx, 0.0, -arena_half_d), 0.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(wx, 0.0, arena_half_d), 180.0, Vector3(3.0, 2.0, 0.9))
	for i in range(21):
		var wz := -30.0 + float(i) * 3.0
		_place("perimeter_blast_wall", Vector3(-arena_half_w, 0.0, wz), 90.0, Vector3(3.0, 2.0, 0.9))
		_place("perimeter_blast_wall", Vector3(arena_half_w, 0.0, wz), -90.0, Vector3(3.0, 2.0, 0.9))
	for cp in [
		Vector3(-arena_half_w, 0.0, -arena_half_d),
		Vector3(arena_half_w, 0.0, -arena_half_d),
		Vector3(-arena_half_w, 0.0, arena_half_d),
		Vector3(arena_half_w, 0.0, arena_half_d),
	]:
		_place("pillar_structural", cp, 0.0, Vector3(2.6, 3.2, 2.6), false, 1.0, false, false, false)

	# ICONIC CENTERPIECE: Upgraded 2K PBR Brick Locomotive Shed (PARALLEL to +29 deg tracks, open drive-through bays!)
	var shed_cols: Array[Dictionary] = [
		{"size": Vector3(15.6, 4.2, 0.65), "offset": Vector3(0.0, 2.1, -4.85)},
		{"size": Vector3(15.6, 4.2, 0.65), "offset": Vector3(0.0, 2.1, 4.85)},
	]
	_place_hr("locomotive_shed_upgraded", Vector3(0.0, 0.0, 0.0), 29.0, Vector3.ONE, false, 1.15, shed_cols)
	# Organic brick rubble & anthracite coal debris piles tucked right against the blown-out south wall!
	_place_hr("railyard_debris_piles", Vector3(1.5, 0.0, 6.9), 29.0, Vector3(6.8, 0.9, 2.8), false, 0.95)

	# Parallel diagonal rail tracks + boxcars, tankers & open gondolas (clear of shed walls!)
	var ang := deg_to_rad(-29.0)
	var dir_v := Vector3(cos(ang), 0.0, sin(ang))
	var perp_v := Vector3(-sin(ang), 0.0, cos(ang))
	for lane_off in [-13.2, 13.2]:
		for i in range(-9, 10):
			var p := dir_v * (float(i) * 4.0) + perp_v * float(lane_off)
			if absf(p.x) < arena_half_w - 1.5 and absf(p.z) < arena_half_d - 1.5:
				_place_ry("rail_track_segment", p, 29.0, Vector3.ONE, true)

	# Train cars parked cleanly along North & South lanes with wide crossing breaches!
	_place_ext("train_boxcar_mit", dir_v * -15.5 + perp_v * -13.2, 29.0, Vector3(7.8, 2.4, 1.5))
	_place_ext("train_tanker_wagon", dir_v * 14.5 + perp_v * -13.2, 29.0, Vector3(7.2, 1.85, 1.4))
	_place_ry("rail_gondola_open", dir_v * -1.8 + perp_v * -13.2, 29.0, Vector3(4.6, 1.5, 1.9))
	_place_hr("rusted_locomotive_wreck", dir_v * -20.0 + perp_v * 13.2, 119.0, Vector3(3.4, 3.8, 10.6), false, 0.95)
	_place_ext("train_tanker_wagon", dir_v * -5.5 + perp_v * 13.2, 29.0, Vector3(7.2, 1.85, 1.4))
	_place_ext("train_boxcar_mit", dir_v * 15.0 + perp_v * 13.2, 29.0, Vector3(7.8, 2.4, 1.5))
	_place_ry("rail_boxcar_wreck", dir_v * 2.5 + perp_v * 13.2, 29.0, Vector3(5.0, 2.15, 1.95))

	# Industrial skyline silos, water tower, brick ruins, containers & tactical cover
	_place_hr("industrial_water_tower", Vector3(-31.5, 0.0, -21.0), 18.0, Vector3(4.4, 10.0, 4.4), false, 0.88)
	_place("fuel_storage_tank", Vector3(-24.0, 0.0, -22.0), 0.0, Vector3(3.0, 1.6, 1.5))
	_place("fuel_storage_tank", Vector3(-24.0, 0.0, -19.2), 0.0, Vector3(3.0, 1.6, 1.5))
	_place("shipping_container", Vector3(-13.0, 0.0, -24.5), 0.0, Vector3(3.0, 1.5, 1.5))
	_place("shipping_container_open", Vector3(18.0, 0.0, 25.0), 180.0, Vector3(3.0, 1.5, 1.5))
	_place("shipping_container", Vector3(-30.0, 0.0, 12.0), 29.0, Vector3(3.0, 1.5, 1.5))
	_place("shipping_container", Vector3(31.0, 0.0, -10.5), 29.0, Vector3(3.0, 1.5, 1.5))
	_place_ww("ww_brick_ruin", Vector3(25.0, 0.0, -20.5), -18.0, Vector3(6.8, 3.6, 5.4))
	_place_ww("ww_ruin_corner", Vector3(-26.5, 0.0, 19.5), 14.0, Vector3(6.4, 5.2, 5.6))
	_place_ww("ww_ruin_wide", Vector3(27.5, 0.0, 18.5), -16.0, Vector3(6.8, 6.4, 4.8))
	_place_ext("crates_and_barrels", Vector3(-18.5, 0.0, 3.8), 22.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ext("crates_and_barrels", Vector3(19.0, 0.0, -4.2), -26.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ext("crates_and_barrels", Vector3(-2.5, 0.0, 22.5), 10.0, Vector3(2.2, 1.07, 4.2), true, 20.0)
	_place_ww("ww_car_wreck", Vector3(-12.5, 0.0, -20.5), 16.0, Vector3(3.3, 1.05, 1.75))
	_place_ww("ww_bus_wreck", Vector3(11.5, 0.0, 21.5), -24.0, Vector3(6.8, 1.8, 2.0))
	_place("shipping_container", Vector3(-28.0, 0.0, 1.0), 29.0, Vector3(3.0, 1.5, 1.5))
	_place("shipping_container_open", Vector3(27.5, 0.0, 2.2), 29.0, Vector3(3.0, 1.5, 1.5))
	_place("watchtower_base", Vector3(-36.0, 0.0, -26.0), 0.0, Vector3(2.0, 2.8, 2.0))
	_place("watchtower_base", Vector3(36.0, 0.0, 26.0), 0.0, Vector3(2.0, 2.8, 2.0))
	for b in [
		[Vector3(-12.5, 0.0, -2.5), 62.0], [Vector3(12.5, 0.0, 2.5), -118.0],
		[Vector3(-18.5, 0.0, -10.5), 29.0], [Vector3(18.5, 0.0, 10.5), -151.0],
	]:
		_place_ext("ph_concrete_barrier_a", b[0], float(b[1]), Vector3(1.55, 0.83, 0.64), true, 20.0)
	for sb in [Vector3(-14.5, 0.0, 5.2), Vector3(14.5, 0.0, -5.2), Vector3(-6.0, 0.0, 17.5), Vector3(6.0, 0.0, -17.5)]:
		_place("sandbag_barricade", sb, 29.0, Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	_place_ext("ph_flood_lights", Vector3(-16.0, 0.0, -16.0), -35.0, Vector3(1.2, 2.34, 1.2))
	_place_ext("ph_flood_lights", Vector3(16.0, 0.0, 16.0), 145.0, Vector3(1.2, 2.34, 1.2))
	_add_warm_lamp_pool(Vector3(0.0, 8.5, 0.0), Color("#ffdfa8"), 2.4, 22.0, false)


# ===========================================================================
# BIOME PACK HELPERS (2K Poly Haven Swamp/Snow Assets + Custom Cabins!)
# ===========================================================================

func _apply_biome_atmosphere(sun_col: Color, sun_e: float, fog_col: Color, fog_d: float, rim_col: Color, rim_e: float) -> void:
	var sun := get_node_or_null("SunLight") as DirectionalLight3D
	if sun != null:
		sun.light_color = sun_col
		sun.light_energy = sun_e
	var rim := get_node_or_null("RimFill") as DirectionalLight3D
	if rim != null:
		rim.light_color = rim_col
		rim.light_energy = rim_e
	if _world_env != null and _world_env.environment != null:
		_world_env.environment.fog_light_color = fog_col
		_world_env.environment.fog_density = fog_d


func _place_biome(
	biome_id: String,
	pos: Vector3,
	yaw_deg: float = 0.0,
	size: Vector3 = Vector3(2.0, 2.0, 2.0),
	floor_pad: bool = false,
	scale_mul: float = 1.0,
	frost_tint: bool = false
) -> DestructibleProp:
	var p := DestructibleProp.new()
	p.prop_id = biome_id
	p.intact_glb = BIOME_BASE + biome_id + ".glb"
	p.is_destructible = false
	p.skip_realism_override = true
	p.is_floor_pad = floor_pad
	p.collider_size = size
	p.collider_offset = Vector3(0.0, size.y * 0.5, 0.0)
	p.position = pos
	p.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	p.scale = Vector3.ONE * scale_mul
	_props_root.add_child(p)
	if frost_tint:
		call_deferred("_tint_alpine_rock", p)
	return p


func _tint_alpine_rock(root: Node) -> void:
	if root == null or not is_instance_valid(root):
		return
	var stk: Array[Node] = [root]
	while stk.size() > 0:
		var cur: Node = stk.pop_back()
		if cur is MeshInstance3D and (cur as MeshInstance3D).mesh != null:
			var mi := cur as MeshInstance3D
			for s_idx in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s_idx)
				if mat is StandardMaterial3D:
					var sm := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
					sm.albedo_color = Color("#9fb0c2")
					sm.roughness = 0.72
					sm.metallic = 0.05
					mi.set_surface_override_material(s_idx, sm)
		for ch in cur.get_children():
			stk.append(ch)


# ===========================================================================
# MAP 4: BAYOU SWAMP (XXXXL 84m x 64m — Broad Water + Stilt Cabins + 2K Trees!)
# ===========================================================================

func _build_floor_bayou_swamp() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;
uniform sampler2D tex_mud : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_mud_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_leaves : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 v_wp;
float h21(vec2 p){p=fract(p*vec2(127.1,311.7));p+=dot(p,p+34.23);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1,0)),u.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;mat2 r=mat2(vec2(0.8,-0.6),vec2(0.6,0.8));for(int i=0;i<4;i++){v+=a*vn(p);p=r*p*2.02;a*=0.5;}return v;}
float sds(vec2 p,vec2 a,vec2 b){vec2 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);return length(pa-ba*h);}
void vertex(){v_wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 wp=v_wp.xz;
	float n=fbm(wp*0.065), n2=fbm(wp*0.18+vec2(3.4,-6.1));
	vec3 mud=texture(tex_mud,wp*0.14).rgb*vec3(0.72,0.68,0.52);
	vec3 leaves=texture(tex_leaves,wp*0.16).rgb*vec3(0.76,0.80,0.52);
	vec3 moss=texture(tex_grass,wp*0.12).rgb*vec3(0.46,0.68,0.34);
	vec3 bank_base=mix(mix(mud,leaves,smoothstep(0.32,0.72,n)),moss,smoothstep(0.42,0.82,n2)*0.72);
	// Winding Bayou lagoon + twin channels intersecting across the arena!
	vec2 qb=wp+vec2(sin(wp.y*0.11)*2.4,cos(wp.x*0.09)*2.1);
	float d_lag=length(qb)-10.6;
	float d_c1=sds(qb,vec2(-44.0,22.0),vec2(44.0,-22.0))-3.4;
	float d_c2=sds(qb,vec2(-36.0,-20.0),vec2(36.0,20.0))-2.6;
	float d_water=min(d_lag,min(d_c1,d_c2))+(n2-0.5)*1.4;
	// Keep central repair island raised & mossy!
	float d_island=5.2-length(wp);
	d_water=max(d_water,d_island);
	float bank_m=1.0-smoothstep(-0.3,2.6,d_water);
	float water_m=1.0-smoothstep(-0.6,0.8,d_water);
	float flow=sin(wp.x*0.85+wp.y*0.52-TIME*1.4)*0.5+cos(wp.x*1.12-wp.y*0.74-TIME*1.0)*0.5;
	float algae=smoothstep(0.58,0.86,fbm(wp*0.32+vec2(TIME*0.01,0.0)))*(1.0-smoothstep(-2.4,0.2,d_water));
	float foam=(1.0-smoothstep(0.04,0.45,abs(d_water)))*smoothstep(0.3,0.85,n2)*0.32;
	vec3 wcol=mix(vec3(0.09,0.16,0.10),vec3(0.04,0.09,0.06),1.0-smoothstep(-3.2,0.0,d_water))+vec3(0.025,0.045,0.025)*flow;
	wcol=mix(wcol,vec3(0.24,0.36,0.15),algae*0.55);
	vec3 alb=mix(bank_base,vec3(0.14,0.12,0.08),bank_m*0.72);
	alb=mix(alb,wcol,water_m*0.95);
	alb=mix(alb,vec3(0.58,0.68,0.52),foam);
	vec3 wnrm=normalize(vec3(flow*0.08,sin(wp.y*0.9+TIME*1.1)*0.07,1.0))*0.5+0.5;
	ALBEDO=alb*mix(0.84,1.08,n);
	NORMAL_MAP=mix(texture(tex_mud_n,wp*0.14).rgb,wnrm,water_m*0.92);
	NORMAL_MAP_DEPTH=1.45;
	ROUGHNESS=mix(0.88,0.48,bank_m*0.65);
	ROUGHNESS=mix(ROUGHNESS,0.09,water_m*0.92);
	SPECULAR=mix(0.24,0.86,water_m);
	METALLIC=0.0;
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.set_shader_parameter("tex_mud", load(BIOME_TEX_BASE + "brown_mud_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_mud_n", load(BIOME_TEX_BASE + "brown_mud_normal.png") as Texture2D)
	sm.set_shader_parameter("tex_leaves", load(BIOME_TEX_BASE + "mud_leaves_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_grass", load(PH_TEX_BASE + "grass_path_2_albedo.jpg") as Texture2D)
	_build_xxxxl_terrain_mesh(arena_half_w, arena_half_d, sm)


func _build_bayou_swamp_xxxxl() -> void:
	# Central mossy repair island & flank supply drop pads
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.0), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.0)]
	supply_pad_positions = [Vector3(-23.0, 0.0, -4.0), Vector3(23.0, 0.0, 4.0)]
	for sp in supply_pad_positions:
		_place("supply_drop_pad", sp, 0.0, Vector3.ONE, false, 1.0, true)

	# 2 Custom High-Detail Bayou Stilt Cabins with warm glowing amber lanterns over the murky lagoon!
	_place_biome("swamp_stilt_cabin", Vector3(-13.8, 0.0, -13.5), 32.0, Vector3(5.2, 4.6, 5.8), false, 1.05)
	_add_warm_lamp_pool(Vector3(-12.2, 2.6, -10.8), Color("#ff9d3b"), 2.4, 14.0, false)
	_place_biome("swamp_stilt_cabin", Vector3(14.5, 0.0, 12.8), -148.0, Vector3(5.2, 4.6, 5.8), false, 1.08)
	_add_warm_lamp_pool(Vector3(12.8, 2.6, 10.2), Color("#ff9d3b"), 2.4, 14.0, false)

	# Wooden Tank Bridges spanning the winding Bayou channels (drive dry!)
	_place_lm("wooden_bridge_span", Vector3(-15.5, 0.0, 9.5), 26.0, Vector3.ONE, true, 1.24)
	_place_lm("wooden_bridge_span", Vector3(15.5, 0.0, -9.5), 26.0, Vector3.ONE, true, 1.24)

	# Outpost ruins, wrecked vehicles, watchtower, sandbags & oil tins
	_place_hr("wooden_guard_tower", Vector3(25.5, 0.0, -19.5), -38.0, Vector3(2.8, 5.2, 2.8), false, 0.92)
	_place_ext("tent_military", Vector3(-29.5, 0.0, -13.5), 20.0, Vector3(4.8, 1.92, 4.4))
	_place_ww("ww_t34_wreck", Vector3(6.8, 0.0, -18.5), -24.0, Vector3(4.2, 1.05, 1.65))
	_place_ww("ww_car_wreck", Vector3(-22.5, 0.0, 17.5), 42.0, Vector3(3.3, 1.05, 1.75))
	for ot in [Vector3(-10.2, 0.0, -11.5), Vector3(11.4, 0.0, 10.2), Vector3(-26.8, 0.0, -9.5), Vector3(27.2, 0.0, 9.2)]:
		_place_biome("ph_oil_tin", ot, 18.0, Vector3(0.7, 0.6, 0.7), false, 1.25)
	for sb in [
		[Vector3(-19.5, 0.0, 1.5), 74.0], [Vector3(19.5, 0.0, -1.5), -106.0],
		[Vector3(-5.2, 0.0, 14.5), 14.0], [Vector3(5.8, 0.0, -14.2), -16.0],
		[Vector3(-28.5, 0.0, 4.0), 88.0], [Vector3(28.5, 0.0, -4.0), -86.0],
	]:
		_place("sandbag_barricade", sb[0], float(sb[1]), Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	for br in [Vector3(-11.0, 0.0, 19.5), Vector3(11.5, 0.0, -19.5), Vector3(-25.5, 0.0, 12.2)]:
		_place("barrel_acid_green", br, 0.0, Vector3(0.85, 1.1, 0.85), true, 20.0, false, true, true)

	# Dense mossy boulders & Poly Haven 2K Pachira swamp trees + gnarled shrubs + ferns + broadleafs!
	for rk in [
		[Vector3(-16.5, 0.0, -4.8), 20.0, 1.05, "ph_boulder_a"],
		[Vector3(17.2, 0.0, 4.2), -45.0, 1.10, "ph_boulder_b"],
		[Vector3(-6.2, 0.0, -21.5), 12.0, 1.20, "ph_rocks_cluster"],
		[Vector3(8.4, 0.0, 21.8), 64.0, 1.15, "ph_rocks_cluster"],
	]:
		_place_biome(str(rk[3]), rk[0], float(rk[1]), Vector3(2.4, 1.4, 2.2), false, float(rk[2]), false)

	var rng := RandomNumberGenerator.new()
	rng.seed = 40499
	# Dense lush swamp canopy wrapping the perimeter + 10 marsh island trees
	for i in range(108):
		var a := float(i) * (TAU / 108.0) + rng.randf_range(-0.08, 0.08)
		var rd := rng.randf_range(0.0, 1.0)
		var tx := cos(a) * lerpf(arena_half_w - 3.5, arena_half_w + 17.0, rd)
		var tz := sin(a) * lerpf(arena_half_d - 2.0, arena_half_d + 13.5, rd)
		if absf(tx) < 33.5 and absf(tz) < 23.0:
			continue
		if tz > arena_half_d + 0.5 and absf(tx) < 28.0:
			continue
		var ty := _outer_hill_y(tx, tz, arena_half_w, arena_half_d) - 0.35
		var pick := "ph_swamp_tree" if (i % 3 != 0) else ("ph_fir_tree" if (i % 6 == 0) else "ph_swamp_gnarl_shrub")
		var sc := rng.randf_range(0.95, 1.48) if pick == "ph_swamp_tree" else rng.randf_range(1.05, 1.55)
		if pick == "ph_fir_tree":
			_place_ww(pick, Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(0.88, 1.25))
		else:
			_place_biome(pick, Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, true, sc)

	# Interior swamp marsh trees (non-colliding canopy framing the water flanks!)
	for mt in [
		Vector3(-23.5, 0.0, -17.5), Vector3(23.5, 0.0, 17.5), Vector3(-28.0, 0.0, 13.5),
		Vector3(28.5, 0.0, -13.5), Vector3(-6.8, 0.0, 19.5), Vector3(7.2, 0.0, -21.0),
		Vector3(-33.0, 0.0, -2.5), Vector3(33.5, 0.0, 3.0),
	]:
		_place_biome("ph_swamp_tree", mt, rng.randf_range(0.0, 360.0), Vector3.ONE, true, rng.randf_range(0.92, 1.25))

	# Lush swamp ferns, broadleafs & shrubs along water banks
	for i in range(44):
		var sx := rng.randf_range(-arena_half_w + 4.0, arena_half_w - 4.0)
		var sz := rng.randf_range(-arena_half_d + 4.0, arena_half_d - 4.0)
		if Vector2(sx, sz).length() < 6.5:
			continue
		var r := i % 4
		var b_id := "ph_fern_cluster" if r == 0 else ("ph_swamp_broadleaf" if r == 1 else ("ph_swamp_bush" if r == 2 else "ph_swamp_gnarl_shrub"))
		var b_sc := rng.randf_range(1.1, 1.85) if r < 2 else rng.randf_range(0.75, 1.15)
		_place_biome(b_id, Vector3(sx, 0.0, sz), rng.randf_range(0.0, 360.0), Vector3.ONE, true, b_sc)


# ===========================================================================
# MAP 5: ALPINE SNOW (XXXXL 84m x 64m — High-Detail Snow Cabins + Sparse Conifers!)
# ===========================================================================

func _build_floor_alpine_snow() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_back;
uniform sampler2D tex_snow : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_snow_n : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_floor : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D tex_rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 v_wp;
float h21(vec2 p){p=fract(p*vec2(127.1,311.7));p+=dot(p,p+34.23);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p),u=f*f*(3.0-2.0*f);return mix(mix(h21(i),h21(i+vec2(1,0)),u.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float v=0.0,a=0.5;mat2 r=mat2(vec2(0.8,-0.6),vec2(0.6,0.8));for(int i=0;i<4;i++){v+=a*vn(p);p=r*p*2.02;a*=0.5;}return v;}
float sds(vec2 p,vec2 a,vec2 b){vec2 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/dot(ba,ba),0.0,1.0);return length(pa-ba*h);}
void vertex(){v_wp=(MODEL_MATRIX*vec4(VERTEX,1.0)).xyz;}
void fragment(){
	vec2 wp=v_wp.xz;
	float n=fbm(wp*0.055), n2=fbm(wp*0.16+vec2(-4.2,7.1));
	vec3 s1=texture(tex_snow,wp*0.10).rgb*vec3(0.86,0.91,0.98);
	vec3 s2=texture(tex_floor,wp*0.14+vec2(0.31,0.57)).rgb*vec3(0.78,0.85,0.94);
	vec3 rock=texture(tex_rock,wp*0.16).rgb*vec3(0.64,0.68,0.74);
	vec3 alb=mix(s1,s2,smoothstep(0.28,0.76,n2)*0.70);
	// Exposed alpine slate rock ridges near outer flanks
	float edge_r=smoothstep(0.56,0.84,max(abs(wp.x)/42.0,abs(wp.y)/32.0)+n*0.24-0.14);
	alb=mix(alb,rock,edge_r*0.62);
	// Packed slushy tank-track trails linking the 3 alpine cabins
	vec2 q=wp+vec2(sin(wp.y*0.08)*3.0,cos(wp.x*0.07)*2.6);
	float d_rd=min(sds(q,vec2(-34.0,6.0),vec2(34.0,-6.0)),min(sds(q,vec2(-8.0,-22.0),vec2(10.0,22.0)),sds(q,vec2(-26.0,-16.0),vec2(26.0,16.0))));
	float road_m=1.0-smoothstep(1.8,4.6,d_rd+(n2-0.5)*1.4);
	alb=mix(alb,vec3(0.46,0.51,0.58),road_m*0.58);
	// Glossy frozen glacial pond + icy meltwater pool!
	float d_pond=length(wp-vec2(-10.5,-9.0))+(n2-0.5)*1.4-6.2;
	float d_melt=length(wp-vec2(16.0,12.0))+(n2-0.5)*1.1-4.6;
	float d_ice=min(d_pond,d_melt);
	float ice_m=1.0-smoothstep(-0.6,0.7,d_ice);
	float crack=smoothstep(0.48,0.53,abs(sin(wp.x*1.1+n*4.0)*cos(wp.y*0.9-n2*3.0)));
	vec3 ice_col=mix(vec3(0.32,0.56,0.72),vec3(0.18,0.34,0.48),1.0-smoothstep(-3.8,0.0,d_ice))+vec3(0.28,0.34,0.40)*crack*0.35;
	alb=mix(alb,ice_col,ice_m*0.92);
	ALBEDO=alb*mix(0.88,1.04,n);
	NORMAL_MAP=texture(tex_snow_n,wp*0.12).rgb;
	NORMAL_MAP_DEPTH=mix(1.35,0.28,ice_m);
	ROUGHNESS=mix(0.76,0.54,road_m*0.5);
	ROUGHNESS=mix(ROUGHNESS,0.08,ice_m*0.92);
	SPECULAR=mix(0.35,0.92,ice_m);
	METALLIC=0.0;
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.set_shader_parameter("tex_snow", load(BIOME_TEX_BASE + "snow_01_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_snow_n", load(BIOME_TEX_BASE + "snow_01_normal.png") as Texture2D)
	sm.set_shader_parameter("tex_floor", load(BIOME_TEX_BASE + "snow_floor_albedo.jpg") as Texture2D)
	sm.set_shader_parameter("tex_rock", load(BIOME_TEX_BASE + "rock_face_03_albedo.jpg") as Texture2D)
	_build_xxxxl_terrain_mesh(arena_half_w, arena_half_d, sm)


func _build_alpine_snow_xxxxl() -> void:
	_place("repair_bay_pad", Vector3(0.0, 0.0, 0.0), 0.0, Vector3.ONE, false, 1.0, true)
	repair_pad_positions = [Vector3(0.0, 0.0, 0.0)]
	supply_pad_positions = [Vector3(-22.0, 0.0, 10.0), Vector3(22.0, 0.0, -10.0)]
	for sp in supply_pad_positions:
		_place("supply_drop_pad", sp, 0.0, Vector3.ONE, false, 1.0, true)

	# 3 Custom High-Detail Alpine Snow Log Cabins w/ warm glowing hearth lights contrasting cold blue snow!
	_place_biome("alpine_snow_cabin", Vector3(11.5, 0.0, -13.2), -24.0, Vector3(6.2, 5.2, 5.6), false, 1.06)
	_add_warm_lamp_pool(Vector3(9.8, 2.5, -10.0), Color("#ffad55"), 2.8, 16.0, false)
	_place_biome("alpine_snow_cabin", Vector3(-16.5, 0.0, 13.8), 148.0, Vector3(6.2, 5.2, 5.6), false, 1.04)
	_add_warm_lamp_pool(Vector3(-14.8, 2.5, 10.8), Color("#ffad55"), 2.8, 16.0, false)
	_place_biome("alpine_snow_cabin", Vector3(-28.0, 0.0, -16.5), 42.0, Vector3(5.8, 4.9, 5.2), false, 0.96)
	_add_warm_lamp_pool(Vector3(-25.8, 2.4, -14.2), Color("#ffad55"), 2.2, 13.0, false)

	# Frost-tinted alpine boulders framing wide clean sniper/tank lanes
	for rk in [
		[Vector3(-4.0, 0.0, -18.5), 22.0, 1.35, "ph_boulder_a"],
		[Vector3(24.5, 0.0, 5.0), -34.0, 1.45, "ph_boulder_b"],
		[Vector3(-24.5, 0.0, -2.5), 55.0, 1.25, "ph_boulder_b"],
		[Vector3(6.5, 0.0, 18.8), -18.0, 1.30, "ph_rocks_cluster"],
		[Vector3(28.5, 0.0, -21.0), 12.0, 1.55, "ph_rocks_cluster"],
		[Vector3(-31.5, 0.0, 19.5), -64.0, 1.40, "ph_boulder_a"],
	]:
		_place_biome(str(rk[3]), rk[0], float(rk[1]), Vector3(2.8, 1.6, 2.6), false, float(rk[2]), true)

	# Military winter outpost cover: containers, bunker, tents, oil tins, sandbags & hedgehogs
	_place("bunker_small", Vector3(2.0, 0.0, 14.5), 180.0, Vector3(3.0, 1.9, 3.0))
	_place("shipping_container", Vector3(-4.5, 0.0, 7.2), 18.0, Vector3(3.0, 1.5, 1.5))
	_place("shipping_container_open", Vector3(11.0, 0.0, 2.5), -14.0, Vector3(3.0, 1.5, 1.5))
	_place_ext("tent_military", Vector3(28.5, 0.0, -15.5), -138.0, Vector3(4.8, 1.92, 4.4))
	_place("fuel_storage_tank", Vector3(-19.5, 0.0, -19.5), 0.0, Vector3(3.0, 1.6, 1.5))
	_place_ext("ph_barrel_stove", Vector3(7.2, 0.0, -8.8), 0.0, Vector3(0.62, 0.86, 0.62), true, 20.0)
	_add_warm_lamp_pool(Vector3(7.2, 0.7, -8.8), Color("#ff7a22"), 1.6, 9.0, false)
	for sb in [
		[Vector3(-12.5, 0.0, 2.2), 68.0], [Vector3(14.0, 0.0, -3.5), -110.0],
		[Vector3(3.5, 0.0, -10.5), 16.0], [Vector3(-6.2, 0.0, 17.5), -20.0],
	]:
		_place("sandbag_barricade", sb[0], float(sb[1]), Vector3(2.0, 0.72, 0.65), true, 20.0, false, true, true)
	for hz in [Vector3(-17.5, 0.0, -4.5), Vector3(18.5, 0.0, 1.2), Vector3(-2.5, 0.0, -4.5)]:
		_place("czech_hedgehog", hz, 30.0, Vector3(1.1, 1.0, 1.1), true, 20.0, false, true, true)

	# SPARSE conifers ONLY (~30 outer rim — zero leafy green swamp/broadleaf bushes!)
	var rng := RandomNumberGenerator.new()
	rng.seed = 80877
	for i in range(34):
		var a := float(i) * (TAU / 34.0) + rng.randf_range(-0.14, 0.14)
		var rd := rng.randf_range(0.08, 1.0)
		var tx := cos(a) * lerpf(arena_half_w - 2.0, arena_half_w + 15.0, rd)
		var tz := sin(a) * lerpf(arena_half_d - 1.0, arena_half_d + 12.0, rd)
		if absf(tx) < 35.0 and absf(tz) < 24.0:
			continue
		if tz > arena_half_d + 0.5 and absf(tx) < 26.0:
			continue
		var ty := _outer_hill_y(tx, tz, arena_half_w, arena_half_d) - 0.25
		if i % 3 == 0:
			_place_biome("ph_pine_sapling_2k", Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, true, rng.randf_range(0.95, 1.38))
		else:
			_place_ww("ph_fir_tree" if (i % 2 == 0) else "ph_pine_tree", Vector3(tx, ty, tz), rng.randf_range(0.0, 360.0), Vector3.ONE, false, 1.0, true, rng.randf_range(0.85, 1.25))
