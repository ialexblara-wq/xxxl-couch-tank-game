class_name LobbyUI
extends CanvasLayer
## Projector QR Lobby screen (Phase 3):
## - Live scannable QR code + LAN URL
## - Live spinning 3D SubViewport tank-select turntables per player (P1-P8) with underglow ring,
##   pop/scale bounce on tank switch, and 1-line Super / Ultra badge
## - Match Mode selector (LTS / Deathmatch / King of the Hill) + Round/Timer pill selector
## - Master Volume slider & Mute toggle wired to AudioManager

signal start_match_requested
signal add_pc_player_requested
signal add_ai_player_requested
signal remove_ai_player_requested
signal home_requested

const TARGET_PREVIEW_WIDTH := 1.45

var _qr_rect: TextureRect
var _url_label: Label
var _status_label: Label
var _cards_grid: GridContainer
var _hint_label: Label
var _mode_pills_row: HBoxContainer
var _map_pills_row: HBoxContainer
var _opt_pills_row: HBoxContainer
var _team_bar: HBoxContainer
var _team_count_row: HBoxContainer
var _team_roster_row: HBoxContainer
var _target_lbl: Label
var _target_spin: SpinBox
var _lighting_pills_row: HBoxContainer
var _bot_diff_row: HBoxContainer
var _start_btn: Button
var _mute_btn: Button
var _split_sfx_btn: Button
var _cam_mode_btn: Button
var _vol_slider: HSlider

# player_id -> { "card": PanelContainer, "vp": SubViewport, "pivot": Node3D,
#                "tank_holder": Node3D, "tank_id": String, "badge": Label,
#                "tank_lbl": Label, "ability_lbl": Label, "rdy": Label }
var _slot_cache: Dictionary = {}


func _ready() -> void:
	layer = 10
	_build_ui()
	GameManager.roster_changed.connect(_refresh_players)
	GameManager.match_config_changed.connect(_refresh_mode_bar)
	GraphicsSettings.tier_changed.connect(func(_t: int): _refresh_lighting_bar())
	GraphicsSettings.split_sfx_changed.connect(func(_e: bool): _refresh_split_sfx_btn())
	GraphicsSettings.cam_mode_changed.connect(func(_e: bool): _refresh_cam_mode_btn())
	_refresh_qr()
	_refresh_mode_bar()
	_refresh_lighting_bar()
	_refresh_split_sfx_btn()
	_refresh_cam_mode_btn()
	_refresh_players()


func _process(delta: float) -> void:
	if not visible:
		return
	for pid in _slot_cache:
		var slot: Dictionary = _slot_cache[pid]
		var pivot: Node3D = slot.pivot
		if pivot != null and is_instance_valid(pivot):
			pivot.rotate_y(delta * 0.78)


func set_lobby_active(active: bool) -> void:
	visible = active
	var mode_val := SubViewport.UPDATE_ALWAYS if active else SubViewport.UPDATE_DISABLED
	for pid in _slot_cache:
		var vp: SubViewport = _slot_cache[pid].vp
		if vp != null and is_instance_valid(vp):
			vp.render_target_update_mode = mode_val


