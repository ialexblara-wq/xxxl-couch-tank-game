extends Node
## Global match state machine (LOBBY -> COUNTDOWN -> PLAYING -> ROUND_OVER -> MATCH_OVER),
## 3 match modes (Last Tank Standing, Deathmatch, King of the Hill),
## 10-tank roster metadata, player sessions, stats, and colors (P1-P8).

signal roster_changed
signal player_joined(player_id: int)
signal player_updated(player_id: int)
signal player_left(player_id: int)
signal match_phase_changed(new_phase: String)
signal match_config_changed
signal kill_feed_event(killer_id: int, killer_tank: String, victim_id: int, victim_tank: String)
signal ability_cast_event(player_id: int, tank_name: String, ability_name: String, is_ultra: bool, color_hex: String)
signal stats_updated

enum BotDifficulty { NEWBIE, NORMAL, PRO, EXPERT }
const BOT_DIFF_LABELS := ["NEWBIE", "NORMAL", "PRO", "EXPERT"]

enum Phase { LOBBY, COUNTDOWN, PLAYING, ROUND_OVER, MATCH_OVER }
enum MatchMode { LAST_TANK_STANDING, DEATHMATCH, KING_OF_THE_HILL, ZOMBIES, TDM, CONQUEST }
enum MapId { FOREST_SAWMILL, OUTPOST_BASTION, RAIL_YARD, BAYOU_SWAMP, ALPINE_SNOW, INDUSTRIAL_YARD }

const TEAM_NAMES := ["RED", "BLUE", "PURPLE", "YELLOW"]
const TEAM_COLORS := [
	Color("#ef4444"), # Team 0 Red
	Color("#3b82f6"), # Team 1 Blue
	Color("#a855f7"), # Team 2 Purple
	Color("#facc15"), # Team 3 Yellow
]

const PLAYER_COLORS := [
	Color("#ff4d4d"), # P1 Red
	Color("#3b82f6"), # P2 Blue
	Color("#22c55e"), # P3 Green
	Color("#facc15"), # P4 Yellow
	Color("#a855f7"), # P5 Purple
	Color("#f97316"), # P6 Orange
	Color("#06b6d4"), # P7 Cyan
	Color("#ec4899"), # P8 Pink
]

