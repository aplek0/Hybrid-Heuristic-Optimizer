from __future__ import annotations

from model import Instance


class InstanceValidationError(ValueError):
    pass


def validate_instance(instance: Instance) -> list[str]:
    issues: list[str] = []

    if instance.yard.width <= 0 or instance.yard.height <= 0:
        issues.append("Yard width and height must be greater than zero.")

    seen: set[str] = set()
    for block in instance.blocks:
        if not block.block_id:
            issues.append("Every block must have an ID.")
        if block.block_id in seen:
            issues.append(f"Duplicate block ID: {block.block_id}")
        seen.add(block.block_id)

        if block.width <= 0 or block.height <= 0:
            issues.append(f"{block.block_id}: width and height must be greater than zero.")
        if block.end <= block.start:
            issues.append(f"{block.block_id}: end time must be greater than start time.")

        fits_without_rotation = block.width <= instance.yard.width and block.height <= instance.yard.height
        fits_with_rotation = block.rotatable and block.height <= instance.yard.width and block.width <= instance.yard.height
        if not fits_without_rotation and not fits_with_rotation:
            issues.append(f"{block.block_id}: block cannot fit inside the yard in any allowed orientation.")

    if not instance.blocks:
        issues.append("Instance must contain at least one block.")

    return issues


def validate_or_raise(instance: Instance) -> None:
    issues = validate_instance(instance)
    if issues:
        raise InstanceValidationError("\n".join(issues))