func _build_ui() -> void:
	var bg := ColorRect.new()
	bg.color = Color(0.05, 0.07, 0.10, 0.84)
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 36)
	add_child(margin)

	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 18)
	margin.add_child(root)

	# Header Row: Title + Master Volume & Mute
	var hdr := HBoxContainer.new()
	hdr.add_theme_constant_override("separation", 16)
	root.add_child(hdr)

	var title := Label.new()
	title.text = "XXXL COUCH TANK ARENA"
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.add_theme_font_size_override("font_size", 32)
	title.add_theme_color_override("font_color", Color("#facc15"))
	hdr.add_child(title)

	var audio_box := HBoxContainer.new()
	audio_box.add_theme_constant_override("separation", 8)
	hdr.add_child(audio_box)

	var home_btn := _make_pill("⌂ HOME", false, Color("#fb923c"))
	home_btn.custom_minimum_size = Vector2(0, 38)
	home_btn.pressed.connect(func(): home_requested.emit())
	audio_box.add_child(home_btn)

	_split_sfx_btn = _make_pill("PHONE FIRE SFX", GraphicsSettings.split_phone_sfx, Color("#22c55e"))
	_split_sfx_btn.custom_minimum_size = Vector2(0, 38)
	_split_sfx_btn.tooltip_text = "Play firing/casting sounds on each player's phone; keep hits & explosions on the big screen"
	_split_sfx_btn.pressed.connect(func():
		GraphicsSettings.set_split_phone_sfx(not GraphicsSettings.split_phone_sfx)
		_refresh_split_sfx_btn()
	)
	audio_box.add_child(_split_sfx_btn)

	_cam_mode_btn = _make_pill("CAM: HUMANS", GraphicsSettings.frame_bots_in_camera, Color("#38bdf8"))
	_cam_mode_btn.custom_minimum_size = Vector2(0, 38)
	_cam_mode_btn.tooltip_text = "Switch between tight framing around human players vs zooming out to frame all bots too"
	_cam_mode_btn.pressed.connect(func():
		GraphicsSettings.set_frame_bots_in_camera(not GraphicsSettings.frame_bots_in_camera)
		_refresh_cam_mode_btn()
	)
	audio_box.add_child(_cam_mode_btn)

	_mute_btn = Button.new()
	_mute_btn.text = "SFX ON"
	_mute_btn.custom_minimum_size = Vector2(96, 40)
	_mute_btn.pressed.connect(func():
		AudioManager.set_muted(not AudioManager.muted)
		_mute_btn.text = "MUTED" if AudioManager.muted else "SFX ON"
	)
	audio_box.add_child(_mute_btn)

	_vol_slider = HSlider.new()
	_vol_slider.min_value = 0.0
	_vol_slider.max_value = 1.0
	_vol_slider.step = 0.05
	_vol_slider.value = AudioManager.master_volume
	_vol_slider.custom_minimum_size = Vector2(90, 26)
	_vol_slider.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	_vol_slider.value_changed.connect(func(v: float):
		AudioManager.set_master_volume(v)
		_mute_btn.text = "MUTED" if (AudioManager.muted or v <= 0.01) else "SFX ON"
	)
	audio_box.add_child(_vol_slider)

	# 6-Tier Lighting Quality Selector Pill Bar (live in-place, persists to user://settings.cfg)
	var gfx_bar := HBoxContainer.new()
	gfx_bar.add_theme_constant_override("separation", 10)
	root.add_child(gfx_bar)

	var gfx_lbl := Label.new()
	gfx_lbl.text = "Lighting:"
	gfx_lbl.add_theme_font_size_override("font_size", 16)
	gfx_lbl.add_theme_color_override("font_color", Color("#cbd5e1"))
	gfx_bar.add_child(gfx_lbl)

	_lighting_pills_row = HBoxContainer.new()
	_lighting_pills_row.add_theme_constant_override("separation", 6)
	gfx_bar.add_child(_lighting_pills_row)

	var gfx_spacer := Control.new()
	gfx_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	gfx_bar.add_child(gfx_spacer)

	var bot_lbl := Label.new()
	bot_lbl.text = "Bots:"
	bot_lbl.add_theme_font_size_override("font_size", 15)
	bot_lbl.add_theme_color_override("font_color", Color("#cbd5e1"))
	gfx_bar.add_child(bot_lbl)

	_bot_diff_row = HBoxContainer.new()
	_bot_diff_row.add_theme_constant_override("separation", 6)
	gfx_bar.add_child(_bot_diff_row)

	var body := HBoxContainer.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 28)
	root.add_child(body)

	# LEFT PANEL: Crisp Scannable QR Code + URL
	var qr_panel := PanelContainer.new()
	qr_panel.custom_minimum_size = Vector2(390, 0)
	var pstyle := StyleBoxFlat.new()
	pstyle.bg_color = Color(0.10, 0.13, 0.18, 0.94)
	pstyle.border_color = Color("#facc15")
	pstyle.set_border_width_all(3)
	pstyle.set_corner_radius_all(18)
	pstyle.set_content_margin_all(22)
	qr_panel.add_theme_stylebox_override("panel", pstyle)
	body.add_child(qr_panel)

	var qr_vbox := VBoxContainer.new()
	qr_vbox.alignment = BoxContainer.ALIGNMENT_CENTER
	qr_vbox.add_theme_constant_override("separation", 14)
	qr_panel.add_child(qr_vbox)

	var scan_hdr := Label.new()
	scan_hdr.text = "SCAN TO JOIN ON PHONE"
	scan_hdr.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	scan_hdr.add_theme_font_size_override("font_size", 22)
	qr_vbox.add_child(scan_hdr)

	var qr_frame := ColorRect.new()
	qr_frame.color = Color.WHITE
	qr_frame.custom_minimum_size = Vector2(300, 300)
	qr_frame.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	qr_vbox.add_child(qr_frame)

	_qr_rect = TextureRect.new()
	_qr_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	_qr_rect.expand_mode = TextureRect.EXPAND_FIT_WIDTH_PROPORTIONAL
	_qr_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_qr_rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	qr_frame.add_child(_qr_rect)

	_url_label = Label.new()
	_url_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_url_label.add_theme_font_size_override("font_size", 24)
	_url_label.add_theme_color_override("font_color", Color("#38bdf8"))
	qr_vbox.add_child(_url_label)

	_status_label = Label.new()
	_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_status_label.add_theme_font_size_override("font_size", 14)
	_status_label.add_theme_color_override("font_color", Color("#94a3b8"))
	qr_vbox.add_child(_status_label)

	# RIGHT PANEL: 3D Turntable Grid + Match Mode Selector + Controls
	var players_panel := PanelContainer.new()
	players_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var rstyle := pstyle.duplicate() as StyleBoxFlat
	rstyle.border_color = Color(1, 1, 1, 0.22)
	players_panel.add_theme_stylebox_override("panel", rstyle)
	body.add_child(players_panel)

	var pv := VBoxContainer.new()
	pv.add_theme_constant_override("separation", 12)
	players_panel.add_child(pv)

	var phdr := Label.new()
	phdr.text = "LIVE 3D TANK HANGAR (P1–P8)"
	phdr.add_theme_font_size_override("font_size", 20)
	pv.add_child(phdr)

	_hint_label = Label.new()
	_hint_label.text = "Waiting for phones to scan the QR code…\n(Or click '+ TEST ON PC' to preview a spinning 3D turntable and play with WASD + Mouse!)"
	_hint_label.add_theme_font_size_override("font_size", 19)
	_hint_label.add_theme_color_override("font_color", Color("#94a3b8"))
	pv.add_child(_hint_label)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	pv.add_child(scroll)

	_cards_grid = GridContainer.new()
	_cards_grid.columns = 2
	_cards_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_cards_grid.add_theme_constant_override("h_separation", 14)
	_cards_grid.add_theme_constant_override("v_separation", 14)
	scroll.add_child(_cards_grid)

	# Match Mode + Option Pill Bar (Row 1)
	var mode_bar := HBoxContainer.new()
	mode_bar.add_theme_constant_override("separation", 10)
	pv.add_child(mode_bar)

	_mode_pills_row = HBoxContainer.new()
	_mode_pills_row.add_theme_constant_override("separation", 6)
	mode_bar.add_child(_mode_pills_row)

	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	mode_bar.add_child(spacer)

	_opt_pills_row = HBoxContainer.new()
	_opt_pills_row.add_theme_constant_override("separation", 6)
	mode_bar.add_child(_opt_pills_row)

	# Dedicated Map Selector Row (fits all 6 maps cleanly at 1280x720!)
	var map_bar := HBoxContainer.new()
	map_bar.add_theme_constant_override("separation", 8)
	pv.add_child(map_bar)

	var map_lbl := Label.new()
	map_lbl.text = "Map:"
	map_lbl.add_theme_font_size_override("font_size", 14)
	map_lbl.add_theme_color_override("font_color", Color("#94a3b8"))
	map_bar.add_child(map_lbl)

	_map_pills_row = HBoxContainer.new()
	_map_pills_row.add_theme_constant_override("separation", 6)
	map_bar.add_child(_map_pills_row)

	# Customizable Ticket / Score Limit SpinBox + Team Count + Per-Team Bot Controls
	_team_bar = HBoxContainer.new()
	_team_bar.add_theme_constant_override("separation", 12)
	pv.add_child(_team_bar)

	_target_lbl = Label.new()
	_target_lbl.text = "Kills to Win:"
	_target_lbl.add_theme_font_size_override("font_size", 15)
	_target_lbl.add_theme_color_override("font_color", Color("#facc15"))
	_team_bar.add_child(_target_lbl)

	_target_spin = SpinBox.new()
	_target_spin.min_value = 1
	_target_spin.max_value = 999
	_target_spin.step = 1
	_target_spin.value = GameManager.target_score
	_target_spin.custom_minimum_size = Vector2(92, 34)
	_target_spin.value_changed.connect(func(v: float): GameManager.set_target_score(int(v)))
	_team_bar.add_child(_target_spin)

	_team_count_row = HBoxContainer.new()
	_team_count_row.add_theme_constant_override("separation", 6)
	_team_bar.add_child(_team_count_row)

	_team_roster_row = HBoxContainer.new()
	_team_roster_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_team_roster_row.add_theme_constant_override("separation", 8)
	_team_bar.add_child(_team_roster_row)

	# Bottom action bar
	var btn_row := HBoxContainer.new()
	btn_row.add_theme_constant_override("separation", 14)
	pv.add_child(btn_row)

	var add_pc := Button.new()
	add_pc.text = "+ TEST ON PC (WASD)"
	add_pc.custom_minimum_size = Vector2(220, 58)
	add_pc.add_theme_font_size_override("font_size", 16)
	add_pc.pressed.connect(func(): add_pc_player_requested.emit())
	btn_row.add_child(add_pc)

	var add_ai := Button.new()
	add_ai.text = "+ AI FRIEND"
	add_ai.custom_minimum_size = Vector2(150, 58)
	add_ai.add_theme_font_size_override("font_size", 16)
	var astyle := StyleBoxFlat.new()
	astyle.bg_color = Color("#0284c7")
	astyle.set_corner_radius_all(12)
	add_ai.add_theme_stylebox_override("normal", astyle)
	add_ai.pressed.connect(func(): add_ai_player_requested.emit())
	btn_row.add_child(add_ai)

	var rem_ai := Button.new()
	rem_ai.text = "- AI"
	rem_ai.custom_minimum_size = Vector2(72, 58)
	rem_ai.add_theme_font_size_override("font_size", 16)
	rem_ai.pressed.connect(func(): remove_ai_player_requested.emit())
	btn_row.add_child(rem_ai)

	_start_btn = Button.new()
	_start_btn.text = "READY / START MATCH"
	_start_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_start_btn.custom_minimum_size = Vector2(0, 58)
	_start_btn.add_theme_font_size_override("font_size", 24)
	var bstyle := StyleBoxFlat.new()
	bstyle.bg_color = Color("#22c55e")
	bstyle.set_corner_radius_all(12)
	_start_btn.add_theme_stylebox_override("normal", bstyle)
	_start_btn.add_theme_color_override("font_color", Color("#052010"))
	_start_btn.pressed.connect(func(): start_match_requested.emit())
	btn_row.add_child(_start_btn)