const TANK_ROSTER := [
	{
		"id": "cowboy", "name": "Cowboy", "role": "Infantry",
		"accent": "#c28b52", "max_hp": 10, "speed": 7.6, "turn_speed": 4.2,
		"fire_cd": 0.42, "proj_speed": 26.0, "proj_dmg": 1.0,
		"special_ammo": "Golden Ricochet", "special_max": 10,
		"super_name": "Lasso + Quickdraw", "super_cd": 12.0,
		"super_desc": "Golden lasso yank + 4 bouncing slugs",
		"ultra_name": "High Noon Duel", "ultra_kills": 2, "ultra_hits": 6,
		"ultra_desc": "Marks 5 foes, fires giant 2x gold slugs",
		"glb": "res://assets/tanks/cowboy.glb",
	},
	{
		"id": "pyro", "name": "Pyro", "role": "Infantry",
		"accent": "#f97316", "max_hp": 10, "speed": 7.4, "turn_speed": 4.0,
		"fire_cd": 0.40, "proj_speed": 18.0, "proj_dmg": 0.95,
		"special_ammo": "Dragon's Breath", "special_max": 10,
		"super_name": "Flame Jet", "super_cd": 13.5,
		"super_desc": "Long-range sweeping flamethrower",
		"ultra_name": "Triple Tornado", "ultra_kills": 2, "ultra_hits": 4,
		"ultra_desc": "3 huge fast orbiting fire tornadoes",
		"glb": "res://assets/tanks/pyro.glb",
	},
	{
		"id": "slugger", "name": "Slugger", "role": "Infantry",
		"accent": "#eab308", "max_hp": 10, "speed": 7.0, "turn_speed": 3.8,
		"fire_cd": 0.50, "proj_speed": 22.0, "proj_dmg": 1.15,
		"special_ammo": "Bunker Buster", "special_max": 8,
		"super_name": "Pinball Ram", "super_cd": 13.5,
		"super_desc": "Plows through & wall-slams foes",
		"ultra_name": "Earthshaker Leap", "ultra_kills": 2, "ultra_hits": 0,
		"ultra_desc": "Massive 10.5m leap shockwave",
		"glb": "res://assets/tanks/slugger.glb",
	},
	{
		"id": "ninja", "name": "Ninja", "role": "Scout",
		"accent": "#9333ea", "max_hp": 8, "speed": 9.4, "turn_speed": 5.2,
		"fire_cd": 0.40, "proj_speed": 30.0, "proj_dmg": 1.0,
		"special_ammo": "Shadow Kunai", "special_max": 12,
		"super_name": "Shuriken Dance", "super_cd": 15.0,
		"super_desc": "Short dash + 8 shurikens in circle",
		"ultra_name": "Samurai Slash", "ultra_kills": 2, "ultra_hits": 6,
		"ultra_desc": "11m freeze-dash mega pancake split",
		"glb": "res://assets/tanks/ninja.glb",
	},
	{
		"id": "spectre", "name": "Spectre", "role": "Scout",
		"accent": "#22d3ee", "max_hp": 8, "speed": 9.0, "turn_speed": 5.0,
		"fire_cd": 0.46, "proj_speed": 36.0, "proj_dmg": 1.15,
		"special_ammo": "Pulse Beams", "special_max": 10,
		"super_name": "Rail Pierce", "super_cd": 13.5,
		"super_desc": "Wall-piercing cyan laser beam",
		"ultra_name": "Lightning Orb", "ultra_kills": 2, "ultra_hits": 4,
		"ultra_desc": "Huge zap orb + 2s EMP detonation",
		"glb": "res://assets/tanks/spectre.glb",
	},
	{
		"id": "boomer", "name": "Boomer", "role": "Scout",
		"accent": "#ef4444", "max_hp": 8, "speed": 9.2, "turn_speed": 5.1,
		"fire_cd": 0.42, "proj_speed": 24.0, "proj_dmg": 0.95,
		"special_ammo": "Skim Discs", "special_max": 10,
		"super_name": "Magnet Saw", "super_cd": 12.0,
		"super_desc": "Auto-bounces between 3 foes & returns",
		"ultra_name": "Sawblade Cyclone", "ultra_kills": 2, "ultra_hits": 4,
		"ultra_desc": "6 orbiting blades + speed boost",
		"glb": "res://assets/tanks/boomer.glb",
	},
	{
		"id": "artillery", "name": "Artillery", "role": "Destroyer",
		"accent": "#84a94d", "max_hp": 12, "speed": 6.2, "turn_speed": 3.4,
		"fire_cd": 0.54, "proj_speed": 28.0, "proj_dmg": 1.25,
		"special_ammo": "Flak Airburst", "special_max": 8,
		"super_name": "Bunker Rain", "super_cd": 15.0,
		"super_desc": "3 staggered frag mortars in a line",
		"ultra_name": "Orbital Laser Sweep", "ultra_kills": 3, "ultra_hits": 0,
		"ultra_desc": "Live-steered giant sky fire beam",
		"glb": "res://assets/tanks/artillery.glb",
	},
	{
		"id": "atomic", "name": "Atomic", "role": "Destroyer",
		"accent": "#84cc16", "max_hp": 12, "speed": 6.0, "turn_speed": 3.2,
		"fire_cd": 0.56, "proj_speed": 22.0, "proj_dmg": 1.30,
		"special_ammo": "Isotope Shells", "special_max": 8,
		"super_name": "Uranium Core", "super_cd": 15.0,
		"super_desc": "Fast pull-in, green rad FX, 3.8 dmg",
		"ultra_name": "Meltdown", "ultra_kills": 3, "ultra_hits": 0,
		"ultra_desc": "Colossal 12.5m nuke + fallout zone",
		"glb": "res://assets/tanks/atomic.glb",
	},
	{
		"id": "toxic", "name": "Toxic", "role": "Destroyer",
		"accent": "#4ade80", "max_hp": 12, "speed": 6.8, "turn_speed": 3.6,
		"fire_cd": 0.40, "proj_speed": 20.0, "proj_dmg": 0.95,
		"special_ammo": "Acid Globs", "special_max": 8,
		"super_name": "Acid Bubble Trap", "super_cd": 13.5,
		"super_desc": "Sticks, slows, green phone & pops",
		"ultra_name": "Bio-Mortar Volley", "ultra_kills": 2, "ultra_hits": 4,
		"ultra_desc": "10 spiraling acid canisters",
		"glb": "res://assets/tanks/toxic.glb",
	},
	{
		"id": "burster", "name": "Burster", "role": "Destroyer",
		"accent": "#c0ca33", "max_hp": 12, "speed": 6.0, "turn_speed": 3.2,
		"fire_cd": 0.52, "proj_speed": 24.0, "proj_dmg": 1.25,
		"special_ammo": "Micro-Rockets", "special_max": 8,
		"super_name": "Micro-Swarm", "super_cd": 13.5,
		"super_desc": "5 curving homing micro-missiles",
		"ultra_name": "Air Volley", "ultra_kills": 3, "ultra_hits": 0,
		"ultra_desc": "Radar target 20-missile airstrike",
		"glb": "res://assets/tanks/burster.glb",
	},
	{
		"id": "titan", "name": "Titan", "role": "Destroyer",
		"accent": "#dc2626", "max_hp": 12, "speed": 6.4, "turn_speed": 3.5,
		"fire_cd": 0.50, "proj_speed": 30.0, "proj_dmg": 1.30,
		"special_ammo": "Sabot APFSDS", "special_max": 10,
		"super_name": "Trophy APS Shield", "super_cd": 13.5,
		"super_desc": "3.4s dome intercepts & counters shells",
		"ultra_name": "Siege Juggernaut", "ultra_kills": 3, "ultra_hits": 0,
		"ultra_desc": "3 sabot rounds + huge HE bunker-buster",
		"glb": "res://assets/tanks/titan.glb",
	},
	{
		"id": "gepard", "name": "Gepard", "role": "Infantry",
		"accent": "#38bdf8", "max_hp": 10, "speed": 7.9, "turn_speed": 4.5,
		"fire_cd": 0.36, "proj_speed": 32.0, "proj_dmg": 0.85,
		"special_ammo": "Twin Flak", "special_max": 12,
		"super_name": "Radar Lock Barrage", "super_cd": 12.0,
		"super_desc": "Locks 2 foes + 8-round twin 35mm burst",
		"ultra_name": "Skyfall AA Storm", "ultra_kills": 2, "ultra_hits": 4,
		"ultra_desc": "360 radar slow + 24 flak airbursts",
		"glb": "res://assets/tanks/gepard.glb",
	},
]

const MAX_PLAYERS := 12
const COUNTDOWN_DURATION := 3.4
const ROUND_OVER_DURATION := 4.0

