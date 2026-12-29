class_name HomeScreenUI
extends CanvasLayer
## Theatrical Title / Home Screen shown before entering the QR Lobby:
## - Live 3D showcase SubViewport with spinning TITAN (hero center), GEPARD (live RadarDish!), and COWBOY
## - Bold projector-readable title, stat pills, PLAY / QUICK PLAY / QUIT buttons
## - "WHAT'S NEW — REALISM UPDATE v2.0" news feed card

signal play_requested
signal quick_play_requested

var _showcase_vp: SubViewport
var _pivots: Array[Node3D] = []
var _radar_nodes: Array[Node3D] = []
var _url_hint: Label


func _ready() -> void:
	layer = 12
	_build_ui()


func set_home_active(active: bool) -> void:
	visible = active
	if _showcase_vp != null and is_instance_valid(_showcase_vp):
		_showcase_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS if active else SubViewport.UPDATE_DISABLED
	if active and _url_hint != null:
		_url_hint.text = "Phone Join Ready in Lobby  ·  %s" % NetworkManager.get_join_url()


func _process(delta: float) -> void:
	if not visible:
		return
	for i in range(_pivots.size()):
		var p := _pivots[i]
		if p != null and is_instance_valid(p):
			var spd := 0.42 if i == 0 else 0.56
			p.rotate_y(delta * spd)
	for r in _radar_nodes:
		if r != null and is_instance_valid(r):
			r.rotate_y(delta * 4.2)


