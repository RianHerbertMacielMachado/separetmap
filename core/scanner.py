"""Escaneamento e agrupamento inteligente de arquivos FiveM/GTA V."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re


STREAM_EXTENSIONS: set[str] = {
    ".ymap",
    ".ytyp",
    ".ybn",
    ".ydr",
    ".ydd",
    ".ytd",
    ".yft",
    ".ycd",
    ".ynv",
    ".ynd",
    ".yld",
    ".ymf",
    ".ysc",
    ".rpf",
}
META_EXTENSIONS: set[str] = {".meta", ".xml", ".json"}
IGNORED_MANIFEST_NAMES: set[str] = {"fxmanifest.lua", "__resource.lua"}
SUFFIX_PATTERN = re.compile(
    r"(?i)(?:_lod(?:[0-2])?|_hi|\+hi|_stream|_col|_shadow|_detail|_decal|_[0-2])$"
)


@dataclass(slots=True)
class MapResource:
    """Representa um recurso FiveM agrupado a partir dos arquivos escaneados.

    Attributes:
        name: Nome lógico do recurso.
        stream_files: Arquivos de stream relacionados ao recurso.
        meta_files: Arquivos de metadados do recurso.
        script_files: Scripts Lua adicionais do recurso.
        status: Situação calculada para exibição na interface.
    """

    name: str
    stream_files: list[Path]
    meta_files: list[Path]
    script_files: list[Path]
    status: str


@dataclass(slots=True)
class ScanResult:
    """Resultado completo do escaneamento.

    Attributes:
        resources: Recursos agrupados encontrados.
        unclassified_files: Arquivos sem classificação válida.
        total_files: Total de arquivos analisados.
        extensions_by_resource: Extensões encontradas por recurso.
    """

    resources: list[MapResource]
    unclassified_files: list[Path]
    total_files: int
    extensions_by_resource: dict[str, list[str]]


@dataclass(slots=True)
class _ResourceBucket:
    """Estrutura interna usada durante o agrupamento."""

    stream_files: list[Path]
    meta_files: list[Path]
    script_files: list[Path]
    extensions: set[str]


def normalize_resource_name(filename: str) -> str:
    """Normaliza o nome-base do recurso removendo sufixos conhecidos.

    A remoção ocorre somente ao final do nome e pode ser aplicada mais de uma
    vez para cobrir padrões como ``nome_lod0_hi``.

    Args:
        filename: Nome do arquivo sem extensão.

    Returns:
        str: Nome-base normalizado.
    """
    normalized = filename.strip()
    while True:
        updated = SUFFIX_PATTERN.sub("", normalized)
        if updated == normalized:
            break
        normalized = updated

    normalized = normalized.strip("_+- ")
    return normalized or filename.strip()


def iter_files(source_dir: Path, include_subfolders: bool) -> list[Path]:
    """Lista arquivos do diretório de origem.

    Args:
        source_dir: Pasta que será escaneada.
        include_subfolders: Define se subpastas serão incluídas.

    Returns:
        list[Path]: Lista de arquivos encontrados.

    Raises:
        FileNotFoundError: Se a pasta de origem não existir.
        NotADirectoryError: Se o caminho informado não for uma pasta.
    """
    if not source_dir.exists():
        raise FileNotFoundError("A pasta de origem selecionada não existe.")
    if not source_dir.is_dir():
        raise NotADirectoryError("O caminho de origem informado não é uma pasta válida.")

    if include_subfolders:
        return [path for path in source_dir.rglob("*") if path.is_file()]
    return [path for path in source_dir.iterdir() if path.is_file()]


def build_status(stream_files: list[Path], meta_files: list[Path]) -> str:
    """Calcula o status do recurso para exibição.

    Args:
        stream_files: Arquivos de stream agrupados.
        meta_files: Arquivos de metadados agrupados.

    Returns:
        str: Status amigável para a interface.
    """
    if stream_files:
        return "Pronto"
    if meta_files:
        return "Verificar"
    return "Sem stream"


def sort_resources(resources: list[MapResource]) -> list[MapResource]:
    """Ordena os recursos por prioridade e nome.

    Args:
        resources: Lista de recursos já agrupados.

    Returns:
        list[MapResource]: Lista ordenada.
    """
    status_priority = {"Pronto": 0, "Verificar": 1, "Sem stream": 2}
    return sorted(
        resources,
        key=lambda resource: (status_priority.get(resource.status, 99), resource.name.lower()),
    )


def scan_map_resources(source_dir: Path, include_subfolders: bool) -> ScanResult:
    """Escaneia e agrupa arquivos misturados em recursos FiveM.

    Args:
        source_dir: Pasta contendo os arquivos misturados.
        include_subfolders: Se verdadeiro, percorre subpastas.

    Returns:
        ScanResult: Estrutura completa com recursos e arquivos não classificados.
    """
    files = iter_files(source_dir=source_dir, include_subfolders=include_subfolders)
    buckets: defaultdict[str, _ResourceBucket] = defaultdict(
        lambda: _ResourceBucket(
            stream_files=[],
            meta_files=[],
            script_files=[],
            extensions=set(),
        )
    )
    unclassified_files: list[Path] = []

    for file_path in files:
        extension = file_path.suffix.lower()
        file_name = file_path.name.lower()
        stem = file_path.stem
        resource_name = normalize_resource_name(stem)

        if extension in STREAM_EXTENSIONS:
            bucket = buckets[resource_name]
            bucket.stream_files.append(file_path)
            bucket.extensions.add(extension)
            continue

        if extension in META_EXTENSIONS:
            bucket = buckets[resource_name]
            bucket.meta_files.append(file_path)
            bucket.extensions.add(extension)
            continue

        if extension == ".lua" and file_name not in IGNORED_MANIFEST_NAMES:
            bucket = buckets[resource_name]
            bucket.script_files.append(file_path)
            bucket.extensions.add(extension)
            continue

        unclassified_files.append(file_path)

    resources: list[MapResource] = []
    extensions_by_resource: dict[str, list[str]] = {}

    for resource_name, bucket in buckets.items():
        status = build_status(
            stream_files=bucket.stream_files,
            meta_files=bucket.meta_files,
        )
        resource = MapResource(
            name=resource_name,
            stream_files=sorted(bucket.stream_files),
            meta_files=sorted(bucket.meta_files),
            script_files=sorted(bucket.script_files),
            status=status,
        )
        resources.append(resource)
        extensions_by_resource[resource_name] = sorted(bucket.extensions)

    resources = sort_resources(resources)
    return ScanResult(
        resources=resources,
        unclassified_files=sorted(unclassified_files),
        total_files=len(files),
        extensions_by_resource=extensions_by_resource,
    )
