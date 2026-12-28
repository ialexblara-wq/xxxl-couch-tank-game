extends Node
## Cinematic 70/30 VFX & Juice Factory (Godot 4.8 Forward+).
## - Scales density cleanly across all 6 GraphicsSettings tiers
## - 3-layer explosions: Core HDR Flash + Dynamic OmniLight3D, Expanding Shockwave & Billows, Bouncing Sparks & Debris
## - Persistent scorch/crater/stain decals capped per tier & cleared cleanly in reset_fx()
## - Micro-hitstop freeze frames (guaranteed auto-restore of Engine.time_scale = 1.0)
## - Full-screen additive impact flash overlay + optional expanding heat-ripple ring shader (ULTRA / PC KILLER)
## - Hero helpers: jagged ImmediateMesh lightning arcs, brass muzzle rings, smoke billows, fallout motes

const SCORCH_LIFETIME := 16.0

var _scorch_pool: Array[MeshInstance3D] = []
var _active_lights: Array[OmniLight3D] = []
var _fx_root: Node3D
var _flash_layer: CanvasLayer
var _flash_rect: ColorRect
var _hitstop_gen: int = 0

var _ring_mesh: TorusMesh
var _sphere_mesh: SphereMesh
var _disc_mesh: CylinderMesh
var _box_mesh: BoxMesh
var _ripple_shader: Shader
var _smoke_tex: Texture2D
var _scorch_tex: Texture2D
var _detail_alb_tex: Texture2D
var _detail_nrm_tex: Texture2D
var _contact_shadow_tex: Texture2D
var _fire_ramp: GradientTexture1D
var _smoke_ramp: GradientTexture1D


func get_contact_shadow_texture() -> Texture2D:
	if _contact_shadow_tex != null:
		return _contact_shadow_tex
	if ResourceLoader.exists("res://assets/textures/realism/fx_contact_shadow.png"):
		_contact_shadow_tex = load("res://assets/textures/realism/fx_contact_shadow.png") as Texture2D
		return _contact_shadow_tex
	return null


func _ensure_detail_textures() -> void:
	if _detail_alb_tex == null and ResourceLoader.exists("res://assets/textures/realism/detail_grunge_albedo.png"):
		_detail_alb_tex = load("res://assets/textures/realism/detail_grunge_albedo.png") as Texture2D
	if _detail_nrm_tex == null and ResourceLoader.exists("res://assets/textures/realism/detail_surface_normal.png"):
		_detail_nrm_tex = load("res://assets/textures/realism/detail_surface_normal.png") as Texture2D


func get_smoke_texture() -> Texture2D:
	if _smoke_tex != null:
		return _smoke_tex
	if ResourceLoader.exists("res://assets/textures/realism/fx_smoke_256.png"):
		_smoke_tex = load("res://assets/textures/realism/fx_smoke_256.png") as Texture2D
		return _smoke_tex
	var sz := 128
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	for y in range(sz):
		for x in range(sz):
			var u := (float(x) / float(sz - 1)) * 2.0 - 1.0
			var v := (float(y) / float(sz - 1)) * 2.0 - 1.0
			var d := sqrt(u * u + v * v)
			var w1 := sin(u * 4.3 + v * 3.1) * cos(v * 5.2 - u * 2.4)
			var w2 := sin(u * 9.1 - v * 7.7) * 0.45
			var w3 := cos(u * 15.3 + v * 12.6) * 0.22
			var turb := clampf(0.5 + (w1 * 0.28 + w2 * 0.22 + w3 * 0.14), 0.1, 1.0)
			var radial := clampf(1.0 - d, 0.0, 1.0)
			var a := pow(radial, 1.55) * (0.48 + 0.52 * turb)
			var shade := clampf(0.74 - v * 0.18 + (w1 * 0.12 + w2 * 0.08), 0.42, 1.0)
			img.set_pixel(x, y, Color(shade, shade * 0.99, shade * 0.97, clampf(a, 0.0, 1.0)))
	_smoke_tex = ImageTexture.create_from_image(img)
	return _smoke_tex


func get_scorch_texture() -> Texture2D:
	if _scorch_tex != null:
		return _scorch_tex
	if ResourceLoader.exists("res://assets/textures/realism/fx_scorch_256.png"):
		_scorch_tex = load("res://assets/textures/realism/fx_scorch_256.png") as Texture2D
		return _scorch_tex
	var sz := 128
	var img := Image.create(sz, sz, false, Image.FORMAT_RGBA8)
	for y in range(sz):
		for x in range(sz):
			var u := (float(x) / float(sz - 1)) * 2.0 - 1.0
			var v := (float(y) / float(sz - 1)) * 2.0 - 1.0
			var d := sqrt(u * u + v * v)
			var ang := atan2(v, u)
			var streaks := 0.5 + 0.5 * sin(ang * 11.0 + sin(ang * 5.0) * 1.4)
			var grit := 0.5 + 0.5 * sin(u * 19.0 + v * 13.0) * cos(u * 7.0 - v * 23.0)
			var edge := clampf(1.0 - (d / (0.68 + streaks * 0.28)), 0.0, 1.0)
			var a := pow(edge, 1.45) * (0.62 + 0.38 * grit)
			var core := clampf(1.0 - d * 2.2, 0.0, 1.0)
			# Charred soot center with subtle warm dark-ash outer halo
			var r := lerpf(0.14, 0.03, core)
			var g := lerpf(0.12, 0.025, core)
			var b := lerpf(0.11, 0.02, core)
			img.set_pixel(x, y, Color(r, g, b, clampf(a, 0.0, 1.0)))
	_scorch_tex = ImageTexture.create_from_image(img)
	return _scorch_tex


