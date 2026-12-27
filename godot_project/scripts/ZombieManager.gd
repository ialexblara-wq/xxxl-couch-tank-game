class_name ZombieManager
extends Node
## Co-op Zombies Wave Defense Coordinator.
## Spawns escalating waves (Shambler, Runner, Brute, Spitter), manages the 18s Buy Phase,
## revives downed tanks between waves, and handles all Phone Shop purchases / upgrades / refills.

signal wave_cleared(wave: int)

const BUY_PHASE_DURATION := 18.0
const SHOP_PRICES := {
	"sandbag": 50,
	"gatling": 150,
	"flame": 250,
	"laser": 350,
	"refill": 40,
}

const COMP_COSTS := {
	"buy": 200,
	"t2": 300,
	"t3": 450,
	"t4a": 700,
	"t4b": 700,
	"repair": 100,
}

const SPAWN_BREACHES := [
	Vector3(-21.0, 0.0, -14.0),
	Vector3(21.0, 0.0, -14.0),
	Vector3(-21.0, 0.0, 14.0),
	Vector3(21.0, 0.0, 14.0),
	Vector3(0.0, 0.0, -15.5),
	Vector3(0.0, 0.0, 15.5),
]

var active := false
var _spawn_queue: Array[String] = []
var _spawn_timer := 0.0
var _wave_running := false
var _companions: Dictionary = {} # player_id -> CompanionTank


func start_mode() -> void:
	clear_all()
	active = true
	GameManager.zombie_wave = 0
	GameManager.zombie_buy_phase = false
	GameManager.zombie_buy_timer = 0.0
	_start_next_wave()


func stop_mode() -> void:
	active = false
	_spawn_queue.clear()
	_wave_running = false
	clear_all()


func clear_all() -> void:
	for n in get_tree().get_nodes_in_group("zombies_mode"):
		if is_instance_valid(n):
			n.queue_free()
	_companions.clear()
	_spawn_queue.clear()
	GameManager.zombies_left = 0


func skip_buy_phase() -> void:
	if active and GameManager.zombie_buy_phase:
		GameManager.zombie_buy_phase = false
		GameManager.zombie_buy_timer = 0.0
		_start_next_wave()


func _start_next_wave() -> void:
	GameManager.zombie_wave += 1
	var w := GameManager.zombie_wave
	_spawn_queue.clear()
	var total := 5 + w * 3
	for i in range(total):
		var roll := randf()
		if w >= 4 and roll < 0.16:
			_spawn_queue.append("spitter")
		elif w >= 3 and roll < 0.34:
			_spawn_queue.append("brute")
		elif w >= 2 and roll < 0.58:
			_spawn_queue.append("runner")
		else:
			_spawn_queue.append("shambler")
	_spawn_timer = 0.4
	_wave_running = true
	GameManager.zombie_buy_phase = false
	GameManager.zombies_left = _spawn_queue.size()
	AudioManager.play("countdown_go", -1.0, 0.92)
	GameManager.stats_updated.emit()


func _process(delta: float) -> void:
	if not active or GameManager.phase != GameManager.Phase.PLAYING:
		return

	if GameManager.zombie_buy_phase:
		GameManager.zombie_buy_timer = maxf(0.0, GameManager.zombie_buy_timer - delta)
		if GameManager.zombie_buy_timer <= 0.0:
			_start_next_wave()
		return

	if _wave_running:
		if not _spawn_queue.is_empty():
			_spawn_timer -= delta
			if _spawn_timer <= 0.0:
				_spawn_timer = maxf(0.35, 1.15 - GameManager.zombie_wave * 0.07)
				_spawn_one(_spawn_queue.pop_front())
		var alive_z := _count_alive_zombies()
		GameManager.zombies_left = alive_z + _spawn_queue.size()
		if _spawn_queue.is_empty() and alive_z == 0:
			_on_wave_cleared()


func _spawn_one(kind: String) -> void:
	var z := ZombieUnit.new()
	var sp: Vector3 = SPAWN_BREACHES[randi() % SPAWN_BREACHES.size()]
	sp += Vector3(randf_range(-1.8, 1.8), 0.0, randf_range(-1.2, 1.2))
	z.setup(kind, sp, GameManager.zombie_wave)
	get_tree().current_scene.add_child(z)


func _count_alive_zombies() -> int:
	var cnt := 0
	for n in get_tree().get_nodes_in_group("zombies"):
		if n is ZombieUnit and (n as ZombieUnit).is_alive():
			cnt += 1
	return cnt


func _on_wave_cleared() -> void:
	_wave_running = false
	var bonus := 50 + GameManager.zombie_wave * 15
	for pid in GameManager.players:
		GameManager.add_scrap(int(pid), bonus)
	GameManager.zombie_buy_phase = true
	GameManager.zombie_buy_timer = BUY_PHASE_DURATION
	AudioManager.play("round_win", 0.0, 1.05)
	wave_cleared.emit(GameManager.zombie_wave)
	GameManager.stats_updated.emit()


# ---------------------------------------------------------------------------
# Phone Shop Actions
# ---------------------------------------------------------------------------

func find_nearest_turret(pos: Vector3, max_dist: float = 6.5) -> Turret:
	var best: Turret = null
	var best_d := max_dist
	for n in get_tree().get_nodes_in_group("turrets"):
		if n is Turret and is_instance_valid(n):
			var d := pos.distance_to((n as Node3D).global_position)
			if d < best_d:
				best_d = d
				best = n as Turret
	return best


func get_near_turret_json(pos: Vector3) -> Variant:
	var t := find_nearest_turret(pos, 7.0)
	if t == null:
		return null
	return {
		"kind": t.turret_kind,
		"tier": t.tier,
		"max_tier": Turret.MAX_TIER,
		"upgrade_cost": t.get_upgrade_cost(),
		"ammo": t.ammo,
		"max_ammo": t.max_ammo,
		"refill_cost": Turret.REFILL_COST,
	}


