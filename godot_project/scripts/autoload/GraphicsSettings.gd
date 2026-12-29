extends Node
## 6-Tier Live Lighting & Performance Preset System (Godot 4.8 Forward+).
## Persists player selection to user://settings.cfg and applies dynamically in-place
## to WorldEnvironment, DirectionalLight3D, VoxelGI, RenderingServer, and ExplosionFactory.

signal tier_changed(tier: int)
signal split_sfx_changed(enabled: bool)
signal cam_mode_changed(frame_bots: bool)

enum Tier { NO_LIGHTING, LOW, MEDIUM, HIGH, ULTRA, PC_KILLER }

const TIER_LABELS := [
	"NO LIGHTING",
	"LOW",
	"MEDIUM",
	"HIGH",
	"ULTRA",
	"PC KILLER",
]

const SETTINGS_PATH := "user://settings.cfg"
const CFG_SECTION := "graphics"
const CFG_KEY := "lighting_tier"
const DEFAULT_TIER: int = Tier.ULTRA

var current_tier: int = DEFAULT_TIER
var max_dynamic_lights: int = 12
var split_phone_sfx: bool = true
var frame_bots_in_camera: bool = false


func _ready() -> void:
	load_settings()
	apply_current_settings()


func load_settings() -> void:
	var cfg := ConfigFile.new()
	var err := cfg.load(SETTINGS_PATH)
	if err == OK:
		var saved: int = int(cfg.get_value(CFG_SECTION, CFG_KEY, DEFAULT_TIER))
		current_tier = clampi(saved, Tier.NO_LIGHTING, Tier.PC_KILLER)
		split_phone_sfx = bool(cfg.get_value("audio", "split_phone_sfx", true))
		frame_bots_in_camera = bool(cfg.get_value("camera", "frame_bots", false))
	else:
		current_tier = DEFAULT_TIER
		split_phone_sfx = true
		frame_bots_in_camera = false


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH) # Preserve any other sections if present
	cfg.set_value(CFG_SECTION, CFG_KEY, current_tier)
	cfg.set_value("audio", "split_phone_sfx", split_phone_sfx)
	cfg.set_value("camera", "frame_bots", frame_bots_in_camera)
	cfg.save(SETTINGS_PATH)


func set_frame_bots_in_camera(enabled: bool) -> void:
	frame_bots_in_camera = enabled
	save_settings()
	cam_mode_changed.emit(frame_bots_in_camera)


func set_split_phone_sfx(enabled: bool) -> void:
	split_phone_sfx = enabled
	save_settings()
	split_sfx_changed.emit(split_phone_sfx)


func set_tier(new_tier: int, persist: bool = true) -> void:
	current_tier = clampi(new_tier, Tier.NO_LIGHTING, Tier.PC_KILLER)
	if persist:
		save_settings()
	apply_current_settings()
	tier_changed.emit(current_tier)


func _get_agx_tonemap_or_aces() -> int:
	if ClassDB.class_has_integer_constant("Environment", "TONE_MAPPER_AGX"):
		return ClassDB.class_get_integer_constant("Environment", "TONE_MAPPER_AGX")
	return Environment.TONE_MAPPER_ACES


func get_tier_label(tier: int = -1) -> String:
	var t := current_tier if tier < 0 else clampi(tier, Tier.NO_LIGHTING, Tier.PC_KILLER)
	return str(TIER_LABELS[t])