func _make_pill(text: String, active: bool, active_col: Color) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(0, 38)
	b.add_theme_font_size_override("font_size", 14)
	var st := StyleBoxFlat.new()
	st.bg_color = active_col if active else Color(0.16, 0.21, 0.29, 0.96)
	st.border_color = active_col if active else Color(1, 1, 1, 0.16)
	st.set_border_width_all(2)
	st.set_corner_radius_all(99)
	st.content_margin_left = 14
	st.content_margin_right = 14
	b.add_theme_stylebox_override("normal", st)
	b.add_theme_color_override("font_color", Color("#0b1117") if active else Color("#dbe4f0"))
	return b


func _refresh_mode_bar() -> void:
	if _mode_pills_row == null or _opt_pills_row == null:
		return
	for ch in _mode_pills_row.get_children():
		ch.queue_free()
	if _map_pills_row != null:
		for ch in _map_pills_row.get_children():
			ch.queue_free()
	for ch in _opt_pills_row.get_children():
		ch.queue_free()

	var modes := [
		["TDM", GameManager.MatchMode.TDM],
		["CONQUEST", GameManager.MatchMode.CONQUEST],
		["LTS", GameManager.MatchMode.LAST_TANK_STANDING],
		["DM", GameManager.MatchMode.DEATHMATCH],
		["KOTH", GameManager.MatchMode.KING_OF_THE_HILL],
		["ZOMBIES", GameManager.MatchMode.ZOMBIES],
	]
	for item in modes:
		var m_val: int = int(item[1])
		var active := (GameManager.match_mode == m_val)
		var btn := _make_pill(str(item[0]), active, Color("#facc15"))
		btn.pressed.connect(func(): GameManager.set_match_mode(m_val))
		_mode_pills_row.add_child(btn)

	if _map_pills_row != null:
		var maps := [
			["FOREST", GameManager.MapId.FOREST_SAWMILL],
			["OUTPOST", GameManager.MapId.OUTPOST_BASTION],
			["RAIL YARD", GameManager.MapId.RAIL_YARD],
			["SWAMP", GameManager.MapId.BAYOU_SWAMP],
			["SNOW", GameManager.MapId.ALPINE_SNOW],
			["INDUSTRIAL", GameManager.MapId.INDUSTRIAL_YARD],
		]
		for mp in maps:
			var map_val: int = int(mp[1])
			var mb := _make_pill(str(mp[0]), GameManager.map_id == map_val, Color("#22c55e"))
			mb.pressed.connect(func(): GameManager.set_map_id(map_val))
			_map_pills_row.add_child(mb)

	if _target_lbl != null and _target_spin != null:
		_target_lbl.text = GameManager.get_target_label()
		if int(_target_spin.value) != GameManager.target_score:
			_target_spin.set_value_no_signal(float(GameManager.target_score))

	if _team_count_row != null:
		for ch in _team_count_row.get_children():
			ch.queue_free()
		if GameManager.match_mode == GameManager.MatchMode.TDM:
			var tlbl := Label.new()
			tlbl.text = "Teams:"
			tlbl.add_theme_font_size_override("font_size", 14)
			tlbl.add_theme_color_override("font_color", Color("#cbd5e1"))
			_team_count_row.add_child(tlbl)
			for tc in [2, 3, 4]:
				var tci: int = int(tc)
				var tb := _make_pill(str(tci), GameManager.team_count == tci, Color("#a855f7"))
				tb.custom_minimum_size = Vector2(44, 34)
				tb.pressed.connect(func(): GameManager.set_team_count(tci))
				_team_count_row.add_child(tb)

	_refresh_team_roster_bar()

	if GameManager.match_mode == GameManager.MatchMode.LAST_TANK_STANDING:
		for pair in [["BO3", 2], ["BO5", 3]]:
			var v: int = int(pair[1])
			var b := _make_pill(str(pair[0]), GameManager.rounds_to_win == v, Color("#38bdf8"))
			b.pressed.connect(func(): GameManager.set_mode_option(v))
			_opt_pills_row.add_child(b)
	elif GameManager.match_mode == GameManager.MatchMode.DEATHMATCH:
		for pair in [["2:00", 120], ["3:00", 180], ["5:00", 300]]:
			var v: int = int(pair[1])
			var b := _make_pill(str(pair[0]), GameManager.dm_duration_sec == v, Color("#38bdf8"))
			b.pressed.connect(func(): GameManager.set_mode_option(v))
			_opt_pills_row.add_child(b)
	else:
		for pair in [["20 PTS", 20], ["30 PTS", 30], ["45 PTS", 45]]:
			var v: int = int(pair[1])
			var b := _make_pill(str(pair[0]), GameManager.koth_target_score == v, Color("#38bdf8"))
			b.pressed.connect(func(): GameManager.set_mode_option(v))
			_opt_pills_row.add_child(b)

	# 4 Bot Difficulty Pills (Newbie | Normal | Pro | Expert) on top-right row so ZERO clipping!
	if _bot_diff_row != null:
		for ch in _bot_diff_row.get_children():
			ch.queue_free()
		for di in range(GameManager.BOT_DIFF_LABELS.size()):
			var diff_i: int = di
			var db_col := Color("#4ade80") if di == 0 else (Color("#38bdf8") if di == 1 else (Color("#f97316") if di == 2 else Color("#ef4444")))
			var db := _make_pill(str(GameManager.BOT_DIFF_LABELS[di]), GameManager.bot_difficulty == diff_i, db_col)
			db.custom_minimum_size = Vector2(0, 30)
			db.add_theme_font_size_override("font_size", 12)
			db.pressed.connect(func(): GameManager.set_bot_difficulty(diff_i))
			_bot_diff_row.add_child(db)


