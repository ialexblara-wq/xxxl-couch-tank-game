class_name ScoreboardUI
extends CanvasLayer
## High-contrast XXXL projector HUD, Kill-Feed, Countdown Banner,
## End-of-Round Winner Banner, and Full Ranked Match-Over Scoreboard & Podium.

signal rematch_requested
signal lobby_requested

const MAX_KILL_FEED := 4

var _top_bar: PanelContainer
var _mode_label: Label
var _timer_label: Label
var _pips_row: HBoxContainer

var _kill_feed: VBoxContainer
var _ability_banner_holder: VBoxContainer
var _countdown_label: Label
var _round_overlay: PanelContainer
var _round_title: Label
var _round_table: VBoxContainer

class MinimapControl extends Control:
	var arena_half := Vector2(40.0, 30.0)
	func _draw() -> void:
		var sz := size
		draw_rect(Rect2(Vector2.ZERO, sz), Color(0.05, 0.08, 0.11, 0.78), true)
		draw_rect(Rect2(Vector2.ZERO, sz), Color(1, 1, 1, 0.25), false, 2.0)
		var pad := 10.0
		var usable := sz - Vector2(pad * 2.0, pad * 2.0)
		var to_map := func(wp: Vector3) -> Vector2:
			var nx := clampf((wp.x + arena_half.x) / maxf(1.0, arena_half.x * 2.0), 0.0, 1.0)
			var nz := clampf((wp.z + arena_half.y) / maxf(1.0, arena_half.y * 2.0), 0.0, 1.0)
			return Vector2(pad + nx * usable.x, pad + nz * usable.y)
		if GameManager.match_mode == GameManager.MatchMode.CONQUEST:
			var rp: Vector2 = to_map.call(GameManager.conquest_ring_pos)
			var rad := (GameManager.conquest_ring_radius / maxf(1.0, arena_half.x * 2.0)) * usable.x
			var rc := Color("#facc15")
			if GameManager.conquest_ring_status == "CAPTURING":
				rc = GameManager.get_team_color(GameManager.conquest_attack_team)
			elif GameManager.conquest_ring_status == "CONTESTED":
				rc = Color("#ef4444")
			draw_circle(rp, maxf(6.0, rad), Color(rc.r, rc.g, rc.b, 0.22))
			draw_arc(rp, maxf(6.0, rad), 0.0, TAU, 28, rc, 2.2)
			if GameManager.conquest_ring_progress > 0.5:
				draw_arc(rp, maxf(8.5, rad + 2.5), -PI * 0.5, -PI * 0.5 + TAU * (GameManager.conquest_ring_progress / 100.0), 28, Color("#22c55e"), 2.5)
		for node in get_tree().get_nodes_in_group("tanks"):
			if not (node is TankController):
				continue
			var t := node as TankController
			var mp: Vector2 = to_map.call(t.global_position)
			var c := t.player_color
			if t.is_alive():
				draw_circle(mp, 4.5, c)
				draw_arc(mp, 4.5, 0.0, TAU, 12, Color.BLACK, 1.2)
			else:
				draw_arc(mp, 3.0, 0.0, TAU, 10, Color(c.r, c.g, c.b, 0.4), 1.2)

var _match_overlay: ColorRect
var _match_title: Label
var _match_sub: Label
var _match_table: VBoxContainer
var _mvp_panel: PanelContainer
var _minimap: MinimapControl
var _glow_t := 0.0

var _prev_countdown_txt := ""


func _ready() -> void:
	layer = 8
	_build_top_bar()
	_build_kill_feed()
	_build_ability_banner()
	_build_countdown_banner()
	_build_round_overlay()
	_build_match_overlay()
	_minimap = MinimapControl.new()
	_minimap.anchor_left = 0.0
	_minimap.anchor_right = 0.0
	_minimap.anchor_top = 1.0
	_minimap.anchor_bottom = 1.0
	_minimap.offset_left = 20.0
	_minimap.offset_right = 228.0
	_minimap.offset_top = -176.0
	_minimap.offset_bottom = -20.0
	_minimap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap.visible = false
	add_child(_minimap)
	GameManager.stats_updated.connect(_refresh_top_bar)
	GameManager.kill_feed_event.connect(_push_kill_feed)
	GameManager.ability_cast_event.connect(_push_ability_banner)
	GameManager.match_phase_changed.connect(_on_phase_changed)
	_on_phase_changed(GameManager.get_phase_name())