func get_tier_spec(tier: int) -> Dictionary:
	match tier:
		Tier.NO_LIGHTING:
			return {
				"shadows": false, "splits": DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS,
				"blend_splits": false, "shadow_normal_bias": 2.0, "shadow_bias": 0.06,
				"shadow_max_dist": 68.0, "shadow_fade_start": 0.85,
				"shadow_atlas": 1024, "shadow_quality": RenderingServer.SHADOW_QUALITY_HARD,
				"shadow_blur": 0.0, "specular": 0.0,
				"sun_energy": 0.72, "rim_energy": 0.42, "ambient_energy": 1.48,
				"voxel_gi": false, "voxel_gi_high": false,
				"sdfgi": false, "sdfgi_cascades": 4, "sdfgi_cell": 0.5, "sdfgi_energy": 1.0, "sdfgi_bounce": 0.5,
				"ssao": false, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_VERY_LOW, "ssao_radius": 1.0, "ssao_intensity": 0.0, "ssao_power": 1.35, "ssao_detail": 0.5,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW, "ssil_radius": 4.0, "ssil_intensity": 0.0,
				"ssr": false, "ssr_steps": 16,
				"fog_enabled": false, "fog_density": 0.0, "fog_begin": 45.0, "fog_end": 120.0, "fog_aerial": 0.0,
				"vol_fog": false, "vol_fog_density": 0.0, "vol_fog_length": 76.0, "vol_fog_aniso": 0.35, "vol_fog_ambient": 0.2,
				"glow": false, "glow_intensity": 0.0, "glow_bloom": 0.0,
				"tonemap": Environment.TONE_MAPPER_LINEAR, "tonemap_white": 4.0, "tonemap_exposure": 1.0,
				"adjust": false, "contrast": 1.0, "saturation": 1.0,
				"local_shadows_key": false, "local_shadows_all": false,
				"refl_probe": false, "refl_live": false,
				"msaa": Viewport.MSAA_DISABLED, "deband": false,
				"max_dynamic_lights": 0,
			}
		Tier.LOW:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS,
				"blend_splits": false, "shadow_normal_bias": 1.9, "shadow_bias": 0.05,
				"shadow_max_dist": 68.0, "shadow_fade_start": 0.85,
				"shadow_atlas": 2048, "shadow_quality": RenderingServer.SHADOW_QUALITY_HARD,
				"shadow_blur": 0.0, "specular": 0.65,
				"sun_energy": 1.60, "rim_energy": 0.35, "ambient_energy": 0.65,
				"voxel_gi": false, "voxel_gi_high": false,
				"sdfgi": false, "sdfgi_cascades": 4, "sdfgi_cell": 0.5, "sdfgi_energy": 1.0, "sdfgi_bounce": 0.5,
				"ssao": false, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_VERY_LOW, "ssao_radius": 1.0, "ssao_intensity": 0.0, "ssao_power": 1.35, "ssao_detail": 0.5,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW, "ssil_radius": 4.0, "ssil_intensity": 0.0,
				"ssr": false, "ssr_steps": 16,
				"fog_enabled": false, "fog_density": 0.0, "fog_begin": 45.0, "fog_end": 120.0, "fog_aerial": 0.0,
				"vol_fog": false, "vol_fog_density": 0.0, "vol_fog_length": 76.0, "vol_fog_aniso": 0.4, "vol_fog_ambient": 0.2,
				"glow": false, "glow_intensity": 0.0, "glow_bloom": 0.0,
				"tonemap": Environment.TONE_MAPPER_LINEAR, "tonemap_white": 4.5, "tonemap_exposure": 1.0,
				"adjust": false, "contrast": 1.0, "saturation": 1.0,
				"local_shadows_key": false, "local_shadows_all": false,
				"refl_probe": false, "refl_live": false,
				"msaa": Viewport.MSAA_DISABLED, "deband": false,
				"max_dynamic_lights": 2,
			}
		Tier.MEDIUM:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"blend_splits": true, "shadow_normal_bias": 1.8, "shadow_bias": 0.045,
				"shadow_max_dist": 68.0, "shadow_fade_start": 0.85,
				"shadow_atlas": 2048, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_LOW,
				"shadow_blur": 1.0, "specular": 0.90,
				"sun_energy": 1.80, "rim_energy": 0.38, "ambient_energy": 0.55,
				"voxel_gi": false, "voxel_gi_high": false,
				"sdfgi": false, "sdfgi_cascades": 4, "sdfgi_cell": 0.5, "sdfgi_energy": 1.0, "sdfgi_bounce": 0.5,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_LOW, "ssao_radius": 1.05, "ssao_intensity": 1.15, "ssao_power": 1.35, "ssao_detail": 0.5,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW, "ssil_radius": 4.0, "ssil_intensity": 0.0,
				"ssr": false, "ssr_steps": 16,
				"fog_enabled": true, "fog_density": 0.0028, "fog_begin": 40.0, "fog_end": 120.0, "fog_aerial": 0.22,
				"vol_fog": false, "vol_fog_density": 0.0, "vol_fog_length": 76.0, "vol_fog_aniso": 0.45, "vol_fog_ambient": 0.25,
				"glow": true, "glow_intensity": 0.22, "glow_bloom": 0.06,
				"tonemap": Environment.TONE_MAPPER_ACES, "tonemap_white": 5.5, "tonemap_exposure": 1.02,
				"adjust": false, "contrast": 1.02, "saturation": 1.0,
				"local_shadows_key": false, "local_shadows_all": false,
				"refl_probe": true, "refl_live": false,
				"msaa": Viewport.MSAA_2X, "deband": true,
				"max_dynamic_lights": 4,
			}
		Tier.HIGH:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"blend_splits": true, "shadow_normal_bias": 1.7, "shadow_bias": 0.04,
				"shadow_max_dist": 66.0, "shadow_fade_start": 0.86,
				"shadow_atlas": 4096, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM,
				"shadow_blur": 0.92, "specular": 1.0,
				"sun_energy": 2.95, "rim_energy": 0.42, "ambient_energy": 0.44,
				"voxel_gi": true, "voxel_gi_high": false,
				"sdfgi": false, "sdfgi_cascades": 4, "sdfgi_cell": 0.42, "sdfgi_energy": 1.0, "sdfgi_bounce": 0.5,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_MEDIUM, "ssao_radius": 0.95, "ssao_intensity": 1.75, "ssao_power": 1.40, "ssao_detail": 0.6,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW, "ssil_radius": 4.0, "ssil_intensity": 0.0,
				"ssr": false, "ssr_steps": 32,
				"fog_enabled": true, "fog_density": 0.0026, "fog_begin": 42.0, "fog_end": 120.0, "fog_aerial": 0.20,
				"vol_fog": false, "vol_fog_density": 0.0, "vol_fog_length": 76.0, "vol_fog_aniso": 0.55, "vol_fog_ambient": 0.3,
				"glow": true, "glow_intensity": 0.28, "glow_bloom": 0.10,
				"tonemap": Environment.TONE_MAPPER_ACES, "tonemap_white": 6.0, "tonemap_exposure": 1.03,
				"adjust": true, "contrast": 1.05, "saturation": 1.02,
				"local_shadows_key": false, "local_shadows_all": false,
				"refl_probe": true, "refl_live": false,
				"msaa": Viewport.MSAA_2X, "deband": true,
				"max_dynamic_lights": 8,
			}
		Tier.ULTRA:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"blend_splits": true, "shadow_normal_bias": 1.45, "shadow_bias": 0.032,
				"shadow_max_dist": 62.0, "shadow_fade_start": 0.87,
				"shadow_atlas": 8192, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_HIGH,
				"shadow_blur": 0.90, "specular": 1.0,
				"sun_energy": 3.20, "rim_energy": 0.40, "ambient_energy": 0.36,
				"voxel_gi": true, "voxel_gi_high": true,
				"sdfgi": true, "sdfgi_cascades": 4, "sdfgi_cell": 0.35, "sdfgi_energy": 1.15, "sdfgi_bounce": 0.62,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_HIGH, "ssao_radius": 0.82, "ssao_intensity": 2.15, "ssao_power": 1.50, "ssao_detail": 0.72,
				"ssil": true, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_MEDIUM, "ssil_radius": 3.8, "ssil_intensity": 1.15,
				"ssr": true, "ssr_steps": 48,
				"fog_enabled": true, "fog_density": 0.0024, "fog_begin": 44.0, "fog_end": 122.0, "fog_aerial": 0.18,
				"vol_fog": true, "vol_fog_density": 0.0032, "vol_fog_length": 88.0, "vol_fog_aniso": 0.66, "vol_fog_ambient": 0.30,
				"glow": true, "glow_intensity": 0.32, "glow_bloom": 0.10,
				"tonemap": Environment.TONE_MAPPER_ACES, "tonemap_white": 6.2, "tonemap_exposure": 1.04,
				"adjust": true, "contrast": 1.08, "saturation": 1.04,
				"local_shadows_key": true, "local_shadows_all": false,
				"refl_probe": true, "refl_live": false,
				"msaa": Viewport.MSAA_2X, "deband": true,
				"max_dynamic_lights": 12,
			}
		_: # Tier.PC_KILLER
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"blend_splits": true, "shadow_normal_bias": 1.15, "shadow_bias": 0.024,
				"shadow_max_dist": 56.0, "shadow_fade_start": 0.88,
				"shadow_atlas": 16384, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_ULTRA,
				"shadow_blur": 0.68, "specular": 1.0,
				"sun_energy": 3.45, "rim_energy": 0.32, "ambient_energy": 0.28,
				"voxel_gi": true, "voxel_gi_high": true,
				"sdfgi": true, "sdfgi_cascades": 6, "sdfgi_cell": 0.22, "sdfgi_energy": 1.32, "sdfgi_bounce": 0.78,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_ULTRA, "ssao_radius": 0.62, "ssao_intensity": 2.85, "ssao_power": 1.65, "ssao_detail": 0.85,
				"ssil": true, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_HIGH, "ssil_radius": 3.2, "ssil_intensity": 1.45,
				"ssr": true, "ssr_steps": 64,
				"fog_enabled": true, "fog_density": 0.0018, "fog_begin": 48.0, "fog_end": 128.0, "fog_aerial": 0.12,
				"vol_fog": true, "vol_fog_density": 0.0022, "vol_fog_length": 96.0, "vol_fog_aniso": 0.72, "vol_fog_ambient": 0.18,
				"glow": true, "glow_intensity": 0.34, "glow_bloom": 0.11,
				"tonemap": _get_agx_tonemap_or_aces(), "tonemap_white": 4.6, "tonemap_exposure": 1.12,
				"adjust": true, "contrast": 1.14, "saturation": 1.10,
				"local_shadows_key": true, "local_shadows_all": true,
				"refl_probe": true, "refl_live": true,
				"msaa": Viewport.MSAA_4X, "deband": true,
				"max_dynamic_lights": 24,
			}


