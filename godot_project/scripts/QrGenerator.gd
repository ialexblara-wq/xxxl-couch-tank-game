class_name QrGenerator
extends RefCounted
## Pure-GDScript ISO/IEC 18004 QR Code Generator (Byte mode, ECC Level M, Versions 1-6).
## Produces a crisp nearest-neighbor ImageTexture with zero external dependencies.

# Version table for ECC Level M: [total_codewords, ec_per_block, num_blocks_g1, data_per_block_g1]
const VERSION_TABLE := {
	1: {"size": 21, "total": 26, "ec_per_blk": 10, "blocks": 1, "data_per_blk": 16, "align": []},
	2: {"size": 25, "total": 44, "ec_per_blk": 16, "blocks": 1, "data_per_blk": 28, "align": [6, 18]},
	3: {"size": 29, "total": 70, "ec_per_blk": 26, "blocks": 1, "data_per_blk": 44, "align": [6, 22]},
	4: {"size": 33, "total": 100, "ec_per_blk": 18, "blocks": 2, "data_per_blk": 32, "align": [6, 26]},
	5: {"size": 37, "total": 134, "ec_per_blk": 24, "blocks": 2, "data_per_blk": 43, "align": [6, 30]},
	6: {"size": 41, "total": 172, "ec_per_blk": 16, "blocks": 4, "data_per_blk": 27, "align": [6, 34]},
}

# Precomputed GF(256) exp/log tables with primitive polynomial 0x11d
static var _gf_ready := false
static var _gf_exp := PackedInt32Array()
static var _gf_log := PackedInt32Array()


static func _init_gf() -> void:
	if _gf_ready:
		return
	_gf_exp.resize(512)
	_gf_log.resize(256)
	var x := 1
	for i in range(255):
		_gf_exp[i] = x
		_gf_log[x] = i
		x <<= 1
		if (x & 0x100) != 0:
			x ^= 0x11d
	for i in range(255, 512):
		_gf_exp[i] = _gf_exp[i - 255]
	_gf_ready = true


static func _gf_mul(a: int, b: int) -> int:
	if a == 0 or b == 0:
		return 0
	return _gf_exp[_gf_log[a] + _gf_log[b]]


static func _rs_generator(degree: int) -> Array[int]:
	var g: Array[int] = [1]
	for i in range(degree):
		var next_g: Array[int] = []
		next_g.resize(g.size() + 1)
		next_g.fill(0)
		var root := _gf_exp[i]
		for j in range(g.size()):
			next_g[j] ^= g[j]
			next_g[j + 1] ^= _gf_mul(g[j], root)
		g = next_g
	return g


static func _rs_encode(data: PackedByteArray, ec_len: int) -> PackedByteArray:
	var gen := _rs_generator(ec_len)
	var rem := PackedInt32Array()
	rem.resize(ec_len)
	rem.fill(0)
	for b in data:
		var factor := int(b) ^ rem[0]
		for i in range(ec_len - 1):
			rem[i] = rem[i + 1] ^ _gf_mul(gen[i + 1], factor)
		rem[ec_len - 1] = _gf_mul(gen[ec_len], factor)
	var out := PackedByteArray()
	out.resize(ec_len)
	for i in range(ec_len):
		out[i] = rem[i]
	return out


static func _append_bits(bits: Array[int], val: int, count: int) -> void:
	for i in range(count - 1, -1, -1):
		bits.append((val >> i) & 1)


static func _pick_version(byte_len: int) -> int:
	for v in range(1, 7):
		var info: Dictionary = VERSION_TABLE[v]
		var data_cap: int = info.blocks * info.data_per_blk
		# 4-bit mode + 8-bit length + bytes <= data_cap * 8
		if 12 + byte_len * 8 <= data_cap * 8:
			return v
	return 6


