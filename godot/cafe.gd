extends Node3D
# Represents Sticks Café: the outdoor cafe table, the four hands, and the menus.
# Python (sticks_3d.py) runs the camera, the hand tracking and the game itself,
# and sends the game here many times a second. This scene draws it.
# Key presses (S, 1-4, N) and menu choices are sent back to Python.

const Accessories = preload("res://accessories.gd")

const LISTEN_PORT := 4242
const PYTHON_PORT := 4243

# Size of the table, and how high its top is
const TABLE_SCALE := 0.72
const TABLE_TOP := 1.2314 * TABLE_SCALE

# Where each shoulder sits, and which way each arm reaches.
# Your arms come from the bottom of the screen, theirs from the top.
# Index 0 is the hand on the left of the screen.
const YOUR_SHOULDERS := [Vector3(-0.22, TABLE_TOP + 0.16, 0.7), Vector3(0.22, TABLE_TOP + 0.16, 0.7)]
const YOUR_REACH := [Vector3(0.12, -0.14, -1), Vector3(-0.12, -0.14, -1)]
const COMPUTER_SHOULDERS := [Vector3(-0.22, TABLE_TOP + 0.16, -0.86), Vector3(0.22, TABLE_TOP + 0.16, -0.86)]
const COMPUTER_REACH := [Vector3(0.12, -0.14, 1), Vector3(-0.12, -0.14, 1)]
# Every palm faces down at the table
const PALM_DOWN := Vector3(0, -1, 0)
# The smallest gap between any finger and the table top
const TABLE_CLEARANCE := 0.002

# Which arm of the model is used for each hand, so each pointer finger
# is on the inside, next to the thumb, like real left and right hands
const YOUR_SIDES := ["B", "A"]
const COMPUTER_SIDES := ["A", "B"]

# How far apart two hands are (knuckle to knuckle) when their fingertips just touch.
# Hands can never get closer than this, so they stop instead of going through each other.
const TOUCH_GAP := 0.2
# How fast the arms slide to where they should be
const ARM_SPEED := 10.0
# How long the computer's tap takes, in seconds
const TAP_TIME := 0.7
# A small hop when a hand's number changes: how high and how long
const HOP_HEIGHT := 0.02
const HOP_TIME := 0.35
# A split: both hands lean in toward each other, then go back
const SPLIT_TIME := 0.6
const SPLIT_LEAN := 0.05

# Sitting down: how long the camera takes to lower to the table, then how long
# the hands take to slide in from past the edges of the screen, and from how far
const SIT_TIME := 1.8
const ARRIVE_TIME := 0.9
const ARRIVE_DISTANCE := 0.55

const SKIN_COLOUR := Color(1.0, 0.84, 0.75)
const MATCH_COLOUR := Color(0.55, 0.95, 0.6)

# The three people you can play. Each has a level, a skin tone, a hand size,
# food on the table, and maybe a ring or a watch.
# Food is [model, which side (-1 left, 1 right), how much it's turned, how wide it is].
const OPPONENTS := {
	"milo": {
		"name": "Milo",
		"level": 1,
		"skin": Color(0.93, 0.75, 0.63),
		"hand_size": 0.82,
		"food": [["res://props/cocoa_mug.glb", -1, 200.0, 0.14], ["res://props/cookies.glb", 1, 0.0, 0.17]],
	},
	"hazel": {
		"name": "Hazel",
		"level": 2,
		"skin": Color(1.0, 0.94, 0.9),
		"hand_size": 1.0,
		"ring": true,
		"food": [["res://props/toast_banana.glb", -1, 15.0, 0.105], ["res://props/toast_avocado.glb", 1, -12.0, 0.105]],
		"plates": true,
	},
	"kona": {
		"name": "Kona",
		"level": 3,
		"skin": Color(0.72, 0.56, 0.46),
		"hand_size": 1.0,
		"watch": true,
		"food": [["res://props/coffee.glb", -1, 140.0, 0.15], ["res://props/coffee.glb", 1, 30.0, 0.15]],
	},
}
# Where the food sits: out to each side of the table, between the two players.
# The left one sits a little closer to you and the right one a little further away.
const FOOD_SPOT := Vector3(0.29, 0, -0.09)
const FOOD_STAGGER := 0.06
const PLATE_MODEL := "res://props/plate.glb"
const PLATE_WIDTH := 0.17

