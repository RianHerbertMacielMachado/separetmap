"""Geração de manifestos FiveM para recursos organizados."""

from __future__ import annotations

from core.scanner import MapResource


def generate_fxmanifest(resource: MapResource) -> str:
    """Gera o conteúdo do ``fxmanifest.lua`` para um recurso.

    Args:
        resource: Recurso que será descrito no manifesto.

    Returns:
        str: Conteúdo textual do manifesto.
    """
    lines: list[str] = [
        "fx_version 'cerulean'",
        "game 'gta5'",
        "",
        "this_is_a_map 'yes'",
        "",
        f"description 'Recurso organizado automaticamente: {resource.name}'",
        "author 'FiveM Map Organizer'",
        "version '1.0.0'",
    ]

    if resource.meta_files:
        lines.extend(["", "files {"])
        for meta_file in resource.meta_files:
            lines.append(f"    '{meta_file.name}',")
        lines.append("}")

    if resource.script_files:
        lines.extend(["", "client_scripts {"])
        lines.append("    -- Scripts adicionais detectados automaticamente")
        for script_file in resource.script_files:
            lines.append(f"    'scripts/{script_file.name}',")
        lines.append("}")

    return "\n".join(lines) + "\n"
