extends Node
## 6-Tier Live Lighting & Performance Preset System (Godot 4.8 Forward+).
## Persists player selection to user://settings.cfg and applies dynamically in-place
## to WorldEnvironment, DirectionalLight3D, VoxelGI, RenderingServer, and ExplosionFactory.

signal tier_changed(tier: int)
signal split_sfx_changed(enabled: bool)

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
	else:
		current_tier = DEFAULT_TIER
		split_phone_sfx = true


func save_settings() -> void:
	var cfg := ConfigFile.new()
	cfg.load(SETTINGS_PATH) # Preserve any other sections if present
	cfg.set_value(CFG_SECTION, CFG_KEY, current_tier)
	cfg.set_value("audio", "split_phone_sfx", split_phone_sfx)
	cfg.save(SETTINGS_PATH)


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


func get_tier_label(tier: int = -1) -> String:
	var t := current_tier if tier < 0 else clampi(tier, Tier.NO_LIGHTING, Tier.PC_KILLER)
	return str(TIER_LABELS[t])


func get_tier_spec(tier: int) -> Dictionary:
	match tier:
		Tier.NO_LIGHTING:
			return {
				"shadows": false, "splits": DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS,
				"shadow_atlas": 1024, "shadow_quality": RenderingServer.SHADOW_QUALITY_HARD,
				"shadow_blur": 0.0, "specular": 0.0,
				"sun_energy": 0.72, "rim_energy": 0.42, "ambient_energy": 1.48,
				"voxel_gi": false, "voxel_gi_high": false, "sdfgi": false,
				"ssao": false, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_VERY_LOW,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW,
				"ssr": false, "ssr_steps": 16,
				"vol_fog": false, "vol_fog_density": 0.0,
				"glow": false, "glow_intensity": 0.0, "glow_bloom": 0.0,
				"tonemap": Environment.TONE_MAPPER_LINEAR,
				"max_dynamic_lights": 0,
			}
		Tier.LOW:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS,
				"shadow_atlas": 2048, "shadow_quality": RenderingServer.SHADOW_QUALITY_HARD,
				"shadow_blur": 0.0, "specular": 0.65,
				"sun_energy": 1.55, "rim_energy": 0.35, "ambient_energy": 0.68,
				"voxel_gi": false, "voxel_gi_high": false, "sdfgi": false,
				"ssao": false, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_VERY_LOW,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW,
				"ssr": false, "ssr_steps": 16,
				"vol_fog": false, "vol_fog_density": 0.0,
				"glow": false, "glow_intensity": 0.0, "glow_bloom": 0.0,
				"tonemap": Environment.TONE_MAPPER_LINEAR,
				"max_dynamic_lights": 2,
			}
		Tier.MEDIUM:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"shadow_atlas": 2048, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_LOW,
				"shadow_blur": 1.0, "specular": 0.90,
				"sun_energy": 1.65, "rim_energy": 0.40, "ambient_energy": 0.62,
				"voxel_gi": false, "voxel_gi_high": false, "sdfgi": false,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_LOW,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW,
				"ssr": false, "ssr_steps": 16,
				"vol_fog": false, "vol_fog_density": 0.0,
				"glow": true, "glow_intensity": 0.24, "glow_bloom": 0.08,
				"tonemap": Environment.TONE_MAPPER_ACES,
				"max_dynamic_lights": 4,
			}
		Tier.HIGH:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"shadow_atlas": 4096, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM,
				"shadow_blur": 1.25, "specular": 1.0,
				"sun_energy": 1.75, "rim_energy": 0.44, "ambient_energy": 0.56,
				"voxel_gi": true, "voxel_gi_high": false, "sdfgi": false,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_MEDIUM,
				"ssil": false, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_VERY_LOW,
				"ssr": false, "ssr_steps": 32,
				"vol_fog": false, "vol_fog_density": 0.0,
				"glow": true, "glow_intensity": 0.36, "glow_bloom": 0.14,
				"tonemap": Environment.TONE_MAPPER_ACES,
				"max_dynamic_lights": 8,
			}
		Tier.ULTRA:
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"shadow_atlas": 4096, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_HIGH,
				"shadow_blur": 1.45, "specular": 1.0,
				"sun_energy": 1.82, "rim_energy": 0.48, "ambient_energy": 0.52,
				"voxel_gi": true, "voxel_gi_high": true, "sdfgi": false,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_HIGH,
				"ssil": true, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_MEDIUM,
				"ssr": true, "ssr_steps": 32,
				"vol_fog": true, "vol_fog_density": 0.004,
				"glow": true, "glow_intensity": 0.44, "glow_bloom": 0.18,
				"tonemap": Environment.TONE_MAPPER_ACES,
				"max_dynamic_lights": 12,
			}
		_: # Tier.PC_KILLER
			return {
				"shadows": true, "splits": DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS,
				"shadow_atlas": 8192, "shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_ULTRA,
				"shadow_blur": 1.65, "specular": 1.0,
				"sun_energy": 1.92, "rim_energy": 0.54, "ambient_energy": 0.48,
				"voxel_gi": true, "voxel_gi_high": true, "sdfgi": true,
				"ssao": true, "ssao_quality": RenderingServer.ENV_SSAO_QUALITY_ULTRA,
				"ssil": true, "ssil_quality": RenderingServer.ENV_SSIL_QUALITY_HIGH,
				"ssr": true, "ssr_steps": 64,
				"vol_fog": true, "vol_fog_density": 0.0085,
				"glow": true, "glow_intensity": 0.62, "glow_bloom": 0.24,
				"tonemap": Environment.TONE_MAPPER_ACES,
				"max_dynamic_lights": 24,
			}