var phase: int = Phase.LOBBY
var match_mode: int = MatchMode.TDM
var map_id: int = MapId.FOREST_SAWMILL
var bot_difficulty: int = BotDifficulty.NORMAL
var team_count: int = 2          # 2, 3, or 4 for TDM (Conquest always 2)
var friendly_fire: bool = false
var target_score: int = 20       # Shared custom ticket/kill/round limit (1-999)
var rounds_to_win: int = 2       # BO3=2, BO5=3
var dm_duration_sec: int = 180   # 120 / 180 / 300
var koth_target_score: int = 30  # 20 / 30 / 45

# Team / Conquest live match state
var team_scores: Array[int] = [0, 0, 0, 0]
var conquest_attack_team: int = 0
var conquest_defend_team: int = 1
var conquest_tickets: int = 15
var conquest_ring_progress: float = 0.0
var conquest_ring_checkpoint: float = 0.0
var conquest_ring_status: String = "DEFENDING"
var conquest_ring_pos: Vector3 = Vector3(22.0, 0.0, 0.0)
var conquest_ring_radius: float = 5.4
var conquest_swap_sides_after_round: bool = false

var round_number: int = 1
var phase_timer: float = 0.0
var match_winner_id: int = -1
var round_winner_id: int = -1
var round_winner_text: String = ""
var next_after_round_is_match_over: bool = false

# Co-op Zombies wave state
var zombie_wave: int = 0
var zombie_buy_phase: bool = false
var zombie_buy_timer: float = 0.0
var zombies_left: int = 0

# player_id (1..8) -> session dictionary
var players: Dictionary = {}
# token (String) -> player_id (int)
var _token_to_id: Dictionary = {}


func get_tank_info(tank_id: String) -> Dictionary:
	for t in TANK_ROSTER:
		if t.id == tank_id:
			return t
	return TANK_ROSTER[0]


func get_player_color(player_id: int) -> Color:
	if is_team_mode() and players.has(player_id):
		var tid: int = clampi(int(players[player_id].get("team_id", 0)), 0, 3)
		return TEAM_COLORS[tid]
	return PLAYER_COLORS[(player_id - 1) % PLAYER_COLORS.size()]


func get_team_color(team_id: int) -> Color:
	return TEAM_COLORS[clampi(team_id, 0, 3)]


func get_team_name(team_id: int) -> String:
	return TEAM_NAMES[clampi(team_id, 0, 3)]


func is_team_mode() -> bool:
	return match_mode == MatchMode.TDM or match_mode == MatchMode.CONQUEST


func active_team_count() -> int:
	if match_mode == MatchMode.CONQUEST:
		return 2
	return clampi(team_count, 2, 4)


func max_per_team() -> int:
	return maxi(2, int(ceilf(float(MAX_PLAYERS) / float(active_team_count()))))


func is_friendly(attacker_id: int, victim_id: int) -> bool:
	if attacker_id == victim_id:
		return true
	if attacker_id <= 0 or victim_id <= 0:
		return false
	if match_mode == MatchMode.ZOMBIES:
		return true
	if is_team_mode() and not friendly_fire:
		if players.has(attacker_id) and players.has(victim_id):
			return int(players[attacker_id].get("team_id", -1)) == int(players[victim_id].get("team_id", -2))
	return false


func get_team_member_ids(team_id: int) -> Array[int]:
	var out: Array[int] = []
	for pid in players:
		if int(players[pid].get("team_id", 0)) == team_id:
			out.append(int(pid))
	out.sort()
	return out


func _pick_smallest_team(exclude_team: int = -1) -> int:
	var best_t := 0
	var best_c := 999
	for t in range(active_team_count()):
		if t == exclude_team:
			continue
		var c := get_team_member_ids(t).size()
		if c < best_c:
			best_c = c
			best_t = t
	return best_t


func _sync_all_player_colors() -> void:
	for pid in players:
		var s: Dictionary = players[pid]
		var col := get_player_color(int(pid))
		s.color = "#" + col.to_html(false)


func get_phase_name() -> String:
	match phase:
		Phase.LOBBY: return "lobby"
		Phase.COUNTDOWN: return "countdown"
		Phase.PLAYING: return "playing"
		Phase.ROUND_OVER: return "round_over"
		Phase.MATCH_OVER: return "match_over"
	return "lobby"


func get_mode_name() -> String:
	match match_mode:
		MatchMode.LAST_TANK_STANDING: return "lts"
		MatchMode.DEATHMATCH: return "dm"
		MatchMode.KING_OF_THE_HILL: return "koth"
		MatchMode.ZOMBIES: return "zombies"
		MatchMode.TDM: return "tdm"
		MatchMode.CONQUEST: return "conquest"
	return "tdm"


func get_mode_label() -> String:
	match match_mode:
		MatchMode.LAST_TANK_STANDING: return "LAST TANK STANDING"
		MatchMode.DEATHMATCH: return "DEATHMATCH"
		MatchMode.KING_OF_THE_HILL: return "KING OF THE HILL"
		MatchMode.ZOMBIES: return "ZOMBIES CO-OP"
		MatchMode.TDM: return "TEAM DEATHMATCH"
		MatchMode.CONQUEST: return "CONQUEST"
	return "TEAM DEATHMATCH"


func get_target_label() -> String:
	match match_mode:
		MatchMode.TDM: return "Kills to Win:"
		MatchMode.CONQUEST: return "Attacker Tickets:"
		MatchMode.LAST_TANK_STANDING: return "Rounds to Win:"
		MatchMode.KING_OF_THE_HILL: return "Target Score:"
		MatchMode.DEATHMATCH: return "Time (sec):"
		MatchMode.ZOMBIES: return "Start Lives:"
	return "Score Limit:"