func _build_top_bar() -> void:
	_top_bar = PanelContainer.new()
	_top_bar.anchor_left = 0.0
	_top_bar.anchor_right = 1.0
	_top_bar.offset_left = 180.0
	_top_bar.offset_right = -24.0
	_top_bar.offset_top = 12.0
	_top_bar.offset_bottom = 72.0
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.06, 0.08, 0.12, 0.84)
	st.border_color = Color(1, 1, 1, 0.16)
	st.set_border_width_all(2)
	st.set_corner_radius_all(14)
	st.content_margin_left = 18
	st.content_margin_right = 18
	st.content_margin_top = 6
	st.content_margin_bottom = 6
	_top_bar.add_theme_stylebox_override("panel", st)
	add_child(_top_bar)

	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 20)
	_top_bar.add_child(h)

	_mode_label = Label.new()
	_mode_label.add_theme_font_size_override("font_size", 18)
	_mode_label.add_theme_color_override("font_color", Color("#94a3b8"))
	_mode_label.custom_minimum_size = Vector2(240, 0)
	h.add_child(_mode_label)

	_timer_label = Label.new()
	_timer_label.add_theme_font_size_override("font_size", 28)
	_timer_label.add_theme_color_override("font_color", Color("#facc15"))
	_timer_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_timer_label.custom_minimum_size = Vector2(180, 0)
	h.add_child(_timer_label)

	_pips_row = HBoxContainer.new()
	_pips_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_pips_row.alignment = BoxContainer.ALIGNMENT_END
	_pips_row.add_theme_constant_override("separation", 10)
	h.add_child(_pips_row)


func _build_kill_feed() -> void:
	_kill_feed = VBoxContainer.new()
	_kill_feed.anchor_left = 1.0
	_kill_feed.anchor_right = 1.0
	_kill_feed.offset_left = -380.0
	_kill_feed.offset_right = -24.0
	_kill_feed.offset_top = 86.0
	_kill_feed.offset_bottom = 320.0
	_kill_feed.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_kill_feed.add_theme_constant_override("separation", 6)
	add_child(_kill_feed)


func _build_ability_banner() -> void:
	_ability_banner_holder = VBoxContainer.new()
	_ability_banner_holder.anchor_left = 0.5
	_ability_banner_holder.anchor_right = 0.5
	_ability_banner_holder.offset_left = -340.0
	_ability_banner_holder.offset_right = 340.0
	_ability_banner_holder.offset_top = 84.0
	_ability_banner_holder.offset_bottom = 240.0
	_ability_banner_holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ability_banner_holder.alignment = BoxContainer.ALIGNMENT_BEGIN
	_ability_banner_holder.add_theme_constant_override("separation", 8)
	add_child(_ability_banner_holder)


