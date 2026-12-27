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
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("#161d26")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#9fb5cf")
	env.ambient_light_energy = 0.58
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.tonemap_exposure = 1.02
	env.glow_enabled = true
	env.glow_intensity = 0.38
	env.glow_bloom = 0.14
	we.environment = env
	we.add_to_group("graphics_env")
	add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "SunLight"
	sun.rotation_degrees = Vector3(-56.0, -34.0, 0.0)
	sun.light_color = Color("#fff4df")
	sun.light_energy = 1.75
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 85.0
	sun.shadow_blur = 1.15
	sun.add_to_group("graphics_sun")
	add_child(sun)

	var rim := DirectionalLight3D.new()
	rim.name = "RimFill"
	rim.rotation_degrees = Vector3(-35.0, 148.0, 0.0)
	rim.light_color = Color("#8fb6e8")
	rim.light_energy = 0.42
	rim.shadow_enabled = false
	rim.add_to_group("graphics_rim")
	add_child(rim)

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


func _build_floor_industrial() -> void:
	var img := Image.create(256, 256, false, Image.FORMAT_RGBA8)
	var base := Color("#3a4048")
	var alt := Color("#3f464f")
	var seam := Color("#2a2f36")
	for y in range(256):
		for x in range(256):
			var gx := int(x / 128)
			var gy := int(y / 128)
			var c := base if ((gx + gy) % 2 == 0) else alt
			if (x % 128) < 2 or (y % 128) < 2:
				c = seam
			img.set_pixel(x, y, c)
	_build_floor_base(img, 0.86, 0.05)

	# Asymmetrical worn service markings & shell scorch patches
	var line_mat := StandardMaterial3D.new()
	line_mat.albedo_color = Color("#c9a544")
	line_mat.roughness = 0.82
	line_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_add_floor_strip(Vector3(-8.5, 0.013, -1.5), Vector2(18.0, 0.16), line_mat, 8.0)
	_add_floor_strip(Vector3(7.5, 0.013, 2.8), Vector2(15.0, 0.16), line_mat, -11.0)
	_add_crater_stain(Vector3(-3.2, 0.016, 4.4), 3.1, Color("#262220"))
	_add_crater_stain(Vector3(9.4, 0.016, -6.2), 2.8, Color("#2a2420"))
	_add_crater_stain(Vector3(-12.5, 0.016, 8.1), 2.3, Color("#25211f"))


func _build_floor_dirt() -> void:
	var img := Image.create(256, 256, false, Image.FORMAT_RGBA8)
	var base := Color("#74583c")
	var alt := Color("#6a4f35")
	var rut := Color("#4f3824")
	for y in range(256):
		for x in range(256):
			var gx := int(x / 128)
			var gy := int(y / 128)
			var c := base if ((gx + gy) % 2 == 0) else alt
			if (x % 128) < 2 or (y % 128) < 2:
				c = c.lerp(rut, 0.45)
			elif (y > 46 and y < 58) or (y > 192 and y < 205):
				c = c.lerp(rut, 0.28)
			img.set_pixel(x, y, c)
	_build_floor_base(img, 0.95, 0.0)

	# Scattered organic blast craters & muddy battle ruts across no-man's-land
	for c in [
		[Vector3(0.4, 0.018, -0.5), 6.2, Color("#3a2b1e")],
		[Vector3(-8.2, 0.016, -3.5), 3.4, Color("#423121")],
		[Vector3(6.8, 0.016, 5.1), 3.8, Color("#3d2d1e")],
		[Vector3(-13.4, 0.016, 6.4), 2.9, Color("#453323")],
		[Vector3(12.2, 0.016, -8.3), 3.1, Color("#3f2e1f")],
		[Vector3(1.8, 0.016, 10.6), 2.5, Color("#463424")],
		[Vector3(-4.5, 0.016, -11.4), 2.8, Color("#3d2d1e")],
	]:
		_add_crater_stain(c[0], float(c[1]), c[2])

	# Angled muddy tread scars cutting diagonally across the valley
	var mud_mat := StandardMaterial3D.new()
	mud_mat.albedo_color = Color(0.24, 0.17, 0.11, 0.55)
	mud_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mud_mat.roughness = 0.96
	_add_floor_strip(Vector3(-6.0, 0.015, 1.5), Vector2(16.0, 0.55), mud_mat, -21.0)
	_add_floor_strip(Vector3(6.5, 0.015, -2.0), Vector2(15.0, 0.52), mud_mat, 18.0)


