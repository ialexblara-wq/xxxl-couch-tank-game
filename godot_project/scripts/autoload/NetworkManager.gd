extends Node
## Embedded HTTP static server (Port 8080) + WebSocket game server (Port 8081).
## Zero external dependencies — runs completely inside Godot 4 on Windows / Linux / SteamOS.

const HTTP_PORT := 8080
const WS_PORT := 8081
const CONTROLLER_PATH := "res://web/controller.html"
const STATE_PUSH_INTERVAL := 0.05  # 20 Hz HUD sync to phones

var lan_ip := "127.0.0.1"
var http_server := TCPServer.new()
var ws_server := TCPServer.new()
var http_ok := false
var ws_ok := false

# Active HTTP connections waiting for full request headers
var _http_clients: Array[Dictionary] = []
# Pending TCP connections upgrading to WebSocket
var _ws_pending: Array[Dictionary] = []
# Live WebSocket clients: [{ "ws": WebSocketPeer, "player_id": int, "pending_haptic": String }]
var _ws_clients: Array[Dictionary] = []

var _cached_html := PackedByteArray()
var _html_loaded := false
var _push_accum := 0.0
var _radar_accum := 0.0
var _radar_watchers: Dictionary = {} # player_id -> bool


func _ready() -> void:
	lan_ip = detect_lan_ip()
	_load_controller_html()
	var herr := http_server.listen(HTTP_PORT, "0.0.0.0")
	http_ok = (herr == OK)
	var werr := ws_server.listen(WS_PORT, "0.0.0.0")
	ws_ok = (werr == OK)
	print("[NetworkManager] LAN=%s | HTTP :%d=%s | WS :%d=%s" % [
		lan_ip, HTTP_PORT, "OK" if http_ok else "ERR:%d" % herr,
		WS_PORT, "OK" if ws_ok else "ERR:%d" % werr
	])


func get_join_url() -> String:
	return "http://%s:%d" % [lan_ip, HTTP_PORT]


func detect_lan_ip() -> String:
	# Score candidate IPv4 addresses preferring private RFC1918 LAN interfaces
	var addrs := IP.get_local_addresses()
	var best := ""
	var best_score := -1
	for raw in addrs:
		var a := str(raw)
		if ":" in a or a.begins_with("127.") or a.begins_with("169.254.") or a == "0.0.0.0":
			continue
		var score := 1
		if a.begins_with("192.168."):
			score = 100
		elif a.begins_with("10."):
			score = 80
		elif a.begins_with("172."):
			var parts := a.split(".")
			if parts.size() == 4:
				var second := int(parts[1])
				if second >= 16 and second <= 31:
					score = 60
		# Slight penalty for common virtual adapters ending in .1 (e.g. Hyper-V / WSL)
		if a.ends_with(".1"):
			score -= 10
		if score > best_score:
			best_score = score
			best = a
	return best if best != "" else "127.0.0.1"


func _load_controller_html() -> void:
	var exe_dir := OS.get_executable_path().get_base_dir()
	var candidates: Array[String] = [
		CONTROLLER_PATH,
		ProjectSettings.globalize_path(CONTROLLER_PATH),
		exe_dir.path_join("web/controller.html"),
		exe_dir.path_join("godot_project/web/controller.html"),
		exe_dir.path_join("controller.html"),
	]
	for p in candidates:
		if p != "" and FileAccess.file_exists(p):
			var f := FileAccess.open(p, FileAccess.READ)
			if f != null:
				_cached_html = f.get_buffer(f.get_length())
				f.close()
				if _cached_html.size() > 64:
					_html_loaded = true
					print("[NetworkManager] Loaded controller.html from %s (%d bytes)" % [p, _cached_html.size()])
					return
	_html_loaded = false
	_cached_html = "<h1>Missing res://web/controller.html</h1><p>Place controller.html inside godot_project/web/ and refresh.</p>".to_utf8_buffer()


func _process(delta: float) -> void:
	_poll_http_server()
	_poll_ws_server()
	_push_accum += delta
	if _push_accum >= STATE_PUSH_INTERVAL:
		_push_accum = 0.0
		broadcast_states()
	if not _radar_watchers.is_empty():
		_radar_accum += delta
		if _radar_accum >= 0.5:
			_radar_accum = 0.0
			_broadcast_radar_snapshots()