var listener := PacketPeerUDP.new()
var sender := PacketPeerUDP.new()

# Who you're playing, and what is showing: "menu", "sitting", "playing" or "paused"
var opponent := "kona"
var mode := "menu"

var camera: Camera3D
var screens: Control
var hud: Control
var menu_spin := 0.0   # how far the camera has turned over the menus
var sit_time := 0.0    # how far into sitting down

# The food on the table, and the ring or watch, so they can be swapped for a new person
var food_holder: Node3D
var accessories := []

var you: Node3D
var computer: Node3D
var attack_rings := []

var measured := false
var your_home := []        # where your hands rest on the table
var computer_home := []    # where their hands rest
var attack_depth := -0.4   # how far forward your hand moves to attack

var your_offset := [Vector3.ZERO, Vector3.ZERO]
var your_goal := [Vector3.ZERO, Vector3.ZERO]
var your_goal_shown := [Vector3.ZERO, Vector3.ZERO]   # where your hand is drawn, after hops and the no-crossing line
var computer_offset := [Vector3.ZERO, Vector3.ZERO]
var tap_target := [0, 0]           # which of your hands the computer is tapping
var tap_time := [-1.0, -1.0]       # how far into the tap (-1 = not tapping)

# Little extra moves added on top of where each hand should be
var your_hop := [-1.0, -1.0]
var computer_hop := [-1.0, -1.0]
var your_split := -1.0
var computer_split := -1.0
var last_numbers := []

# The newest game from Python
var state := {}
var last_message_time := -100.0
var last_move_number := -1


# ----------------------------------------------------------------------
# Building the cafe
# ----------------------------------------------------------------------

# This method builds the cafe, the hands and the menus, and opens the connection to Python.
func _ready() -> void:
	build_cafe()
	build_hands()
	build_rings()
	build_screens()

	listener.bind(LISTEN_PORT, "127.0.0.1")
	sender.set_dest_address("127.0.0.1", PYTHON_PORT)

	show_starting_hands()
	set_hands_visible(false)


# This method makes the light, the camera, the cobblestones, the table and the food.
func build_cafe() -> void:
	var sky := Environment.new()
	sky.background_mode = Environment.BG_COLOR
	sky.background_color = Color(0.55, 0.55, 0.55)
	sky.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	sky.ambient_light_color = Color(0.92, 0.95, 1.0)
	sky.ambient_light_energy = 0.38
	sky.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	# A soft sky that only shows up in reflections, so metal like the watch keeps its real colour
	var reflection := Sky.new()
	reflection.sky_material = ProceduralSkyMaterial.new()
	sky.sky = reflection
	sky.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	# A touch warmer and richer colour, like late afternoon
	sky.adjustment_enabled = true
	sky.adjustment_saturation = 1.08
	sky.adjustment_contrast = 1.05
	var world := WorldEnvironment.new()
	world.environment = sky
	add_child(world)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-58, 35, 0)
	sun.light_energy = 0.7
	sun.light_color = Color(1.0, 0.97, 0.92)
	sun.shadow_enabled = true
	# Light, blurry shadows so they don't look like dark outlines around the hands
	sun.shadow_opacity = 0.5
	sun.shadow_blur = 4.0
	add_child(sun)

	# A soft warm light from the other side, so the shadows aren't too dark
	var fill := DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-35, -140, 0)
	fill.light_energy = 0.3
	fill.light_color = Color(1.0, 0.85, 0.7)
	add_child(fill)

	# The cobblestone ground under the table
	var ground: Node3D = load("res://cafe/cobblestone.glb").instantiate()
	ground.position = Vector3(0, -0.263, 0)
	add_child(ground)

	# The carved bronze table, centred under the hands
	var table: Node3D = load("res://cafe/bronze_table.glb").instantiate()
	table.scale = Vector3.ONE * TABLE_SCALE
	table.position = Vector3(-27.667 * TABLE_SCALE, 1.7136 * TABLE_SCALE, -18.468 * TABLE_SCALE - 0.08)
	add_child(table)

	food_holder = Node3D.new()
	add_child(food_holder)
	lay_table()

	camera = Camera3D.new()
	camera.position = Vector3(0, TABLE_TOP + 0.85, 0.1)
	camera.fov = 40
	add_child(camera)
	camera.look_at(Vector3(0, TABLE_TOP, -0.1), Vector3.UP)