func _add_crater_stain(pos: Vector3, rad: float, col: Color) -> void:
	var m := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = rad * 0.78
	cm.bottom_radius = rad
	cm.height = 0.05
	cm.radial_segments = 18
	m.mesh = cm
	m.position = pos
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.roughness = 0.97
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
	p.max_hp = hp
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

	# Perimeter lights & warm glow pools
	_place("floodlight_tower_quad", Vector3(-21.8, 0, -1.8), 15.0, Vector3(0.9, 3.1, 0.9))
	_place("floodlight_tower_quad", Vector3(21.8, 0, 3.2), -20.0, Vector3(0.9, 3.1, 0.9))
	_add_warm_lamp_pool(Vector3(-19.5, 3.4, -1.5), Color("#ffdfa8"), 2.3, 14.0)
	_add_warm_lamp_pool(Vector3(19.5, 3.4, 2.5), Color("#ffdfa8"), 2.3, 14.0)
	_place("streetlamp_industrial", Vector3(-9.2, 0, 15.0), 170.0, Vector3(0.8, 3.8, 0.8))
	_place("streetlamp_industrial", Vector3(6.4, 0, -15.2), -10.0, Vector3(0.8, 3.8, 0.8))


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


func _add_dirt_berm(pos: Vector3, sz: Vector3, mat: Material, yaw_deg: float = 0.0) -> void:
	var body := StaticBody3D.new()
	body.position = pos
	body.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
	body.collision_layer = 1
	body.collision_mask = 0
	_floor_root.add_child(body)

	var col := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(sz.x, sz.y, sz.z)
	col.shape = box
	col.position = Vector3(0.0, sz.y * 0.5, 0.0)
	body.add_child(col)

	var mesh_i := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(sz.x, sz.y * 0.72, sz.z)
	mesh_i.mesh = bm
	mesh_i.position = Vector3(0.0, sz.y * 0.36, 0.0)
	mesh_i.material_override = mat
	body.add_child(mesh_i)

	var crest := MeshInstance3D.new()
	var cm := BoxMesh.new()
	cm.size = Vector3(sz.x * 0.86, sz.y * 0.44, sz.z * 0.60)
	crest.mesh = cm
	crest.position = Vector3(0.0, sz.y * 0.82, 0.0)
	crest.material_override = mat
	body.add_child(crest)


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
	smoke.amount = 12
	smoke.lifetime = 2.8
	var pm := ParticleProcessMaterial.new()
	pm.direction = Vector3(0.15, 1.0, 0.05)
	pm.spread = 22.0
	pm.initial_velocity_min = 1.0
	pm.initial_velocity_max = 1.8
	pm.gravity = Vector3(0.22, 0.3, 0.0)
	pm.scale_min = 0.42
	pm.scale_max = 1.08
	pm.color = Color(0.28, 0.26, 0.25, 0.48)
	smoke.process_material = pm
	var sph := SphereMesh.new()
	sph.radius = 0.40
	sph.height = 0.80
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(0.30, 0.28, 0.27, 0.46)
	smat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smat.roughness = 0.96
	sph.material = smat
	smoke.draw_pass_1 = sph
	body.add_child(smoke)

	var ember := OmniLight3D.new()
	ember.position = Vector3(0.0, 0.95, 0.0)
	ember.light_color = Color("#ff6a1a")
	ember.light_energy = 1.4
	ember.omni_range = 6.0
	ember.shadow_enabled = false
	body.add_child(ember)


func _override_materials_recursive(node: Node, mat: Material) -> void:
	if node is MeshInstance3D:
		(node as MeshInstance3D).material_override = mat
	for ch in node.get_children():
		_override_materials_recursive(ch, mat)


func _add_warm_lamp_pool(pos: Vector3, col: Color, energy: float, rng: float) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = col
	l.light_energy = energy
	l.omni_range = rng
	l.shadow_enabled = false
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