func set_target_score(val: int) -> void:
	target_score = clampi(val, 1, 999)
	match match_mode:
		MatchMode.LAST_TANK_STANDING:
			rounds_to_win = target_score
		MatchMode.KING_OF_THE_HILL:
			koth_target_score = target_score
		MatchMode.DEATHMATCH:
			dm_duration_sec = target_score
		MatchMode.CONQUEST:
			conquest_tickets = target_score
	match_config_changed.emit()


func set_bot_difficulty(diff: int) -> void:
	bot_difficulty = clampi(diff, BotDifficulty.NEWBIE, BotDifficulty.EXPERT)
	match_config_changed.emit()


func get_bot_difficulty_label() -> String:
	return str(BOT_DIFF_LABELS[clampi(bot_difficulty, 0, BOT_DIFF_LABELS.size() - 1)])


func set_team_count(cnt: int) -> void:
	var new_c := clampi(cnt, 2, 4)
	if match_mode == MatchMode.CONQUEST:
		new_c = 2
	team_count = new_c
	# Default: 2 bots on Purple (2) and 2 bots on Yellow (3) when 3-4 teams are enabled!
	if match_mode == MatchMode.TDM:
		if team_count >= 3 and get_team_member_ids(2).is_empty():
			add_bot_to_team(2)
			add_bot_to_team(2)
		if team_count >= 4 and get_team_member_ids(3).is_empty():
			add_bot_to_team(3)
			add_bot_to_team(3)
	# Reassign anyone stranded on a disabled team
	for pid in players.keys():
		if int(players[pid].get("team_id", 0)) >= active_team_count():
			var dest := _pick_smallest_team()
			players[pid].team_id = dest
	_sync_all_player_colors()
	roster_changed.emit()
	match_config_changed.emit()


func assign_player_team(player_id: int, new_team: int) -> bool:
	if not players.has(player_id):
		return false
	var target_t := clampi(new_team, 0, active_team_count() - 1)
	var cur_t: int = int(players[player_id].get("team_id", 0))
	if cur_t == target_t:
		return true
	var members := get_team_member_ids(target_t)
	if members.size() >= max_per_team():
		# Smart Bot Displacement: bump a bot from the target team to the smallest active team!
		var bot_to_bump := -1
		for mpid in members:
			if bool(players[mpid].get("is_ai", false)):
				bot_to_bump = mpid
				break
		if bot_to_bump < 0:
			return false
		var alt := _pick_smallest_team(target_t)
		if get_team_member_ids(alt).size() >= max_per_team():
			return false
		players[bot_to_bump].team_id = alt
	players[player_id].team_id = target_t
	_sync_all_player_colors()
	player_updated.emit(player_id)
	roster_changed.emit()
	return true


func add_bot_to_team(team_id: int) -> Dictionary:
	var tid := clampi(team_id, 0, active_team_count() - 1)
	if get_team_member_ids(tid).size() >= max_per_team():
		return {}
	var sess := add_ai_player("")
	if not sess.is_empty():
		sess.team_id = tid
		_sync_all_player_colors()
		player_updated.emit(int(sess.player_id))
		roster_changed.emit()
	return sess


func remove_bot_from_team(team_id: int) -> bool:
	var target_pid := -1
	for pid in players:
		var s: Dictionary = players[pid]
		if bool(s.get("is_ai", false)) and int(s.get("team_id", 0)) == team_id and int(pid) > target_pid:
			target_pid = int(pid)
	if target_pid < 0:
		return false
	var tok: String = str(players[target_pid].get("token", ""))
	if tok != "":
		_token_to_id.erase(tok)
	players.erase(target_pid)
	roster_changed.emit()
	return true


func get_map_label() -> String:
	match map_id:
		MapId.FOREST_SAWMILL:
			return "FOREST SAWMILL (XXXXL)"
		MapId.OUTPOST_BASTION:
			return "OUTPOST BASTION (XXXXL)"
		MapId.RAIL_YARD:
			return "RAIL YARD (XXXXL)"
		MapId.BAYOU_SWAMP:
			return "BAYOU SWAMP (XXXXL)"
		MapId.ALPINE_SNOW:
			return "ALPINE SNOW (XXXXL)"
		_:
			return "INDUSTRIAL YARD"


func get_map_name() -> String:
	match map_id:
		MapId.FOREST_SAWMILL:
			return "forest"
		MapId.OUTPOST_BASTION:
			return "outpost"
		MapId.RAIL_YARD:
			return "railyard"
		MapId.BAYOU_SWAMP:
			return "swamp"
		MapId.ALPINE_SNOW:
			return "snow"
		_:
			return "industrial"


func set_map_id(new_map: int) -> void:
	var clamped := clampi(new_map, MapId.FOREST_SAWMILL, MapId.INDUSTRIAL_YARD)
	if clamped == map_id:
		return
	map_id = clamped
	AudioManager.play("tank_switch", -3.0, 1.05)
	match_config_changed.emit()


func set_map_by_name(mname: String) -> void:
	var low := mname.to_lower()
	if "forest" in low or "saw" in low:
		set_map_id(MapId.FOREST_SAWMILL)
	elif "outpost" in low or "bastion" in low:
		set_map_id(MapId.OUTPOST_BASTION)
	elif "rail" in low:
		set_map_id(MapId.RAIL_YARD)
	elif "swamp" in low or "bayou" in low:
		set_map_id(MapId.BAYOU_SWAMP)
	elif "snow" in low or "alpine" in low or "winter" in low:
		set_map_id(MapId.ALPINE_SNOW)
	else:
		set_map_id(MapId.INDUSTRIAL_YARD)