# This method makes your two arms and the computer's two arms.
func build_hands() -> void:
	var model: PackedScene = load("res://cafe/hands.glb")
	var arms_script = load("res://arms.gd")

	you = Node3D.new()
	you.set_script(arms_script)
	add_child(you)
	you.setup(model)

	computer = Node3D.new()
	computer.set_script(arms_script)
	add_child(computer)
	computer.setup(model)

	# Your skin, and the other person's skin and hand size
	var info: Dictionary = OPPONENTS[opponent]
	paint_skin(you, SKIN_COLOUR)
	paint_skin(computer, info["skin"])
	computer.scale = Vector3.ONE * info["hand_size"]

	place_arms()


# This method makes the circles in front of the computer's hands.
# Move your hand into a circle and hold it there to attack.
func build_rings() -> void:
	for i in 2:
		var ring := MeshInstance3D.new()
		var shape := TorusMesh.new()
		shape.inner_radius = 0.07
		shape.outer_radius = 0.077
		ring.mesh = shape
		var glow := StandardMaterial3D.new()
		glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		glow.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		glow.albedo_color = Color(1, 1, 1, 0.5)
		ring.material_override = glow
		ring.visible = false
		add_child(ring)
		attack_rings.append(ring)


# This method makes the menus and the words shown while you play.
func build_screens() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)

	hud = Control.new()
	hud.set_script(load("res://hud.gd"))
	layer.add_child(hud)
	hud.visible = false
	hud.pause_pressed.connect(pause)

	screens = Control.new()
	screens.set_script(load("res://screens.gd"))
	layer.add_child(screens)
	screens.set_people(OPPONENTS)
	screens.sit_pressed.connect(sit_down)
	screens.resume_pressed.connect(resume)
	screens.leave_pressed.connect(leave_table)
	screens.quit_pressed.connect(quit_game)
	screens.show_opening()


# ----------------------------------------------------------------------
# The table and the person you play
# ----------------------------------------------------------------------

# This method sets up the table for a new person: their food, their skin,
# their hand size, and their ring or watch.
func set_opponent(who: String) -> void:
	opponent = who
	lay_table()
	var info: Dictionary = OPPONENTS[opponent]
	paint_skin(computer, info["skin"])
	computer.scale = Vector3.ONE * info["hand_size"]
	for old in accessories:
		old.queue_free()
	accessories.clear()
	# Start from resting hands, and measure them again on the next frame
	for i in 2:
		your_offset[i] = Vector3.ZERO
		your_goal[i] = Vector3.ZERO
		your_goal_shown[i] = Vector3.ZERO
		computer_offset[i] = Vector3.ZERO
		tap_time[i] = -1.0
		your_hop[i] = -1.0
		computer_hop[i] = -1.0
	your_split = -1.0
	computer_split = -1.0
	last_numbers = []
	state = {}
	show_starting_hands()
	you.settle_fingers()
	computer.settle_fingers()
	place_arms()
	measured = false


# This method puts the food for whoever you're playing on the table, one on each side.
func lay_table() -> void:
	for old in food_holder.get_children():
		old.queue_free()
	var info: Dictionary = OPPONENTS[opponent]
	for item in info["food"]:
		var spot := Vector3(FOOD_SPOT.x * item[1], TABLE_TOP + 0.002, FOOD_SPOT.z - FOOD_STAGGER * item[1])
		if info.get("plates", false):
			var plate := place_food(PLATE_MODEL, spot, 0.0, PLATE_WIDTH)
			spot.y = plate_top(plate)
		place_food(item[0], spot, item[2], item[3])


