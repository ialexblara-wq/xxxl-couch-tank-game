extends Node
## Zero-dependency procedural WAV SFX synthesizer autoload (Phase 3).
## Generates crisp, punchy 16-bit mono PCM AudioStreamWAV buffers in memory once on startup.
## Uses a pooled AudioStreamPlayer array with light rate-limiting so simultaneous booms never clip.

signal volume_changed(vol: float, is_muted: bool)

const MIX_RATE := 22050
const POOL_SIZE := 16
const MIN_RETRIGGER_MS := 35

var master_volume := 0.75
var muted := false

var _streams: Dictionary = {}
var _pool: Array[AudioStreamPlayer] = []
var _pool_idx := 0
var _last_played_ms: Dictionary = {}
var _master_bus_idx := -1


func _ready() -> void:
	_master_bus_idx = AudioServer.get_bus_index("Master")
	for i in range(POOL_SIZE):
		var p := AudioStreamPlayer.new()
		p.bus = "Master"
		add_child(p)
		_pool.append(p)
	_build_all_sfx()
	_apply_bus_volume()


func set_master_volume(val: float) -> void:
	master_volume = clampf(val, 0.0, 1.0)
	_apply_bus_volume()
	volume_changed.emit(master_volume, muted)


func set_muted(flag: bool) -> void:
	muted = flag
	_apply_bus_volume()
	volume_changed.emit(master_volume, muted)


func _apply_bus_volume() -> void:
	if _master_bus_idx < 0 or _master_bus_idx >= AudioServer.bus_count:
		return
	AudioServer.set_bus_mute(_master_bus_idx, muted or master_volume <= 0.001)
	var db := linear_to_db(maxf(0.001, master_volume))
	AudioServer.set_bus_volume_db(_master_bus_idx, db)


func has_sfx(sfx_name: String) -> bool:
	return _streams.has(sfx_name)


func play(sfx_name: String, vol_db: float = 0.0, pitch: float = 1.0) -> void:
	if muted or not _streams.has(sfx_name) or _pool.is_empty():
		return
	var now := Time.get_ticks_msec()
	var prev: int = int(_last_played_ms.get(sfx_name, -9999))
	if now - prev < MIN_RETRIGGER_MS:
		return
	_last_played_ms[sfx_name] = now

	var player := _pool[_pool_idx]
	_pool_idx = (_pool_idx + 1) % _pool.size()
	player.stream = _streams[sfx_name]
	player.volume_db = vol_db
	player.pitch_scale = clampf(pitch, 0.5, 2.0)
	player.play()


func play_explosion(radius: float) -> void:
	if radius >= 4.0:
		play("explosion_lg", 2.0, randf_range(0.88, 1.02))
	elif radius >= 2.0:
		play("explosion_md", 0.5, randf_range(0.92, 1.08))
	else:
		play("explosion_sm", -2.5, randf_range(0.95, 1.15))


func play_weapon(kind: String) -> void:
	match kind:
		"ap", "pulse_beam", "shadow_kunai":
			play("weapon_ap", -1.5, randf_range(0.96, 1.12))
		"shrapnel", "flak_airburst":
			play("weapon_shrapnel", -1.5, randf_range(0.94, 1.06))
		"thermite", "isotope_shell":
			play("weapon_thermite", -2.0, randf_range(0.92, 1.08))
		"acid_glob":
			play("acid_hose", -2.5, randf_range(0.95, 1.12))
		"dragons_breath":
			play("flamethrower_roar", -2.0, randf_range(1.05, 1.2))
		"breacher", "bunker_buster":
			play("weapon_breacher", 0.5, randf_range(0.92, 1.02))
		"ricochet", "skim_disc", "golden_ricochet":
			play("weapon_ricochet", -2.5, randf_range(0.96, 1.14))
		"micro_rocket":
			play("swarm_launch", -2.0, randf_range(1.12, 1.26))
		_:
			play("cannon_standard", -2.0, randf_range(0.94, 1.06))


func get_sfx_names() -> PackedStringArray:
	var out := PackedStringArray()
	for k in _streams.keys():
		out.append(str(k))
	return out