func _ensure_ramps() -> void:
	if _fire_ramp != null:
		return
	var fg := Gradient.new()
	fg.offsets = PackedFloat32Array([0.0, 0.14, 0.36, 0.62, 0.85, 1.0])
	fg.colors = PackedColorArray([
		Color(1.0, 0.98, 0.82, 0.95),  # white-hot core
		Color(1.0, 0.72, 0.18, 0.92),  # bright amber
		Color(0.95, 0.34, 0.06, 0.86), # fierce orange fire
		Color(0.42, 0.12, 0.04, 0.72), # cooling ember red-soot
		Color(0.12, 0.11, 0.10, 0.48), # heavy dark smoke
		Color(0.08, 0.08, 0.08, 0.0),  # soft dissipate
	])
	_fire_ramp = GradientTexture1D.new()
	_fire_ramp.gradient = fg

	var sg := Gradient.new()
	sg.offsets = PackedFloat32Array([0.0, 0.2, 0.72, 1.0])
	sg.colors = PackedColorArray([
		Color(0.32, 0.28, 0.24, 0.0),
		Color(0.24, 0.22, 0.20, 0.68),
		Color(0.15, 0.14, 0.14, 0.52),
		Color(0.10, 0.10, 0.10, 0.0),
	])
	_smoke_ramp = GradientTexture1D.new()
	_smoke_ramp.gradient = sg


func apply_85_15_realism_pbr(node: Node) -> void:
	## Full 85/15 grounded realism pass across EVERY tank, companion & prop .glb:
	##  - Eliminates plastic specular sheen on painted armor, concrete, wood & dirt
	##  - Injects seamless micro-weathering grunge albedo + hammered/pitted normal detail map
	##    so close-ups and projector shots have rich real-world texture depth
	##  - Preserves bare steel highlights, emissives, and alpha-cutout decals/fences
	_ensure_detail_textures()
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh != null:
			for s_idx in range(mi.mesh.get_surface_count()):
				var mat := mi.get_active_material(s_idx)
				if mat is StandardMaterial3D:
					var sm := (mat as StandardMaterial3D).duplicate() as StandardMaterial3D
					if sm.emission_enabled:
						sm.emission_energy_multiplier = minf(sm.emission_energy_multiplier, 2.0)
					elif sm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR or sm.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA:
						# Leave cutout signs / chain-link fences / glass clean
						pass
					else:
						var mlow: String = sm.resource_name.to_lower()
						var is_worn_metal: bool = (sm.metallic >= 0.55) or ("steel" in mlow) or ("rail" in mlow) or ("iron" in mlow) or ("gunmetal" in mlow) or ("chrome" in mlow)
						if is_worn_metal:
							sm.roughness = clampf(sm.roughness, 0.35, 0.48)
							sm.metallic_specular = 0.84
							if sm.metallic < 0.65 and ("rail" in mlow or "steel" in mlow or "iron" in mlow):
								sm.metallic = 0.72
						else:
							sm.roughness = maxf(sm.roughness, 0.68)
							sm.metallic_specular = 0.22
							var lum := sm.albedo_color.get_luminance()
							sm.albedo_color = sm.albedo_color.lerp(Color(lum, lum, lum, sm.albedo_color.a), 0.16).darkened(0.08)
						if _detail_alb_tex != null and _detail_nrm_tex != null:
							sm.detail_enabled = true
							sm.detail_albedo = _detail_alb_tex
							sm.detail_normal = _detail_nrm_tex
							sm.detail_blend_mode = BaseMaterial3D.BLEND_MODE_MUL
							sm.detail_uv_layer = BaseMaterial3D.DETAIL_UV_1
					mi.set_surface_override_material(s_idx, sm)
	for ch in node.get_children():
		apply_85_15_realism_pbr(ch)


func _ready() -> void:
	GraphicsSettings.tier_changed.connect(_on_graphics_tier_changed)

	_ring_mesh = TorusMesh.new()
	_ring_mesh.inner_radius = 0.78
	_ring_mesh.outer_radius = 1.0
	_ring_mesh.rings = 28
	_ring_mesh.ring_segments = 8

	_sphere_mesh = SphereMesh.new()
	_sphere_mesh.radius = 1.0
	_sphere_mesh.height = 2.0
	_sphere_mesh.radial_segments = 14
	_sphere_mesh.rings = 8

	_disc_mesh = CylinderMesh.new()
	_disc_mesh.top_radius = 1.0
	_disc_mesh.bottom_radius = 1.0
	_disc_mesh.height = 0.04
	_disc_mesh.radial_segments = 24

	_box_mesh = BoxMesh.new()
	_box_mesh.size = Vector3.ONE

	# Lightweight unshaded expanding heat-ripple ring shader (ULTRA / PC KILLER)
	_ripple_shader = Shader.new()
	_ripple_shader.code = """
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;
uniform float alpha_val : hint_range(0.0, 1.0) = 0.45;
uniform vec4 tint_col : source_color = vec4(1.0, 0.85, 0.55, 1.0);
void fragment() {
	vec2 centered = UV - vec2(0.5);
	float d = length(centered) * 2.0;
	float ring = smoothstep(0.55, 0.78, d) * (1.0 - smoothstep(0.84, 1.0, d));
	float wave = 0.7 + 0.3 * sin(d * 28.0 - TIME * 16.0);
	ALBEDO = tint_col.rgb * wave;
	ALPHA = ring * alpha_val;
}
"""
	_ensure_flash_overlay()


func _ensure_flash_overlay() -> void:
	if _flash_layer != null and is_instance_valid(_flash_layer):
		return
	_flash_layer = CanvasLayer.new()
	_flash_layer.layer = 40
	add_child(_flash_layer)
	_flash_rect = ColorRect.new()
	_flash_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_flash_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_flash_rect.color = Color(1, 1, 1, 0)
	_flash_layer.add_child(_flash_rect)


func _ensure_fx_root() -> Node3D:
	if _fx_root == null or not is_instance_valid(_fx_root):
		_fx_root = Node3D.new()
		_fx_root.name = "FXRoot"
		var cur := get_tree().current_scene
		if cur != null:
			cur.add_child(_fx_root)
		else:
			add_child(_fx_root)
	return _fx_root


func get_max_scorch_decals() -> int:
	if GraphicsSettings.current_tier <= GraphicsSettings.Tier.LOW:
		return 8
	if GraphicsSettings.current_tier <= GraphicsSettings.Tier.HIGH:
		return 18
	return 32