# This method puts a food model on the table at a spot, turned, and sized so it
# is a certain width across.
func place_food(path: String, spot: Vector3, turn: float, width: float) -> Node3D:
	var food: Node3D = load(path).instantiate()
	food_holder.add_child(food)
	food.rotation_degrees.y = turn
	var box := visible_box(food)
	var size: float = max(box.size.x, box.size.z)
	food.scale = Vector3.ONE * (width / size)
	box = visible_box(food)
	food.position += spot - Vector3(box.get_center().x, box.position.y, box.get_center().z)
	soften(food)
	return food


# This method tones down shiny white plates and cups so they match the table's light
func soften(root: Node3D) -> void:
	for mesh in root.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.get_surface_override_material_count():
			var mat = mesh.get_active_material(i)
			if not mat is BaseMaterial3D:
				continue
			mat = mat.duplicate()
			# Some models ignore the scene's light, so turn that back on
			mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
			mat.albedo_color = mat.albedo_color * Color(0.74, 0.72, 0.69)
			mat.roughness = max(mat.roughness, 0.45)
			mat.metallic = min(mat.metallic, 0.1)
			mesh.set_surface_override_material(i, mat)


# This method finds the box around every visible mesh in a model, in world space.
func visible_box(root: Node3D) -> AABB:
	var box := AABB()
	var first := true
	for mesh in root.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree():
			continue
		var b: AABB = mesh.global_transform * mesh.get_aabb()
		box = b if first else box.merge(b)
		first = false
	return box


# This method gives how high the top of a plate is, so food can sit on it.
func plate_top(plate: Node3D) -> float:
	var box := visible_box(plate)
	return box.position.y + box.size.y * 0.55


# This method gives a person's hands a skin tone.
func paint_skin(person: Node3D, tone: Color) -> void:
	for mesh in person.find_children("*", "MeshInstance3D", true, false):
		var mat: StandardMaterial3D = mesh.get_active_material(0).duplicate()
		mat.albedo_color = tone
		mat.roughness = 0.75
		mesh.material_override = mat


# This method puts on a ring or a watch, for the people who have them.
# It runs once the hands are posed, so it knows where each finger and wrist is.
func dress_up() -> void:
	var info: Dictionary = OPPONENTS[opponent]
	if info.get("ring", false):
		# On their right hand, which is on the left of the screen for you
		accessories.append(Accessories.put_on_ring(computer, COMPUTER_SIDES[0]))
	if info.get("watch", false):
		# On their left hand, which is on the right of the screen for you
		accessories.append(Accessories.put_on_watch(computer, COMPUTER_SIDES[1]))


# ----------------------------------------------------------------------
# Menus, sitting down and the camera
# ----------------------------------------------------------------------

# This method sits you down at someone's table: it sets up their table,
# tells Python which level to play, and starts the camera moving down to the table.
# The hands stay hidden until the camera is down, so you never see where the arms end.
func sit_down(who: String) -> void:
	var info: Dictionary = OPPONENTS[who]
	set_opponent(who)
	send_key("seat %d" % info["level"])
	screens.show_sitting(info["name"] + "  ·  " + screens.LEVEL_NAMES[info["level"]])
	mode = "sitting"
	sit_time = 0.0


# This method pauses the game. Python stops the game too, so nothing moves.
func pause() -> void:
	if mode != "playing":
		return
	mode = "paused"
	send_key("pause")
	screens.show_pause()


# This method closes the pause menu and carries on with the game.
func resume() -> void:
	mode = "playing"
	send_key("resume")
	screens.hide_all()


# This method gets up from the table and goes back to picking a seat.
func leave_table() -> void:
	send_key("pause")
	mode = "menu"
	hud.visible = false
	set_hands_visible(false)
	for ring in attack_rings:
		ring.visible = false
	screens.show_seats()


# This method closes the game, and tells Python to stop too.
func quit_game() -> void:
	send_key("q")
	get_tree().quit()


