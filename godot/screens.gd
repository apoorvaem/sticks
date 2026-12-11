extends Control
# Represents the menus: the opening screen, How to play, Pick a seat,
# the name card while you sit down, and the pause menu.
# The cafe table stays behind all of them.

signal sit_pressed(who: String)
signal resume_pressed
signal leave_pressed
signal quit_pressed

# Colours that go with the cafe: cream text and a copper accent
const CREAM := Color(0.96, 0.92, 0.85)
const COPPER := Color(0.77, 0.53, 0.43)
const SHADE := Color(0.08, 0.07, 0.05, 0.72)
const WON_GREEN := Color(0.5, 0.82, 0.5)

const LEVEL_NAMES := {1: "Beginner", 2: "Intermediate", 3: "Expert"}
const SAVE_FILE := "user://beaten.json"

var title_font: FontVariation
var body_font: FontVariation
var bold_font: FontVariation

var people := {}
var beaten := {}
var page: Control
# Which page Back goes to from the page showing now
var back_to := ""


# This method sets up the fonts and reads who you have already beaten.
func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	make_fonts()
	load_beaten()


# This method keeps the list of people you can play, for the seat cards.
func set_people(list: Dictionary) -> void:
	people = list


# This method loads Lora for titles and Source Sans for everything else.
func make_fonts() -> void:
	title_font = make_font("res://fonts/Lora.ttf", 500)
	body_font = make_font("res://fonts/SourceSans3.ttf", 400)
	bold_font = make_font("res://fonts/SourceSans3.ttf", 600)


# This method makes a font at a certain weight (400 is normal, 600 is bold).
func make_font(path: String, weight: int) -> FontVariation:
	var font := FontVariation.new()
	font.base_font = load(path)
	font.variation_opentype = {"wght": weight}
	return font


# This method reads who you've beaten before, so the check marks stay after you close the game.
func load_beaten() -> void:
	if not FileAccess.file_exists(SAVE_FILE):
		return
	var data = JSON.parse_string(FileAccess.get_file_as_string(SAVE_FILE))
	if data is Dictionary:
		beaten = data


# This method remembers that you beat someone.
func mark_beaten(who: String) -> void:
	if beaten.get(who, false):
		return
	beaten[who] = true
	var file := FileAccess.open(SAVE_FILE, FileAccess.WRITE)
	if file:
		file.store_string(JSON.stringify(beaten))


# This method clears the page showing now and starts a new one.
# dim darkens the table behind it.
func new_page(dim: float) -> void:
	if page:
		page.queue_free()
	page = Control.new()
	page.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(page)
	if dim > 0.0:
		var shade := ColorRect.new()
		shade.color = Color(0, 0, 0, dim)
		shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		page.add_child(shade)
	visible = true


# This method hides every menu.
func hide_all() -> void:
	if page:
		page.queue_free()
		page = null
	back_to = ""
	visible = false


# This method goes back one page, for Esc.
func go_back() -> void:
	if back_to == "opening":
		show_opening()
	elif back_to == "pause":
		show_pause()
	elif back_to == "resume":
		resume_pressed.emit()


# This method shows the opening screen: the name, the line under it, and three buttons.
func show_opening() -> void:
	new_page(0.0)
	back_to = ""
	page.add_child(edge_shade())
	var column := centre_column(14)
	column.add_child(make_label("Sticks Café", title_font, 104, CREAM))
	column.add_child(make_line(220))
	column.add_child(make_label("Grab a seat. It's the loser's treat.", body_font, 24, CREAM.darkened(0.05)))
	column.add_child(make_gap(24))

	var play := make_button("Play", true)
	play.pressed.connect(show_seats)
	column.add_child(play)
	var rules := make_button("How to play", false)
	rules.pressed.connect(show_rules.bind("opening"))
	column.add_child(rules)
	var quit := make_button("Quit", false)
	quit.pressed.connect(func(): quit_pressed.emit())
	column.add_child(quit)
	play.grab_focus.call_deferred()