func get_host_player_id() -> int:
	var ids := players.keys()
	ids.sort()
	for pid in ids:
		if bool(players[pid].get("connected", true)):
			return int(pid)
	if not ids.is_empty():
		return int(ids[0])
	return 1


func set_match_mode(mode: int) -> void:
	match_mode = clampi(mode, MatchMode.LAST_TANK_STANDING, MatchMode.CONQUEST)
	match match_mode:
		MatchMode.TDM:
			target_score = 20
		MatchMode.CONQUEST:
			team_count = 2
			target_score = 15
			conquest_tickets = 15
		MatchMode.LAST_TANK_STANDING:
			target_score = rounds_to_win
		MatchMode.KING_OF_THE_HILL:
			target_score = koth_target_score
		MatchMode.DEATHMATCH:
			target_score = dm_duration_sec
		_:
			target_score = 3
	_sync_all_player_colors()
	AudioManager.play("tank_switch", -3.0, 1.1)
	match_config_changed.emit()
	roster_changed.emit()


func set_match_mode_by_name(mname: String) -> void:
	match mname.to_lower():
		"dm", "deathmatch": set_match_mode(MatchMode.DEATHMATCH)
		"koth", "king_of_the_hill": set_match_mode(MatchMode.KING_OF_THE_HILL)
		"zombies", "zombie", "coop": set_match_mode(MatchMode.ZOMBIES)
		"tdm", "team_deathmatch": set_match_mode(MatchMode.TDM)
		"conquest", "defend": set_match_mode(MatchMode.CONQUEST)
		_: set_match_mode(MatchMode.LAST_TANK_STANDING)


func set_mode_option(val: int) -> void:
	match match_mode:
		MatchMode.LAST_TANK_STANDING:
			rounds_to_win = 3 if val >= 3 else 2
		MatchMode.DEATHMATCH:
			if val in [120, 180, 300]:
				dm_duration_sec = val
		MatchMode.KING_OF_THE_HILL:
			if val in [20, 30, 45]:
				koth_target_score = val
	AudioManager.play("tank_switch", -3.0, 1.2)
	match_config_changed.emit()


func get_config_json() -> Dictionary:
	return {
		"mode": get_mode_name(),
		"mode_label": get_mode_label(),
		"map": get_map_name(),
		"map_label": get_map_label(),
		"rounds_to_win": rounds_to_win,
		"dm_duration_sec": dm_duration_sec,
		"koth_target_score": koth_target_score,
	}


func get_roster_json() -> Array:
	var out: Array = []
	for t in TANK_ROSTER:
		out.append({
			"id": t.id, "name": t.name, "role": t.role, "accent": t.accent,
			"max_hp": t.max_hp, "speed": t.speed, "special_ammo": t.special_ammo,
			"super_name": t.super_name, "ultra_name": t.ultra_name,
			"super_desc": t.get("super_desc", ""), "ultra_desc": t.get("ultra_desc", ""),
		})
	return out


func register_or_reconnect(token: String, player_name: String, preferred_tank: String = "") -> Dictionary:
	if token != "" and _token_to_id.has(token):
		var pid: int = _token_to_id[token]
		var sess: Dictionary = players[pid]
		sess.connected = true
		if player_name != "":
			sess.name = player_name.substr(0, 14)
		if preferred_tank != "" and phase == Phase.LOBBY:
			sess.tank = get_tank_info(preferred_tank).id
		player_updated.emit(pid)
		roster_changed.emit()
		return sess

	var new_id := _allocate_player_id()
	if new_id == -1:
		return {}

	var final_token := token if token != "" else _generate_token(new_id)
	var default_tank_idx := (new_id - 1) % TANK_ROSTER.size()
	var tank_id: String = TANK_ROSTER[default_tank_idx].id
	if preferred_tank != "":
		tank_id = get_tank_info(preferred_tank).id

	var tinfo := get_tank_info(tank_id)
	var assign_team := _pick_smallest_team()
	var col := get_team_color(assign_team) if is_team_mode() else get_player_color(new_id)
	var session := {
		"player_id": new_id,
		"team_id": assign_team,
		"token": final_token,
		"name": player_name.substr(0, 14) if player_name != "" else "P%d" % new_id,
		"color": "#" + col.to_html(false),
		"tank": tank_id,
		"ready": false,
		"connected": true,
		"is_local": false,
		"alive": true,
		"respawn_left": 0.0,
		"hp": tinfo.max_hp,
		"max_hp": tinfo.max_hp,
		"super_cd": 0.0,
		"super_max_cd": tinfo.super_cd,
		"ultra_kills": 0,
		"ultra_hits": 0,
		"ultra_req_kills": int(tinfo.ultra_kills),
		"ultra_req_hits": int(tinfo.ultra_hits),
		"ultra_kills_left": int(tinfo.ultra_kills),
		"ultra_ready": false,
		"special_ammo_count": tinfo.special_max,
		"special_ammo_type": tinfo.special_ammo,
		"round_wins": 0,
		"score": 0,
		"kills": 0,
		"deaths": 0,
		"damage_dealt": 0.0,
		"scrap": 100,
		"scrap_spent": 0,
		"zombies_killed": 0,
		"input": {
			"move_x": 0.0, "move_y": 0.0,
			"aim_x": 0.0, "aim_y": 0.0,
			"fire_down": false, "fire_release": false,
			"fire_mode": "release", "ammo_mode": "standard",
			"simple_mode": false,
			"super_pressed": false,
			"ability_aiming": false,
			"ability_aim_kind": "super",
			"ability_aim_x": 0.0,
			"ability_aim_y": 0.0,
			"ability_fire": false,
			"ability_fire_kind": "super",
			"ability_smart_aim": false,
		},
	}
	players[new_id] = session
	_token_to_id[final_token] = new_id
	AudioManager.play("lobby_join", -1.5)
	player_joined.emit(new_id)
	roster_changed.emit()
	return session