func _push_ability_banner(pid: int, tank_name: String, ability_name: String, is_ultra: bool, color_hex: String) -> void:
	if _ability_banner_holder == null or GameManager.phase != GameManager.Phase.PLAYING:
		return
	while _ability_banner_holder.get_child_count() >= 3:
		var old := _ability_banner_holder.get_child(0)
		_ability_banner_holder.remove_child(old)
		old.queue_free()

	var pcol := Color(color_hex) if color_hex != "" else Color("#facc15")
	var panel := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.14, 0.04, 0.24, 0.90) if is_ultra else Color(0.06, 0.09, 0.14, 0.84)
	st.border_color = Color("#c084fc") if is_ultra else pcol
	st.set_border_width_all(3 if is_ultra else 2)
	st.set_corner_radius_all(12)
	st.content_margin_left = 18
	st.content_margin_right = 18
	st.content_margin_top = 6
	st.content_margin_bottom = 6
	panel.add_theme_stylebox_override("panel", st)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.size_flags_horizontal = Control.SIZE_SHRINK_CENTER

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	panel.add_child(row)

	var sirens: Array[Label] = []
	if is_ultra:
		var s_left := Label.new()
		s_left.text = "((!))"
		s_left.add_theme_font_size_override("font_size", 22)
		s_left.add_theme_color_override("font_color", Color("#ef4444"))
		row.add_child(s_left)
		sirens.append(s_left)

	var who := Label.new()
	who.text = "P%d %s used" % [pid, tank_name]
	who.add_theme_font_size_override("font_size", 22 if is_ultra else 18)
	who.add_theme_color_override("font_color", Color("#f8fafc"))
	who.add_theme_color_override("font_outline_color", Color("#0a0d12"))
	who.add_theme_constant_override("outline_size", 4)
	row.add_child(who)

	# Ability Name badge — Ultras get bold glowing PURPLE outline!
	var ab := Label.new()
	ab.text = ability_name.to_upper() if is_ultra else ability_name
	ab.add_theme_font_size_override("font_size", 26 if is_ultra else 20)
	ab.add_theme_color_override("font_color", Color("#f3e8ff") if is_ultra else pcol.lightened(0.25))
	ab.add_theme_color_override("font_outline_color", Color("#9333ea") if is_ultra else Color("#0a0d12"))
	ab.add_theme_constant_override("outline_size", 9 if is_ultra else 4)
	row.add_child(ab)

	if is_ultra:
		var s_right := Label.new()
		s_right.text = "((!))"
		s_right.add_theme_font_size_override("font_size", 22)
		s_right.add_theme_color_override("font_color", Color("#ef4444"))
		row.add_child(s_right)
		sirens.append(s_right)
		AudioManager.play("ultra_alert", -2.5, 1.0)

	_ability_banner_holder.add_child(panel)
	panel.modulate.a = 0.0
	var tw := panel.create_tween()
	tw.set_ignore_time_scale(true)
	tw.tween_property(panel, "modulate:a", 1.0, 0.14)
	if is_ultra and not sirens.is_empty():
		for k in range(8):
			var col_k := Color("#ef4444") if (k % 2 == 0) else Color("#c084fc")
			tw.tween_callback(func():
				for sr in sirens:
					if is_instance_valid(sr):
						sr.add_theme_color_override("font_color", col_k)
			)
			tw.tween_interval(0.16)
	else:
		tw.tween_interval(1.6)
	tw.tween_interval(0.85 if is_ultra else 0.35)
	tw.tween_property(panel, "modulate:a", 0.0, 0.38)
	tw.tween_callback(panel.queue_free)


func _build_countdown_banner() -> void:
	_countdown_label = Label.new()
	_countdown_label.set_anchors_preset(Control.PRESET_CENTER)
	_countdown_label.offset_left = -280.0
	_countdown_label.offset_right = 280.0
	_countdown_label.offset_top = -120.0
	_countdown_label.offset_bottom = 120.0
	_countdown_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_countdown_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_countdown_label.add_theme_font_size_override("font_size", 148)
	_countdown_label.add_theme_color_override("font_color", Color("#facc15"))
	_countdown_label.add_theme_color_override("font_outline_color", Color("#0a0d12"))
	_countdown_label.add_theme_constant_override("outline_size", 14)
	_countdown_label.pivot_offset = Vector2(280.0, 120.0)
	_countdown_label.visible = false
	add_child(_countdown_label)


func _build_round_overlay() -> void:
	_round_overlay = PanelContainer.new()
	_round_overlay.set_anchors_preset(Control.PRESET_CENTER)
	_round_overlay.offset_left = -360.0
	_round_overlay.offset_right = 360.0
	_round_overlay.offset_top = -180.0
	_round_overlay.offset_bottom = 180.0
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.06, 0.09, 0.14, 0.94)
	st.border_color = Color("#facc15")
	st.set_border_width_all(4)
	st.set_corner_radius_all(20)
	st.set_content_margin_all(28)
	_round_overlay.add_theme_stylebox_override("panel", st)
	_round_overlay.visible = false
	add_child(_round_overlay)

	var v := VBoxContainer.new()
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", 18)
	_round_overlay.add_child(v)

	_round_title = Label.new()
	_round_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_round_title.add_theme_font_size_override("font_size", 42)
	_round_title.add_theme_color_override("font_color", Color("#facc15"))
	v.add_child(_round_title)

	_round_table = VBoxContainer.new()
	_round_table.add_theme_constant_override("separation", 8)
	v.add_child(_round_table)


