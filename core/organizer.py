"""Lógica de criação de estrutura, cópia/movimentação e relatórios."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import errno
from pathlib import Path
import shutil
from typing import Iterable

from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.tree import Tree

from core.manifest import generate_fxmanifest
from core.scanner import MapResource
from ui.display import console, print_runtime_log, show_error
from utils.helpers import Config


@dataclass(slots=True)
class OrganizationReport:
    """Resumo final do processamento de organização.

    Attributes:
        created_resources: Quantidade de recursos criados.
        processed_files: Quantidade de arquivos copiados ou movidos.
        skipped_files: Quantidade de arquivos ignorados.
        unclassified_files: Quantidade de arquivos enviados para não classificados.
        report_path: Caminho do relatório salvo, se existir.
        preview_text: Prévia textual do relatório.
    """

    created_resources: int
    processed_files: int
    skipped_files: int
    unclassified_files: int
    report_path: Path | None
    preview_text: str


@dataclass(slots=True)
class _OperationCounters:
    """Contadores internos de execução."""

    created_resources: int = 0
    processed_files: int = 0
    skipped_files: int = 0
    unclassified_files: int = 0


def preview_tree(
    resources: list[MapResource],
    unclassified_files: list[Path],
    destination_dir: Path,
) -> Tree:
    """Gera a árvore visual prevista para o modo preview.

    Args:
        resources: Recursos identificados no escaneamento.
        unclassified_files: Arquivos que serão enviados para não classificados.
        destination_dir: Pasta de destino selecionada.

    Returns:
        Tree: Estrutura pronta para renderização com Rich.
    """
    root = Tree(f"[bold cyan]{destination_dir}[/bold cyan]")

    for resource in resources:
        resource_branch = root.add(f"[bold]{resource.name}[/bold]  [green]({resource.status})[/green]")
        resource_branch.add("fxmanifest.lua")

        if resource.stream_files:
            stream_branch = resource_branch.add("stream/")
            for file_path in resource.stream_files:
                stream_branch.add(file_path.name)

        if resource.meta_files:
            meta_branch = resource_branch.add("meta em raiz")
            for file_path in resource.meta_files:
                meta_branch.add(file_path.name)

        if resource.script_files:
            scripts_branch = resource_branch.add("scripts/")
            for file_path in resource.script_files:
                scripts_branch.add(file_path.name)

    if unclassified_files:
        unclassified_branch = root.add("[red]_nao_classificados[/red]")
        for file_path in unclassified_files:
            unclassified_branch.add(file_path.name)

    return root


def ensure_directory(path: Path) -> None:
    """Garante a existência de uma pasta.

    Args:
        path: Diretório a ser criado.
    """
    path.mkdir(parents=True, exist_ok=True)


def resolve_duplicate_path(target_path: Path, strategy: str) -> tuple[Path | None, bool]:
    """Resolve conflitos de arquivos no destino.

    Args:
        target_path: Caminho final desejado.
        strategy: Estratégia configurada para duplicatas.

    Returns:
        tuple[Path | None, bool]: Caminho resolvido e flag indicando se o arquivo
        deve ser processado.
    """
    if not target_path.exists():
        return target_path, True

    if strategy == "Pular":
        return None, False

    if strategy == "Sobrescrever":
        if target_path.is_file():
            target_path.unlink(missing_ok=True)
        return target_path, True

    counter = 1
    while True:
        candidate = target_path.with_name(
            f"{target_path.stem}_{counter}{target_path.suffix}"
        )
        if not candidate.exists():
            return candidate, True
        counter += 1


def transfer_file(source_path: Path, target_path: Path, operation_mode: str) -> None:
    """Copia ou move um arquivo para o destino.

    Args:
        source_path: Arquivo de origem.
        target_path: Arquivo de destino.
        operation_mode: Modo de operação, ``Copiar`` ou ``Mover``.

    Raises:
        RuntimeError: Se ocorrer erro conhecido de sistema de arquivos.
    """
    try:
        if operation_mode == "Mover":
            shutil.move(str(source_path), str(target_path))
        else:
            shutil.copy2(source_path, target_path)
    except PermissionError as exc:
        raise RuntimeError(
            f"Permissão negada ao processar o arquivo: {source_path.name}."
        ) from exc
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise RuntimeError("Espaço em disco insuficiente para concluir a operação.") from exc
        if exc.errno in {errno.EBUSY, errno.ETXTBSY}:
            raise RuntimeError(
                f"O arquivo está em uso e não pode ser processado agora: {source_path.name}."
            ) from exc
        raise RuntimeError(f"Falha ao processar o arquivo: {source_path.name}.") from exc


def process_file_batch(
    files: Iterable[Path],
    destination_folder: Path,
    counters: _OperationCounters,
    config: Config,
) -> None:
    """Processa um conjunto de arquivos para uma mesma pasta de destino.

    Args:
        files: Arquivos a serem processados.
        destination_folder: Pasta de destino final.
        counters: Contadores compartilhados da execução.
        config: Configuração atual.
    """
    file_list = list(files)
    if not file_list:
        return

    ensure_directory(destination_folder)

    for file_path in file_list:
        target_path = destination_folder / file_path.name
        resolved_path, should_process = resolve_duplicate_path(
            target_path=target_path,
            strategy=config.duplicate_handling,
        )
        if not should_process or resolved_path is None:
            counters.skipped_files += 1
            print_runtime_log(
                level="WARN",
                message=f"Ignorado por duplicata: {file_path.name}",
            )
            continue

        transfer_file(
            source_path=file_path,
            target_path=resolved_path,
            operation_mode=config.operation_mode,
        )
        counters.processed_files += 1
        print_runtime_log(
            level="OK",
            message=f"Processado: {file_path.name} -> {resolved_path.parent.name}/",
        )


def write_manifest(resource: MapResource, resource_dir: Path) -> None:
    """Cria o manifesto do recurso.

    Args:
        resource: Recurso atual.
        resource_dir: Pasta base do recurso.
    """
    manifest_content = generate_fxmanifest(resource)
    manifest_path = resource_dir / "fxmanifest.lua"
    manifest_path.write_text(manifest_content, encoding="utf-8")


def save_report(destination_dir: Path, content: str) -> Path:
    """Salva o relatório final no destino.

    Args:
        destination_dir: Pasta onde o relatório será salvo.
        content: Conteúdo textual do relatório.

    Returns:
        Path: Caminho do relatório gerado.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = destination_dir / f"_relatorio_{timestamp}.txt"
    report_path.write_text(content, encoding="utf-8")
    return report_path