# This method shows How to play. came_from is where Back goes.
func show_rules(came_from: String) -> void:
	new_page(0.35)
	back_to = came_from
	add_back_button()

	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", box_style(18, 40, 30))
	center(panel)
	page.add_child(panel)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 12)
	panel.add_child(column)
	column.add_child(make_label("How to play", title_font, 44, CREAM))
	column.add_child(make_line(120))

	var rules := [
		["START", "Each hand starts with one finger up. Hold both hands up to the camera and match your fingers to the hands on the table."],
		["ATTACK", "On your turn, move one hand forward into a circle and hold it there. That hand's fingers get added to theirs."],
		["OUT", "A hand with five or more fingers is out."],
		["SPLIT", "Press S to share your fingers between your hands in a new way."],
		["WIN", "Win when both of their hands are out."],
	]
	for rule in rules:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 18)
		column.add_child(row)
		var heading := make_label(rule[0], bold_font, 16, COPPER)
		heading.custom_minimum_size = Vector2(80, 0)
		heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		row.add_child(heading)
		var words := make_label(rule[1], body_font, 19, CREAM)
		words.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		words.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		words.custom_minimum_size = Vector2(520, 0)
		row.add_child(words)
	column.add_child(make_label("S  split      N  new game      Esc  pause", body_font, 18, COPPER))


# This method shows the three seats. A table you've beaten gets a green tint and a check.
func show_seats() -> void:
	new_page(0.45)
	back_to = "opening"
	add_back_button()

	var column := centre_column(14)
	column.add_child(make_label("Pick a seat", title_font, 48, CREAM))
	column.add_child(make_line(110))
	column.add_child(make_gap(8))

	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 28)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_child(row)

	var first: Button = null
	for who in people:
		var sit := add_seat_card(row, who)
		if first == null:
			first = sit
	first.grab_focus.call_deferred()


# This method makes one seat card: a picture of their table, their name and level, and a button.
func add_seat_card(row: HBoxContainer, who: String) -> Button:
	var info: Dictionary = people[who]
	var won: bool = beaten.get(who, false)

	var card := PanelContainer.new()
	var style := box_style(18, 22, 22)
	style.border_color = COPPER
	if won:
		style.bg_color = Color(0.12, 0.24, 0.14, 0.82)
		style.border_color = WON_GREEN
		style.set_border_width_all(2)
	card.add_theme_stylebox_override("panel", style)
	card.custom_minimum_size = Vector2(270, 0)
	row.add_child(card)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 8)
	card.add_child(column)

	var holder := Control.new()
	holder.custom_minimum_size = Vector2(226, 200)
	column.add_child(holder)
	var picture := TextureRect.new()
	picture.texture = load("res://props/seat_%s.png" % who)
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	holder.add_child(picture)
	if won:
		picture.modulate = Color(0.85, 1.0, 0.85)
		holder.add_child(check_badge())

	column.add_child(make_label(info["name"], title_font, 30, CREAM))
	column.add_child(make_label(LEVEL_NAMES[info["level"]].to_upper(), bold_font, 17, COPPER))

	var sit := make_button("Sit down", true)
	sit.custom_minimum_size = Vector2(0, 50)
	sit.size_flags_horizontal = Control.SIZE_FILL
	sit.pressed.connect(func(): sit_pressed.emit(who))
	column.add_child(sit)
	return sit


# This method makes the round green check in the corner of a beaten table's picture.
func check_badge() -> PanelContainer:
	var badge := PanelContainer.new()
	var round := StyleBoxFlat.new()
	round.bg_color = Color(0.42, 0.75, 0.45)
	round.set_corner_radius_all(20)
	round.content_margin_left = 10
	round.content_margin_right = 10
	round.content_margin_top = 2
	round.content_margin_bottom = 2
	badge.add_theme_stylebox_override("panel", round)
	var mark := make_label("✓", bold_font, 24, Color.WHITE)
	mark.add_theme_constant_override("shadow_offset_y", 0)
	badge.add_child(mark)
	badge.position = Vector2(180, 8)
	return badge