func apply_current_settings() -> void:
	var sp := get_tier_spec(current_tier)
	max_dynamic_lights = int(sp.max_dynamic_lights)

	# RenderingServer global shadow & GI quality controls
	RenderingServer.directional_shadow_atlas_set_size(int(sp.shadow_atlas), true)
	RenderingServer.directional_soft_shadow_filter_set_quality(int(sp.shadow_quality))
	RenderingServer.positional_soft_shadow_filter_set_quality(int(sp.shadow_quality))
	RenderingServer.voxel_gi_set_quality(
		RenderingServer.VOXEL_GI_QUALITY_HIGH if bool(sp.voxel_gi_high) else RenderingServer.VOXEL_GI_QUALITY_LOW
	)
	RenderingServer.environment_set_ssao_quality(int(sp.ssao_quality), not bool(sp.ssao), 0.5, 2, 50.0, 300.0)
	RenderingServer.environment_set_ssil_quality(int(sp.ssil_quality), not bool(sp.ssil), 0.5, 4, 50.0, 300.0)

	# Viewport MSAA & debanding polish
	var vp: Viewport = get_viewport()
	if vp != null:
		vp.msaa_3d = int(sp.msaa)
		vp.use_debanding = bool(sp.deband)

	# Apply to live arena WorldEnvironment, DirectionalLight3Ds, local shadow lights, ReflectionProbe, and VoxelGI
	for node in get_tree().get_nodes_in_group("graphics_env"):
		if node is WorldEnvironment and (node as WorldEnvironment).environment != null:
			_apply_to_environment((node as WorldEnvironment).environment, sp)

	for node in get_tree().get_nodes_in_group("graphics_sun"):
		if node is DirectionalLight3D:
			var sun := node as DirectionalLight3D
			sun.shadow_enabled = bool(sp.shadows)
			sun.directional_shadow_mode = int(sp.splits)
			sun.directional_shadow_blend_splits = bool(sp.blend_splits)
			sun.directional_shadow_max_distance = float(sp.shadow_max_dist)
			sun.directional_shadow_fade_start = float(sp.shadow_fade_start)
			sun.shadow_normal_bias = float(sp.shadow_normal_bias)
			sun.shadow_bias = float(sp.shadow_bias)
			sun.shadow_blur = float(sp.shadow_blur)
			sun.light_specular = float(sp.specular)
			sun.light_energy = float(sp.sun_energy)

	for node in get_tree().get_nodes_in_group("graphics_rim"):
		if node is DirectionalLight3D:
			var rim := node as DirectionalLight3D
			rim.light_specular = float(sp.specular)
			rim.light_energy = float(sp.rim_energy)

	for node in get_tree().get_nodes_in_group("graphics_key_light"):
		if node is Light3D:
			(node as Light3D).shadow_enabled = bool(sp.local_shadows_key)

	for node in get_tree().get_nodes_in_group("graphics_local_light"):
		if node is Light3D:
			(node as Light3D).shadow_enabled = bool(sp.local_shadows_all)

	for node in get_tree().get_nodes_in_group("graphics_refl_probe"):
		if node is ReflectionProbe:
			var rp := node as ReflectionProbe
			rp.visible = bool(sp.refl_probe)
			if bool(sp.refl_live):
				rp.update_mode = ReflectionProbe.UPDATE_ALWAYS
				rp.enable_shadows = true
			else:
				rp.update_mode = ReflectionProbe.UPDATE_ONCE
				rp.enable_shadows = false

	for node in get_tree().get_nodes_in_group("graphics_voxel_gi"):
		if node is VoxelGI:
			(node as VoxelGI).visible = bool(sp.voxel_gi)