static func encode_matrix(text: String) -> Array:
	_init_gf()
	var payload := text.to_utf8_buffer()
	var ver := _pick_version(payload.size())
	var info: Dictionary = VERSION_TABLE[ver]
	var size: int = info.size
	var num_blocks: int = info.blocks
	var data_per_blk: int = info.data_per_blk
	var ec_per_blk: int = info.ec_per_blk
	var total_data: int = num_blocks * data_per_blk

	# Build bit stream (Byte mode = 0100, 8-bit count for v1..v9)
	var bits: Array[int] = []
	_append_bits(bits, 0b0100, 4)
	_append_bits(bits, payload.size(), 8)
	for b in payload:
		_append_bits(bits, int(b), 8)
	var max_bits := total_data * 8
	var term := mini(4, max_bits - bits.size())
	_append_bits(bits, 0, term)
	while (bits.size() % 8) != 0:
		bits.append(0)

	var data_bytes := PackedByteArray()
	for i in range(0, bits.size(), 8):
		var v := 0
		for k in range(8):
			v = (v << 1) | bits[i + k]
		data_bytes.append(v)

	var pad_toggle := 0
	while data_bytes.size() < total_data:
		data_bytes.append(0xEC if pad_toggle == 0 else 0x11)
		pad_toggle = 1 - pad_toggle

	# Split into blocks and compute RS ECC
	var data_blocks: Array[PackedByteArray] = []
	var ec_blocks: Array[PackedByteArray] = []
	for bi in range(num_blocks):
		var start := bi * data_per_blk
		var blk := data_bytes.slice(start, start + data_per_blk)
		data_blocks.append(blk)
		ec_blocks.append(_rs_encode(blk, ec_per_blk))

	# Interleave codewords
	var stream := PackedByteArray()
	for i in range(data_per_blk):
		for bi in range(num_blocks):
			stream.append(data_blocks[bi][i])
	for i in range(ec_per_blk):
		for bi in range(num_blocks):
			stream.append(ec_blocks[bi][i])

	# Build module grid (-1 = unset, 0 = white, 1 = black) and reserved mask
	var grid: Array = []
	var reserved: Array = []
	for r in range(size):
		var grow := PackedInt32Array()
		grow.resize(size)
		grow.fill(0)
		var rrow := PackedInt32Array()
		rrow.resize(size)
		rrow.fill(0)
		grid.append(grow)
		reserved.append(rrow)

	var set_mod := func(r: int, c: int, val: int, is_res: bool) -> void:
		if r < 0 or r >= size or c < 0 or c >= size:
			return
		grid[r][c] = val
		if is_res:
			reserved[r][c] = 1

	# Finder patterns + separators
	var draw_finder := func(r0: int, c0: int) -> void:
		for dr in range(-1, 8):
			for dc in range(-1, 8):
				var rr := r0 + dr
				var cc := c0 + dc
				if rr < 0 or rr >= size or cc < 0 or cc >= size:
					continue
				var dark := 0
				if dr >= 0 and dr <= 6 and dc >= 0 and dc <= 6:
					var edge := dr == 0 or dr == 6 or dc == 0 or dc == 6
					var core := dr >= 2 and dr <= 4 and dc >= 2 and dc <= 4
					dark = 1 if (edge or core) else 0
				set_mod.call(rr, cc, dark, true)

	draw_finder.call(0, 0)
	draw_finder.call(0, size - 7)
	draw_finder.call(size - 7, 0)

	# Alignment patterns
	var aligns: Array = info.align
	for ar in aligns:
		for ac in aligns:
			if reserved[ar][ac] == 1:
				continue
			for dr in range(-2, 3):
				for dc in range(-2, 3):
					var is_dark := (absi(dr) == 2 or absi(dc) == 2 or (dr == 0 and dc == 0))
					set_mod.call(ar + dr, ac + dc, 1 if is_dark else 0, true)

	# Timing patterns
	for i in range(8, size - 8):
		var bit := 1 if (i % 2 == 0) else 0
		if reserved[6][i] == 0:
			set_mod.call(6, i, bit, true)
		if reserved[i][6] == 0:
			set_mod.call(i, 6, bit, true)

	# Dark module
	set_mod.call(size - 8, 8, 1, true)

	# Reserve format info cells
	for i in range(9):
		if reserved[8][i] == 0:
			set_mod.call(8, i, 0, true)
		if reserved[i][8] == 0:
			set_mod.call(i, 8, 0, true)
	for i in range(8):
		set_mod.call(8, size - 1 - i, 0, true)
		set_mod.call(size - 1 - i, 8, 0, true)

	# Place data + ECC bits in standard zig-zag order
	var data_bits: Array[int] = []
	for b in stream:
		_append_bits(data_bits, int(b), 8)
	var bit_idx := 0
	var col := size - 1
	var upward := true
	while col > 0:
		if col == 6:
			col -= 1
		var rows_iter := range(size - 1, -1, -1) if upward else range(size)
		for row in rows_iter:
			for off in [0, -1]:
				var cc: int = col + int(off)
				if reserved[row][cc] == 0:
					var bval := data_bits[bit_idx] if bit_idx < data_bits.size() else 0
					bit_idx += 1
					grid[row][cc] = bval
		upward = not upward
		col -= 2

	# Test all 8 masks and choose lowest penalty score
	var best_mask := 0
	var best_score := 1 << 30
	var best_grid: Array = []
	for m in range(8):
		var cand: Array = []
		for r in range(size):
			var row_copy: PackedInt32Array = grid[r].duplicate()
			for c in range(size):
				if reserved[r][c] == 0 and _mask_bit(m, r, c):
					row_copy[c] ^= 1
			cand.append(row_copy)
		_write_format_info(cand, size, m)
		var sc := _penalty(cand, size)
		if sc < best_score:
			best_score = sc
			best_mask = m
			best_grid = cand

	return best_grid