func _refresh_cam_mode_btn() -> void:
	if _cam_mode_btn == null:
		return
	var on := GraphicsSettings.frame_bots_in_camera
	_cam_mode_btn.text = "CAM: ALL + BOTS" if on else "CAM: HUMANS"
	var st := _cam_mode_btn.get_theme_stylebox("normal") as StyleBoxFlat
	if st != null:
		st.bg_color = Color("#38bdf8") if on else Color(0.16, 0.21, 0.29, 0.96)
		st.border_color = Color("#38bdf8") if on else Color(1, 1, 1, 0.16)
	_cam_mode_btn.add_theme_color_override("font_color", Color("#082f49") if on else Color("#dbe4f0"))


func _refresh_split_sfx_btn() -> void:
	if _split_sfx_btn == null:
		return
	var on := GraphicsSettings.split_phone_sfx
	_split_sfx_btn.text = "PHONE SFX: ON" if on else "PHONE SFX: OFF"
	var st := _split_sfx_btn.get_theme_stylebox("normal") as StyleBoxFlat
	if st != null:
		st.bg_color = Color("#22c55e") if on else Color(0.16, 0.21, 0.29, 0.96)
		st.border_color = Color("#22c55e") if on else Color(1, 1, 1, 0.16)
	_split_sfx_btn.add_theme_color_override("font_color", Color("#052010") if on else Color("#dbe4f0"))