func _apply_to_environment(env: Environment, sp: Dictionary) -> void:
	env.ambient_light_energy = float(sp.ambient_energy)
	env.tonemap_mode = int(sp.tonemap)
	env.tonemap_exposure = float(sp.tonemap_exposure)
	env.tonemap_white = float(sp.tonemap_white)
	env.adjustment_enabled = bool(sp.adjust)
	env.adjustment_contrast = float(sp.contrast)
	env.adjustment_saturation = float(sp.saturation)
	env.glow_enabled = bool(sp.glow)
	env.glow_intensity = float(sp.glow_intensity)
	env.glow_bloom = float(sp.glow_bloom)
	env.glow_hdr_threshold = 0.95
	env.ssao_enabled = bool(sp.ssao)
	env.ssao_radius = float(sp.ssao_radius)
	env.ssao_intensity = float(sp.ssao_intensity)
	env.ssao_power = float(sp.ssao_power)
	env.ssao_detail = float(sp.ssao_detail)
	env.ssao_horizon = 0.06
	env.ssil_enabled = bool(sp.ssil)
	env.ssil_radius = float(sp.ssil_radius)
	env.ssil_intensity = float(sp.ssil_intensity)
	env.ssr_enabled = bool(sp.ssr)
	env.ssr_max_steps = int(sp.ssr_steps)
	env.ssr_fade_in = 0.15
	env.ssr_fade_out = 2.0
	env.ssr_depth_tolerance = 0.25
	env.fog_enabled = bool(sp.fog_enabled)
	env.fog_density = float(sp.fog_density)
	env.fog_depth_begin = float(sp.fog_begin)
	env.fog_depth_end = float(sp.fog_end)
	env.fog_aerial_perspective = float(sp.fog_aerial)
	env.volumetric_fog_enabled = bool(sp.vol_fog)
	env.volumetric_fog_density = float(sp.vol_fog_density)
	env.volumetric_fog_length = float(sp.vol_fog_length)
	env.volumetric_fog_anisotropy = float(sp.vol_fog_aniso)
	env.volumetric_fog_detail_spread = 1.6
	env.volumetric_fog_ambient_inject = float(sp.vol_fog_ambient)
	env.volumetric_fog_sky_affect = 0.24
	env.volumetric_fog_temporal_reprojection_enabled = true
	env.volumetric_fog_temporal_reprojection_amount = 0.90
	# Real-time multi-bounce SDFGI global illumination (no bake required!)
	env.sdfgi_enabled = bool(sp.sdfgi)
	env.sdfgi_use_occlusion = true
	env.sdfgi_read_sky_light = true
	env.sdfgi_cascades = int(sp.sdfgi_cascades)
	env.sdfgi_min_cell_size = float(sp.sdfgi_cell)
	env.sdfgi_energy = float(sp.sdfgi_energy)
	env.sdfgi_bounce_feedback = float(sp.sdfgi_bounce)
	env.sdfgi_normal_bias = 1.1
	env.sdfgi_probe_bias = 1.1