func get_particle_scale() -> float:
	if GraphicsSettings.current_tier <= GraphicsSettings.Tier.LOW:
		return 0.45
	if GraphicsSettings.current_tier <= GraphicsSettings.Tier.HIGH:
		return 0.85
	return 1.25


func use_heat_ripple() -> bool:
	return GraphicsSettings.current_tier >= GraphicsSettings.Tier.ULTRA


func reset_fx() -> void:
	_hitstop_gen += 1
	Engine.time_scale = 1.0
	if _fx_root != null and is_instance_valid(_fx_root):
		for ch in _fx_root.get_children():
			ch.queue_free()
	_scorch_pool.clear()
	_active_lights.clear()
	if _flash_rect != null and is_instance_valid(_flash_rect):
		_flash_rect.color = Color(1, 1, 1, 0)


func get_active_light_count() -> int:
	for i in range(_active_lights.size() - 1, -1, -1):
		if not is_instance_valid(_active_lights[i]):
			_active_lights.remove_at(i)
	return _active_lights.size()


func _on_graphics_tier_changed(_tier: int) -> void:
	var cap := GraphicsSettings.max_dynamic_lights
	while get_active_light_count() > cap:
		var old: OmniLight3D = _active_lights.pop_front()
		if is_instance_valid(old):
			old.queue_free()


func trigger_hitstop(duration_sec: float = 0.06, time_scale_val: float = 0.12) -> void:
	## Brief micro-freeze guaranteed to restore Engine.time_scale = 1.0 via unscaled timer + token.
	_hitstop_gen += 1
	var my_gen := _hitstop_gen
	Engine.time_scale = clampf(time_scale_val, 0.05, 0.85)
	var t := get_tree().create_timer(clampf(duration_sec, 0.02, 0.35), true, false, true)
	t.timeout.connect(func():
		if _hitstop_gen == my_gen:
			Engine.time_scale = 1.0
	)


func trigger_screen_flash(col: Color = Color.WHITE, peak_alpha: float = 0.38, fade_sec: float = 0.22) -> void:
	_ensure_flash_overlay()
	_flash_rect.color = Color(col.r, col.g, col.b, clampf(peak_alpha, 0.05, 0.72))
	var tw := _flash_rect.create_tween()
	tw.set_ignore_time_scale(true)
	tw.tween_property(_flash_rect, "color:a", 0.0, fade_sec).set_ease(Tween.EASE_OUT)


func trigger_camera_punch(fov_delta: float = -2.6, shake: float = 0.35, dir: Vector3 = Vector3.ZERO) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam != null:
		if cam.has_method("add_shake"):
			cam.add_shake(shake, dir)
		if cam.has_method("add_fov_punch"):
			cam.add_fov_punch(fov_delta)