# This method places the camera. Over the menus it floats high above the table
# and turns slowly. While you sit down it lowers to where you play from,
# then the hands slide in, then the game starts.
func move_camera(delta: float) -> void:
	menu_spin += delta * 0.04
	var high_spot := Vector3(0, TABLE_TOP + 1.6, -0.08)
	var high_up := Vector3.FORWARD.rotated(Vector3.UP, menu_spin)
	var low_spot := Vector3(0, TABLE_TOP + 0.85, 0.1)
	var amount := 1.0
	if mode == "menu":
		amount = 0.0
	elif mode == "sitting":
		sit_time += delta
		amount = smoothstep(0.0, 1.0, sit_time / SIT_TIME)
		if sit_time >= SIT_TIME:
			set_hands_visible(true)
		if sit_time >= SIT_TIME + ARRIVE_TIME:
			mode = "playing"
			screens.hide_all()
			hud.visible = true
	camera.position = high_spot.lerp(low_spot, amount)
	var look := Vector3(0, TABLE_TOP, -0.08).lerp(Vector3(0, TABLE_TOP, -0.1), amount)
	camera.look_at(look, high_up.slerp(Vector3.UP, amount).normalized())


# This method gives how far back the arms are while they slide in at the start.
# They start past the edges of the screen and ease in to where they rest.
func arrive_offset() -> float:
	if mode != "sitting":
		return 0.0
	var progress: float = (sit_time - SIT_TIME) / ARRIVE_TIME
	return ARRIVE_DISTANCE * (1.0 - smoothstep(0.0, 1.0, progress))


# This method shows one finger up on every hand, like the start of a game.
func show_starting_hands() -> void:
	for i in 2:
		you.show_number(YOUR_SIDES[i], 1)
		computer.show_number(COMPUTER_SIDES[i], 1)


# This method shows or hides all four hands.
func set_hands_visible(shown: bool) -> void:
	you.visible = shown
	computer.visible = shown


# ----------------------------------------------------------------------
# Every frame
# ----------------------------------------------------------------------

# This method runs every frame: it reads the game from Python, moves the camera
# and the hands, and updates everything on screen.
func _process(delta: float) -> void:
	if not measured:
		measure_hands()
		dress_up()

	read_messages()
	move_camera(delta)
	move_arms(delta)
	if mode != "playing" and mode != "paused":
		return

	var now := Time.get_ticks_msec() / 1000.0
	if state.is_empty() or now - last_message_time > 2.0:
		hud.show_waiting()
		for ring in attack_rings:
			ring.visible = false
		return

	show_hands()
	show_rings()
	hud.show_game(state, OPPONENTS[opponent]["name"])
	remember_win()
	play_last_move()


# This method reads everything Python has sent and keeps the newest game.
func read_messages() -> void:
	while listener.get_available_packet_count() > 0:
		var text := listener.get_packet().get_string_from_utf8()
		var data = JSON.parse_string(text)
		if data is Dictionary:
			state = data
			last_message_time = Time.get_ticks_msec() / 1000.0


# This method remembers that you beat someone, so their seat gets a check mark.
func remember_win() -> void:
	if state["over"] == "player" and not state.get("paused", false):
		screens.mark_beaten(opponent)


# ----------------------------------------------------------------------
# Moving the hands
# ----------------------------------------------------------------------

# This method puts every arm where it should be, plus how far it has moved.
# arrive pushes the arms back past the edges of the screen, for sitting down.
func place_arms(arrive_amount := 0.0) -> void:
	var arrive := Vector3(0, 0, arrive_amount)
	for i in 2:
		place_above_table(you, YOUR_SIDES[i], YOUR_SHOULDERS[i] + your_goal_shown[i] + arrive, YOUR_REACH[i])
		place_above_table(computer, COMPUTER_SIDES[i], COMPUTER_SHOULDERS[i] + computer_offset[i] - arrive, COMPUTER_REACH[i])