func _build_match_overlay() -> void:
	_match_overlay = ColorRect.new()
	_match_overlay.color = Color(0.04, 0.06, 0.09, 0.88)
	_match_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_match_overlay.visible = false
	add_child(_match_overlay)

	var m := MarginContainer.new()
	m.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		m.add_theme_constant_override("margin_" + side, 56)
	_match_overlay.add_child(m)

	var card := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.09, 0.12, 0.18, 0.96)
	st.border_color = Color("#facc15")
	st.set_border_width_all(3)
	st.set_corner_radius_all(22)
	st.set_content_margin_all(34)
	card.add_theme_stylebox_override("panel", st)
	m.add_child(card)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 18)
	card.add_child(v)

	_match_title = Label.new()
	_match_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_match_title.add_theme_font_size_override("font_size", 54)
	_match_title.add_theme_color_override("font_color", Color("#facc15"))
	v.add_child(_match_title)

	_match_sub = Label.new()
	_match_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_match_sub.add_theme_font_size_override("font_size", 22)
	_match_sub.add_theme_color_override("font_color", Color("#94a3b8"))
	v.add_child(_match_sub)

	# Column header row
	var hdr := _make_stats_row("#", "PLAYER", "TANK", "SCORE", "KOs", "DEATHS", "DMG", true, Color.WHITE, false)
	v.add_child(hdr)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(scroll)

	_match_table = VBoxContainer.new()
	_match_table.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_match_table.add_theme_constant_override("separation", 8)
	scroll.add_child(_match_table)

	var btn_row := HBoxContainer.new()
	btn_row.alignment = BoxContainer.ALIGNMENT_CENTER
	btn_row.add_theme_constant_override("separation", 24)
	v.add_child(btn_row)

	var rematch_btn := Button.new()
	rematch_btn.text = "PLAY AGAIN (Same Tanks)"
	rematch_btn.custom_minimum_size = Vector2(360, 64)
	rematch_btn.add_theme_font_size_override("font_size", 24)
	var rst := StyleBoxFlat.new()
	rst.bg_color = Color("#22c55e")
	rst.set_corner_radius_all(12)
	rematch_btn.add_theme_stylebox_override("normal", rst)
	rematch_btn.add_theme_color_override("font_color", Color("#052010"))
	rematch_btn.pressed.connect(func(): rematch_requested.emit())
	btn_row.add_child(rematch_btn)

	var lobby_btn := Button.new()
	lobby_btn.text = "BACK TO LOBBY"
	lobby_btn.custom_minimum_size = Vector2(280, 64)
	lobby_btn.add_theme_font_size_override("font_size", 24)
	lobby_btn.pressed.connect(func(): lobby_requested.emit())
	btn_row.add_child(lobby_btn)


func _make_stats_row(
	rank_txt: String, player_txt: String, tank_txt: String,
	score_txt: String, ko_txt: String, death_txt: String, dmg_txt: String,
	is_header: bool, accent: Color, is_mvp: bool
) -> PanelContainer:
	var pc := PanelContainer.new()
	var st := StyleBoxFlat.new()
	if is_header:
		st.bg_color = Color(1, 1, 1, 0.06)
	elif is_mvp:
		st.bg_color = Color(0.24, 0.19, 0.05, 0.94)
		st.border_color = Color("#facc15")
		st.set_border_width_all(3)
	else:
		st.bg_color = Color(0.13, 0.17, 0.24, 0.92)
		st.border_color = Color(accent.r, accent.g, accent.b, 0.55)
		st.set_border_width_all(2)
	st.set_corner_radius_all(10)
	st.content_margin_left = 18
	st.content_margin_right = 18
	st.content_margin_top = 10
	st.content_margin_bottom = 10
	pc.add_theme_stylebox_override("panel", st)
	if is_mvp:
		_mvp_panel = pc

	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	pc.add_child(h)

	var fs := 16 if is_header else 22
	var cols := [
		[rank_txt, 74.0, HORIZONTAL_ALIGNMENT_CENTER, Color("#facc15") if is_mvp else accent],
		[player_txt, 260.0, HORIZONTAL_ALIGNMENT_LEFT, Color("#94a3b8") if is_header else accent],
		[tank_txt, 200.0, HORIZONTAL_ALIGNMENT_LEFT, Color("#94a3b8") if is_header else Color.WHITE],
		[score_txt, 140.0, HORIZONTAL_ALIGNMENT_CENTER, Color("#94a3b8") if is_header else Color("#facc15")],
		[ko_txt, 100.0, HORIZONTAL_ALIGNMENT_CENTER, Color("#94a3b8") if is_header else Color.WHITE],
		[death_txt, 110.0, HORIZONTAL_ALIGNMENT_CENTER, Color("#94a3b8") if is_header else Color("#cbd5e1")],
		[dmg_txt, 120.0, HORIZONTAL_ALIGNMENT_RIGHT, Color("#94a3b8") if is_header else Color("#38bdf8")],
	]
	for idx in range(cols.size()):
		var spec: Array = cols[idx]
		var lbl := Label.new()
		lbl.text = str(spec[0])
		lbl.custom_minimum_size = Vector2(float(spec[1]), 0)
		lbl.horizontal_alignment = int(spec[2])
		lbl.add_theme_font_size_override("font_size", fs)
		lbl.add_theme_color_override("font_color", spec[3])
		if idx == 1:
			lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(lbl)
	return pc