func add_local_player(tank_id: String = "cowboy") -> Dictionary:
	for pid in players:
		if players[pid].get("is_local", false):
			return players[pid]
	var sess := register_or_reconnect("local_host_p1", "HOST P1", tank_id)
	if not sess.is_empty():
		sess.is_local = true
		sess.ready = true
		player_updated.emit(sess.player_id)
		roster_changed.emit()
	return sess


func add_ai_player(preferred_tank: String = "") -> Dictionary:
	var bot_count := 0
	var used_tanks: Array[String] = []
	for pid in players:
		if bool(players[pid].get("is_ai", false)):
			bot_count += 1
		used_tanks.append(str(players[pid].tank))
	var chosen := preferred_tank
	if chosen == "":
		for t in TANK_ROSTER:
			var tid := str(t.id)
			if not (tid in used_tanks):
				chosen = tid
				break
		if chosen == "":
			chosen = str(TANK_ROSTER[bot_count % TANK_ROSTER.size()].id)
	var tok := "ai_bot_%d_%d" % [bot_count + 1, randi() % 99999]
	var bot_names := ["ACE", "BLITZ", "VIPER", "NOVA", "ROOK", "GHOST", "IRON", "KAI"]
	var bname := "AI %s" % str(bot_names[bot_count % bot_names.size()])
	var sess := register_or_reconnect(tok, bname, chosen)
	if not sess.is_empty():
		sess.is_ai = true
		sess.ready = true
		player_updated.emit(sess.player_id)
		roster_changed.emit()
	return sess


func remove_last_ai_player() -> bool:
	var last_pid := -1
	for pid in players:
		if bool(players[pid].get("is_ai", false)) and int(pid) > last_pid:
			last_pid = int(pid)
	if last_pid < 0:
		return false
	var tok: String = str(players[last_pid].get("token", ""))
	if tok != "":
		_token_to_id.erase(tok)
	players.erase(last_pid)
	roster_changed.emit()
	return true


func set_player_tank(player_id: int, tank_id: String) -> void:
	if not players.has(player_id):
		return
	var info := get_tank_info(tank_id)
	var s: Dictionary = players[player_id]
	s.tank = info.id
	s.hp = info.max_hp
	s.max_hp = info.max_hp
	s.super_max_cd = info.super_cd
	s.ultra_req_kills = int(info.ultra_kills)
	s.ultra_req_hits = int(info.ultra_hits)
	s.ultra_kills_left = maxi(0, int(info.ultra_kills) - int(s.get("ultra_kills", 0)))
	s.special_ammo_type = info.special_ammo
	s.special_ammo_count = info.special_max
	AudioManager.play("tank_switch", -3.0, randf_range(0.95, 1.08))
	player_updated.emit(player_id)
	roster_changed.emit()


func cycle_player_tank(player_id: int, delta: int = 1) -> void:
	if not players.has(player_id):
		return
	var cur: String = players[player_id].tank
	var idx := 0
	for i in range(TANK_ROSTER.size()):
		if TANK_ROSTER[i].id == cur:
			idx = i
			break
	var next_idx := posmod(idx + delta, TANK_ROSTER.size())
	set_player_tank(player_id, TANK_ROSTER[next_idx].id)


func set_player_ready(player_id: int, is_ready: bool) -> void:
	if not players.has(player_id):
		return
	players[player_id].ready = is_ready
	AudioManager.play("tank_switch", -3.0, 1.25 if is_ready else 0.85)
	player_updated.emit(player_id)
	roster_changed.emit()


func mark_disconnected(player_id: int) -> void:
	if players.has(player_id):
		players[player_id].connected = false
		players[player_id].input.move_x = 0.0
		players[player_id].input.move_y = 0.0
		players[player_id].input.fire_down = false
		player_left.emit(player_id)
		roster_changed.emit()


func record_damage(attacker_id: int, victim_id: int, amount: float) -> void:
	if attacker_id > 0 and attacker_id != victim_id and players.has(attacker_id):
		players[attacker_id].damage_dealt = float(players[attacker_id].damage_dealt) + maxf(0.0, amount)


func _check_ultra_unlock(s: Dictionary) -> void:
	if bool(s.ultra_ready):
		return
	var req_k: int = int(s.get("ultra_req_kills", 1))
	var req_h: int = int(s.get("ultra_req_hits", 0))
	var cur_k: int = int(s.get("ultra_kills", 0))
	var cur_h: int = int(s.get("ultra_hits", 0))
	s.ultra_kills_left = maxi(0, req_k - cur_k)
	if cur_k >= req_k and cur_h >= req_h:
		s.ultra_ready = true
		AudioManager.play("ultra_ready", -1.0)


