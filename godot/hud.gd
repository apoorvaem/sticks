extends Control
# Represents the words on screen while you play: whose turn it is, the score,
# the pause button, and a bar at the bottom that shows whether the camera can see each of your hands.

signal pause_pressed

const CREAM := Color(0.96, 0.92, 0.85)
const COPPER := Color(0.77, 0.53, 0.43)
const SHADE := Color(0.08, 0.07, 0.05, 0.68)
const GOOD := Color(0.56, 0.8, 0.52)      # hand seen and fingers match
const CHECK := Color(0.93, 0.74, 0.38)    # hand seen but fingers don't match
const MISSING := Color(0.55, 0.52, 0.5)   # hand not seen

var title_font: FontVariation
var body_font: FontVariation
var bold_font: FontVariation

var turn_label: Label
var turn_line: ColorRect
var hint_label: Label
var score_box: PanelContainer
var computer_score: Label
var your_score: Label
var tracking_box: PanelContainer
var hand_dots := []
var hand_states := []
var big_box: PanelContainer
var big_title: Label
var big_words: Label


# This method builds everything on screen, starting hidden until the game starts.
func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	make_fonts()
	build_turn()
	build_score()
	build_tracking()
	build_big_box()
	build_pause_button()


# This method loads Lora for titles and Source Sans for everything else.
func make_fonts() -> void:
	title_font = FontVariation.new()
	title_font.base_font = load("res://fonts/Lora.ttf")
	title_font.variation_opentype = {"wght": 500}
	body_font = FontVariation.new()
	body_font.base_font = load("res://fonts/SourceSans3.ttf")
	body_font.variation_opentype = {"wght": 400}
	bold_font = FontVariation.new()
	bold_font.base_font = load("res://fonts/SourceSans3.ttf")
	bold_font.variation_opentype = {"wght": 600}


# This method makes the turn title at the top, with a thin copper line and a hint under it.
func build_turn() -> void:
	var column := VBoxContainer.new()
	column.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	column.grow_horizontal = Control.GROW_DIRECTION_BOTH
	column.offset_top = 18
	column.add_theme_constant_override("separation", 6)
	add_child(column)

	turn_label = make_label("", title_font, 40, CREAM)
	column.add_child(turn_label)

	turn_line = ColorRect.new()
	turn_line.color = COPPER
	turn_line.custom_minimum_size = Vector2(90, 2)
	turn_line.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	column.add_child(turn_line)

	hint_label = make_label("", body_font, 18, CREAM)
	column.add_child(hint_label)


# This method makes the small score card in the top left corner.
func build_score() -> void:
	score_box = PanelContainer.new()
	score_box.position = Vector2(24, 22)
	score_box.add_theme_stylebox_override("panel", box_style(12, 18, 12))
	add_child(score_box)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 2)
	score_box.add_child(column)

	computer_score = make_label("", body_font, 18, CREAM)
	computer_score.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	computer_score.tab_stops = PackedFloat32Array([80])
	column.add_child(computer_score)
	your_score = make_label("", body_font, 18, CREAM)
	your_score.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	your_score.tab_stops = PackedFloat32Array([80])
	column.add_child(your_score)


# This method makes the bar at the bottom: a dot for each of your hands that turns
# green when the camera sees it and your fingers match the hand on the table.
func build_tracking() -> void:
	tracking_box = PanelContainer.new()
	tracking_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	tracking_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	tracking_box.grow_vertical = Control.GROW_DIRECTION_BEGIN
	tracking_box.offset_bottom = -22
	tracking_box.add_theme_stylebox_override("panel", box_style(30, 26, 12))
	add_child(tracking_box)

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 34)
	tracking_box.add_child(row)

	for i in 2:
		var item := HBoxContainer.new()
		item.add_theme_constant_override("separation", 10)
		row.add_child(item)

		var dot := Panel.new()
		dot.custom_minimum_size = Vector2(14, 14)
		dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		var round := StyleBoxFlat.new()
		round.set_corner_radius_all(7)
		round.bg_color = MISSING
		dot.add_theme_stylebox_override("panel", round)
		item.add_child(dot)
		hand_dots.append(round)

		var words := VBoxContainer.new()
		words.add_theme_constant_override("separation", -2)
		item.add_child(words)
		var name_label := make_label("LEFT HAND" if i == 0 else "RIGHT HAND", bold_font, 13, COPPER)
		name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		words.add_child(name_label)
		var state_label := make_label("", body_font, 17, CREAM)
		state_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		state_label.custom_minimum_size = Vector2(150, 0)
		words.add_child(state_label)
		hand_states.append(state_label)


