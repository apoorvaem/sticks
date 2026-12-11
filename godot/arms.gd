extends Node3D
# Represents one person's two arms (from the "Hands model rigged" model).
# It lays each arm on the table where we want it and bends the fingers to show a number.

# Bone names in the model. Each arm has an upper arm, a forearm and a hand.
# Fingers are listed index, middle, ring, pinky (the thumb stays tucked in Sticks).
const SIDES := {
	"A": {
		"arm": "Bone_02",
		"hand": "Bone.002_025",
		"fingers": ["Bone.012_035", "Bone.009_032", "Bone.006_029", "Bone.003_026"],
		"thumb": "Bone.015_038",
	},
	"B": {
		"arm": "Bone1_05",
		"hand": "Bone.0021_08",
		"fingers": ["Bone.0121_018", "Bone.0091_015", "Bone.0061_012", "Bone.0031_09"],
		"thumb": "Bone.0151_021",
	},
}

# How far each finger joint bends in a fist (base, middle, tip), in degrees
const CURL_ANGLES := [75.0, 95.0, 65.0]
const THUMB_ANGLES := [10.0, 20.0, 20.0]
const BEND_SPEED := 9.0
# About half a finger's thickness, so fingers are kept off the table by their skin, not their bones
const FINGER_THICKNESS := 0.009

var skeleton: Skeleton3D
var bind := {}            # bone -> its transform in the model's base pose
var finger_chains := {}   # side -> 4 lists of bones
var thumb_chain := {}     # side -> list of bones
var arm_bones := {}       # side -> [upper arm bone, hand bone]
var placement := {}       # side -> where the arm goes
var bend := {"A": [0.0, 0.0, 0.0, 0.0], "B": [0.0, 0.0, 0.0, 0.0]}
var bend_goal := {"A": [0.0, 0.0, 0.0, 0.0], "B": [0.0, 0.0, 0.0, 0.0]}
var palm_normal := {}     # side -> which way the palm faces in the base pose


# This method loads the model and reads its base pose.
func setup(model_scene: PackedScene) -> void:
	var model: Node3D = model_scene.instantiate()
	add_child(model)
	skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	var mesh: MeshInstance3D = model.find_children("*", "MeshInstance3D", true, false)[0]

	for i in mesh.skin.get_bind_count():
		var bone := mesh.skin.get_bind_bone(i)
		if bone < 0:
			bone = skeleton.find_bone(mesh.skin.get_bind_name(i))
		bind[bone] = mesh.skin.get_bind_pose(i).affine_inverse()

	for side in SIDES:
		var info: Dictionary = SIDES[side]
		arm_bones[side] = [skeleton.find_bone(info["arm"]), skeleton.find_bone(info["hand"])]
		finger_chains[side] = []
		for name in info["fingers"]:
			finger_chains[side].append(chain_from(skeleton.find_bone(name)))
		thumb_chain[side] = chain_from(skeleton.find_bone(info["thumb"]))
		placement[side] = Transform3D.IDENTITY

		# The palm faces away from the back of the hand: across the knuckles, then
		# pick the side the thumb leans toward
		var along := arm_direction(side)
		var index_knuckle: Vector3 = bind[finger_chains[side][0][0]].origin
		var pinky_knuckle: Vector3 = bind[finger_chains[side][3][0]].origin
		var normal := (index_knuckle - pinky_knuckle).cross(along).normalized()
		var thumb_lean: Vector3 = bind[thumb_chain[side][0]].basis.y
		if normal.dot(thumb_lean) < 0.0:
			normal = -normal
		palm_normal[side] = normal


# This method lists a finger's three bones, from the knuckle to the tip.
func chain_from(first: int) -> Array:
	var chain := [first]
	while chain.size() < 3:
		var children := skeleton.get_bone_children(chain[-1])
		if children.is_empty():
			break
		chain.append(children[0])
	return chain


# This method gives the direction the arm points in the base pose (shoulder to hand).
func arm_direction(side: String) -> Vector3:
	var shoulder: Vector3 = bind[arm_bones[side][0]].origin
	var hand: Vector3 = bind[arm_bones[side][1]].origin
	return (hand - shoulder).normalized()


# This method puts an arm on the table.
# shoulder = where the shoulder is, reach = the direction the arm points,
# palm = which way the palm faces. All in this node's space.
func place_arm(side: String, shoulder: Vector3, reach: Vector3, palm: Vector3) -> void:
	var to_skeleton := skeleton_space()
	var a_from := arm_direction(side)
	var n_from: Vector3 = palm_normal[side]
	var a_to := to_skeleton.basis * reach.normalized()
	var n_to := to_skeleton.basis * palm.normalized()
	n_to = (n_to - a_to * n_to.dot(a_to)).normalized()
	var turn := Basis(a_to.cross(n_to), a_to, n_to) * Basis(a_from.cross(n_from), a_from, n_from).inverse()
	var start: Vector3 = bind[arm_bones[side][0]].origin
	placement[side] = Transform3D(turn, to_skeleton * shoulder - turn * start)