func record_shell_hit(attacker_id: int, victim_id: int) -> void:
	if attacker_id <= 0 or attacker_id == victim_id or not players.has(attacker_id):
		return
	var k: Dictionary = players[attacker_id]
	if bool(k.ultra_ready):
		return
	var req_h: int = int(k.get("ultra_req_hits", 0))
	k.ultra_hits = mini(req_h, int(k.get("ultra_hits", 0)) + 1) if req_h > 0 else int(k.get("ultra_hits", 0))
	_check_ultra_unlock(k)


func consume_ultra_charge(player_id: int) -> void:
	if not players.has(player_id):
		return
	var s: Dictionary = players[player_id]
	s.ultra_ready = false
	s.ultra_kills = 0
	s.ultra_hits = 0
	s.ultra_kills_left = int(s.get("ultra_req_kills", 1))


func record_kill(victim_id: int, killer_id: int) -> void:
	var victim_tank := "cowboy"
	var killer_tank := ""
	if players.has(victim_id):
		var v: Dictionary = players[victim_id]
		victim_tank = str(v.tank)
		v.deaths = int(v.deaths) + 1
		v.alive = false
	if killer_id > 0 and killer_id != victim_id and players.has(killer_id):
		var k: Dictionary = players[killer_id]
		killer_tank = str(k.tank)
		k.kills = int(k.kills) + 1
		if match_mode == MatchMode.DEATHMATCH or match_mode == MatchMode.TDM or match_mode == MatchMode.CONQUEST:
			k.score = int(k.kills)
		if match_mode == MatchMode.TDM and not is_friendly(killer_id, victim_id):
			var kteam: int = clampi(int(k.get("team_id", 0)), 0, 3)
			team_scores[kteam] += 1
		if not bool(k.ultra_ready):
			var req_k: int = int(k.get("ultra_req_kills", 1))
			k.ultra_kills = mini(req_k, int(k.get("ultra_kills", 0)) + 1)
			_check_ultra_unlock(k)
	if match_mode == MatchMode.CONQUEST and players.has(victim_id):
		if int(players[victim_id].get("team_id", 0)) == conquest_attack_team:
			conquest_tickets = maxi(0, conquest_tickets - 1)
	kill_feed_event.emit(killer_id, killer_tank, victim_id, victim_tank)
	stats_updated.emit()


func add_koth_score(player_id: int, pts: int = 1) -> void:
	if not players.has(player_id):
		return
	players[player_id].score = int(players[player_id].score) + pts
	stats_updated.emit()


func add_scrap(player_id: int, amount: int) -> void:
	if not players.has(player_id) or amount <= 0:
		return
	players[player_id].scrap = int(players[player_id].get("scrap", 0)) + amount
	stats_updated.emit()


func spend_scrap(player_id: int, amount: int) -> bool:
	if not players.has(player_id) or amount < 0:
		return false
	var cur: int = int(players[player_id].get("scrap", 0))
	if cur < amount:
		return false
	players[player_id].scrap = cur - amount
	players[player_id].scrap_spent = int(players[player_id].get("scrap_spent", 0)) + amount
	stats_updated.emit()
	return true


func record_zombie_kill(killer_id: int, scrap_reward: int) -> void:
	if killer_id > 0 and players.has(killer_id):
		var k: Dictionary = players[killer_id]
		k.zombies_killed = int(k.get("zombies_killed", 0)) + 1
		k.kills = int(k.kills) + 1
		k.score = int(k.zombies_killed)
		k.scrap = int(k.get("scrap", 0)) + scrap_reward
		if not bool(k.ultra_ready):
			var req_k: int = int(k.get("ultra_req_kills", 1))
			k.ultra_kills = mini(req_k, int(k.get("ultra_kills", 0)) + 1)
			_check_ultra_unlock(k)
	stats_updated.emit()


func get_scoreboard_entries() -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for pid in players:
		var s: Dictionary = players[pid]
		var info := get_tank_info(str(s.tank))
		var primary_val: int = int(s.round_wins) if match_mode == MatchMode.LAST_TANK_STANDING else int(s.score)
		rows.append({
			"player_id": int(pid),
			"name": str(s.name),
			"color": str(s.color),
			"tank_id": str(s.tank),
			"tank_name": str(info.name),
			"round_wins": int(s.round_wins),
			"score": int(s.score),
			"primary": primary_val,
			"kills": int(s.kills),
			"deaths": int(s.deaths),
			"damage_dealt": snappedf(float(s.damage_dealt), 0.1),
		})
	rows.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		if a.primary != b.primary:
			return a.primary > b.primary
		if a.kills != b.kills:
			return a.kills > b.kills
		if match_mode == MatchMode.DEATHMATCH and a.deaths != b.deaths:
			return a.deaths < b.deaths
		if a.damage_dealt != b.damage_dealt:
			return a.damage_dealt > b.damage_dealt
		return a.player_id < b.player_id
	)
	for i in range(rows.size()):
		rows[i]["rank"] = i + 1
	return rows


func _reset_player_round_fields(reset_match_stats: bool) -> void:
	for pid in players:
		var s: Dictionary = players[pid]
		var info := get_tank_info(str(s.tank))
		s.alive = true
		s.respawn_left = 0.0
		s.hp = info.max_hp
		s.max_hp = info.max_hp
		s.super_cd = 0.0
		s.super_max_cd = info.super_cd
		s.special_ammo_count = info.special_max
		s.special_ammo_type = info.special_ammo
		if reset_match_stats:
			s.round_wins = 0
			s.score = 0
			s.kills = 0
			s.deaths = 0
			s.damage_dealt = 0.0
			s.scrap = 100
			s.scrap_spent = 0
			s.zombies_killed = 0
			s.ultra_kills = 0
			s.ultra_hits = 0
			s.ultra_req_kills = int(info.ultra_kills)
			s.ultra_req_hits = int(info.ultra_hits)
			s.ultra_kills_left = int(info.ultra_kills)
			s.ultra_ready = false
		# Partial Ultra charge carries over between rounds in Last Tank Standing!