func update_objective_readout(timer_text: String) -> void:
	if _timer_label != null:
		_timer_label.text = timer_text


func update_countdown_visual(time_left: float) -> void:
	var txt := ""
	if time_left > 2.4:
		txt = "3"
	elif time_left > 1.4:
		txt = "2"
	elif time_left > 0.45:
		txt = "1"
	else:
		txt = "GO!"
	if txt != _prev_countdown_txt:
		_prev_countdown_txt = txt
		_countdown_label.text = txt
		_countdown_label.add_theme_color_override("font_color", Color("#22c55e") if txt == "GO!" else Color("#facc15"))
		_countdown_label.scale = Vector2(1.45, 1.45)
		var tw := create_tween()
		tw.tween_property(_countdown_label, "scale", Vector2.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		if txt == "GO!":
			AudioManager.play("countdown_go", 0.0)
		else:
			AudioManager.play("countdown_tick", -1.0)


func set_minimap_bounds(half_ext: Vector2) -> void:
	if _minimap != null:
		_minimap.arena_half = half_ext


func _process(delta: float) -> void:
	if _minimap != null:
		var show_mm := (GameManager.phase == GameManager.Phase.PLAYING) and (
			GameManager.is_team_mode() or GameManager.map_id != GameManager.MapId.INDUSTRIAL_YARD
		)
		_minimap.visible = show_mm
		if show_mm:
			_minimap.queue_redraw()
	if _match_overlay.visible and _mvp_panel != null and is_instance_valid(_mvp_panel):
		_glow_t += delta
		var st := _mvp_panel.get_theme_stylebox("panel") as StyleBoxFlat
		if st != null:
			var pulse := 0.5 + 0.5 * sin(_glow_t * 5.0)
			st.border_color = Color("#facc15").lerp(Color("#fff7c2"), pulse * 0.65)
			st.shadow_color = Color(0.98, 0.80, 0.08, 0.35 + 0.25 * pulse)
			st.shadow_size = 16


func _on_phase_changed(new_phase: String) -> void:
	_top_bar.visible = (new_phase == "countdown" or new_phase == "playing" or new_phase == "round_over")
	_countdown_label.visible = (new_phase == "countdown")
	_round_overlay.visible = (new_phase == "round_over")
	_match_overlay.visible = (new_phase == "match_over")
	if new_phase == "lobby":
		_prev_countdown_txt = ""
		for ch in _kill_feed.get_children():
			ch.queue_free()
	if new_phase == "countdown":
		_prev_countdown_txt = ""
		update_countdown_visual(GameManager.phase_timer)
	elif new_phase == "round_over":
		_populate_round_overlay()
	elif new_phase == "match_over":
		_populate_match_overlay()
	_refresh_top_bar()


func _refresh_top_bar() -> void:
	if _mode_label == null:
		return
	match GameManager.match_mode:
		GameManager.MatchMode.LAST_TANK_STANDING:
			_mode_label.text = "LTS · R%d (FIRST TO %d)" % [GameManager.round_number, GameManager.rounds_to_win]
		GameManager.MatchMode.DEATHMATCH:
			_mode_label.text = "DEATHMATCH · TIMED"
		GameManager.MatchMode.KING_OF_THE_HILL:
			_mode_label.text = "KOTH · FIRST TO %d PTS" % GameManager.koth_target_score
		GameManager.MatchMode.ZOMBIES:
			_mode_label.text = "ZOMBIES · WAVE %d" % maxi(1, GameManager.zombie_wave)
		GameManager.MatchMode.TDM:
			_mode_label.text = "TDM · FIRST TO %d KOs" % GameManager.target_score
		GameManager.MatchMode.CONQUEST:
			_mode_label.text = "CONQUEST · DEFEND RING"

	for ch in _pips_row.get_children():
		ch.queue_free()
	if GameManager.match_mode == GameManager.MatchMode.TDM:
		for tid in range(GameManager.active_team_count()):
			var col := GameManager.get_team_color(tid)
			var pill := PanelContainer.new()
			var pst := StyleBoxFlat.new()
			pst.bg_color = Color(0.11, 0.14, 0.20, 0.92)
			pst.border_color = col
			pst.set_border_width_all(2)
			pst.set_corner_radius_all(9)
			pst.content_margin_left = 12
			pst.content_margin_right = 12
			pst.content_margin_top = 4
			pst.content_margin_bottom = 4
			pill.add_theme_stylebox_override("panel", pst)
			var lbl := Label.new()
			lbl.text = "%s %d" % [GameManager.get_team_name(tid), int(GameManager.team_scores[tid])]
			lbl.add_theme_font_size_override("font_size", 20)
			lbl.add_theme_color_override("font_color", col)
			pill.add_child(lbl)
			_pips_row.add_child(pill)
		return
	elif GameManager.match_mode == GameManager.MatchMode.CONQUEST:
		var lbl := Label.new()
		lbl.text = "TICKETS: %d   |   RING: %d%%   [%s]" % [
			GameManager.conquest_tickets,
			int(roundf(GameManager.conquest_ring_progress)),
			GameManager.conquest_ring_status,
		]
		lbl.add_theme_font_size_override("font_size", 20)
		var scol := Color("#facc15")
		if GameManager.conquest_ring_status == "CAPTURING":
			scol = Color("#22c55e")
		elif GameManager.conquest_ring_status == "CONTESTED":
			scol = Color("#ef4444")
		lbl.add_theme_color_override("font_color", scol)
		_pips_row.add_child(lbl)
		return
	var ids := GameManager.players.keys()
	ids.sort()
	for pid in ids:
		var s: Dictionary = GameManager.players[pid]
		var col := Color(s.color)
		var pill := PanelContainer.new()
		var pst := StyleBoxFlat.new()
		pst.bg_color = Color(0.11, 0.14, 0.20, 0.92)
		pst.border_color = col
		pst.set_border_width_all(2)
		pst.set_corner_radius_all(9)
		pst.content_margin_left = 10
		pst.content_margin_right = 10
		pst.content_margin_top = 4
		pst.content_margin_bottom = 4
		pill.add_theme_stylebox_override("panel", pst)
		if not bool(s.get("alive", true)):
			pill.modulate = Color(1, 1, 1, 0.42)

		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 6)
		pill.add_child(h)

		var plbl := Label.new()
		plbl.text = "P%d" % pid
		plbl.add_theme_font_size_override("font_size", 16)
		plbl.add_theme_color_override("font_color", col)
		h.add_child(plbl)

		if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING:
			for i in range(GameManager.rounds_to_win):
				var dot := ColorRect.new()
				dot.custom_minimum_size = Vector2(12, 12)
				dot.color = Color("#facc15") if i < int(s.round_wins) else Color(1, 1, 1, 0.16)
				dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
				h.add_child(dot)
		else:
			var sc := Label.new()
			sc.text = str(int(s.score))
			sc.add_theme_font_size_override("font_size", 18)
			sc.add_theme_color_override("font_color", Color("#facc15"))
			h.add_child(sc)
		_pips_row.add_child(pill)