# This method puts one arm in place, then lifts it if any finger would go into the table.
# shoulder is in world space.
func place_above_table(person: Node3D, side: String, shoulder: Vector3, reach: Vector3) -> void:
	var size: float = person.scale.x
	person.place_arm(side, shoulder / size, reach, PALM_DOWN)
	var dip: float = TABLE_TOP + TABLE_CLEARANCE - person.lowest_point(side)
	if dip > 0.0:
		person.place_arm(side, (shoulder + Vector3(0, dip, 0)) / size, reach, PALM_DOWN)


# This method finds where each hand rests, once the arms are posed,
# so we know how far your hand has to move to reach the computer's.
func measure_hands() -> void:
	your_home.clear()
	computer_home.clear()
	for i in 2:
		your_home.append(you.hand_point(YOUR_SIDES[i]))
		computer_home.append(computer.hand_point(COMPUTER_SIDES[i]))
	attack_depth = computer_home[0].z - your_home[0].z + TOUCH_GAP
	for i in 2:
		attack_rings[i].position = Vector3(computer_home[i].x, TABLE_TOP + 0.004, computer_home[i].z + TOUCH_GAP * 0.5)
	measured = true


# This method slides the arms toward where they should be,
# adds the taps, hops and splits, and keeps hands from going through each other.
func move_arms(delta: float) -> void:
	var step: float = min(1.0, ARM_SPEED * delta)

	for i in 2:
		your_hop[i] = tick(your_hop[i], delta, HOP_TIME)
		computer_hop[i] = tick(computer_hop[i], delta, HOP_TIME)
	your_split = tick(your_split, delta, SPLIT_TIME)
	computer_split = tick(computer_split, delta, SPLIT_TIME)

	for i in 2:
		var lean: float = 1.0 if i == 0 else -1.0

		# Your hand follows your real hand
		your_offset[i] = your_offset[i].lerp(your_goal[i], step)
		var yours: Vector3 = your_offset[i]
		yours.y += hop_lift(your_hop[i])
		yours.x += lean * SPLIT_LEAN * wave(your_split, SPLIT_TIME)

		# The computer's hand rests, or reaches over to tap one of yours
		var theirs: Vector3 = computer_tap(i, delta)
		theirs.y += hop_lift(computer_hop[i])
		theirs.x += lean * SPLIT_LEAN * wave(computer_split, SPLIT_TIME)
		computer_offset[i] = theirs
		your_goal_shown[i] = yours

	keep_apart()
	place_arms(arrive_offset())


# This method moves a timer forward. -1 means it is not running.
func tick(time: float, delta: float, length: float) -> float:
	if time < 0.0:
		return -1.0
	time += delta
	return -1.0 if time >= length else time


# This method goes from 0 up to 1 and back to 0 over the length of a move.
func wave(time: float, length: float) -> float:
	if time < 0.0:
		return 0.0
	return sin(PI * time / length)


# This method gives how high a hand is during a hop.
func hop_lift(time: float) -> float:
	return HOP_HEIGHT * wave(time, HOP_TIME)


# This method moves the computer's hand during a tap: it lifts, reaches over
# until the fingertips touch, then goes back home.
func computer_tap(i: int, delta: float) -> Vector3:
	if tap_time[i] < 0.0:
		return Vector3.ZERO
	tap_time[i] += delta
	var progress: float = tap_time[i] / TAP_TIME
	if progress >= 1.0:
		tap_time[i] = -1.0
		return Vector3.ZERO

	var target: int = tap_target[i]
	var your_hand: Vector3 = your_home[target] + your_goal_shown[target]
	var reach: Vector3 = your_hand - computer_home[i]
	reach.y = 0.0
	var distance := reach.length()
	var go: Vector3 = reach.normalized() * max(0.0, distance - TOUCH_GAP)

	# Out in the first half, back in the second half, with a little lift on the way
	var out: float = sin(PI * progress)
	var move: Vector3 = go * out
	move.y = 0.035 * sin(PI * min(1.0, progress * 2.0)) * (1.0 - progress)

	return move


