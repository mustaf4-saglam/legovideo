"""Reusable, composable motion clips for rigid LDraw characters."""

import math

from .animation_controller import _check_frame, animate_transform, set_interpolation
from .character_rig import get_character
from .scene_manager import vector3

MOTIONS = ("walk", "run", "jump", "wave", "nod", "look", "idle")


def _pose(motion, t, cycles, strength):
    """Return rotations in rest-space XYZ degrees, foot pitch and lift in LDU."""
    phase = math.tau * t * cycles
    swing = math.sin(phase)
    pulse = (1.0 - math.cos(phase)) / 2
    pose = {}
    leg = lift = 0.0
    if motion in {"walk", "run"}:
        running = motion == "run"
        leg = (42 if running else 24) * strength * swing
        arm = (48 if running else 25) * strength * swing
        pose = {
            "Leg.R": (leg, 0, 0), "Leg.L": (-leg, 0, 0),
            "Arm.R": (-arm, 0, 0), "Arm.L": (arm, 0, 0),
            "Torso": (0, 0, leg * 0.14), "Head": (0, 0, -leg * 0.1),
        }
        if running:
            lift = 6 * strength * swing**2
    elif motion == "jump":
        u = (t * cycles) % 1
        lift = 4 * u * (1 - u) * 32 * strength
        leg = 16 * strength * pulse
        pose = {
            "Leg.R": (leg, 0, 0), "Leg.L": (-leg, 0, 0),
            "Arm.R": (-124 * strength * pulse, -14 * pulse, 0),
            "Arm.L": (-124 * strength * pulse, 14 * pulse, 0),
        }
    elif motion == "wave":
        raised = min(1, t * 4, (1 - t) * 4)
        raised = raised * raised * (3 - 2 * raised) * strength
        wave = math.sin(math.tau * cycles * min(1, max(0, (t - 0.25) * 2)))
        pose = {
            "Arm.R": ((-136 + 5 * wave) * raised, (-29 + 12 * wave) * raised, 0),
            "Hand.R": (0, 0, (11 + 12 * wave) * raised),
        }
    elif motion == "nod":
        pose["Head"] = (11 * pulse * strength, 0, 0)
    elif motion == "look":
        pose["Head"] = (0, 0, 35 * swing * strength)
    elif motion == "idle":
        pose = {"Torso": (0, 0, 3 * swing * strength), "Head": (2 * pulse * strength, 0, 0)}
    return pose, math.radians(leg), lift


def _key_poses(rig, poses):
    from mathutils import Euler, Quaternion, Vector

    changed = {}
    for frame, rotations in poses:
        for name, degrees in rotations.items():
            bone = rig.pose.bones[name]
            rest = bone.bone.matrix_local.to_quaternion()
            radians = tuple(math.radians(angle) for angle in degrees)
            if name.startswith("Hand."):
                # The hand's local Y axis follows its wrist pin.
                rotation = Quaternion((0, 1, 0), radians[2])
            else:
                rotation = Euler(radians, "XYZ").to_quaternion()
                if name.startswith("Arm."):
                    # Match the inclined shoulder sockets of the LDraw torso.
                    slope = -0.17 if name == "Arm.R" else 0.17
                    hinge = Vector((0.985, 0, slope)).normalized()
                    rotation = Quaternion((0, 1, 0), radians[1]) @ Quaternion(hinge, radians[0])
                rotation = rest.inverted() @ rotation @ rest
            bone.rotation_quaternion = rotation
            if not bone.keyframe_insert("rotation_quaternion", frame=frame, group=name):
                raise RuntimeError(f"Could not key {name} on frame {frame}.")
            changed.setdefault(bone.path_from_id("rotation_quaternion"), set()).add(frame)
    set_interpolation(rig, changed, "LINEAR")


def play_motion(
    character_name: str, motion: str, *, start_frame: int, end_frame: int,
    cycles: int = 1, strength: float = 1.0, distance: float | None = None,
) -> None:
    """Bake a clip to editable pose keys; distance is forward travel in scene units."""
    import bpy

    rig = get_character(character_name)
    if motion not in MOTIONS:
        raise ValueError(f"Unknown motion '{motion}'; choose from {', '.join(MOTIONS)}.")
    _check_frame(start_frame)
    _check_frame(end_frame)
    if type(cycles) is not int or cycles < 1 or end_frame - start_frame < cycles * (8 if motion == "wave" else 4):
        raise ValueError("Supply positive cycles and enough frames for each motion cycle.")
    if not 0 < strength <= 1:
        raise ValueError("Motion strength must be in (0, 1].")
    unit = rig["ldraw_unit"]
    if distance is not None:
        if motion not in {"walk", "run"} or not math.isfinite(distance):
            raise ValueError("Only walk and run accept a finite distance.")
    elif motion in {"walk", "run"}:
        angle = math.radians((42 if motion == "run" else 24) * strength)
        distance = cycles * 4 * 28 * unit * math.sin(angle)
    else:
        distance = 0.0

    scene = bpy.context.scene
    original, subframe = scene.frame_current, scene.frame_subframe
    try:
        scene.frame_set(start_frame)
        origin = rig.location.copy()
        yaw = rig.rotation_euler.z
        poses, travel = [], []
        for frame in range(start_frame, end_frame + 1):
            t = (frame - start_frame) / (end_frame - start_frame)
            pose, pitch, lift = _pose(motion, t, cycles, strength)
            poses.append((frame, pose))
            if motion in {"walk", "run", "jump"}:
                # The forward edge of the lower shoe is 11.25 LDU ahead of
                # the 28 LDU axle. Compensate its arc before adding flight.
                dz = 11.25 * abs(math.sin(pitch)) - 28 * (1 - math.cos(pitch))
                position = (
                    origin.x + math.sin(yaw) * distance * t,
                    origin.y - math.cos(yaw) * distance * t,
                    origin.z + (dz + lift) * unit * rig.scale.z,
                )
                travel.append({"frame": frame, "location": vector3(position, "Motion position")})
        for name in poses[0][1]:
            bone = rig.pose.bones.get(name)
            if not bone or bone.rotation_mode != "QUATERNION":
                raise ValueError(f"Missing or incompatible pose bone: {name}.")
        _key_poses(rig, poses)
        if travel:
            animate_transform(rig.name, travel, interpolation="LINEAR")
    finally:
        scene.frame_set(original, subframe=subframe)