func explode(
	origin: Vector3,
	radius: float,
	damage: float,
	knockback: float,
	attacker_id: int,
	tint: Color = Color("#ff7b1a"),
	cover_mult: float = 1.0,
	shake_scale: float = 1.0,
	spawn_scorch: bool = true
) -> void:
	var root := _ensure_fx_root()
	var ground_pos := Vector3(origin.x, 0.05, origin.z)

	# 1. Gameplay AoE: damage + knockback tanks & destructibles
	var hit_any_wall := false
	var hit_any_tank := false
	var is_coop := (GameManager.match_mode == GameManager.MatchMode.ZOMBIES)
	for node in get_tree().get_nodes_in_group("tanks"):
		if not (node is TankController):
			continue
		var tank := node as TankController
		if not tank.is_alive():
			continue
		var delta_v := tank.global_position - ground_pos
		delta_v.y = 0.0
		var dist := delta_v.length()
		if dist <= radius + 0.85:
			var falloff := clampf(1.0 - (dist / maxf(0.1, radius + 1.0)) * 0.55, 0.35, 1.0)
			if tank.player_id != attacker_id and damage > 0.0 and not (is_coop and attacker_id > 0):
				tank.take_damage(damage * falloff, attacker_id)
				hit_any_tank = true
			if knockback > 0.0 and not (is_coop and attacker_id > 0):
				var push_dir := delta_v.normalized() if dist > 0.05 else Vector3.RIGHT
				tank.apply_knockback(push_dir * knockback * falloff * 0.55)

	for zn in get_tree().get_nodes_in_group("zombies"):
		if not (zn is ZombieUnit):
			continue
		var zu := zn as ZombieUnit
		if not zu.is_alive():
			continue
		var zd := zu.global_position - ground_pos
		zd.y = 0.0
		var zdist := zd.length()
		if zdist <= radius + 0.85:
			var zfall := clampf(1.0 - (zdist / maxf(0.1, radius + 1.0)) * 0.55, 0.35, 1.0)
			if damage > 0.0 and attacker_id > 0:
				zu.take_damage(damage * zfall, attacker_id)
				hit_any_tank = true
			if knockback > 0.0:
				var zpush := zd.normalized() if zdist > 0.05 else Vector3.RIGHT
				zu.apply_knockback(zpush * knockback * zfall)

	# Only enemy blasts (attacker_id <= 0) can ever damage companions
	if attacker_id <= 0 and damage > 0.0:
		for cn in get_tree().get_nodes_in_group("companions"):
			if not (cn is CompanionTank):
				continue
			var comp := cn as CompanionTank
			if not comp.is_alive():
				continue
			var cd := comp.global_position - ground_pos
			cd.y = 0.0
			var cdist := cd.length()
			if cdist <= radius + 0.85:
				var cfall := clampf(1.0 - (cdist / maxf(0.1, radius + 1.0)) * 0.55, 0.35, 1.0)
				comp.take_damage(damage * cfall * 18.0, attacker_id)

	for prop in get_tree().get_nodes_in_group("destructibles"):
		if not (prop is DestructibleProp):
			continue
		var dp := prop as DestructibleProp
		if not dp.is_destructible or dp.state == 2:
			continue
		var d2 := Vector2(dp.global_position.x - ground_pos.x, dp.global_position.z - ground_pos.z).length()
		if d2 <= radius + 1.1:
			dp.apply_damage(damage * cover_mult, attacker_id)
			hit_any_wall = true

	if attacker_id > 0:
		if hit_any_wall:
			NetworkManager.queue_haptic(attacker_id, "wall_break")
		elif hit_any_tank or radius >= 2.2:
			NetworkManager.queue_haptic(attacker_id, "explosion")

	# 2. Restrained camera shake only on real blasts (not tiny bullet sparks!)
	if damage > 0.0 or radius >= 1.5:
		AudioManager.play_explosion(radius)
	if damage > 0.0 or radius >= 1.6:
		var cam := get_viewport().get_camera_3d()
		if cam != null and cam.has_method("add_shake"):
			var sdir := Vector3(randf_range(-1.0, 1.0), 0.0, randf_range(-1.0, 1.0)).normalized()
			cam.add_shake(clampf(radius * 0.045 * shake_scale, 0.04, 0.36), sdir)

	var pscale := get_particle_scale()
	var fx := Node3D.new()
	root.add_child(fx)
	fx.global_position = Vector3(origin.x, maxf(0.25, origin.y), origin.z)

	# Layer 1: Core HDR Flash (0-0.16s) + Dynamic OmniLight3D (strict tier cap)
	var flash := MeshInstance3D.new()
	flash.mesh = _sphere_mesh
	flash.scale = Vector3.ONE * (0.28 * maxf(0.6, radius * 0.36))
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(1.0, 0.96, 0.82, 0.96)
	fmat.emission_enabled = true
	fmat.emission = tint.lightened(0.25)
	fmat.emission_energy_multiplier = 4.6 if GraphicsSettings.current_tier >= GraphicsSettings.Tier.HIGH else 2.8
	fmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	flash.material_override = fmat
	fx.add_child(flash)

	var light: OmniLight3D = null
	if get_active_light_count() < GraphicsSettings.max_dynamic_lights:
		light = OmniLight3D.new()
		light.light_color = tint.lightened(0.2)
		light.light_energy = clampf(radius * 2.2, 3.0, 9.5)
		light.omni_range = clampf(radius * 2.8, 5.0, 15.0)
		fx.add_child(light)
		_active_lights.append(light)

	# Layer 2: Fast Ground Shockwave Ring + Stylized Chunky Rising Smoke Billows
	var ring := MeshInstance3D.new()
	ring.mesh = _ring_mesh
	ring.position = Vector3(0, -fx.position.y + 0.12, 0)
	ring.scale = Vector3(0.35, 0.30, 0.35)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(tint.r, tint.g, tint.b, 0.92)
	rmat.emission_enabled = true
	rmat.emission = tint
	rmat.emission_energy_multiplier = 3.0
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material_override = rmat
	fx.add_child(ring)

	if radius >= 2.2 and use_heat_ripple():
		var ripple := MeshInstance3D.new()
		var rpm := PlaneMesh.new()
		rpm.size = Vector2(2.0, 2.0)
		ripple.mesh = rpm
		ripple.position = Vector3(0, -fx.position.y + 0.18, 0)
		ripple.scale = Vector3(0.4, 1.0, 0.4)
		var shmat := ShaderMaterial.new()
		shmat.shader = _ripple_shader
		shmat.set_shader_parameter("tint_col", tint.lightened(0.35))
		shmat.set_shader_parameter("alpha_val", 0.58)
		ripple.material_override = shmat
		fx.add_child(ripple)
		var rtw := ripple.create_tween()
		rtw.set_parallel(true)
		rtw.tween_property(ripple, "scale", Vector3(radius * 1.45, 1.0, radius * 1.45), 0.44).set_ease(Tween.EASE_OUT)
		rtw.tween_method(func(a: float): shmat.set_shader_parameter("alpha_val", a), 0.58, 0.0, 0.44)

	if radius >= 1.2 and pscale >= 0.45:
		_ensure_ramps()
		var smoke_t := get_smoke_texture()
		# Layer 2B: Real fiery billowing fireball plume (white-hot -> orange -> dark soot!)
		var fire_p := GPUParticles3D.new()
		fire_p.emitting = true
		fire_p.one_shot = true
		fire_p.explosiveness = 0.88
		fire_p.amount = maxi(8, int(clampf(radius * 7.0, 10, 30) * pscale))
		fire_p.lifetime = clampf(0.55 + radius * 0.12, 0.55, 1.35)
		var fpm := ParticleProcessMaterial.new()
		fpm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		fpm.emission_sphere_radius = clampf(radius * 0.26, 0.25, 1.1)
		fpm.direction = Vector3(0, 1, 0)
		fpm.spread = 58.0
		fpm.initial_velocity_min = 1.6 + radius * 0.35
		fpm.initial_velocity_max = 3.8 + radius * 0.85
		fpm.gravity = Vector3(0, 1.9, 0)
		fpm.damping_min = 2.6
		fpm.damping_max = 4.2
		fpm.scale_min = clampf(radius * 0.42, 0.55, 1.9)
		fpm.scale_max = clampf(radius * 0.78, 0.95, 2.8)
		fpm.angle_min = -180.0
		fpm.angle_max = 180.0
		fpm.angular_velocity_min = -55.0
		fpm.angular_velocity_max = 55.0
		fpm.color_ramp = _fire_ramp
		fire_p.process_material = fpm
		var fp_mat := StandardMaterial3D.new()
		fp_mat.albedo_texture = smoke_t
		fp_mat.vertex_color_use_as_albedo = true
		fp_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		fp_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		fp_mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		fp_mat.billboard_keep_scale = true
		fp_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
		var fp_quad := QuadMesh.new()
		fp_quad.size = Vector2(1.4, 1.4)
		fp_quad.material = fp_mat
		fire_p.draw_pass_1 = fp_quad
		fx.add_child(fire_p)

		# Layer 2C: Lingering heavy dark charcoal smoke column
		var smk_p := GPUParticles3D.new()
		smk_p.emitting = true
		smk_p.one_shot = true
		smk_p.explosiveness = 0.72
		smk_p.amount = maxi(6, int(clampf(radius * 6.0, 8, 24) * pscale))
		smk_p.lifetime = clampf(1.25 + radius * 0.22, 1.2, 2.4)
		var spm := ParticleProcessMaterial.new()
		spm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		spm.emission_sphere_radius = clampf(radius * 0.36, 0.3, 1.3)
		spm.direction = Vector3(0.12, 1, 0.06)
		spm.spread = 46.0
		spm.initial_velocity_min = 1.4 + radius * 0.25
		spm.initial_velocity_max = 3.2 + radius * 0.55
		spm.gravity = Vector3(0.25, 1.2, 0.1)
		spm.damping_min = 1.2
		spm.damping_max = 2.4
		spm.scale_min = clampf(radius * 0.52, 0.75, 2.4)
		spm.scale_max = clampf(radius * 0.96, 1.3, 3.6)
		spm.angle_min = -180.0
		spm.angle_max = 180.0
		spm.angular_velocity_min = -28.0
		spm.angular_velocity_max = 28.0
		spm.color_ramp = _smoke_ramp
		smk_p.process_material = spm
		var sp_mat := fp_mat.duplicate() as StandardMaterial3D
		var sp_quad := QuadMesh.new()
		sp_quad.size = Vector2(1.5, 1.5)
		sp_quad.material = sp_mat
		smk_p.draw_pass_1 = sp_quad
		fx.add_child(smk_p)

	# Layer 3: Velocity-stretched incandescent sparks/embers (realistic hot shrapnel!)
	var sparks := GPUParticles3D.new()
	sparks.emitting = true
	sparks.one_shot = true
	sparks.explosiveness = 0.96
	sparks.amount = maxi(8, int(clampf(radius * 10.0, 12, 42) * pscale))
	sparks.lifetime = 0.72
	var pm := ParticleProcessMaterial.new()
	pm.particle_flag_align_y = true
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 66.0
	pm.initial_velocity_min = 6.0 + radius * 0.8
	pm.initial_velocity_max = 12.5 + radius * 2.0
	pm.gravity = Vector3(0, -21.0, 0)
	pm.scale_min = 0.05
	pm.scale_max = 0.11
	pm.color = tint.lightened(0.32)
	sparks.process_material = pm
	var sm := BoxMesh.new()
	sm.size = Vector3(0.45, 3.8, 0.45)
	var smat := StandardMaterial3D.new()
	smat.albedo_color = Color(1.0, 0.90, 0.65)
	smat.emission_enabled = true
	smat.emission = tint.lightened(0.18)
	smat.emission_energy_multiplier = 3.6
	smat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.material = smat
	sparks.draw_pass_1 = sm
	fx.add_child(sparks)

	var tw := fx.create_tween()
	tw.set_parallel(true)
	tw.tween_property(flash, "scale", Vector3.ONE * (radius * 0.72), 0.22)
	tw.tween_property(fmat, "albedo_color:a", 0.0, 0.24)
	tw.tween_property(ring, "scale", Vector3(radius, 0.22, radius), 0.36).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_QUAD)
	tw.tween_property(rmat, "albedo_color:a", 0.0, 0.38)
	if light != null:
		tw.tween_property(light, "light_energy", 0.0, 0.34)
	tw.chain().tween_interval(2.1)
	tw.chain().tween_callback(func():
		if light != null:
			_active_lights.erase(light)
		if is_instance_valid(fx):
			fx.queue_free()
	)

	if spawn_scorch:
		add_scorch_stain(ground_pos, radius * 0.95, Color(0.10, 0.09, 0.08, 0.82))


