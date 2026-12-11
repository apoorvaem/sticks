extends RefCounted
# Represents the ring and the watch some people wear.
# Each one is fitted to the hand once the arms are posed, then stuck to a bone
# so it moves with the hand.

const RING_MODEL := "res://props/silver_ring.glb"
const WATCH_MODEL := "res://props/watch_womens_darci_rose_gold.glb"

# How the ring model fits the finger: the centre of its hole, how big the hole is,
# and how far along the finger it sits (0 = knuckle, 1 = first joint)
const RING_CENTRE := Vector3(0.0, -2.8, 0.0)
const RING_HOLE := 1.92
const RING_ALONG := 0.5
# The finger measure runs a little wide, so this keeps the band snug
const RING_SNUG := 0.93
# The mesh in the ring model that is the big purple stone
const RING_STONE := "dobj_Material_0"

# How the watch model fits the wrist: the centre of its band, its size,
# how far up the arm it sits, and how far it sits off the skin
const WATCH_CENTRE := Vector3(-0.98, -102.7, -1.56)
const WATCH_SCALE := 0.00104
const WATCH_UP_ARM := 0.008
const WATCH_LIFT := -0.004


# This method puts the silver ring on the pointer finger of one hand,
# between the knuckle and the first joint, with the stone facing up.
# It gives back the holder, so the ring can be taken off later.
static func put_on_ring(person: Node3D, side: String) -> Node3D:
	var ring: Node3D = load(RING_MODEL).instantiate()
	make_silver(ring)
	var pointer: Array = person.finger_chains[side][0]
	var knuckle: Vector3 = bone_world(person, pointer[0]).origin
	var joint: Vector3 = bone_world(person, pointer[1]).origin
	var along := (joint - knuckle).normalized()

	# The stone faces straight up, square to the finger
	var up := (Vector3.UP - along * Vector3.UP.dot(along)).normalized()
	var finger: Array = measure_finger(person, pointer[0], knuckle, joint)
	var size: float = finger[1] * RING_SNUG / RING_HOLE
	var spot: Vector3 = finger[0] + along * (RING_ALONG - 0.5) * knuckle.distance_to(joint)

	# The ring model's hole goes along its Z axis, and its stone points along +Y
	var turn := Basis(up.cross(along), up, along).scaled(Vector3.ONE * size)
	var place := Transform3D(turn, spot) * Transform3D(Basis(), -RING_CENTRE)
	return stick_to_bone(person, pointer[0], ring, place)


# This method makes the ring's band and little side stones shiny silver,
# so only the big middle stone stays purple.
static func make_silver(ring: Node3D) -> void:
	var silver := StandardMaterial3D.new()
	silver.albedo_color = Color(0.93, 0.93, 0.95)
	silver.metallic = 1.0
	silver.roughness = 0.18
	for mesh in ring.find_children("*", "MeshInstance3D", true, false):
		if mesh.name == RING_STONE:
			continue
		for i in mesh.mesh.get_surface_count():
			mesh.set_surface_override_material(i, silver)


# This method puts the rose gold watch on one wrist, face up on the back of the wrist.
# It gives back the holder, so the watch can be taken off later.
static func put_on_watch(person: Node3D, side: String) -> Node3D:
	var watch: Node3D = load(WATCH_MODEL).instantiate()
	var hand: int = person.arm_bones[side][1]
	var wrist: Vector3 = bone_world(person, hand).origin

	# The hand lies flat, so the arm points the same way as the hand, toward the middle knuckle
	var knuckle: Vector3 = bone_world(person, person.finger_chains[side][1][0]).origin
	var along := (knuckle - wrist).normalized()
	var up := across_hand(person, side).cross(along).normalized()
	if up.y < 0.0:
		up = -up
	var spot := wrist - along * WATCH_UP_ARM + up * WATCH_LIFT

	# The watch model's band goes around its X axis, and its face points along +Z
	var turn := Basis(along, up.cross(along), up).scaled(Vector3.ONE * WATCH_SCALE * person.scale.x)
	var place := Transform3D(turn, spot) * Transform3D(Basis(), -WATCH_CENTRE)
	return stick_to_bone(person, hand, watch, place)