func _populate_round_overlay() -> void:
	_round_title.text = GameManager.round_winner_text
	for ch in _round_table.get_children():
		ch.queue_free()
	var ranked := GameManager.get_scoreboard_entries()
	for r in ranked:
		var h := HBoxContainer.new()
		h.add_theme_constant_override("separation", 14)
		var name_lbl := Label.new()
		name_lbl.text = "#%d  P%d %s (%s)" % [int(r.rank), int(r.player_id), str(r.name), str(r.tank_name)]
		name_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		name_lbl.add_theme_font_size_override("font_size", 22)
		name_lbl.add_theme_color_override("font_color", Color(str(r.color)))
		h.add_child(name_lbl)

		var stat_lbl := Label.new()
		if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING:
			stat_lbl.text = "%d / %d WINS  ·  %d KOs" % [int(r.round_wins), GameManager.rounds_to_win, int(r.kills)]
		else:
			stat_lbl.text = "%d PTS  ·  %d KOs" % [int(r.score), int(r.kills)]
		stat_lbl.add_theme_font_size_override("font_size", 20)
		stat_lbl.add_theme_color_override("font_color", Color("#facc15"))
		h.add_child(stat_lbl)
		_round_table.add_child(h)


func _populate_match_overlay() -> void:
	_mvp_panel = null
	var ranked := GameManager.get_scoreboard_entries()
	if GameManager.match_mode == GameManager.MatchMode.ZOMBIES:
		var total_spent := 0
		for pid in GameManager.players:
			total_spent += int(GameManager.players[pid].get("scrap_spent", 0))
		_match_title.text = "SQUAD OVERRUN — WAVE %d REACHED!" % GameManager.zombie_wave
		_match_sub.text = "ZOMBIES CO-OP  ·  TOTAL SCRAP SPENT: $%d" % total_spent
	elif not ranked.is_empty():
		var top: Dictionary = ranked[0]
		_match_title.text = "CROWN CHAMPION: P%d %s (%s)!" % [int(top.player_id), str(top.name), str(top.tank_name).to_upper()]
		_match_sub.text = "%s  ·  FINAL STANDINGS" % GameManager.get_mode_label()
	else:
		_match_title.text = "MATCH OVER!"
		_match_sub.text = "%s  ·  FINAL STANDINGS" % GameManager.get_mode_label()

	for ch in _match_table.get_children():
		ch.queue_free()
	for r in ranked:
		var is_mvp := (int(r.rank) == 1)
		var rank_str := "MVP #1" if is_mvp else ("#%d" % int(r.rank))
		var score_str := ""
		if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING:
			score_str = "%d/%d W" % [int(r.round_wins), GameManager.rounds_to_win]
		else:
			score_str = "%d" % int(r.score)
		var row := _make_stats_row(
			rank_str,
			"P%d  %s" % [int(r.player_id), str(r.name)],
			str(r.tank_name),
			score_str,
			str(int(r.kills)),
			str(int(r.deaths)),
			"%.1f" % float(r.damage_dealt),
			false,
			Color(str(r.color)),
			is_mvp
		)
		_match_table.add_child(row)


