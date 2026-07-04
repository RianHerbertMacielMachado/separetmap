"""Ponto de entrada do FiveM Map Organizer.

Este módulo verifica dependências obrigatórias antes de qualquer import
relacionado à interface e inicia o menu principal da aplicação.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path


REQUIRED_PACKAGES: tuple[str, ...] = ("rich", "questionary")
APP_VERSION = "1.0.0"
CONFIG_FILE = Path("config.json")


def ensure_dependencies() -> None:
    """Verifica e instala dependências obrigatórias automaticamente.

    Raises:
        RuntimeError: Se a instalação de alguma dependência falhar.
    """
    missing_packages: list[str] = []
    for package in REQUIRED_PACKAGES:
        try:
            importlib.import_module(package)
        except ModuleNotFoundError:
            missing_packages.append(package)

    if not missing_packages:
        return

    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", *missing_packages],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError as exc:
        package_list = ", ".join(missing_packages)
        raise RuntimeError(
            f"Não foi possível instalar automaticamente: {package_list}."
        ) from exc


ensure_dependencies()

import os
from typing import Callable

from core.organizer import OrganizationReport, organize_resources, preview_tree
from core.scanner import ScanResult, scan_map_resources
from ui.display import (
    console,
    print_preview_tree,
    print_report_content,
    show_banner,
    show_error,
    show_info,
    show_last_report_missing,
    show_scan_results,
    show_settings_saved,
    show_summary_panel,
    show_success_panel,
)
from ui.prompts import (
    ask_confirmation,
    ask_destination_path,
    ask_main_menu,
    ask_source_path,
    ask_settings,
)
from utils.helpers import Config, get_latest_report_path, open_in_file_explorer


MenuHandler = Callable[[Config], Config]


def run_scan_flow(config: Config, preview_mode: bool = False) -> None:
    """Executa o fluxo principal de escaneamento e organização.

    Args:
        config: Configuração atual da aplicação.
        preview_mode: Se verdadeiro, não move/copía arquivos.
    """
    source_path = ask_source_path()
    if source_path is None:
        return

    destination_path = ask_destination_path(create_if_missing=True)
    if destination_path is None:
        return

    try:
        with console.status(
            "[bold]Escaneando arquivos e agrupando recursos...[/bold]",
            spinner="dots",
        ):
            scan_result = scan_map_resources(
                source_dir=source_path,
                include_subfolders=config.include_subfolders,
            )
    except Exception as exc:  # pragma: no cover - proteção em runtime
        show_error(str(exc))
        return

    show_scan_results(scan_result=scan_result, accent_color=config.accent_color)
    show_summary_panel(
        total_files=scan_result.total_files,
        total_groups=len(scan_result.resources),
        total_unclassified=len(scan_result.unclassified_files),
        preview_mode=preview_mode,
        accent_color=config.accent_color,
    )

    if not scan_result.resources and not scan_result.unclassified_files:
        show_info("Nenhum arquivo compatível foi encontrado na pasta selecionada.")
        return

    if not ask_confirmation(
        "Continuar processamento",
        default=True,
        instruction=(
            "A pré-visualização exibirá a árvore prevista."
            if preview_mode
            else "Os arquivos serão organizados conforme a configuração atual."
        ),
    ):
        return

    if preview_mode:
        preview = preview_tree(
            resources=scan_result.resources,
            unclassified_files=scan_result.unclassified_files,
            destination_dir=destination_path,
        )
        print_preview_tree(preview_tree_obj=preview)
        show_success_panel(
            title="Pré-visualização concluída",
            message="Nenhum arquivo foi movido. A estrutura abaixo representa o que seria criado.",
            stats={
                "Recursos previstos": str(len(scan_result.resources)),
                "Arquivos analisados": str(scan_result.total_files),
                "Não classificados": str(len(scan_result.unclassified_files)),
                "Destino previsto": str(destination_path),
            },
            accent_color=config.accent_color,
        )
        return

    try:
        report = organize_resources(
            resources=scan_result.resources,
            unclassified_files=scan_result.unclassified_files,
            destination_dir=destination_path,
            config=config,
        )
    except Exception as exc:  # pragma: no cover - proteção em runtime
        show_error(str(exc))
        return

    if config.auto_generate_report and report.report_path is not None:
        config.last_report_path = str(report.report_path)
        config.save(CONFIG_FILE)

    show_success_panel(
        title="Organização concluída com sucesso",
        message="Os recursos FiveM foram estruturados conforme as regras configuradas.",
        stats={
            "Arquivos processados": str(report.processed_files),
            "Recursos criados": str(report.created_resources),
            "Arquivos ignorados": str(report.skipped_files),
            "Não classificados": str(report.unclassified_files),
            "Relatório": str(report.report_path) if report.report_path else "Desativado",
        },
        accent_color=config.accent_color,
    )

    if report.report_path is not None:
        print_report_content(report.preview_text)

    if ask_confirmation(
        "Abrir pasta de destino",
        default=False,
        instruction="Isso abrirá a pasta final no explorador do sistema.",
    ):
        try:
            open_in_file_explorer(destination_path)
        except Exception as exc:  # pragma: no cover - proteção em runtime
            show_error(str(exc))


def handle_settings(config: Config) -> Config:
    """Abre a tela de configurações e persiste as alterações.

    Args:
        config: Configuração atual.

    Returns:
        Config: Configuração atualizada.
    """
    updated_config = ask_settings(config)
    if updated_config is None:
        return config

    updated_config.save(CONFIG_FILE)
    show_settings_saved(updated_config)
    return updated_config


def handle_view_last_report(config: Config) -> Config:
    """Exibe o último relatório salvo, se existir.

    Args:
        config: Configuração atual.

    Returns:
        Config: A mesma configuração recebida.
    """
    report_path = get_latest_report_path(config.last_report_path)
    if report_path is None:
        show_last_report_missing()
        return config

    try:
        content = report_path.read_text(encoding="utf-8")
    except OSError as exc:
        show_error(str(exc))
        return config

    print_report_content(content)
    return config


def main() -> None:
    """Inicializa o programa e controla o loop principal do menu."""
    config = Config.load(CONFIG_FILE)
    show_banner(version=APP_VERSION, accent_color=config.accent_color)

    handlers: dict[str, MenuHandler] = {
        "Organizar Mapas": lambda current: (run_scan_flow(current, preview_mode=False), current)[1],
        "Pré-visualizar Preview Mode": lambda current: (run_scan_flow(current, preview_mode=True), current)[1],
        "Configurações": handle_settings,
        "Ver último relatório": handle_view_last_report,
        "Sair": lambda current: current,
    }

    while True:
        selected_option = ask_main_menu(config)
        if selected_option is None or selected_option == "Sair":
            show_info("Encerrando o FiveM Map Organizer. Até a próxima.")
            break

        handler = handlers.get(selected_option)
        if handler is None:
            show_error("Opção de menu inválida.")
            continue

        try:
            config = handler(config)
        except Exception as exc:  # pragma: no cover - proteção em runtime
            show_error(str(exc))


if __name__ == "__main__":
    main()