func _build_ui() -> void:
	# Rich dark tactical scrim over the live 3D arena background
	var scrim := ColorRect.new()
	scrim.color = Color(0.03, 0.045, 0.075, 0.78)
	scrim.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(scrim)

	# Subtle warm orange top accent stripe
	var top_bar := ColorRect.new()
	top_bar.color = Color("#f97316")
	top_bar.set_anchors_preset(Control.PRESET_TOP_WIDE)
	top_bar.custom_minimum_size = Vector2(0, 4)
	add_child(top_bar)

	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	margin.add_theme_constant_override("margin_left", 42)
	margin.add_theme_constant_override("margin_right", 42)
	margin.add_theme_constant_override("margin_top", 28)
	margin.add_theme_constant_override("margin_bottom", 26)
	add_child(margin)

	var cols := HBoxContainer.new()
	cols.add_theme_constant_override("separation", 30)
	margin.add_child(cols)

	# =====================================================================
	# LEFT COLUMN: Title + Live 3D Tank Showcase + PLAY CTA
	# =====================================================================
	var left := VBoxContainer.new()
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.size_flags_stretch_ratio = 1.48
	left.add_theme_constant_override("separation", 12)
	cols.add_child(left)

	# Update eyebrow badge + meta pills
	var eyebrow_row := HBoxContainer.new()
	eyebrow_row.add_theme_constant_override("separation", 10)
	left.add_child(eyebrow_row)

	eyebrow_row.add_child(_make_badge("REALISM UPDATE · v2.0", Color("#f97316"), Color("#1a0c02")))
	eyebrow_row.add_child(_make_badge("%d TANKS" % GameManager.TANK_ROSTER.size(), Color("#334155"), Color("#f8fafc")))
	eyebrow_row.add_child(_make_badge("6 XXXXL ARENAS", Color("#334155"), Color("#f8fafc")))
	eyebrow_row.add_child(_make_badge("NO APP NEEDED", Color("#14532d"), Color("#86efac")))

	# Title stack
	var title := Label.new()
	title.text = "IRON CLASH"
	title.add_theme_font_size_override("font_size", 58)
	title.add_theme_color_override("font_color", Color("#facc15"))
	title.add_theme_color_override("font_shadow_color", Color(0.0, 0.0, 0.0, 0.85))
	title.add_theme_constant_override("shadow_offset_x", 0)
	title.add_theme_constant_override("shadow_offset_y", 5)
	left.add_child(title)

	var sub := Label.new()
	sub.text = "XXXL COUCH TANK ARENA  ·  SCAN QR & BATTLE ON PHONES"
	sub.add_theme_font_size_override("font_size", 18)
	sub.add_theme_color_override("font_color", Color("#fb923c"))
	left.add_child(sub)

	# Live 3D Showcase Viewport (TITAN hero + GEPARD + COWBOY!)
	var stage_frame := PanelContainer.new()
	stage_frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	stage_frame.custom_minimum_size = Vector2(0, 290)
	var st_style := StyleBoxFlat.new()
	st_style.bg_color = Color(0.05, 0.07, 0.11, 0.88)
	st_style.border_color = Color("#fb923c")
	st_style.set_border_width_all(2)
	st_style.set_corner_radius_all(16)
	st_style.content_margin_left = 4
	st_style.content_margin_right = 4
	st_style.content_margin_top = 4
	st_style.content_margin_bottom = 4
	stage_frame.add_theme_stylebox_override("panel", st_style)
	left.add_child(stage_frame)

	var svc := SubViewportContainer.new()
	svc.stretch = true
	svc.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	svc.size_flags_vertical = Control.SIZE_EXPAND_FILL
	stage_frame.add_child(svc)

	_showcase_vp = SubViewport.new()
	_showcase_vp.own_world_3d = true
	_showcase_vp.transparent_bg = true
	_showcase_vp.msaa_3d = Viewport.MSAA_2X
	_showcase_vp.size = Vector2i(760, 340)
	_showcase_vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	svc.add_child(_showcase_vp)
	_build_3d_hero_stage(_showcase_vp)

	# Tank name captions strip under 3D stage (bright orange!)
	var cap_row := HBoxContainer.new()
	cap_row.add_theme_constant_override("separation", 10)
	left.add_child(cap_row)
	for cap in [["GEPARD · TWIN 35MM", "#38bdf8"], ["★ TITAN · HEAVY MBT", "#fb923c"], ["COWBOY · REVOLVER", "#facc15"]]:
		var cl := Label.new()
		cl.text = str(cap[0])
		cl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		cl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		cl.add_theme_font_size_override("font_size", 13)
		cl.add_theme_color_override("font_color", Color(str(cap[1])))
		cap_row.add_child(cl)

	# Action CTA buttons
	var cta_row := HBoxContainer.new()
	cta_row.add_theme_constant_override("separation", 14)
	left.add_child(cta_row)

	var play_btn := _make_cta("▶  ENTER LOBBY", Color("#22c55e"), Color("#052010"), 230, 60, 22)
	play_btn.pressed.connect(func():
		AudioManager.play("super_ready", -2.0, 1.05)
		play_requested.emit()
	)
	cta_row.add_child(play_btn)

	var quick_btn := _make_cta("⚡ QUICK MATCH", Color("#f97316"), Color("#1a0c02"), 200, 60, 18)
	quick_btn.pressed.connect(func():
		AudioManager.play("tank_switch", -1.5, 1.1)
		quick_play_requested.emit()
	)
	cta_row.add_child(quick_btn)

	var quit_btn := _make_cta("QUIT", Color("#1e293b"), Color("#cbd5e1"), 96, 60, 15)
	quit_btn.pressed.connect(func(): get_tree().quit())
	cta_row.add_child(quit_btn)

	_url_hint = Label.new()
	_url_hint.text = "Phone Join Ready in Lobby  ·  %s" % NetworkManager.get_join_url()
	_url_hint.add_theme_font_size_override("font_size", 13)
	_url_hint.add_theme_color_override("font_color", Color("#94a3b8"))
	left.add_child(_url_hint)

	# =====================================================================
	# RIGHT COLUMN: "WHAT'S NEW — REALISM UPDATE" News Card
	# =====================================================================
	var news_panel := PanelContainer.new()
	news_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	news_panel.size_flags_stretch_ratio = 1.0
	var nstyle := StyleBoxFlat.new()
	nstyle.bg_color = Color(0.08, 0.11, 0.16, 0.94)
	nstyle.border_color = Color("#f97316")
	nstyle.set_border_width_all(3)
	nstyle.set_corner_radius_all(18)
	nstyle.set_content_margin_all(22)
	news_panel.add_theme_stylebox_override("panel", nstyle)
	cols.add_child(news_panel)

	var nv := VBoxContainer.new()
	nv.add_theme_constant_override("separation", 12)
	news_panel.add_child(nv)

	var n_hdr := HBoxContainer.new()
	n_hdr.add_theme_constant_override("separation", 10)
	nv.add_child(n_hdr)

	var n_title := Label.new()
	n_title.text = "WHAT'S NEW"
	n_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	n_title.add_theme_font_size_override("font_size", 24)
	n_title.add_theme_color_override("font_color", Color("#facc15"))
	n_hdr.add_child(n_title)

	n_hdr.add_child(_make_badge("v2.0 LIVE", Color("#22c55e"), Color("#052010")))

	var n_sub := Label.new()
	n_sub.text = "THE REALISM UPDATE"
	n_sub.add_theme_font_size_override("font_size", 15)
	n_sub.add_theme_color_override("font_color", Color("#fb923c"))
	nv.add_child(n_sub)

	var div := ColorRect.new()
	div.color = Color(0.98, 0.45, 0.09, 0.45)
	div.custom_minimum_size = Vector2(0, 2)
	nv.add_child(div)

	var items := [
		["NEW TANKS", Color("#ef4444"), "TITAN & GEPARD", "T-90M/Merkava MBT w/ Trophy APS shell-intercept dome & Shtora eyes — plus Flakpanzer Twin-35mm SPAAG w/ live spinning radar!"],
		["NEW MAPS", Color("#22c55e"), "Bayou Swamp & Alpine Snow", "Custom timber stilt cabins, snow-roofed log lodges, murky water lagoon, wooden bridges & glossy frozen glacial pond."],
		["REALISM", Color("#38bdf8"), "85/15 Overhaul & 2K Assets", "Poly Haven 2K trees, ferns, boulders, mud & snow PBR maps, warm 4 PM golden-hour shadows & splash water physics."],
		["BALANCE", Color("#a855f7"), "10-HP Scale & OP Ultras", "Role-scaled 8/10/12 HP, 5 reworked Supers (Lasso, Pinball Ram, Magnet Saw, Bunker Rain, Acid Trap) & 20-missile Air Volley!"],
		["QUALITY", Color("#facc15"), "Faster Imports & Clean UI", "Embedded glTF fast-import defaults, orange high-contrast tank names, and automatic stale-instance cleanup in PLAY.bat."],
	]
	for it in items:
		nv.add_child(_make_news_card(str(it[0]), it[1] as Color, str(it[2]), str(it[3])))

	var footer_spacer := Control.new()
	footer_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	nv.add_child(footer_spacer)

	var tip := Label.new()
	tip.text = "Supports P1–P8+ phones on Wi-Fi  ·  LTS, TDM (2–4 Teams), Conquest, DM, KOTH & Zombies"
	tip.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	tip.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tip.add_theme_font_size_override("font_size", 11)
	tip.add_theme_color_override("font_color", Color("#94a3b8"))
	nv.add_child(tip)