func _build_all_sfx() -> void:
	# Weapons
	_streams["cannon_standard"] = _gen_tone_noise(0.18, 165.0, 52.0, 0.35, 0.85, 0.004)
	_streams["weapon_ap"] = _gen_tone_noise(0.14, 920.0, 210.0, 0.42, 0.72, 0.002)
	_streams["weapon_shrapnel"] = _gen_multi_pop(0.20, 3)
	_streams["weapon_thermite"] = _gen_noise_sweep(0.28, 0.45, 0.12)
	_streams["weapon_breacher"] = _gen_tone_noise(0.32, 128.0, 34.0, 0.48, 0.95, 0.004)
	_streams["weapon_ricochet"] = _gen_fm_ping(0.22, 1180.0, 1740.0, 0.55)

	# Impacts & World
	_streams["tank_hit"] = _gen_tone_noise(0.12, 220.0, 75.0, 0.30, 0.72, 0.003)
	_streams["prop_crack"] = _gen_tone_noise(0.16, 460.0, 140.0, 0.58, 0.65, 0.002)
	_streams["prop_rubble"] = _gen_crumble(0.34)
	_streams["explosion_sm"] = _gen_tone_noise(0.24, 130.0, 36.0, 0.55, 0.78, 0.003)
	_streams["explosion_md"] = _gen_tone_noise(0.42, 112.0, 28.0, 0.65, 0.92, 0.004)
	_streams["explosion_lg"] = _gen_tone_noise(0.68, 92.0, 22.0, 0.72, 1.0, 0.005)
	_streams["pickup_ammo"] = _gen_arpeggio([523.25, 659.25], 0.08, 0.45)
	_streams["pickup_repair"] = _gen_arpeggio([440.0, 554.37, 659.25], 0.075, 0.45)
	_streams["pickup_ultra"] = _gen_arpeggio([392.0, 523.25, 783.99], 0.09, 0.50)

	# UI & Loop
	_streams["lobby_join"] = _gen_arpeggio([493.88, 739.99], 0.07, 0.38)
	_streams["tank_switch"] = _gen_tone_noise(0.055, 680.0, 420.0, 0.14, 0.35, 0.001)
	_streams["countdown_tick"] = _gen_pure_tone(0.16, 587.33, 0.48)
	_streams["countdown_go"] = _gen_arpeggio([880.0, 1174.66], 0.12, 0.58)
	_streams["super_ready"] = _gen_arpeggio([587.33, 880.0], 0.07, 0.34)
	_streams["ultra_ready"] = _gen_arpeggio([523.25, 659.25, 783.99, 1046.5], 0.07, 0.48)
	_streams["cli_tick"] = _gen_pure_tone(0.03, 1420.0, 0.25)
	_streams["radar_lock"] = _gen_arpeggio([987.77, 1318.51], 0.06, 0.42)
	_streams["round_win"] = _gen_arpeggio([392.0, 523.25, 659.25, 783.99], 0.12, 0.55)
	_streams["match_win"] = _gen_arpeggio([392.0, 523.25, 659.25, 783.99, 1046.5], 0.14, 0.62)
	_streams["koth_tick"] = _gen_pure_tone(0.06, 784.0, 0.24)
	_streams["ninja_blink"] = _gen_noise_sweep(0.18, 0.48, 0.35)
	_streams["ninja_unsheathe"] = _gen_fm_ping(0.26, 1680.0, 2940.0, 0.52)
	_streams["ninja_sheathe"] = _gen_arpeggio([1568.0, 2093.0], 0.032, 0.42)
	_streams["ninja_split"] = _gen_tone_noise(0.28, 320.0, 42.0, 0.52, 0.92, 0.002)
	_streams["revolver_fan"] = _gen_tone_noise(0.11, 560.0, 140.0, 0.48, 0.72, 0.002)
	_streams["flamethrower_roar"] = _gen_noise_sweep(0.32, 0.52, 0.65)
	_streams["katana_slash"] = _gen_fm_ping(0.20, 1420.0, 2600.0, 0.48)
	_streams["chain_lightning"] = _gen_multi_pop(0.22, 4)
	_streams["sawblade_whirr"] = _gen_fm_ping(0.28, 420.0, 880.0, 0.46)
	_streams["orbital_laser"] = _gen_tone_noise(0.55, 220.0, 95.0, 0.38, 0.88, 0.01)
	_streams["nuke_siren"] = _gen_arpeggio([440.0, 622.25, 440.0, 622.25], 0.14, 0.46)
	_streams["nuke_boom"] = _gen_tone_noise(0.85, 86.0, 18.0, 0.76, 1.0, 0.006)
	_streams["rad_geiger"] = _gen_multi_pop(1.15, 14)
	_streams["rail_wallbang"] = _gen_tone_noise(0.38, 1280.0, 140.0, 0.42, 0.94, 0.003)
	_streams["water_splash"] = _gen_noise_sweep(0.24, 0.42, 0.48)
	_streams["ultra_alert"] = _gen_arpeggio([523.25, 783.99, 659.25, 1046.5], 0.09, 0.42)
	_streams["earthshaker_slam"] = _gen_tone_noise(0.45, 118.0, 24.0, 0.62, 0.98, 0.004)
	_streams["acid_hose"] = _gen_noise_sweep(0.26, 0.42, 0.22)
	_streams["swarm_launch"] = _gen_multi_pop(0.24, 5)


