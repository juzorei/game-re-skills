extends RefCounted


static func capture(target: Node3D, stable_id: String, session: String, sample: int) -> String:
    if not OS.is_debug_build():
        push_error("Use a debug build for memory monitors.")
        return ""
    if not is_instance_valid(target) or not target.is_inside_tree() or target.is_queued_for_deletion():
        push_error("Expected a live Node3D in the scene tree.")
        return ""
    if stable_id.strip_edges().is_empty() or stable_id == "@tree" or session.strip_edges().is_empty() or sample < 0:
        push_error("Supply a unique ID, a session and a nonnegative sample number.")
        return ""
    var height := target.global_position.y
    if not is_finite(height):
        push_error("Non-finite transform.")
        return ""

    var used := int(Performance.get_monitor(Performance.MEMORY_STATIC))
    var nodes := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
    var orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
    return JSON.stringify({
        "engine": "godot", "session": session, "sample": sample,
        "memory_bytes": {"static": used if used > 0 else null},
        "objects": [
            {"id": stable_id, "fields": {"world_y": height, "visible": target.is_visible_in_tree()}},
            {"id": "@tree", "fields": {"nodes": nodes, "orphans": orphans}}
        ]
    }, "", false, true)