func _refresh_lighting_bar() -> void:
	if _lighting_pills_row == null:
		return
	for ch in _lighting_pills_row.get_children():
		ch.queue_free()
	for i in range(GraphicsSettings.TIER_LABELS.size()):
		var lbl_txt: String = str(GraphicsSettings.TIER_LABELS[i])
		var active: bool = (GraphicsSettings.current_tier == i)
		var is_killer: bool = (i == GraphicsSettings.Tier.PC_KILLER)
		var col := Color("#ef4444") if is_killer else Color("#38bdf8")
		var btn_txt := (lbl_txt + " (!)") if is_killer else lbl_txt
		var btn := _make_pill(btn_txt, active, col)
		btn.custom_minimum_size = Vector2(0, 32)
		btn.add_theme_font_size_override("font_size", 13)
		if is_killer:
			btn.tooltip_text = "Heavy GPU load (max shadows, SDFGI + VoxelGI, SSAO, SSIL, full SSR, volumetric fog)"
		else:
			btn.tooltip_text = "Switch lighting preset live (saves to user://settings.cfg)"
		var tier_idx: int = i
		btn.pressed.connect(func(): GraphicsSettings.set_tier(tier_idx))
		_lighting_pills_row.add_child(btn)


func _refresh_qr() -> void:
	var url := NetworkManager.get_join_url()
	_url_label.text = url
	_qr_rect.texture = QrGenerator.make_texture(url, 10, 3)
	_status_label.text = "HTTP :%d (%s)  ·  WS :%d (%s)  ·  %d Tanks Ready" % [
		NetworkManager.HTTP_PORT, "ON" if NetworkManager.http_ok else "ERR",
		NetworkManager.WS_PORT, "ON" if NetworkManager.ws_ok else "ERR",
		GameManager.TANK_ROSTER.size(),
	]