# This method stops a hand from going through another hand.
# If your hand gets too close to one of the computer's, your hand stops at the touch point.
func keep_apart() -> void:
	for i in 2:
		var mine: Vector3 = your_home[i] + your_goal_shown[i]
		for j in 2:
			var theirs: Vector3 = computer_home[j] + computer_offset[j]
			var apart := mine - theirs
			apart.y = 0.0
			var distance := apart.length()
			if distance < TOUCH_GAP and distance > 0.0001:
				mine += apart.normalized() * (TOUCH_GAP - distance)
		your_goal_shown[i] = mine - your_home[i]


# This method turns where your real hand is in the camera picture
# into how far your 3D hand moves on the table.
# Your home spots and the attack circles line up with the same spots in sticks_camera.py.
func camera_to_table(i: int, x: float, y: float) -> Vector3:
	var home: Array = state["your_spots"]
	var target: Array = state["computer_spots"]
	var spread: float = your_home[1].x - your_home[0].x
	var across: float = (x - home[i][0]) / (home[1][0] - home[0][0]) * spread
	var forward: float = (y - home[i][1]) / (target[i][1] - home[i][1])
	forward = clamp(forward, -0.3, 1.1)
	return Vector3(across, 0, forward * attack_depth)


# This method moves your hands to follow your real hands and shows the game numbers.
func show_hands() -> void:
	var yours: Array = state["you"]
	var theirs: Array = state["computer"]
	var tracked: Array = state["hands"]

	for i in 2:
		you.show_number(YOUR_SIDES[i], int(yours[i]))
		computer.show_number(COMPUTER_SIDES[i], int(theirs[i]))
		var seen: Dictionary = tracked[i]
		if seen["seen"]:
			your_goal[i] = camera_to_table(i, seen["x"], seen["y"])
		else:
			your_goal[i] = Vector3.ZERO


# This method lights up the attack circles, and fills them as you hold your hand there.
func show_rings() -> void:
	var your_turn: bool = mode == "playing" and state["turn"] == "player" and state["over"] == null and not state["split_mode"]
	var held: Array = state["held"]
	for i in 2:
		var ring: MeshInstance3D = attack_rings[i]
		ring.visible = your_turn and int(state["computer"][i]) > 0
		var glow: StandardMaterial3D = ring.material_override
		var amount: float = held[i]
		if state["armed"]:
			glow.albedo_color = Color(1, 1, 1, 0.45).lerp(MATCH_COLOUR, amount)
		else:
			glow.albedo_color = Color(0.5, 0.5, 0.5, 0.3)
		ring.scale = Vector3.ONE * (1.0 + amount * 0.25)


# This method plays the last move: the computer's tap, a split,
# and a little hop on every hand whose number changed.
func play_last_move() -> void:
	var numbers: Array = [int(state["you"][0]), int(state["you"][1]), int(state["computer"][0]), int(state["computer"][1])]
	if last_numbers.size() == 4:
		for i in 2:
			if numbers[i] != last_numbers[i]:
				your_hop[i] = 0.0
			if numbers[i + 2] != last_numbers[i + 2]:
				computer_hop[i] = 0.0
	last_numbers = numbers

	var move = state["last_move"]
	if move == null or int(state["move_number"]) == last_move_number:
		return
	last_move_number = int(state["move_number"])

	if move["type"] == "split":
		if move["who"] == "ai":
			computer_split = 0.0
		else:
			your_split = 0.0
		return

	var source := int(move["source"])
	var target := int(move["target"])
	if move["who"] == "ai":
		tap_target[source] = target
		tap_time[source] = 0.0


# ----------------------------------------------------------------------
# Keys and messages to Python
# ----------------------------------------------------------------------

# This method handles keys: Esc pauses or goes back, and the game keys go to Python.
func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	if event.keycode == KEY_ESCAPE:
		if mode == "playing":
			pause()
		elif mode == "paused":
			screens.go_back()
		elif mode == "menu":
			screens.go_back()
		return
	if mode != "playing":
		return
	var key := OS.get_keycode_string(event.keycode).to_lower()
	if key in ["s", "n", "1", "2", "3", "4"]:
		send_key(key)


# This method tells Python to stop too when the window is closed.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		send_key("q")


# This method sends a key press or a menu choice to Python.
func send_key(key: String) -> void:
	sender.put_packet(key.to_utf8_buffer())
