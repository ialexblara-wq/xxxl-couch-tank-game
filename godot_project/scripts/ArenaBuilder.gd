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

var spawn_points: Array[Transform3D] = []
var supply_pad_positions: Array[Vector3] = []
var repair_pad_positions: Array[Vector3] = []
var current_map_id: int = -1

var _floor_root: Node3D
var _props_root: Node3D
var _decor_root: Node3D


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

	if map_id == GameManager.MapId.SCORCHED_BATTLEFIELD:
		_build_floor_dirt()
		_build_perimeter()
		_build_scorched_battlefield()
	else:
		_build_floor_industrial()
		_build_perimeter()
		_build_industrial_yard_asymmetric()

	_define_spawn_points()
	GraphicsSettings.apply_current_settings()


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
	add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "SunLight"
	sun.rotation_degrees = Vector3(-44.0, -38.0, 0.0)
	sun.light_color = Color("#ffe5be")
	sun.light_energy = 2.25
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 82.0
	sun.shadow_blur = 0.95
	sun.add_to_group("graphics_sun")
	add_child(sun)

	var rim := DirectionalLight3D.new()
	rim.name = "RimFill"
	rim.rotation_degrees = Vector3(-32.0, 146.0, 0.0)
	rim.light_color = Color("#89aad4")
	rim.light_energy = 0.34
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


func _build_floor_pbr(alb_path: String, nrm_path: String, rg_path: String, nrm_scale: float, uv_tile: float, displace_terrain: bool = false) -> void:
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

	var fmat := StandardMaterial3D.new()
	if ResourceLoader.exists(alb_path):
		fmat.albedo_texture = load(alb_path) as Texture2D
	if ResourceLoader.exists(nrm_path):
		fmat.normal_enabled = true
		fmat.normal_texture = load(nrm_path) as Texture2D
		fmat.normal_scale = nrm_scale
	if ResourceLoader.exists(rg_path):
		fmat.roughness_texture = load(rg_path) as Texture2D
	fmat.roughness = 1.0
	fmat.metallic = 0.04
	fmat.metallic_specular = 0.26
	fmat.uv1_scale = Vector3(ARENA_W / uv_tile, ARENA_D / uv_tile, 1.0)
	mi.material_override = fmat
	floor_body.add_child(mi)


func _build_floor_industrial() -> void:
	_build_floor_pbr(
		"res://assets/textures/realism/asphalt_albedo.png",
		"res://assets/textures/realism/asphalt_normal.png",
		"res://assets/textures/realism/asphalt_roughness.png",
		1.45, 7.5, false
	)
	# Weathered painted lane markings & real feathered blast scorch marks
	var line_mat := StandardMaterial3D.new()
	line_mat.albedo_color = Color(0.76, 0.62, 0.24, 0.58)
	line_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	line_mat.roughness = 0.90
	_add_floor_strip(Vector3(-8.5, 0.015, -1.5), Vector2(18.0, 0.16), line_mat, 8.0)
	_add_floor_strip(Vector3(7.5, 0.015, 2.8), Vector2(15.0, 0.16), line_mat, -11.0)
	_add_crater_stain(Vector3(-3.2, 0.018, 4.4), 3.4, Color(0.14, 0.12, 0.11, 0.85))
	_add_crater_stain(Vector3(9.4, 0.018, -6.2), 3.0, Color(0.14, 0.12, 0.11, 0.80))
	_add_crater_stain(Vector3(-12.5, 0.018, 8.1), 2.5, Color(0.14, 0.12, 0.11, 0.78))


func _build_floor_dirt() -> void:
	_build_floor_pbr(
		"res://assets/textures/realism/dirt_albedo.png",
		"res://assets/textures/realism/dirt_normal.png",
		"res://assets/textures/realism/dirt_roughness.png",
		1.95, 8.0, true
	)
	# Organic feathered blast craters across no-man's-land
	for c in [
		[Vector3(0.4, 0.02, -0.5), 6.2, Color(0.18, 0.14, 0.10, 0.82)],
		[Vector3(-8.2, 0.02, -3.5), 3.6, Color(0.20, 0.15, 0.10, 0.76)],
		[Vector3(6.8, 0.02, 5.1), 4.0, Color(0.19, 0.14, 0.10, 0.78)],
		[Vector3(-13.4, 0.02, 6.4), 3.1, Color(0.21, 0.16, 0.11, 0.74)],
		[Vector3(12.2, 0.02, -8.3), 3.3, Color(0.20, 0.15, 0.10, 0.75)],
		[Vector3(1.8, 0.02, 10.6), 2.8, Color(0.21, 0.16, 0.11, 0.72)],
		[Vector3(-4.5, 0.02, -11.4), 3.0, Color(0.19, 0.14, 0.10, 0.74)],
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


func _define_spawn_points() -> void:
	spawn_points.clear()
	var coords := [
		[Vector3(-16.0, 0, -2.5), -90.0],  # P1
		[Vector3(16.0, 0, 2.5), 90.0],     # P2
		[Vector3(-16.0, 0, 2.5), -90.0],   # P3
		[Vector3(16.0, 0, -2.5), 90.0],    # P4
		[Vector3(-3.2, 0, -14.2), 180.0],  # P5
		[Vector3(3.2, 0, 14.2), 0.0],      # P6
		[Vector3(3.2, 0, -14.2), 180.0],   # P7
		[Vector3(-3.2, 0, 14.2), 0.0],     # P8
	]
	for item in coords:
		var t := Transform3D(Basis.from_euler(Vector3(0, deg_to_rad(float(item[1])), 0)), item[0])
		spawn_points.append(t)