func spawn_nuke_mushroom_cloud(pos: Vector3) -> void:
	## Realistic multi-layered nuclear mushroom cloud (85/15 realism):
	##  - Blinding thermal dome flash + high-range amber light
	##  - Ground-hugging radial dust shockwave (Mach stem skirt)
	##  - Towering churning fire-and-smoke column stem
	##  - Rolling toroidal cap glowing fiery orange inside, cooling to heavy charcoal soot outside
	##  - Crisp white Wilson condensation collar ring & drifting fallout ash embers
	_ensure_ramps()
	var fx_root := _ensure_fx_root()
	var smoke_t := get_smoke_texture()
	var pscale := get_particle_scale()

	var holder := Node3D.new()
	holder.name = "NukeMushroomCloud"
	holder.position = Vector3(pos.x, 0.05, pos.z)
	fx_root.add_child(holder)

	# 1. Ground thermal dome flash + lingering amber glow light
	var dome := MeshInstance3D.new()
	dome.mesh = _sphere_mesh
	dome.scale = Vector3.ONE * 0.9
	var dmat := StandardMaterial3D.new()
	dmat.albedo_color = Color(1.0, 0.95, 0.78, 0.96)
	dmat.emission_enabled = true
	dmat.emission = Color("#ffaa33")
	dmat.emission_energy_multiplier = 5.5
	dmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	dmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	dome.material_override = dmat
	holder.add_child(dome)

	var nlight := OmniLight3D.new()
	nlight.position = Vector3(0.0, 3.8, 0.0)
	nlight.light_color = Color("#ff8828")
	nlight.light_energy = 16.0
	nlight.omni_range = 24.0
	holder.add_child(nlight)

	# 2. Shared unshaded billboarded cloud material
	var cloud_mat := StandardMaterial3D.new()
	cloud_mat.albedo_texture = smoke_t
	cloud_mat.vertex_color_use_as_albedo = true
	cloud_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	cloud_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	cloud_mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	cloud_mat.billboard_keep_scale = true
	cloud_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED

	# 3. Ground dust Mach-stem shock skirt rushing outward across arena
	var skirt := GPUParticles3D.new()
	skirt.emitting = true
	skirt.one_shot = true
	skirt.explosiveness = 0.85
	skirt.amount = maxi(20, int(44 * pscale))
	skirt.lifetime = 2.8
	var sk_pm := ParticleProcessMaterial.new()
	sk_pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	sk_pm.emission_ring_axis = Vector3(0, 1, 0)
	sk_pm.emission_ring_radius = 1.6
	sk_pm.emission_ring_inner_radius = 0.8
	sk_pm.emission_ring_height = 0.4
	sk_pm.direction = Vector3(0, 0.14, 0)
	sk_pm.spread = 88.0
	sk_pm.initial_velocity_min = 4.6
	sk_pm.initial_velocity_max = 7.8
	sk_pm.gravity = Vector3(0, 0.4, 0)
	sk_pm.damping_min = 1.6
	sk_pm.damping_max = 2.6
	sk_pm.scale_min = 1.6
	sk_pm.scale_max = 3.2
	sk_pm.angle_min = -180.0
	sk_pm.angle_max = 180.0
	sk_pm.color_ramp = _smoke_ramp
	skirt.process_material = sk_pm
	var sk_q := QuadMesh.new()
	sk_q.size = Vector2(2.0, 2.0)
	sk_q.material = cloud_mat
	skirt.draw_pass_1 = sk_q
	holder.add_child(skirt)

	# 4. Towering rising column stem (fiery base -> dark boiling smoke!)
	var stem := GPUParticles3D.new()
	stem.emitting = true
	stem.one_shot = true
	stem.explosiveness = 0.35
	stem.amount = maxi(24, int(52 * pscale))
	stem.lifetime = 3.4
	var st_pm := ParticleProcessMaterial.new()
	st_pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
	st_pm.emission_sphere_radius = 1.05
	st_pm.direction = Vector3(0, 1, 0)
	st_pm.spread = 14.0
	st_pm.initial_velocity_min = 3.8
	st_pm.initial_velocity_max = 6.2
	st_pm.gravity = Vector3(0, 1.35, 0)
	st_pm.damping_min = 0.55
	st_pm.damping_max = 1.15
	st_pm.scale_min = 1.4
	st_pm.scale_max = 2.7
	st_pm.angle_min = -180.0
	st_pm.angle_max = 180.0
	st_pm.angular_velocity_min = -28.0
	st_pm.angular_velocity_max = 28.0
	st_pm.color_ramp = _fire_ramp
	stem.process_material = st_pm
	var st_q := QuadMesh.new()
	st_q.size = Vector2(2.0, 2.0)
	st_q.material = cloud_mat
	stem.draw_pass_1 = st_q
	holder.add_child(stem)

	# 5. Massive churning toroidal mushroom cap! (rises up at y=6.2 then rolls wide)
	var cap := GPUParticles3D.new()
	cap.position = Vector3(0.0, 5.2, 0.0)
	cap.emitting = true
	cap.one_shot = true
	cap.explosiveness = 0.62
	cap.amount = maxi(36, int(76 * pscale))
	cap.lifetime = 4.2
	var cp_pm := ParticleProcessMaterial.new()
	cp_pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	cp_pm.emission_ring_axis = Vector3(0, 1, 0)
	cp_pm.emission_ring_radius = 2.6
	cp_pm.emission_ring_inner_radius = 0.5
	cp_pm.emission_ring_height = 1.3
	cp_pm.direction = Vector3(0, 0.65, 0)
	cp_pm.spread = 82.0
	cp_pm.initial_velocity_min = 1.8
	cp_pm.initial_velocity_max = 3.9
	cp_pm.gravity = Vector3(0, 0.85, 0)
	cp_pm.damping_min = 0.85
	cp_pm.damping_max = 1.45
	cp_pm.scale_min = 2.2
	cp_pm.scale_max = 4.1
	cp_pm.angle_min = -180.0
	cp_pm.angle_max = 180.0
	cp_pm.angular_velocity_min = -32.0
	cp_pm.angular_velocity_max = 32.0
	cp_pm.color_ramp = _fire_ramp
	cap.process_material = cp_pm
	var cp_q := QuadMesh.new()
	cp_q.size = Vector2(2.3, 2.3)
	cp_q.material = cloud_mat
	cap.draw_pass_1 = cp_q
	holder.add_child(cap)

	# 6. Wilson white condensation shock collar ring around upper stem
	var collar := MeshInstance3D.new()
	collar.mesh = _ring_mesh
	collar.position = Vector3(0.0, 3.8, 0.0)
	collar.scale = Vector3(1.4, 0.35, 1.4)
	var cmat := StandardMaterial3D.new()
	cmat.albedo_color = Color(0.95, 0.96, 0.98, 0.62)
	cmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	cmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	collar.material_override = cmat
	holder.add_child(collar)

	var tw := holder.create_tween()
	tw.set_parallel(true)
	tw.tween_property(dome, "scale", Vector3(4.6, 3.6, 4.6), 0.55).set_trans(Tween.TRANS_EXPO).set_ease(Tween.EASE_OUT)
	tw.tween_property(dmat, "albedo_color:a", 0.0, 0.72)
	tw.tween_property(nlight, "light_energy", 0.0, 2.4)
	tw.tween_property(collar, "scale", Vector3(4.8, 0.52, 4.8), 1.45).set_ease(Tween.EASE_OUT)
	tw.tween_property(cmat, "albedo_color:a", 0.0, 1.55)
	tw.tween_property(cap, "position:y", 7.8, 2.8).set_ease(Tween.EASE_OUT)
	tw.chain().tween_interval(3.0)
	tw.chain().tween_callback(holder.queue_free)