func _refresh_players() -> void:
	if _cards_grid == null:
		return
	var ids := GameManager.players.keys()
	ids.sort()
	_hint_label.visible = ids.is_empty()

	# Scale columns cleanly for 1-2 vs 3-4 vs 5-8 players
	if ids.size() <= 2:
		_cards_grid.columns = maxi(1, ids.size())
	elif ids.size() <= 4:
		_cards_grid.columns = 2
	else:
		_cards_grid.columns = 4

	# Remove disconnected slots no longer in GameManager.players
	var existing_ids := _slot_cache.keys()
	for old_pid in existing_ids:
		if not GameManager.players.has(old_pid):
			var c: Control = _slot_cache[old_pid].card
			if is_instance_valid(c):
				c.queue_free()
			_slot_cache.erase(old_pid)

	_refresh_team_roster_bar()
	for pid in ids:
		var s: Dictionary = GameManager.players[pid]
		var info := GameManager.get_tank_info(str(s.tank))
		var slot: Dictionary
		if _slot_cache.has(pid):
			slot = _slot_cache[pid]
		else:
			slot = _create_turntable_card(int(pid), Color(str(s.color)))
			_slot_cache[pid] = slot
			_cards_grid.add_child(slot.card)

		var badge_lbl: Label = slot.badge
		badge_lbl.text = "P%d  %s" % [pid, str(s.name)]
		badge_lbl.add_theme_color_override("font_color", Color(str(s.color)))

		var rdy_lbl: Label = slot.rdy
		rdy_lbl.text = "READY" if bool(s.ready) else "PICKING"
		rdy_lbl.add_theme_color_override("font_color", Color("#22c55e") if bool(s.ready) else Color("#94a3b8"))

		var tank_lbl: Label = slot.tank_lbl
		tank_lbl.text = "%s (%s · %d HP)" % [str(info.name), str(info.role), int(info.max_hp)]

		var ability_lbl: Label = slot.ability_lbl
		var super_desc := str(info.get("super_desc", ""))
		var ultra_desc := str(info.get("ultra_desc", ""))
		var team_prefix := ("TEAM %s  ·  " % GameManager.get_team_name(int(s.get("team_id", 0)))) if GameManager.is_team_mode() else ""
		ability_lbl.text = "%sSUPER: %s — %s\nULTRA: %s — %s" % [
			team_prefix, str(info.super_name), super_desc, str(info.ultra_name), ultra_desc
		]
		var hp_bar_el: ProgressBar = slot.hp_bar
		var spd_bar_el: ProgressBar = slot.spd_bar
		hp_bar_el.value = float(info.max_hp)
		spd_bar_el.value = float(info.speed)

		if str(slot.tank_id) != str(info.id):
			slot.tank_id = str(info.id)
			_swap_turntable_tank(slot, str(info.glb))