# This method makes the big box in the middle used for splits and the end of a game.
func build_big_box() -> void:
	big_box = PanelContainer.new()
	big_box.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	big_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	big_box.grow_vertical = Control.GROW_DIRECTION_BOTH
	big_box.add_theme_stylebox_override("panel", box_style(18, 46, 28))
	big_box.visible = false
	add_child(big_box)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 10)
	big_box.add_child(column)
	big_title = make_label("", title_font, 54, CREAM)
	column.add_child(big_title)
	var line := ColorRect.new()
	line.color = COPPER
	line.custom_minimum_size = Vector2(110, 2)
	line.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	column.add_child(line)
	big_words = make_label("", body_font, 21, CREAM)
	column.add_child(big_words)


# This method makes the round pause button in the top right corner.
func build_pause_button() -> void:
	var button := Button.new()
	button.text = "II"
	button.focus_mode = Control.FOCUS_NONE
	button.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	button.offset_left = -84
	button.offset_right = -28
	button.offset_top = 24
	button.offset_bottom = 74
	button.add_theme_font_override("font", bold_font)
	button.add_theme_font_size_override("font_size", 20)
	var normal := box_style(25, 0, 0)
	normal.bg_color = Color(0, 0, 0, 0.35)
	normal.border_color = COPPER
	normal.set_border_width_all(2)
	var hover := normal.duplicate()
	hover.bg_color = Color(COPPER, 0.35)
	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", hover)
	button.add_theme_color_override("font_color", CREAM)
	button.add_theme_color_override("font_hover_color", CREAM)
	button.pressed.connect(func(): pause_pressed.emit())
	add_child(button)


# This method shows the screen while Python hasn't started the game yet.
func show_waiting() -> void:
	turn_label.text = "Waiting for the game"
	hint_label.text = "Start it in Terminal with  python sticks_3d.py"
	score_box.visible = false
	tracking_box.visible = false
	big_box.visible = false


# This method updates everything on screen from the newest game.
# name is the person you're playing.
func show_game(state: Dictionary, name: String) -> void:
	score_box.visible = true
	tracking_box.visible = true

	var yours: Array = state["you"]
	var theirs: Array = state["computer"]
	computer_score.text = "%s\t%s  ·  %s" % [name, hand_text(theirs[0]), hand_text(theirs[1])]
	your_score.text = "You\t%s  ·  %s" % [hand_text(yours[0]), hand_text(yours[1])]

	# The tracking bar
	var tracked: Array = state["hands"]
	for i in 2:
		var hand: Dictionary = tracked[i]
		var wanted := int(yours[i])
		if not hand["seen"]:
			hand_dots[i].bg_color = MISSING
			hand_states[i].text = "Can't see it"
		elif hand["match"]:
			hand_dots[i].bg_color = GOOD
			hand_states[i].text = "Ready"
		elif wanted == 0:
			hand_dots[i].bg_color = CHECK
			hand_states[i].text = "Make a fist"
		else:
			hand_dots[i].bg_color = CHECK
			hand_states[i].text = "Hold up %d %s" % [wanted, "finger" if wanted == 1 else "fingers"]

	# The turn title, hint and big box
	big_box.visible = false
	var over = state["over"]
	if state["camera_blocked"]:
		turn_label.text = "Camera is blocked"
		hint_label.text = "Move what's covering the camera"
	elif over != null:
		turn_label.text = ""
		hint_label.text = ""
		big_box.visible = true
		if over == "player":
			big_title.text = "You win"
			big_words.text = "%s's treat.\n\nPress N to play again" % name
		elif over == "ai":
			big_title.text = "%s wins" % name
			big_words.text = "Your treat.\n\nPress N to play again"
		else:
			big_title.text = "It's a draw"
			big_words.text = "Split the bill.\n\nPress N to play again"
	elif state["split_mode"]:
		turn_label.text = "Your turn"
		hint_label.text = "Press S to cancel"
		big_box.visible = true
		big_title.text = "Split"
		var lines := ""
		var options: Array = state["split_options"]
		for i in options.size():
			lines += "%d     %d  +  %d\n" % [i + 1, int(options[i][0]), int(options[i][1])]
		big_words.text = lines.strip_edges() + "\n\nPress a number"
	elif state["turn"] == "player":
		turn_label.text = "Your turn"
		hint_label.text = "Move a hand into a circle and hold it to attack    ·    S to split"
	else:
		turn_label.text = "%s's turn" % name
		hint_label.text = ""
	turn_line.visible = turn_label.text != ""


# This method writes a hand's number, or "out" for 0.
func hand_text(value) -> String:
	return "out" if int(value) == 0 else str(int(value))


# This method makes a line of text with a soft shadow.
func make_label(text: String, font: Font, size: int, colour: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", colour)
	label.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.6))
	label.add_theme_constant_override("shadow_offset_y", 2)
	return label


# This method gives a soft dark rounded box with a thin copper edge.
func box_style(radius: int, side: int, top: int) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = SHADE
	box.set_corner_radius_all(radius)
	box.border_color = Color(COPPER, 0.55)
	box.set_border_width_all(1)
	box.content_margin_left = side
	box.content_margin_right = side
	box.content_margin_top = top
	box.content_margin_bottom = top
	return box