func start_match() -> void:
	Engine.time_scale = 1.0
	if players.is_empty():
		add_local_player("cowboy")
	round_number = 1
	team_scores = [0, 0, 0, 0]
	conquest_attack_team = 0
	conquest_defend_team = 1
	conquest_tickets = target_score if match_mode == MatchMode.CONQUEST else 15
	conquest_ring_progress = 0.0
	conquest_ring_checkpoint = 0.0
	conquest_ring_status = "DEFENDING"
	zombie_wave = 0
	zombie_buy_phase = false
	zombie_buy_timer = 0.0
	zombies_left = 0
	match_winner_id = -1
	round_winner_id = -1
	round_winner_text = ""
	next_after_round_is_match_over = false
	_reset_player_round_fields(true)
	phase = Phase.COUNTDOWN
	phase_timer = COUNTDOWN_DURATION
	stats_updated.emit()
	match_phase_changed.emit(get_phase_name())


func rematch_same_tanks() -> void:
	start_match()


func start_next_round() -> void:
	Engine.time_scale = 1.0
	round_number += 1
	round_winner_id = -1
	round_winner_text = ""
	next_after_round_is_match_over = false
	_reset_player_round_fields(false)
	phase = Phase.COUNTDOWN
	phase_timer = COUNTDOWN_DURATION
	stats_updated.emit()
	match_phase_changed.emit(get_phase_name())


func begin_playing() -> void:
	phase = Phase.PLAYING
	if match_mode == MatchMode.DEATHMATCH:
		phase_timer = float(dm_duration_sec)
	else:
		phase_timer = 0.0
	match_phase_changed.emit(get_phase_name())


func finish_round(winner_id: int, label_override: String = "") -> void:
	if phase == Phase.ROUND_OVER or phase == Phase.MATCH_OVER or phase == Phase.LOBBY:
		return
	round_winner_id = winner_id
	next_after_round_is_match_over = false

	if match_mode == MatchMode.TDM:
		round_winner_text = label_override if label_override != "" else "TEAM VICTORY!"
		match_winner_id = winner_id
		next_after_round_is_match_over = true
	elif match_mode == MatchMode.CONQUEST:
		round_winner_text = label_override if label_override != "" else "CONQUEST COMPLETE!"
		match_winner_id = winner_id
		next_after_round_is_match_over = true
	elif match_mode == MatchMode.LAST_TANK_STANDING:
		if winner_id > 0 and players.has(winner_id):
			players[winner_id].round_wins = int(players[winner_id].round_wins) + 1
			players[winner_id].score = int(players[winner_id].round_wins)
			var tname := str(get_tank_info(str(players[winner_id].tank)).name).to_upper()
			round_winner_text = "P%d %s WINS ROUND %d!" % [winner_id, tname, round_number]
			if int(players[winner_id].round_wins) >= rounds_to_win:
				match_winner_id = winner_id
				next_after_round_is_match_over = true
		else:
			round_winner_text = "DRAW ROUND %d!" % round_number
	else:
		var ranked := get_scoreboard_entries()
		if not ranked.is_empty():
			match_winner_id = int(ranked[0].player_id)
			round_winner_id = match_winner_id
			round_winner_text = label_override if label_override != "" else ("P%d %s WINS!" % [match_winner_id, str(ranked[0].tank_name).to_upper()])
		else:
			round_winner_text = label_override if label_override != "" else "MATCH COMPLETE!"
		next_after_round_is_match_over = true

	if next_after_round_is_match_over:
		AudioManager.play("match_win", 0.0)
	else:
		AudioManager.play("round_win", 0.0)

	phase = Phase.ROUND_OVER
	phase_timer = ROUND_OVER_DURATION
	stats_updated.emit()
	match_phase_changed.emit(get_phase_name())


func enter_match_over() -> void:
	Engine.time_scale = 1.0
	phase = Phase.MATCH_OVER
	phase_timer = 0.0
	stats_updated.emit()
	match_phase_changed.emit(get_phase_name())


func return_to_lobby() -> void:
	Engine.time_scale = 1.0
	phase = Phase.LOBBY
	phase_timer = 0.0
	round_number = 1
	team_scores = [0, 0, 0, 0]
	conquest_attack_team = 0
	conquest_defend_team = 1
	conquest_tickets = target_score if match_mode == MatchMode.CONQUEST else 15
	conquest_ring_progress = 0.0
	conquest_ring_checkpoint = 0.0
	conquest_ring_status = "DEFENDING"
	zombie_wave = 0
	zombie_buy_phase = false
	zombie_buy_timer = 0.0
	zombies_left = 0
	match_winner_id = -1
	round_winner_id = -1
	round_winner_text = ""
	next_after_round_is_match_over = false
	for pid in players:
		players[pid].alive = true
		players[pid].respawn_left = 0.0
		if not players[pid].get("is_local", false):
			players[pid].ready = false
	stats_updated.emit()
	match_phase_changed.emit(get_phase_name())


func _allocate_player_id() -> int:
	for i in range(1, MAX_PLAYERS + 1):
		if not players.has(i):
			return i
	return -1


func _generate_token(player_id: int) -> String:
	return "tk_%d_%d_%d" % [player_id, Time.get_unix_time_from_system(), randi() % 999999]