func _build_3d_hero_stage(vp: SubViewport) -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("#94a3b8")
	env.ambient_light_energy = 0.92
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	we.environment = env
	vp.add_child(we)

	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-34.0, -32.0, 0.0)
	key.light_color = Color("#ffe0b2")
	key.light_energy = 2.6
	vp.add_child(key)

	var rim := DirectionalLight3D.new()
	rim.rotation_degrees = Vector3(-22.0, 148.0, 0.0)
	rim.light_color = Color("#38bdf8")
	rim.light_energy = 1.45
	vp.add_child(rim)

	var cam := Camera3D.new()
	cam.fov = 30.0
	cam.look_at_from_position(Vector3(0.0, 3.1, 8.6), Vector3(0.0, 0.65, -0.2), Vector3.UP)
	vp.add_child(cam)

	var specs := [
		["res://assets/tanks/titan.glb", Vector3(0.0, 0.0, 0.6), 1.92, Color("#ef4444"), 24.0],
		["res://assets/tanks/gepard.glb", Vector3(-3.0, 0.0, -0.8), 1.65, Color("#38bdf8"), -32.0],
		["res://assets/tanks/cowboy.glb", Vector3(3.0, 0.0, -0.8), 1.62, Color("#facc15"), 36.0],
	]
	for sp in specs:
		var pivot := Node3D.new()
		pivot.position = sp[1] as Vector3
		pivot.rotation_degrees.y = float(sp[4])
		vp.add_child(pivot)
		_pivots.append(pivot)

		# Glowing pedestal ring
		var col: Color = sp[3] as Color
		var ring := MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = 1.15
		tm.outer_radius = 1.32
		tm.rings = 36
		tm.ring_segments = 8
		ring.mesh = tm
		ring.position = Vector3(0.0, 0.04, 0.0)
		ring.scale = Vector3(1.0, 0.25, 1.0)
		var rmat := StandardMaterial3D.new()
		rmat.albedo_color = col
		rmat.emission_enabled = true
		rmat.emission = col
		rmat.emission_energy_multiplier = 2.8
		rmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		ring.material_override = rmat
		pivot.add_child(ring)

		var glb_path := str(sp[0])
		if not ResourceLoader.exists(glb_path):
			continue
		var ps := load(glb_path) as PackedScene
		if ps == null:
			continue
		var inst := ps.instantiate() as Node3D
		var bb := _compute_aabb(inst, Transform3D.IDENTITY)
		var sf := float(sp[2]) / maxf(0.1, bb.size.x)
		inst.scale = Vector3.ONE * sf
		inst.position = Vector3(-bb.get_center().x * sf, -bb.position.y * sf, -bb.get_center().z * sf)
		pivot.add_child(inst)
		var radar := inst.find_child("RadarDish", true, false) as Node3D
		if radar != null:
			_radar_nodes.append(radar)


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