func open_air_volley(player_id: int) -> void:
	_radar_watchers[player_id] = true
	AudioManager.play("radar_lock", -2.5, 0.9)
	for c in _ws_clients:
		if c.player_id == player_id and c.ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
			c.ws.send_text(JSON.stringify({
				"type": "open_air_volley",
				"arena_w": ArenaBuilder.ARENA_W,
				"arena_d": ArenaBuilder.ARENA_D,
			}))
	_broadcast_radar_snapshots()


func clear_radar_watchers() -> void:
	_radar_watchers.clear()


func _broadcast_radar_snapshots() -> void:
	var p_list: Array = []
	for node in get_tree().get_nodes_in_group("tanks"):
		if node is TankController and node.is_alive():
			p_list.append({
				"id": node.player_id,
				"x": snappedf(node.global_position.x, 0.1),
				"z": snappedf(node.global_position.z, 0.1),
				"color": "#" + node.player_color.to_html(false),
			})
	var cover_list: Array = []
	for node in get_tree().get_nodes_in_group("solid_cover"):
		if node is DestructibleProp:
			cover_list.append({
				"x": snappedf(node.global_position.x, 0.1),
				"z": snappedf(node.global_position.z, 0.1),
				"w": snappedf(node.collider_size.x, 0.1),
				"d": snappedf(node.collider_size.z, 0.1),
			})
	var payload := JSON.stringify({
		"type": "radar_snapshot",
		"arena_w": ArenaBuilder.ARENA_W,
		"arena_d": ArenaBuilder.ARENA_D,
		"players": p_list,
		"cover": cover_list,
	})
	for c in _ws_clients:
		if _radar_watchers.has(c.player_id) and c.ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
			c.ws.send_text(payload)


func queue_haptic(player_id: int, event_name: String) -> void:
	for c in _ws_clients:
		if c.player_id == player_id:
			c.pending_haptic = event_name
			# Send immediately for crisp tactile latency
			_send_state_to_client(c)


func send_sfx(player_id: int, sfx_name: String) -> void:
	## Sends a zero-latency fire/cast SFX trigger directly to that player's phone speaker.
	for c in _ws_clients:
		if c.player_id == player_id and c.ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
			c.ws.send_text(JSON.stringify({"type": "sfx", "name": sfx_name}))
			return


func send_phone_fx(player_id: int, fx_kind: String, duration_ms: int = 1200, label: String = "") -> void:
	## Sends visual screen FX (rad green glow, pyro fire vignette, cowboy marked alert) to a target's phone.
	for c in _ws_clients:
		if c.player_id == player_id and c.ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
			c.ws.send_text(JSON.stringify({
				"type": "phone_fx",
				"kind": fx_kind,
				"duration_ms": duration_ms,
				"text": label,
			}))
			return


func broadcast_phase_change() -> void:
	broadcast_states(true)


func broadcast_states(force_immediate: bool = false) -> void:
	for c in _ws_clients:
		if c.player_id > 0 and (force_immediate or c.ws.get_ready_state() == WebSocketPeer.STATE_OPEN):
			_send_state_to_client(c)