func add_scorch_stain(pos: Vector3, rad: float, tint: Color = Color(0.08, 0.07, 0.06, 0.72)) -> void:
	var root := _ensure_fx_root()
	var max_decals := get_max_scorch_decals()
	while _scorch_pool.size() >= max_decals:
		var old: MeshInstance3D = _scorch_pool.pop_front()
		if is_instance_valid(old):
			old.queue_free()

	var sc := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(rad * 2.1, rad * 2.1)
	sc.mesh = pm
	sc.position = Vector3(pos.x, 0.024, pos.z)
	sc.rotation_degrees = Vector3(0.0, randf_range(0.0, 360.0), 0.0)
	sc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = get_scorch_texture()
	mat.albedo_color = tint
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sc.material_override = mat
	root.add_child(sc)
	_scorch_pool.append(sc)

	var tw := sc.create_tween()
	tw.tween_interval(SCORCH_LIFETIME * 0.6)
	tw.tween_property(mat, "albedo_color:a", 0.0, SCORCH_LIFETIME * 0.4)
	tw.tween_callback(func():
		_scorch_pool.erase(sc)
		if is_instance_valid(sc):
			sc.queue_free()
	)


func spawn_lightning_arc(from_pos: Vector3, to_pos: Vector3, col: Color = Color("#22d3ee"), duration: float = 0.24, segments: int = 7) -> void:
	## Animated jagged ImmediateMesh branching lightning bolt!
	var root := _ensure_fx_root()
	var im := ImmediateMesh.new()
	im.surface_begin(Mesh.PRIMITIVE_LINE_STRIP)
	var diff := to_pos - from_pos
	var perp := diff.cross(Vector3.UP).normalized()
	if perp.length_squared() < 0.01:
		perp = Vector3.RIGHT
	for i in range(segments + 1):
		var u := float(i) / float(segments)
		var pt := from_pos.lerp(to_pos, u)
		if i > 0 and i < segments:
			pt += perp * randf_range(-0.65, 0.65) + Vector3(0.0, randf_range(-0.28, 0.28), 0.0)
		im.surface_add_vertex(pt)
	im.surface_end()

	var mi := MeshInstance3D.new()
	mi.mesh = im
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col.lightened(0.4)
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 4.6
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mi.material_override = mat
	root.add_child(mi)
	var tw := mi.create_tween()
	tw.tween_property(mat, "albedo_color:a", 0.0, duration)
	tw.tween_callback(mi.queue_free)