func _make_badge(text: String, bg: Color, fg: Color) -> PanelContainer:
	var pc := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = bg
	st.set_corner_radius_all(99)
	st.content_margin_left = 12
	st.content_margin_right = 12
	st.content_margin_top = 4
	st.content_margin_bottom = 4
	pc.add_theme_stylebox_override("panel", st)
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", 11)
	l.add_theme_color_override("font_color", fg)
	pc.add_child(l)
	return pc


func _make_cta(text: String, bg: Color, fg: Color, min_w: int, min_h: int, fsize: int) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(min_w, min_h)
	b.add_theme_font_size_override("font_size", fsize)
	b.add_theme_color_override("font_color", fg)
	var st := StyleBoxFlat.new()
	st.bg_color = bg
	st.set_corner_radius_all(12)
	st.content_margin_left = 18
	st.content_margin_right = 18
	var hov := st.duplicate() as StyleBoxFlat
	hov.bg_color = bg.lightened(0.14)
	b.add_theme_stylebox_override("normal", st)
	b.add_theme_stylebox_override("hover", hov)
	b.add_theme_stylebox_override("pressed", st)
	return b


func _make_news_card(tag: String, tag_col: Color, headline: String, body: String) -> PanelContainer:
	var pc := PanelContainer.new()
	var st := StyleBoxFlat.new()
	st.bg_color = Color(0.12, 0.16, 0.23, 0.92)
	st.border_color = Color(tag_col.r, tag_col.g, tag_col.b, 0.45)
	st.set_border_width_all(1)
	st.border_width_left = 4
	st.set_corner_radius_all(10)
	st.content_margin_left = 12
	st.content_margin_right = 12
	st.content_margin_top = 8
	st.content_margin_bottom = 8
	pc.add_theme_stylebox_override("panel", st)

	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 3)
	pc.add_child(v)

	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 8)
	v.add_child(top)

	top.add_child(_make_badge(tag, tag_col, Color("#0a0f18")))

	var hl := Label.new()
	hl.text = headline
	hl.add_theme_font_size_override("font_size", 14)
	hl.add_theme_color_override("font_color", Color("#fb923c"))
	top.add_child(hl)

	var bl := Label.new()
	bl.text = body
	bl.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bl.add_theme_font_size_override("font_size", 12)
	bl.add_theme_color_override("font_color", Color("#cbd5e1"))
	v.add_child(bl)
	return pc