func _send_state_to_client(c: Dictionary) -> void:
	var ws: WebSocketPeer = c.ws
	if ws.get_ready_state() != WebSocketPeer.STATE_OPEN:
		return
	var pid: int = c.player_id
	if not GameManager.players.has(pid):
		return
	var s: Dictionary = GameManager.players[pid]
	var tinfo := GameManager.get_tank_info(str(s.tank))
	var max_cd: float = maxf(0.01, float(s.super_max_cd))
	var charge := clampf(1.0 - float(s.super_cd) / max_cd, 0.0, 1.0)
	var haptic: String = c.pending_haptic
	c.pending_haptic = ""
	var winner_name := ""
	if GameManager.match_winner_id > 0 and GameManager.players.has(GameManager.match_winner_id):
		var wsess: Dictionary = GameManager.players[GameManager.match_winner_id]
		winner_name = "P%d %s" % [GameManager.match_winner_id, str(wsess.name)]
	var msg := {
		"type": "state",
		"player_id": pid,
		"is_host": pid == GameManager.get_host_player_id(),
		"name": s.name,
		"color": s.color,
		"tank": s.tank,
		"team_id": int(s.get("team_id", 0)),
		"team_count": GameManager.active_team_count(),
		"is_team_mode": GameManager.is_team_mode(),
		"conquest_attack_team": GameManager.conquest_attack_team,
		"conquest_defend_team": GameManager.conquest_defend_team,
		"ready": s.ready,
		"phase": GameManager.get_phase_name(),
		"mode": GameManager.get_mode_name(),
		"mode_label": GameManager.get_mode_label(),
		"map": GameManager.get_map_name(),
		"map_label": GameManager.get_map_label(),
		"rounds_to_win": GameManager.rounds_to_win,
		"dm_duration_sec": GameManager.dm_duration_sec,
		"koth_target_score": GameManager.koth_target_score,
		"alive": bool(s.get("alive", true)),
		"respawn_left": snappedf(float(s.get("respawn_left", 0.0)), 0.1),
		"hp": s.hp,
		"max_hp": s.max_hp,
		"super_name": tinfo.super_name,
		"ultra_name": tinfo.ultra_name,
		"super_cd": snappedf(s.super_cd, 0.1),
		"super_cd_remaining": snappedf(s.super_cd, 0.1),
		"super_cd_max": snappedf(max_cd, 0.1),
		"super_charge": snappedf(charge, 0.01),
		"ultra_kills": int(s.get("ultra_kills", 0)),
		"ultra_hits": int(s.get("ultra_hits", 0)),
		"ultra_req_kills": int(s.get("ultra_req_kills", int(tinfo.ultra_kills))),
		"ultra_req_hits": int(s.get("ultra_req_hits", int(tinfo.ultra_hits))),
		"ultra_kills_left": int(s.get("ultra_kills_left", int(tinfo.ultra_kills))),
		"ultra_ready": s.ultra_ready,
		"special_ammo_count": s.special_ammo_count,
		"special_ammo_type": s.special_ammo_type,
		"round_wins": int(s.get("round_wins", 0)),
		"score": int(s.get("score", 0)),
		"kills": s.kills,
		"deaths": int(s.get("deaths", 0)),
		"scrap": int(s.get("scrap", 0)),
		"scrap_spent": int(s.get("scrap_spent", 0)),
		"zombies_killed": int(s.get("zombies_killed", 0)),
		"zombie_wave": GameManager.zombie_wave,
		"zombie_buy_phase": GameManager.zombie_buy_phase,
		"zombie_buy_timer": snappedf(GameManager.zombie_buy_timer, 0.1),
		"zombies_left": GameManager.zombies_left,
		"near_turret": _get_near_turret(pid),
		"companion": _get_companion(pid),
		"match_winner_text": winner_name if GameManager.phase == GameManager.Phase.MATCH_OVER else GameManager.round_winner_text,
		"countdown_left": snappedf(GameManager.phase_timer, 0.1) if GameManager.phase == GameManager.Phase.COUNTDOWN else 0.0,
		"haptic_event": haptic,
	}
	ws.send_text(JSON.stringify(msg))


# ---------------------------------------------------------------------------
# Embedded HTTP Server (Port 8080)
# ---------------------------------------------------------------------------

func _poll_http_server() -> void:
	if http_ok:
		while http_server.is_connection_available():
			var tcp := http_server.take_connection()
			if tcp != null:
				tcp.set_no_delay(true)
				_http_clients.append({"tcp": tcp, "buf": "", "age": 0.0})

	var dt := get_process_delta_time()
	for i in range(_http_clients.size() - 1, -1, -1):
		var c := _http_clients[i]
		var tcp: StreamPeerTCP = c.tcp
		tcp.poll()
		c.age += dt
		var st := tcp.get_status()
		if c.get("sent", false):
			# Keep socket alive briefly so Windows/Linux flushes full HTML payload cleanly
			if st != StreamPeerTCP.STATUS_CONNECTED or c.age > 0.20:
				tcp.disconnect_from_host()
				_http_clients.remove_at(i)
			continue
		if st != StreamPeerTCP.STATUS_CONNECTED or c.age > 3.0:
			tcp.disconnect_from_host()
			_http_clients.remove_at(i)
			continue
		var avail := tcp.get_available_bytes()
		if avail > 0:
			var got := tcp.get_utf8_string(avail)
			c.buf += got
		if "\r\n\r\n" in c.buf or "\n\n" in c.buf:
			_handle_http_request(tcp, c.buf)
			c.sent = true
			c.age = 0.0