func spawn_muzzle_ring(pos: Vector3, dir: Vector3, col: Color = Color("#d8c298")) -> void:
	var root := _ensure_fx_root()
	var r := MeshInstance3D.new()
	r.mesh = _ring_mesh
	r.scale = Vector3(0.18, 0.18, 0.18)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(col.r, col.g, col.b, 0.72)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	r.material_override = mat
	root.add_child(r)
	r.look_at_from_position(pos, pos + dir, Vector3.UP)
	var tw := r.create_tween()
	tw.set_parallel(true)
	tw.tween_property(r, "scale", Vector3(0.75, 0.75, 0.2), 0.24)
	tw.tween_property(mat, "albedo_color:a", 0.0, 0.26)
	tw.chain().tween_callback(r.queue_free)


func spawn_trail_puff(pos: Vector3, col: Color, size: float = 0.22, life: float = 0.26, emissive: bool = false) -> void:
	if GraphicsSettings.current_tier == GraphicsSettings.Tier.NO_LIGHTING:
		return
	var root := _ensure_fx_root()
	var m := MeshInstance3D.new()
	m.mesh = _sphere_mesh
	m.position = pos
	m.scale = Vector3.ONE * size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	if emissive:
		mat.emission_enabled = true
		mat.emission = col
		mat.emission_energy_multiplier = 2.6
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.material_override = mat
	root.add_child(m)
	var tw := m.create_tween()
	tw.set_parallel(true)
	tw.tween_property(m, "scale", Vector3.ONE * (size * 0.18), life)
	tw.tween_property(mat, "albedo_color:a", 0.0, life)
	tw.chain().tween_callback(m.queue_free)


func spawn_fallout_motes(pos: Vector3, radius: float = 5.5, col: Color = Color("#84cc16")) -> void:
	var root := _ensure_fx_root()
	var motes := GPUParticles3D.new()
	motes.position = Vector3(pos.x, 1.2, pos.z)
	motes.amount = maxi(8, int(24 * get_particle_scale()))
	motes.lifetime = 3.2
	motes.one_shot = true
	motes.explosiveness = 0.35
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(radius * 0.7, 0.8, radius * 0.7)
	pm.direction = Vector3(0.1, 1.0, 0.0)
	pm.initial_velocity_min = 0.4
	pm.initial_velocity_max = 1.2
	pm.gravity = Vector3(0, -0.25, 0)
	pm.scale_min = 0.09
	pm.scale_max = 0.22
	pm.color = col
	motes.process_material = pm
	var sm := BoxMesh.new()
	sm.size = Vector3.ONE
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 2.4
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	sm.material = mat
	motes.draw_pass_1 = sm
	root.add_child(motes)
	var tw := motes.create_tween()
	tw.tween_interval(4.2)
	tw.tween_callback(motes.queue_free)


func spawn_warning_ring(pos: Vector3, radius: float, duration: float, tint: Color = Color("#ef4444"), use_flare: bool = false) -> void:
	var root := _ensure_fx_root()
	var holder := Node3D.new()
	holder.position = Vector3(pos.x, 0.04, pos.z)
	root.add_child(holder)

	var ring := MeshInstance3D.new()
	ring.mesh = _ring_mesh
	ring.scale = Vector3(radius, 0.25, radius)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(tint.r, tint.g, tint.b, 0.88)
	rmat.emission_enabled = true
	rmat.emission = tint
	rmat.emission_energy_multiplier = 2.6
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material_override = rmat
	holder.add_child(ring)

	var fill := MeshInstance3D.new()
	fill.mesh = _disc_mesh
	fill.scale = Vector3(0.08, 0.2, 0.08)
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(tint.r, tint.g, tint.b, 0.28)
	fmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	fmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	fill.material_override = fmat
	holder.add_child(fill)

	if use_flare and ResourceLoader.exists("res://assets/projectiles/prop_target_flare.glb"):
		var fsc := load("res://assets/projectiles/prop_target_flare.glb") as PackedScene
		if fsc != null:
			var flare := fsc.instantiate()
			holder.add_child(flare)

	var tw := holder.create_tween()
	tw.set_parallel(true)
	tw.tween_property(fill, "scale", Vector3(radius, 0.2, radius), duration)
	tw.chain().tween_callback(holder.queue_free)