func _push_kill_feed(killer_id: int, killer_tank: String, victim_id: int, victim_tank: String) -> void:
	var v_name := str(GameManager.get_tank_info(victim_tank).name).to_upper()
	var msg := ""
	if killer_id > 0 and killer_id != victim_id:
		var k_name := str(GameManager.get_tank_info(killer_tank).name).to_upper()
		msg = "P%d [%s]  BOOM  P%d [%s]" % [killer_id, k_name, victim_id, v_name]
	else:
		msg = "P%d [%s]  KO'D" % [victim_id, v_name]

	var toast := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.08, 0.11, 0.16, 0.90)
	st.border_color = GameManager.get_player_color(killer_id if killer_id > 0 else victim_id)
	st.set_border_width_all(2)
	st.set_corner_radius_all(8)
	st.content_margin_left = 12
	st.content_margin_right = 12
	st.content_margin_top = 6
	st.content_margin_bottom = 6
	toast.add_theme_stylebox_override("panel", st)

	var lbl := Label.new()
	lbl.text = msg
	lbl.add_theme_font_size_override("font_size", 16)
	lbl.add_theme_color_override("font_color", Color.WHITE)
	toast.add_child(lbl)
	_kill_feed.add_child(toast)

	while _kill_feed.get_child_count() > MAX_KILL_FEED:
		var old := _kill_feed.get_child(0)
		_kill_feed.remove_child(old)
		old.queue_free()

	var tw := toast.create_tween()
	tw.tween_interval(2.7)
	tw.tween_property(toast, "modulate:a", 0.0, 0.5)
	tw.tween_callback(toast.queue_free)