func buy_and_place(player_id: int, item_id: String, world_pos: Vector3, yaw_deg: float = 0.0) -> bool:
	if not SHOP_PRICES.has(item_id):
		return false
	var cost: int = int(SHOP_PRICES[item_id])
	if not GameManager.spend_scrap(player_id, cost):
		return false

	var pos := Vector3(
		clampf(world_pos.x, -ArenaBuilder.HALF_W + 2.0, ArenaBuilder.HALF_W - 2.0),
		0.0,
		clampf(world_pos.z, -ArenaBuilder.HALF_D + 2.0, ArenaBuilder.HALF_D - 2.0)
	)
	if item_id == "sandbag":
		var sb := DestructibleProp.new()
		sb.prop_id = "sandbag_barricade"
		sb.is_destructible = true
		sb.enable_regen = false  # Player-bought sandbags stay destroyed until repurchased
		sb.max_hp = 5.0
		sb.collider_size = Vector3(2.0, 0.72, 0.65)
		sb.collider_offset = Vector3(0.0, 0.36, 0.0)
		sb.position = pos
		sb.rotation_degrees = Vector3(0.0, yaw_deg, 0.0)
		sb.add_to_group("zombies_mode")
		get_tree().current_scene.add_child(sb)
	else:
		var tur := Turret.new()
		tur.setup(item_id, pos, player_id)
		get_tree().current_scene.add_child(tur)
	AudioManager.play("pickup_ammo", -1.0, 1.0)
	ExplosionFactory.explode(pos + Vector3(0.0, 0.4, 0.0), 1.2, 0.0, 0.0, -1, Color("#22c55e"), 0.0, 0.15, false)
	return true


func upgrade_nearest_turret(player_id: int, tank_pos: Vector3) -> bool:
	var t := find_nearest_turret(tank_pos, 7.5)
	if t == null or t.tier >= Turret.MAX_TIER:
		return false
	var cost := t.get_upgrade_cost()
	if not GameManager.spend_scrap(player_id, cost):
		return false
	return t.upgrade()


func refill_nearest_turret(player_id: int, tank_pos: Vector3) -> bool:
	var t := find_nearest_turret(tank_pos, 8.5)
	if t == null or t.turret_kind != "gatling":
		# Fallback: find any placed gatling needing ammo
		for n in get_tree().get_nodes_in_group("turrets"):
			if n is Turret and (n as Turret).turret_kind == "gatling" and (n as Turret).ammo < (n as Turret).max_ammo:
				t = n as Turret
				break
	if t == null or t.turret_kind != "gatling":
		return false
	if not GameManager.spend_scrap(player_id, Turret.REFILL_COST):
		return false
	t.refill_ammo(500)
	return true


# ---------------------------------------------------------------------------
# Companion Mini-Tank Management (1 per player, 4-tier branching T4A/T4B)
# ---------------------------------------------------------------------------

func _get_valid_companion(player_id: int) -> CompanionTank:
	if not _companions.has(player_id):
		return null
	var c = _companions[player_id]
	if c != null and is_instance_valid(c):
		return c as CompanionTank
	_companions.erase(player_id)
	return null


func get_companion_json(player_id: int) -> Variant:
	var c := _get_valid_companion(player_id)
	if c == null:
		return null
	return c.to_status_json()


func buy_companion(player_id: int, owner_pos: Vector3) -> bool:
	if _get_valid_companion(player_id) != null:
		return false
	var cost: int = int(COMP_COSTS["buy"])
	if not GameManager.spend_scrap(player_id, cost):
		return false
	var sp := Vector3(
		clampf(owner_pos.x + 2.4, -ArenaBuilder.HALF_W + 2.0, ArenaBuilder.HALF_W - 2.0),
		0.0,
		clampf(owner_pos.z + 1.8, -ArenaBuilder.HALF_D + 2.0, ArenaBuilder.HALF_D - 2.0)
	)
	var comp := CompanionTank.new()
	comp.setup(player_id, sp, "t1")
	get_tree().current_scene.add_child(comp)
	_companions[player_id] = comp
	AudioManager.play("pickup_ultra", -1.0, 1.0)
	ExplosionFactory.explode(sp + Vector3(0.0, 0.5, 0.0), 1.5, 0.0, 0.0, -1, Color("#4ade80"), 0.0, 0.2, false)
	return true


func upgrade_companion(player_id: int, branch: String = "") -> bool:
	var comp := _get_valid_companion(player_id)
	if comp == null:
		return false
	var target_tier := ""
	if comp.tier_key == "t1":
		target_tier = "t2"
	elif comp.tier_key == "t2":
		target_tier = "t3"
	elif comp.tier_key == "t3":
		if branch == "t4a" or branch == "t4b":
			target_tier = branch
		else:
			target_tier = "t4a"
	else:
		return false
	var cost: int = int(COMP_COSTS[target_tier])
	if not GameManager.spend_scrap(player_id, cost):
		return false
	return comp.upgrade_to(target_tier)


func repair_companion(player_id: int) -> bool:
	var comp := _get_valid_companion(player_id)
	if comp == null or comp.is_alive():
		return false
	var cost: int = int(COMP_COSTS["repair"])
	if not GameManager.spend_scrap(player_id, cost):
		return false
	comp.repair_now()
	return true


func revive_companions() -> void:
	for pid in _companions.keys():
		var comp := _get_valid_companion(int(pid))
		if comp != null:
			if not comp.is_alive():
				comp.repair_now()
			else:
				comp.hp = comp.max_hp
				comp._refresh_ui()