def build_report_text(
    resources: list[MapResource],
    counters: _OperationCounters,
    destination_dir: Path,
    config: Config,
) -> str:
    """Monta o texto do relatório final.

    Args:
        resources: Recursos processados.
        counters: Contadores consolidados.
        destination_dir: Pasta final de saída.
        config: Configuração utilizada na execução.

    Returns:
        str: Relatório formatado.
    """
    lines: list[str] = [
        "FiveM Map Organizer - Relatório de Execução",
        "=" * 52,
        f"Modo de operação: {config.operation_mode}",
        f"Tratamento de duplicatas: {config.duplicate_handling}",
        f"Incluir subpastas: {'Sim' if config.include_subfolders else 'Não'}",
        f"Destino: {destination_dir}",
        "",
        "Resumo:",
        f"- Recursos criados: {counters.created_resources}",
        f"- Arquivos processados: {counters.processed_files}",
        f"- Arquivos ignorados: {counters.skipped_files}",
        f"- Arquivos não classificados: {counters.unclassified_files}",
        "",
        "Recursos:",
    ]

    for resource in resources:
        total_resource_files = (
            len(resource.stream_files) + len(resource.meta_files) + len(resource.script_files)
        )
        lines.append(
            f"- {resource.name}: {total_resource_files} arquivo(s) | status={resource.status}"
        )

    return "\n".join(lines)


def organize_resources(
    resources: list[MapResource],
    unclassified_files: list[Path],
    destination_dir: Path,
    config: Config,
) -> OrganizationReport:
    """Organiza fisicamente os recursos detectados na pasta de destino.

    Args:
        resources: Recursos prontos para processamento.
        unclassified_files: Arquivos sem classificação.
        destination_dir: Pasta de destino.
        config: Configuração atual da aplicação.

    Returns:
        OrganizationReport: Estatísticas e metadados do processamento.
    """
    try:
        ensure_directory(destination_dir)
    except PermissionError as exc:
        raise RuntimeError("Permissão negada para criar a pasta de destino.") from exc
    except OSError as exc:
        raise RuntimeError("Não foi possível preparar a pasta de destino.") from exc

    counters = _OperationCounters()
    total_items = len(resources) + (1 if unclassified_files else 0)

    progress = Progress(
        SpinnerColumn(style=config.accent_color),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(bar_width=42, complete_style=config.accent_color),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    )

    with progress:
        task_id = progress.add_task("Processando recursos...", total=max(total_items, 1))

        for resource in resources:
            resource_dir = destination_dir / resource.name
            stream_dir = resource_dir / "stream"
            scripts_dir = resource_dir / "scripts"

            ensure_directory(resource_dir)
            if resource.stream_files:
                ensure_directory(stream_dir)
            if resource.script_files:
                ensure_directory(scripts_dir)

            process_file_batch(
                files=resource.stream_files,
                destination_folder=stream_dir,
                counters=counters,
                config=config,
            )
            process_file_batch(
                files=resource.meta_files,
                destination_folder=resource_dir,
                counters=counters,
                config=config,
            )
            process_file_batch(
                files=resource.script_files,
                destination_folder=scripts_dir,
                counters=counters,
                config=config,
            )

            write_manifest(resource=resource, resource_dir=resource_dir)
            counters.created_resources += 1
            print_runtime_log(
                level="INFO",
                message=(
                    f"Recurso criado: {resource.name} | "
                    f"stream={len(resource.stream_files)} meta={len(resource.meta_files)} "
                    f"scripts={len(resource.script_files)}"
                ),
            )
            progress.advance(task_id)

        if unclassified_files:
            unclassified_dir = destination_dir / "_nao_classificados"
            before_processed = counters.processed_files
            process_file_batch(
                files=unclassified_files,
                destination_folder=unclassified_dir,
                counters=counters,
                config=config,
            )
            counters.unclassified_files = counters.processed_files - before_processed
            print_runtime_log(
                level="WARN",
                message=(
                    f"Arquivos não classificados enviados para _nao_classificados: "
                    f"{counters.unclassified_files}"
                ),
            )
            progress.advance(task_id)

    report_text = build_report_text(
        resources=resources,
        counters=counters,
        destination_dir=destination_dir,
        config=config,
    )
    report_path: Path | None = None

    if config.auto_generate_report:
        report_path = save_report(destination_dir=destination_dir, content=report_text)

    return OrganizationReport(
        created_resources=counters.created_resources,
        processed_files=counters.processed_files,
        skipped_files=counters.skipped_files,
        unclassified_files=counters.unclassified_files,
        report_path=report_path,
        preview_text=report_text,
    )