func _pack_wav(samples: PackedFloat32Array) -> AudioStreamWAV:
	var n := samples.size()
	var data := PackedByteArray()
	data.resize(n * 2)
	for i in range(n):
		var s := clampf(samples[i], -1.0, 1.0)
		var iv := int(roundf(s * 32767.0))
		data.encode_s16(i * 2, iv)
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = MIX_RATE
	wav.stereo = false
	wav.data = data
	return wav


func _gen_tone_noise(dur: float, f_start: float, f_end: float, noise_mix: float, gain: float, attack: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	var phase := 0.0
	var rng := RandomNumberGenerator.new()
	rng.seed = int(f_start * 13.0 + dur * 997.0)
	var lp := 0.0
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var u := t / dur
		var freq := lerpf(f_start, f_end, pow(u, 0.6))
		phase += TAU * freq / float(MIX_RATE)
		var env := minf(1.0, t / maxf(0.001, attack)) * pow(1.0 - u, 1.85)
		var tone := sin(phase) * (1.0 - noise_mix)
		var nz := rng.randf_range(-1.0, 1.0)
		lp = lp * 0.55 + nz * 0.45
		out[i] = (tone + lp * noise_mix) * env * gain
	return _pack_wav(out)


func _gen_pure_tone(dur: float, freq: float, gain: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var u := t / dur
		var env := minf(1.0, t / 0.006) * pow(1.0 - u, 1.6)
		out[i] = (sin(TAU * freq * t) * 0.8 + sin(TAU * freq * 2.0 * t) * 0.2) * env * gain
	return _pack_wav(out)


func _gen_fm_ping(dur: float, f_base: float, f_mod: float, gain: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var u := t / dur
		var env := minf(1.0, t / 0.003) * pow(1.0 - u, 2.2)
		var mod := sin(TAU * f_mod * t) * 2.4 * (1.0 - u)
		out[i] = sin(TAU * (f_base + u * 340.0) * t + mod) * env * gain
	return _pack_wav(out)


func _gen_noise_sweep(dur: float, gain: float, smooth: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 4099
	var prev := 0.0
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var u := t / dur
		var nz := rng.randf_range(-1.0, 1.0)
		prev = prev * smooth + nz * (1.0 - smooth)
		var env := minf(1.0, t / 0.015) * pow(1.0 - u, 1.2)
		out[i] = (nz - prev * 0.5) * env * gain
	return _pack_wav(out)


func _gen_multi_pop(dur: float, count: int) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 777
	var step := dur / float(count)
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var val := 0.0
		for k in range(count):
			var dt := t - float(k) * step * 0.72
			if dt >= 0.0 and dt < 0.075:
				var u := dt / 0.075
				var f := lerpf(560.0 - k * 80.0, 110.0, u)
				val += (sin(TAU * f * dt) * 0.55 + rng.randf_range(-0.45, 0.45)) * pow(1.0 - u, 2.0) * 0.52
		out[i] = val
	return _pack_wav(out)


func _gen_crumble(dur: float) -> AudioStreamWAV:
	var n := int(dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	var rng := RandomNumberGenerator.new()
	rng.seed = 31337
	var lp := 0.0
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var u := t / dur
		var nz := rng.randf_range(-1.0, 1.0)
		lp = lp * 0.72 + nz * 0.28
		var grit := 0.55 + 0.45 * absf(sin(t * 92.0 + lp * 3.0))
		var env := minf(1.0, t / 0.005) * pow(1.0 - u, 1.4)
		out[i] = lp * grit * env * 0.85
	return _pack_wav(out)


func _gen_arpeggio(freqs: Array, note_dur: float, gain: float) -> AudioStreamWAV:
	var total_dur := note_dur * float(freqs.size()) + 0.14
	var n := int(total_dur * MIX_RATE)
	var out := PackedFloat32Array()
	out.resize(n)
	for i in range(n):
		var t := float(i) / float(MIX_RATE)
		var sample := 0.0
		for idx in range(freqs.size()):
			var f := float(freqs[idx])
			var start_t := float(idx) * note_dur
			if t >= start_t:
				var dt := t - start_t
				var tail := 0.22 if idx == freqs.size() - 1 else (note_dur * 1.4)
				if dt < tail:
					var u := dt / tail
					var env := minf(1.0, dt / 0.008) * pow(1.0 - u, 1.55)
					sample += (sin(TAU * f * dt) * 0.75 + sin(TAU * f * 2.0 * dt) * 0.25) * env * gain
		out[i] = clampf(sample, -1.0, 1.0)
	return _pack_wav(out)