func _handle_http_request(tcp: StreamPeerTCP, req: String) -> void:
	var lines := req.split("\n")
	if lines.is_empty():
		return
	var req_parts := lines[0].strip_edges().split(" ")
	if req_parts.size() < 2:
		return
	var path := req_parts[1].split("?")[0]
	if path == "/" or path == "/index.html" or path == "/controller.html":
		if not _html_loaded:
			_load_controller_html()
		_send_http_response(tcp, 200, "OK", "text/html; charset=utf-8", _cached_html)
	elif path == "/api/roster":
		var payload := JSON.stringify({"ws_port": WS_PORT, "roster": GameManager.get_roster_json()})
		_send_http_response(tcp, 200, "OK", "application/json; charset=utf-8", payload.to_utf8_buffer())
	elif path == "/health":
		_send_http_response(tcp, 200, "OK", "application/json", "{\"ok\":true}".to_utf8_buffer())
	elif path == "/favicon.ico":
		_send_http_response(tcp, 204, "No Content", "text/plain", PackedByteArray())
	else:
		_send_http_response(tcp, 404, "Not Found", "text/plain", "Not Found".to_utf8_buffer())


func _send_http_response(tcp: StreamPeerTCP, code: int, reason: String, mime: String, body: PackedByteArray) -> void:
	var header := (
		"HTTP/1.1 %d %s\r\n" % [code, reason]
		+ "Content-Type: %s\r\n" % mime
		+ "Content-Length: %d\r\n" % body.size()
		+ "Cache-Control: no-store\r\n"
		+ "Access-Control-Allow-Origin: *\r\n"
		+ "Connection: close\r\n\r\n"
	).to_utf8_buffer()
	tcp.put_data(header)
	if body.size() > 0:
		tcp.put_data(body)


# ---------------------------------------------------------------------------
# Embedded WebSocket Server (Port 8081)
# ---------------------------------------------------------------------------

func _poll_ws_server() -> void:
	if ws_ok:
		while ws_server.is_connection_available():
			var tcp := ws_server.take_connection()
			if tcp != null:
				tcp.set_no_delay(true)
				var ws := WebSocketPeer.new()
				var err := ws.accept_stream(tcp)
				if err == OK:
					_ws_clients.append({"ws": ws, "player_id": -1, "pending_haptic": ""})
				else:
					tcp.disconnect_from_host()

	for i in range(_ws_clients.size() - 1, -1, -1):
		var c := _ws_clients[i]
		var ws: WebSocketPeer = c.ws
		ws.poll()
		var state := ws.get_ready_state()
		if state == WebSocketPeer.STATE_OPEN:
			while ws.get_available_packet_count() > 0:
				var raw := ws.get_packet().get_string_from_utf8()
				_handle_ws_message(c, raw)
		elif state == WebSocketPeer.STATE_CLOSED:
			if c.player_id > 0:
				GameManager.mark_disconnected(c.player_id)
			_ws_clients.remove_at(i)