func _refresh_team_roster_bar() -> void:
	if _team_roster_row == null:
		return
	for ch in _team_roster_row.get_children():
		ch.queue_free()
	if not GameManager.is_team_mode():
		return
	var host_pid := GameManager.get_host_player_id()
	for tid in range(GameManager.active_team_count()):
		var col := GameManager.get_team_color(tid)
		var mems := GameManager.get_team_member_ids(tid)
		var pc := PanelContainer.new()
		var st := StyleBoxFlat.new()
		st.bg_color = Color(0.10, 0.13, 0.19, 0.94)
		st.border_color = col
		st.set_border_width_all(2)
		st.set_corner_radius_all(8)
		st.content_margin_left = 8
		st.content_margin_right = 8
		st.content_margin_top = 4
		st.content_margin_bottom = 4
		pc.add_theme_stylebox_override("panel", st)
		var hb := HBoxContainer.new()
		hb.add_theme_constant_override("separation", 5)
		pc.add_child(hb)

		var t_id: int = tid
		var join_b := Button.new()
		var suffix := ""
		if GameManager.match_mode == GameManager.MatchMode.CONQUEST:
			suffix = " (ATK)" if tid == GameManager.conquest_attack_team else " (DEF)"
		join_b.text = "%s%s: %d" % [GameManager.get_team_name(tid), suffix, mems.size()]
		join_b.custom_minimum_size = Vector2(0, 28)
		join_b.add_theme_font_size_override("font_size", 12)
		join_b.add_theme_color_override("font_color", col)
		join_b.pressed.connect(func():
			if GameManager.players.has(host_pid):
				GameManager.assign_player_team(host_pid, t_id)
		)
		hb.add_child(join_b)

		var add_b := Button.new()
		add_b.text = "+BOT"
		add_b.custom_minimum_size = Vector2(46, 28)
		add_b.add_theme_font_size_override("font_size", 11)
		add_b.pressed.connect(func(): GameManager.add_bot_to_team(t_id))
		hb.add_child(add_b)

		var rem_b := Button.new()
		rem_b.text = "-BOT"
		rem_b.custom_minimum_size = Vector2(44, 28)
		rem_b.add_theme_font_size_override("font_size", 11)
		rem_b.pressed.connect(func(): GameManager.remove_bot_from_team(t_id))
		hb.add_child(rem_b)

		_team_roster_row.add_child(pc)