# This method finds the middle and the thickness of a finger, between two joints.
# It looks at the skin that follows the finger bone, after the hand is posed,
# and gives back [middle point, radius].
static func measure_finger(person: Node3D, bone: int, start: Vector3, end: Vector3) -> Array:
	var along := (end - start).normalized()
	var length := start.distance_to(end)
	var skeleton: Skeleton3D = person.skeleton
	var mesh: MeshInstance3D = person.find_children("*", "MeshInstance3D", true, false)[0]

	# Where each bone of the skin is right now
	var bone_places := {}
	for i in mesh.skin.get_bind_count():
		bone_places[i] = skeleton.global_transform * skeleton.get_bone_global_pose(skin_bone(person, mesh, i)) * mesh.skin.get_bind_pose(i)

	# The skin points that mostly follow this finger bone, in the middle part of the finger
	var points := []
	for surface in mesh.mesh.get_surface_count():
		var arrays := mesh.mesh.surface_get_arrays(surface)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var ids: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
		var per_vert: int = ids.size() / verts.size()
		for v in verts.size():
			var strongest := 0
			for k in per_vert:
				if weights[v * per_vert + k] > weights[v * per_vert + strongest]:
					strongest = k
			if skin_bone(person, mesh, ids[v * per_vert + strongest]) != bone:
				continue
			var point := Vector3.ZERO
			for k in per_vert:
				var weight: float = weights[v * per_vert + k]
				if weight > 0.0:
					point += (bone_places[ids[v * per_vert + k]] * verts[v]) * weight
			var how_far := (point - start).dot(along) / length
			if how_far > 0.2 and how_far < 0.8:
				points.append(point)

	# Look at the skin from the end of the finger, measure how wide and how tall
	# it is (skipping the odd stray bit), and take the middle of that
	var sideways := Vector3.UP.cross(along).normalized()
	var up := along.cross(sideways).normalized()
	var xs := []
	var ys := []
	for point in points:
		xs.append((point - start).dot(sideways))
		ys.append((point - start).dot(up))
	xs.sort()
	ys.sort()
	var skip: int = points.size() / 20
	var x_low: float = xs[skip]
	var x_high: float = xs[-1 - skip]
	var y_low: float = ys[skip]
	var y_high: float = ys[-1 - skip]
	var middle := start + along * length / 2.0 + sideways * (x_low + x_high) / 2.0 + up * (y_low + y_high) / 2.0
	var radius: float = max(x_high - x_low, y_high - y_low) / 2.0
	return [middle, radius]


# This method gives which skeleton bone one of the skin's bones is.
static func skin_bone(person: Node3D, mesh: MeshInstance3D, bind: int) -> int:
	var bone := mesh.skin.get_bind_bone(bind)
	if bone < 0:
		bone = person.skeleton.find_bone(mesh.skin.get_bind_name(bind))
	return bone


# This method gives where a bone is, and its whole transform, in world space.
static func bone_world(person: Node3D, bone: int) -> Transform3D:
	var skeleton: Skeleton3D = person.skeleton
	return skeleton.global_transform * skeleton.get_bone_global_pose(bone)


# This method gives the direction across a hand, from the pinky knuckle to the index knuckle.
static func across_hand(person: Node3D, side: String) -> Vector3:
	var index: Vector3 = bone_world(person, person.finger_chains[side][0][0]).origin
	var pinky: Vector3 = bone_world(person, person.finger_chains[side][3][0]).origin
	return (index - pinky).normalized()


# This method sticks a model onto a bone so it moves with it.
# place is where the model should be right now, in world space.
static func stick_to_bone(person: Node3D, bone: int, model: Node3D, place: Transform3D) -> Node3D:
	var holder := BoneAttachment3D.new()
	holder.bone_idx = bone
	person.skeleton.add_child(holder)
	holder.add_child(model)
	model.transform = bone_world(person, bone).affine_inverse() * place
	return holder