func spawn_hazard_zone(
	origin: Vector3,
	radius: float,
	duration: float,
	dps: float,
	slow_factor: float,
	color: Color,
	owner_id: int,
	kind: String = "fire"
) -> void:
	var root := _ensure_fx_root()
	var zone := Node3D.new()
	zone.position = Vector3(origin.x, 0.04, origin.z)
	root.add_child(zone)

	var disc := MeshInstance3D.new()
	disc.mesh = _disc_mesh
	disc.scale = Vector3(radius, 0.3, radius)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(color.r, color.g, color.b, 0.56)
	mat.emission_enabled = true
	mat.emission = color
	mat.emission_energy_multiplier = 2.0
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	disc.material_override = mat
	zone.add_child(disc)

	if kind == "rad" and ResourceLoader.exists("res://assets/projectiles/prop_rad_zone_beaker.glb"):
		var sc := load("res://assets/projectiles/prop_rad_zone_beaker.glb") as PackedScene
		if sc != null:
			zone.add_child(sc.instantiate())

	var timer := Timer.new()
	timer.wait_time = 0.25
	timer.autostart = true
	zone.add_child(timer)
	var state := {"left": duration}
	timer.timeout.connect(func():
		state.left -= 0.25
		if state.left <= 0.0:
			timer.stop()
			var tw := zone.create_tween()
			tw.tween_property(mat, "albedo_color:a", 0.0, 0.35)
			tw.tween_callback(zone.queue_free)
			return
		for node in get_tree().get_nodes_in_group("tanks"):
			if not (node is TankController):
				continue
			var t := node as TankController
			if not t.is_alive() or t.player_id == owner_id:
				continue
			var d2 := Vector2(t.global_position.x - zone.position.x, t.global_position.z - zone.position.z).length()
			if d2 <= radius + 0.5:
				t.take_damage(dps * 0.25, owner_id)
				if slow_factor < 1.0:
					t.apply_slow(slow_factor, 0.38)
	)


func spawn_mine(
	origin: Vector3,
	model_path: String,
	owner_id: int,
	radius: float,
	damage: float,
	stun_sec: float,
	tint: Color,
	is_emp: bool = false
) -> void:
	var root := _ensure_fx_root()
	var mine := Node3D.new()
	mine.position = Vector3(origin.x, 0.02, origin.z)
	root.add_child(mine)

	if ResourceLoader.exists(model_path):
		var sc := load(model_path) as PackedScene
		if sc != null:
			mine.add_child(sc.instantiate())
	else:
		var fb := MeshInstance3D.new()
		fb.mesh = _disc_mesh
		fb.scale = Vector3(0.42, 3.0, 0.42)
		mine.add_child(fb)

	var ring := MeshInstance3D.new()
	ring.mesh = _ring_mesh
	ring.position = Vector3(0, 0.06, 0)
	ring.scale = Vector3(0.55, 0.2, 0.55)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = Color(tint.r, tint.g, tint.b, 0.72)
	rmat.emission_enabled = true
	rmat.emission = tint
	rmat.emission_energy_multiplier = 2.2
	rmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material_override = rmat
	mine.add_child(ring)

	var t := Timer.new()
	t.wait_time = 0.12
	t.autostart = true
	mine.add_child(t)
	var st := {"age": 0.0}
	t.timeout.connect(func():
		st.age += 0.12
		ring.scale = Vector3.ONE * (0.55 + 0.18 * sin(st.age * 9.0))
		if st.age > 16.0:
			mine.queue_free()
			return
		if st.age < 0.45:
			return
		for node in get_tree().get_nodes_in_group("tanks"):
			if not (node is TankController):
				continue
			var tank := node as TankController
			if not tank.is_alive() or tank.player_id == owner_id:
				continue
			var d2 := Vector2(tank.global_position.x - mine.position.x, tank.global_position.z - mine.position.z).length()
			if d2 <= radius * 0.65:
				t.stop()
				explode(mine.position, radius, damage, 10.0 if not is_emp else 4.0, owner_id, tint, 1.0, 0.9, not is_emp)
				if is_emp:
					for n2 in get_tree().get_nodes_in_group("tanks"):
						if n2 is TankController and n2.player_id != owner_id and n2.is_alive():
							var d3 := Vector2(n2.global_position.x - mine.position.x, n2.global_position.z - mine.position.z).length()
							if d3 <= radius + 0.7:
								n2.apply_stun(stun_sec)
				else:
					spawn_hazard_zone(mine.position, radius * 0.7, 2.5, 1.1, 1.0, Color("#ff6b1a"), owner_id, "fire")
				mine.queue_free()
				return
	)


func spawn_smoke_cloud(origin: Vector3, radius: float = 2.6, duration: float = 2.8) -> void:
	var root := _ensure_fx_root()
	var holder := Node3D.new()
	holder.position = Vector3(origin.x, 0.65, origin.z)
	root.add_child(holder)

	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.55, 0.48, 0.68, 0.80)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.roughness = 0.92
	var cnt := maxi(4, int(6 * get_particle_scale()))
	for i in range(cnt):
		var puff := MeshInstance3D.new()
		puff.mesh = _sphere_mesh
		var ang := i * TAU / float(cnt)
		puff.position = Vector3(cos(ang) * radius * 0.38, randf_range(-0.1, 0.35), sin(ang) * radius * 0.38)
		puff.scale = Vector3.ONE * randf_range(0.65, 1.05)
		puff.material_override = mat
		holder.add_child(puff)

	var tw := holder.create_tween()
	tw.set_parallel(true)
	tw.tween_property(holder, "scale", Vector3.ONE * 1.35, duration)
	tw.tween_interval(duration * 0.55)
	tw.chain().tween_property(mat, "albedo_color:a", 0.0, duration * 0.45)
	tw.chain().tween_callback(holder.queue_free)