func _create_turntable_card(pid: int, col: Color) -> Dictionary:
	var card := PanelContainer.new()
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.11, 0.14, 0.20, 0.96)
	st.border_color = col
	st.set_border_width_all(3)
	st.set_corner_radius_all(14)
	st.set_content_margin_all(10)
	card.add_theme_stylebox_override("panel", st)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	card.add_child(v)

	# Header: P# Name + Ready pill
	var top := HBoxContainer.new()
	v.add_child(top)

	var badge := Label.new()
	badge.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	badge.add_theme_font_size_override("font_size", 18)
	top.add_child(badge)

	var rdy := Label.new()
	rdy.add_theme_font_size_override("font_size", 14)
	top.add_child(rdy)

	# Live 3D SubViewport turntable
	var svc := SubViewportContainer.new()
	svc.stretch = true
	svc.custom_minimum_size = Vector2(140, 128)
	svc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_child(svc)

	var vp := SubViewport.new()
	vp.own_world_3d = true
	vp.transparent_bg = true
	vp.msaa_3d = Viewport.MSAA_2X
	vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS if visible else SubViewport.UPDATE_DISABLED
	svc.add_child(vp)

	# Studio lighting matching 70/30 art style
	var world_env := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.08, 0.10, 0.14, 0.0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#b8cbe0")
	env.ambient_light_energy = 0.72
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	world_env.environment = env
	vp.add_child(world_env)

	var key_light := DirectionalLight3D.new()
	key_light.rotation_degrees = Vector3(-42.0, -35.0, 0.0)
	key_light.light_color = Color("#fff5e2")
	key_light.light_energy = 1.65
	vp.add_child(key_light)

	var rim_light := DirectionalLight3D.new()
	rim_light.rotation_degrees = Vector3(-24.0, 145.0, 0.0)
	rim_light.light_color = Color("#7ec4ff")
	rim_light.light_energy = 0.90
	vp.add_child(rim_light)

	var cam := Camera3D.new()
	cam.fov = 26.0
	cam.look_at_from_position(Vector3(0.0, 2.35, 5.2), Vector3(0.0, 0.58, 0.0), Vector3.UP)
	vp.add_child(cam)

	var pivot := Node3D.new()
	pivot.name = "TurntablePivot"
	vp.add_child(pivot)

	# Glowing colored player underglow ring underneath tank
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.98
	tm.outer_radius = 1.16
	tm.rings = 32
	tm.ring_segments = 8
	ring.mesh = tm
	ring.position = Vector3(0.0, 0.03, 0.0)
	ring.scale = Vector3(1.0, 0.25, 1.0)
	var rmat := StandardMaterial3D.new()
	rmat.albedo_color = col
	rmat.emission_enabled = true
	rmat.emission = col
	rmat.emission_energy_multiplier = 2.6
	rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material_override = rmat
	pivot.add_child(ring)

	var tank_holder := Node3D.new()
	tank_holder.name = "TankHolder"
	pivot.add_child(tank_holder)

	# Cycle controls row
	var cyc := HBoxContainer.new()
	cyc.add_theme_constant_override("separation", 6)
	v.add_child(cyc)

	var prev_b := Button.new()
	prev_b.text = "◀"
	prev_b.custom_minimum_size = Vector2(36, 32)
	prev_b.pressed.connect(func(): GameManager.cycle_player_tank(pid, -1))
	cyc.add_child(prev_b)

	var tank_lbl := Label.new()
	tank_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tank_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tank_lbl.add_theme_font_size_override("font_size", 16)
	tank_lbl.add_theme_color_override("font_color", Color("#fb923c"))
	cyc.add_child(tank_lbl)

	var next_b := Button.new()
	next_b.text = "▶"
	next_b.custom_minimum_size = Vector2(36, 32)
	next_b.pressed.connect(func(): GameManager.cycle_player_tank(pid, 1))
	cyc.add_child(next_b)

	# 2 Simple Stat Bars: HEALTH & SPEED
	var stats_box := VBoxContainer.new()
	stats_box.add_theme_constant_override("separation", 3)
	v.add_child(stats_box)

	var make_stat := func(lbl_txt: String, max_v: float, fill_col: Color) -> ProgressBar:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 6)
		var l := Label.new()
		l.text = lbl_txt
		l.custom_minimum_size = Vector2(54, 0)
		l.add_theme_font_size_override("font_size", 11)
		l.add_theme_color_override("font_color", Color("#94a3b8"))
		row.add_child(l)
		var pb := ProgressBar.new()
		pb.min_value = 0.0
		pb.max_value = max_v
		pb.show_percentage = false
		pb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		pb.custom_minimum_size = Vector2(0, 10)
		var bg_st := StyleBoxFlat.new()
		bg_st.bg_color = Color(0.06, 0.08, 0.11, 0.9)
		bg_st.set_corner_radius_all(4)
		var fg_st := StyleBoxFlat.new()
		fg_st.bg_color = fill_col
		fg_st.set_corner_radius_all(4)
		pb.add_theme_stylebox_override("background", bg_st)
		pb.add_theme_stylebox_override("fill", fg_st)
		row.add_child(pb)
		stats_box.add_child(row)
		return pb

	var hp_bar_el: ProgressBar = make_stat.call("HEALTH", 12.0, Color("#ef4444"))
	var spd_bar_el: ProgressBar = make_stat.call("SPEED", 9.6, Color("#38bdf8"))

	var ability_lbl := Label.new()
	ability_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	ability_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	ability_lbl.add_theme_font_size_override("font_size", 11)
	ability_lbl.add_theme_color_override("font_color", Color("#cbd5e1"))
	v.add_child(ability_lbl)

	return {
		"card": card,
		"vp": vp,
		"pivot": pivot,
		"tank_holder": tank_holder,
		"tank_id": "",
		"badge": badge,
		"tank_lbl": tank_lbl,
		"ability_lbl": ability_lbl,
		"hp_bar": hp_bar_el,
		"spd_bar": spd_bar_el,
		"rdy": rdy,
	}


func _compute_aabb(node: Node, xform: Transform3D) -> AABB:
	var res := AABB()
	var first := true
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		res = xform * (node as MeshInstance3D).mesh.get_aabb()
		first = false
	for ch in node.get_children():
		var cx := xform
		if ch is Node3D:
			cx = xform * (ch as Node3D).transform
		var ca := _compute_aabb(ch, cx)
		if ca.size.length_squared() > 0.0:
			res = ca if first else res.merge(ca)
			first = false
	return res


func _swap_turntable_tank(slot: Dictionary, glb_path: String) -> void:
	var holder: Node3D = slot.tank_holder
	for ch in holder.get_children():
		ch.queue_free()
	if not ResourceLoader.exists(glb_path):
		return
	var sc := load(glb_path) as PackedScene
	if sc == null:
		return
	var model := sc.instantiate() as Node3D
	var bb := _compute_aabb(model, Transform3D.IDENTITY)
	var sf := TARGET_PREVIEW_WIDTH / maxf(0.1, bb.size.x)
	model.scale = Vector3.ONE * sf
	model.position = Vector3(0.0, -bb.position.y * sf, 0.0)
	holder.add_child(model)

	# Quick pop/scale bounce animation when switching tanks
	holder.scale = Vector3(0.65, 0.65, 0.65)
	var tw := holder.create_tween()
	tw.tween_property(holder, "scale", Vector3(1.10, 1.10, 1.10), 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tw.tween_property(holder, "scale", Vector3.ONE, 0.14).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