static func _mask_bit(mask_id: int, r: int, c: int) -> bool:
	match mask_id:
		0: return (r + c) % 2 == 0
		1: return r % 2 == 0
		2: return c % 3 == 0
		3: return (r + c) % 3 == 0
		4: return (int(r / 2.0) + int(c / 3.0)) % 2 == 0
		5: return ((r * c) % 2) + ((r * c) % 3) == 0
		6: return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
		7: return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0
	return false


static func _bch_format_bits(ecc_bits: int, mask_id: int) -> int:
	var data := (ecc_bits << 3) | mask_id
	var rem := data << 10
	for i in range(14, 9, -1):
		if ((rem >> i) & 1) != 0:
			rem ^= (0x537 << (i - 10))
	return ((data << 10) | rem) ^ 0x5412


static func _write_format_info(g: Array, size: int, mask_id: int) -> void:
	# ECC Level M = 00
	var fmt := _bch_format_bits(0b00, mask_id)
	var bits: Array[int] = []
	for i in range(15):
		bits.append((fmt >> i) & 1)  # LSB = bit 0

	# Top-left around finder (bits 14..0 standard placement)
	var coords_tl := [
		[8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8],
		[7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
	]
	for i in range(15):
		var rc: Array = coords_tl[i]
		g[rc[0]][rc[1]] = bits[14 - i]

	# Bottom-left vertical (bits 14..8) & top-right horizontal (bits 7..0)
	for i in range(7):
		g[size - 1 - i][8] = bits[14 - i]
	for i in range(8):
		g[8][size - 8 + i] = bits[7 - i]


static func _penalty(g: Array, size: int) -> int:
	var score := 0
	# Rule 1: runs of 5+
	for r in range(size):
		var run := 1
		for c in range(1, size):
			if g[r][c] == g[r][c - 1]:
				run += 1
				if run == 5:
					score += 3
				elif run > 5:
					score += 1
			else:
				run = 1
	for c in range(size):
		var run := 1
		for r in range(1, size):
			if g[r][c] == g[r - 1][c]:
				run += 1
				if run == 5:
					score += 3
				elif run > 5:
					score += 1
			else:
				run = 1
	# Rule 2: 2x2 blocks
	for r in range(size - 1):
		for c in range(size - 1):
			var v: int = g[r][c]
			if g[r][c + 1] == v and g[r + 1][c] == v and g[r + 1][c + 1] == v:
				score += 3
	return score


static func make_texture(text: String, scale: int = 10, quiet_zone: int = 4) -> ImageTexture:
	var mat := encode_matrix(text)
	var n := mat.size()
	var full := (n + quiet_zone * 2) * scale
	var img := Image.create(full, full, false, Image.FORMAT_RGBA8)
	img.fill(Color.WHITE)
	for r in range(n):
		for c in range(n):
			if mat[r][c] == 1:
				img.fill_rect(
					Rect2i((c + quiet_zone) * scale, (r + quiet_zone) * scale, scale, scale),
					Color(0.06, 0.08, 0.11, 1.0)
				)
	return ImageTexture.create_from_image(img)