# This method gives the change from this node's space into the skeleton's space.
func skeleton_space() -> Transform3D:
	return (global_transform.affine_inverse() * skeleton.global_transform).affine_inverse()


# This method shows a number on one hand. The first fingers go up, the rest curl.
func show_number(side: String, number: int) -> void:
	for f in 4:
		bend_goal[side][f] = 0.0 if f < number else 1.0


# This method moves every finger straight to where it should be, with no animation.
func settle_fingers() -> void:
	for side in SIDES:
		for f in 4:
			bend[side][f] = bend_goal[side][f]


# This method works out every bone's position and hands it to the skeleton.
func pose_bones() -> void:
	var wanted := {}
	for i in skeleton.get_bone_count():
		if not bind.has(i):
			continue
		var parent := skeleton.get_bone_parent(i)
		var side := side_of_root(i)
		if side != "":
			wanted[i] = placement[side] * bind[i]
		elif parent >= 0 and wanted.has(parent) and bind.has(parent):
			var local: Transform3D = bind[parent].affine_inverse() * bind[i]
			local.basis = local.basis * curl_for(i, local)
			wanted[i] = wanted[parent] * local
		else:
			wanted[i] = bind[i]

	for i in wanted:
		var parent := skeleton.get_bone_parent(i)
		var local: Transform3D = wanted[i] if parent < 0 or not wanted.has(parent) else wanted[parent].affine_inverse() * wanted[i]
		skeleton.set_bone_pose_position(i, local.origin)
		skeleton.set_bone_pose_rotation(i, local.basis.get_rotation_quaternion())
		skeleton.set_bone_pose_scale(i, local.basis.get_scale())


# This method tells whether a bone is the start of an arm or a hand (it moves with placement).
func side_of_root(bone: int) -> String:
	for side in SIDES:
		if bone in arm_bones[side]:
			return side
	return ""


# This method gives the extra bend for a finger or thumb bone.
func curl_for(bone: int, _local: Transform3D) -> Basis:
	for side in SIDES:
		for f in 4:
			var chain: Array = finger_chains[side][f]
			var joint := chain.find(bone)
			if joint != -1:
				return bend_basis(side, bone, deg_to_rad(CURL_ANGLES[joint]) * bend[side][f])
		var t: int = thumb_chain[side].find(bone)
		if t != -1:
			return bend_basis(side, bone, deg_to_rad(THUMB_ANGLES[t]))
	return Basis.IDENTITY


# This method makes a bend toward the palm, around the bone's own knuckle axis.
func bend_basis(side: String, bone: int, angle: float) -> Basis:
	var b: Basis = bind[bone].basis.orthonormalized()
	var along := b.y
	var axis := along.cross(palm_normal[side]).normalized()
	var local_axis := (b.inverse() * axis).normalized()
	return Basis(local_axis, angle)


# This method eases each finger toward being up or curled, then poses the bones.
func _process(delta: float) -> void:
	if skeleton == null:
		return
	for side in SIDES:
		for f in 4:
			bend[side][f] = lerp(bend[side][f], bend_goal[side][f], min(1.0, BEND_SPEED * delta))
	pose_bones()


# This method gives the height of the lowest bit of finger or thumb on one hand, in world space.
# Each finger is treated as a tube around its bones, with the tip a bit past the last joint.
func lowest_point(side: String) -> float:
	pose_bones()
	var thickness := FINGER_THICKNESS * global_transform.basis.get_scale().x
	var lowest := INF
	var chains: Array = finger_chains[side].duplicate()
	chains.append(thumb_chain[side])
	for chain in chains:
		var points := []
		for bone in chain:
			points.append(skeleton.global_transform * skeleton.get_bone_global_pose(bone).origin)
		# The fingertip goes on past the last joint about as far as the last bone is long
		if points.size() >= 2:
			points.append(points[-1] + (points[-1] - points[-2]) * 0.9)
		for point in points:
			lowest = min(lowest, point.y - thickness)
	return lowest


# This method gives where a hand is on the table (its middle knuckle), in world space.
func hand_point(side: String) -> Vector3:
	pose_bones()
	var knuckle: int = finger_chains[side][1][0]
	return skeleton.global_transform * skeleton.get_bone_global_pose(knuckle).origin