func _handle_ws_message(c: Dictionary, raw: String) -> void:
	var parsed = JSON.parse_string(raw)
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var msg: Dictionary = parsed
	var mtype: String = str(msg.get("type", ""))
	var ws: WebSocketPeer = c.ws

	match mtype:
		"join", "reconnect":
			var token := str(msg.get("token", ""))
			var pname := str(msg.get("name", ""))
			var ptank := str(msg.get("tank", ""))
			var sess := GameManager.register_or_reconnect(token, pname, ptank)
			if sess.is_empty():
				ws.send_text(JSON.stringify({"type": "error", "message": "Lobby full (8/8 players)"}))
				return
			c.player_id = sess.player_id
			ws.send_text(JSON.stringify({
				"type": "welcome",
				"player_id": sess.player_id,
				"token": sess.token,
				"name": sess.name,
				"color": sess.color,
				"tank": sess.tank,
				"team_id": int(sess.get("team_id", 0)),
				"team_count": GameManager.active_team_count(),
				"is_team_mode": GameManager.is_team_mode(),
				"ready": sess.ready,
				"phase": GameManager.get_phase_name(),
				"roster": GameManager.get_roster_json(),
			}))
			_send_state_to_client(c)

		"select_tank":
			if c.player_id > 0:
				GameManager.set_player_tank(c.player_id, str(msg.get("tank", "cowboy")))
				_send_state_to_client(c)

		"set_team":
			if c.player_id > 0 and GameManager.phase == GameManager.Phase.LOBBY:
				GameManager.assign_player_team(c.player_id, int(msg.get("team_id", 0)))
				broadcast_states(true)

		"ready":
			if c.player_id > 0:
				GameManager.set_player_ready(c.player_id, bool(msg.get("ready", true)))
				_send_state_to_client(c)

		"set_mode":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase == GameManager.Phase.LOBBY:
				GameManager.set_match_mode_by_name(str(msg.get("mode", "lts")))
				broadcast_states(true)

		"set_map":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase == GameManager.Phase.LOBBY:
				GameManager.set_map_by_name(str(msg.get("map", "industrial")))
				broadcast_states(true)

		"set_option":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase == GameManager.Phase.LOBBY:
				GameManager.set_mode_option(int(msg.get("value", 2)))
				broadcast_states(true)

		"start_match":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase == GameManager.Phase.LOBBY:
				GameManager.start_match()

		"rematch":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase == GameManager.Phase.MATCH_OVER:
				GameManager.rematch_same_tanks()

		"back_to_lobby":
			if c.player_id == GameManager.get_host_player_id() and GameManager.phase != GameManager.Phase.LOBBY:
				GameManager.return_to_lobby()

		"input":
			var pid: int = c.player_id
			if pid > 0 and GameManager.players.has(pid):
				var inp: Dictionary = GameManager.players[pid].input
				inp.move_x = clampf(float(msg.get("move_x", 0.0)), -1.0, 1.0)
				inp.move_y = clampf(float(msg.get("move_y", 0.0)), -1.0, 1.0)
				inp.aim_x = clampf(float(msg.get("aim_x", 0.0)), -1.0, 1.0)
				inp.aim_y = clampf(float(msg.get("aim_y", 0.0)), -1.0, 1.0)
				inp.fire_down = bool(msg.get("fire_down", false))
				if bool(msg.get("fire_release", false)):
					inp.fire_release = true
				inp.fire_mode = str(msg.get("fire_mode", "release"))
				inp.ammo_mode = str(msg.get("ammo_mode", "standard"))
				inp.simple_mode = bool(msg.get("simple_mode", false))
				inp.ability_aiming = bool(msg.get("ability_aiming", false))
				var ab_type := str(msg.get("ability_type", msg.get("ability_aim_kind", "super")))
				inp.ability_aim_kind = ab_type
				var ab_x := float(msg.get("ability_aim_x", msg.get("aim_x", 0.0)))
				var ab_y := float(msg.get("ability_aim_y", msg.get("aim_y", 0.0)))
				inp.ability_aim_x = clampf(ab_x, -1.0, 1.0)
				inp.ability_aim_y = clampf(ab_y, -1.0, 1.0)
				inp.ability_aim_mag = clampf(float(msg.get("aim_mag", Vector2(ab_x, ab_y).length())), 0.0, 1.0)
				inp.ability_cancel = bool(msg.get("ability_cancel", false))
				if bool(msg.get("ability_fire", false)):
					if not bool(inp.ability_cancel):
						inp.ability_fire = true
						inp.ability_fire_kind = str(msg.get("ability_fire_kind", ab_type))
						inp.ability_smart_aim = bool(msg.get("ability_smart_aim", false))
				if bool(msg.get("super_pressed", false)):
					inp.super_pressed = true

		"air_volley_target":
			var pid2: int = c.player_id
			_radar_watchers.erase(pid2)
			AudioManager.play("radar_lock", -1.0, 1.15)
			if pid2 > 0:
				var tx := clampf(float(msg.get("x", 0.0)), -22.0, 22.0)
				var tz := clampf(float(msg.get("z", 0.0)), -16.0, 16.0)
				var rad := clampf(float(msg.get("radius", 4.5)), 2.2, 7.5)
				var main := get_tree().current_scene
				if main != null and main.has_method("launch_air_volley"):
					main.launch_air_volley(pid2, Vector3(tx, 0.0, tz), rad)

		"air_volley_cancel":
			_radar_watchers.erase(c.player_id)

		"ping":
			ws.send_text(JSON.stringify({"type": "pong", "t": msg.get("t", 0)}))

		"shop_preview":
			var main_sp := get_tree().current_scene
			if main_sp != null and main_sp.has_method("set_shop_preview"):
				main_sp.set_shop_preview(c.player_id, str(msg.get("item", "")))

		"shop_place":
			var main_pl := get_tree().current_scene
			if main_pl != null and main_pl.has_method("place_shop_item"):
				var ok: bool = bool(main_pl.place_shop_item(c.player_id, str(msg.get("item", ""))))
				if ok:
					queue_haptic(c.player_id, "fire")
				_send_state_to_client(c)

		"shop_cancel":
			var main_cn := get_tree().current_scene
			if main_cn != null and main_cn.has_method("set_shop_preview"):
				main_cn.set_shop_preview(c.player_id, "")

		"shop_upgrade":
			var main_up := get_tree().current_scene
			if main_up != null and main_up.has_method("upgrade_turret_for_player"):
				if bool(main_up.upgrade_turret_for_player(c.player_id)):
					queue_haptic(c.player_id, "super")
				_send_state_to_client(c)

		"shop_refill":
			var main_rf := get_tree().current_scene
			if main_rf != null and main_rf.has_method("refill_turret_for_player"):
				if bool(main_rf.refill_turret_for_player(c.player_id)):
					queue_haptic(c.player_id, "fire")
				_send_state_to_client(c)

		"shop_skip_buy":
			var main_sk := get_tree().current_scene
			if c.player_id == GameManager.get_host_player_id() and main_sk != null and main_sk.has_method("skip_zombie_buy"):
				main_sk.skip_zombie_buy()

		"comp_buy":
			var main_cb := get_tree().current_scene
			if main_cb != null and main_cb.has_method("buy_companion_for_player"):
				if bool(main_cb.buy_companion_for_player(c.player_id)):
					queue_haptic(c.player_id, "super")
				_send_state_to_client(c)

		"comp_upgrade":
			var main_cu := get_tree().current_scene
			if main_cu != null and main_cu.has_method("upgrade_companion_for_player"):
				if bool(main_cu.upgrade_companion_for_player(c.player_id, str(msg.get("branch", "")))):
					queue_haptic(c.player_id, "ultra")
				_send_state_to_client(c)

		"comp_repair":
			var main_cr := get_tree().current_scene
			if main_cr != null and main_cr.has_method("repair_companion_for_player"):
				if bool(main_cr.repair_companion_for_player(c.player_id)):
					queue_haptic(c.player_id, "fire")
				_send_state_to_client(c)

		"shop_code":
			var code := str(msg.get("code", ""))
			if c.player_id > 0 and code == "ADMINPACHITO":
				GameManager.add_scrap(c.player_id, 99999)
				AudioManager.play("ultra_ready", 0.0, 1.0)
				queue_haptic(c.player_id, "ultra")
				ws.send_text(JSON.stringify({"type": "code_result", "ok": true, "bonus": 99999}))
				_send_state_to_client(c)
			else:
				ws.send_text(JSON.stringify({"type": "code_result", "ok": false}))


func _get_near_turret(pid: int) -> Variant:
	if GameManager.match_mode != GameManager.MatchMode.ZOMBIES:
		return null
	var cur := get_tree().current_scene
	if cur != null and cur.has_method("get_near_turret_for_player"):
		return cur.get_near_turret_for_player(pid)
	return null


func _get_companion(pid: int) -> Variant:
	if GameManager.match_mode != GameManager.MatchMode.ZOMBIES:
		return null
	var cur := get_tree().current_scene
	if cur != null and cur.has_method("get_companion_for_player"):
		return cur.get_companion_for_player(pid)
	return null