func apply_current_settings() -> void:
	var sp := get_tier_spec(current_tier)
	max_dynamic_lights = int(sp.max_dynamic_lights)

	# RenderingServer global shadow & GI quality controls
	RenderingServer.directional_shadow_atlas_set_size(int(sp.shadow_atlas), true)
	RenderingServer.directional_soft_shadow_filter_set_quality(int(sp.shadow_quality))
	RenderingServer.voxel_gi_set_quality(
		RenderingServer.VOXEL_GI_QUALITY_HIGH if bool(sp.voxel_gi_high) else RenderingServer.VOXEL_GI_QUALITY_LOW
	)
	RenderingServer.environment_set_ssao_quality(int(sp.ssao_quality), not bool(sp.ssao), 0.5, 2, 50.0, 300.0)
	RenderingServer.environment_set_ssil_quality(int(sp.ssil_quality), not bool(sp.ssil), 0.5, 4, 50.0, 300.0)

	# Apply to live arena WorldEnvironment, DirectionalLight3Ds, and any VoxelGI nodes
	for node in get_tree().get_nodes_in_group("graphics_env"):
		if node is WorldEnvironment and (node as WorldEnvironment).environment != null:
			_apply_to_environment((node as WorldEnvironment).environment, sp)

	for node in get_tree().get_nodes_in_group("graphics_sun"):
		if node is DirectionalLight3D:
			var sun := node as DirectionalLight3D
			sun.shadow_enabled = bool(sp.shadows)
			sun.directional_shadow_mode = int(sp.splits)
			sun.shadow_blur = float(sp.shadow_blur)
			sun.light_specular = float(sp.specular)
			sun.light_energy = float(sp.sun_energy)

	for node in get_tree().get_nodes_in_group("graphics_rim"):
		if node is DirectionalLight3D:
			var rim := node as DirectionalLight3D
			rim.light_specular = float(sp.specular)
			rim.light_energy = float(sp.rim_energy)

	for node in get_tree().get_nodes_in_group("graphics_voxel_gi"):
		if node is VoxelGI:
			(node as VoxelGI).visible = bool(sp.voxel_gi)


func _apply_to_environment(env: Environment, sp: Dictionary) -> void:
	env.ambient_light_energy = float(sp.ambient_energy)
	env.tonemap_mode = int(sp.tonemap)
	env.glow_enabled = bool(sp.glow)
	env.glow_intensity = float(sp.glow_intensity)
	env.glow_bloom = float(sp.glow_bloom)
	env.ssao_enabled = bool(sp.ssao)
	env.ssao_radius = 1.0
	env.ssao_intensity = 1.65 if current_tier >= Tier.HIGH else 1.1
	env.ssil_enabled = bool(sp.ssil)
	env.ssil_intensity = 0.85
	env.ssr_enabled = bool(sp.ssr)
	env.ssr_max_steps = int(sp.ssr_steps)
	env.volumetric_fog_enabled = bool(sp.vol_fog)
	env.volumetric_fog_density = float(sp.vol_fog_density)
	env.volumetric_fog_length = 72.0
	env.sdfgi_enabled = bool(sp.sdfgi)