# This method shows the person's name and level in the middle while you sit down.
func show_sitting(words: String) -> void:
	new_page(0.0)
	back_to = ""
	var title := make_label(words, title_font, 52, CREAM)
	center(title)
	page.add_child(title)
	# Fade the name in, hold it, then fade it out as the game starts
	title.modulate.a = 0.0
	var fade := create_tween()
	fade.tween_property(title, "modulate:a", 1.0, 0.5)
	fade.tween_interval(1.0)
	fade.tween_property(title, "modulate:a", 0.0, 0.6)


# This method shows the pause menu.
func show_pause() -> void:
	new_page(0.5)
	back_to = "resume"
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", box_style(18, 46, 32))
	center(panel)
	page.add_child(panel)

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 12)
	panel.add_child(column)
	column.add_child(make_label("Paused", title_font, 44, CREAM))
	column.add_child(make_line(100))
	column.add_child(make_gap(6))

	var resume := make_button("Resume", true)
	resume.pressed.connect(func(): resume_pressed.emit())
	column.add_child(resume)
	var rules := make_button("How to play", false)
	rules.pressed.connect(show_rules.bind("pause"))
	column.add_child(rules)
	var leave := make_button("Leave table", false)
	leave.pressed.connect(func(): leave_pressed.emit())
	column.add_child(leave)
	resume.grab_focus.call_deferred()


# This method adds the ← Back button in the top left corner.
func add_back_button() -> void:
	var back := make_button("←  Back", false)
	back.custom_minimum_size = Vector2(150, 46)
	back.position = Vector2(28, 24)
	back.pressed.connect(go_back)
	page.add_child(back)


# This method darkens the edges of the screen so the words are easy to read.
func edge_shade() -> TextureRect:
	var shade := TextureRect.new()
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var fade := Gradient.new()
	fade.set_color(0, Color(0, 0, 0, 0.15))
	fade.set_color(1, Color(0, 0, 0, 0.75))
	var texture := GradientTexture2D.new()
	texture.gradient = fade
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.45)
	texture.fill_to = Vector2(1.1, 1.1)
	shade.texture = texture
	return shade


# This method makes a column in the middle of the screen.
func centre_column(gap: int) -> VBoxContainer:
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.add_theme_constant_override("separation", gap)
	center(column)
	page.add_child(column)
	return column


# This method keeps a box in the middle of the screen as it grows.
func center(item: Control) -> void:
	item.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	item.grow_horizontal = Control.GROW_DIRECTION_BOTH
	item.grow_vertical = Control.GROW_DIRECTION_BOTH


# This method makes an empty space between things in a column.
func make_gap(height: int) -> Control:
	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, height)
	return gap


# This method makes the thin copper line under a title.
func make_line(width: int) -> ColorRect:
	var line := ColorRect.new()
	line.color = COPPER
	line.custom_minimum_size = Vector2(width, 2)
	line.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	return line


# This method makes a centred line of text with a soft shadow.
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


# This method makes a button. The main one is filled copper, the others are outlined.
func make_button(text: String, main: bool) -> Button:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size = Vector2(260, 50)
	button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	button.add_theme_font_override("font", bold_font)
	button.add_theme_font_size_override("font_size", 20)

	var normal := StyleBoxFlat.new()
	normal.set_corner_radius_all(25)
	normal.bg_color = COPPER if main else Color(0, 0, 0, 0.35)
	normal.border_color = COPPER
	normal.set_border_width_all(2)
	var hover := normal.duplicate()
	hover.bg_color = COPPER.lightened(0.12) if main else Color(COPPER, 0.35)

	button.add_theme_stylebox_override("normal", normal)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", hover)
	button.add_theme_stylebox_override("focus", hover)
	for state in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color"]:
		button.add_theme_color_override(state, CREAM)
	return button


# This method gives a soft dark rounded box with a thin copper edge.
func box_style(radius: int, side: int, top: int) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = SHADE
	box.set_corner_radius_all(radius)
	box.border_color = Color(COPPER, 0.6)
	box.set_border_width_all(1)
	box.content_margin_left = side
	box.content_margin_right = side
	box.content_margin_top = top
	box.content_margin_bottom = top
	return box
