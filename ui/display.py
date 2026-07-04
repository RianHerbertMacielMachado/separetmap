"""Componentes visuais com Rich para a aplicação."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from core.scanner import ScanResult
from utils.helpers import Config


console = Console()


STATUS_STYLE: dict[str, str] = {
    "Pronto": "bold green",
    "Verificar": "bold yellow",
    "Sem stream": "bold red",
}

LOG_STYLE: dict[str, str] = {
    "OK": "bold green",
    "INFO": "bold cyan",
    "WARN": "bold yellow",
    "ERR": "bold red",
}


def show_banner(version: str, accent_color: str) -> None:
    """Exibe a tela de boas-vindas da aplicação.

    Args:
        version: Versão atual da aplicação.
        accent_color: Cor principal do tema.
    """
    banner = Text.from_markup(
        "\n".join(
            [
                f"[{accent_color}]███████╗██╗██╗   ██╗███████╗███╗   ███╗[/{accent_color}]",
                f"[{accent_color}]██╔════╝██║██║   ██║██╔════╝████╗ ████║[/{accent_color}]",
                f"[{accent_color}]█████╗  ██║██║   ██║█████╗  ██╔████╔██║[/{accent_color}]",
                f"[{accent_color}]██╔══╝  ██║╚██╗ ██╔╝██╔══╝  ██║╚██╔╝██║[/{accent_color}]",
                f"[{accent_color}]██║     ██║ ╚████╔╝ ███████╗██║ ╚═╝ ██║[/{accent_color}]",
                f"[{accent_color}]╚═╝     ╚═╝  ╚═══╝  ╚══════╝╚═╝     ╚═╝[/{accent_color}]",
                "[bold white]MAP ORGANIZER[/bold white] [green]GTA V / FiveM Resource Organizer Tool[/green]",
                f"[bold]{version}[/bold]",
            ]
        )
    )

    console.print(
        Panel(
            banner,
            title="[bold white]FiveM Map Organizer[/bold white]",
            subtitle="[green]Automação profissional para recursos de mapa[/green]",
            border_style=accent_color,
            expand=False,
            padding=(1, 3),
        )
    )


def show_scan_results(scan_result: ScanResult, accent_color: str) -> None:
    """Mostra a tabela com os resultados do escaneamento.

    Args:
        scan_result: Resultado retornado pelo scanner.
        accent_color: Cor principal do tema.
    """
    table = Table(
        title="Recursos detectados",
        border_style=accent_color,
        header_style=f"bold {accent_color}",
        expand=True,
    )
    table.add_column("#", justify="right", style="white", width=4)
    table.add_column("Nome do Recurso", style="bold white")
    table.add_column("Arquivos", justify="right", style="green", width=10)
    table.add_column("Extensões encontradas", style="cyan", overflow="fold")
    table.add_column("Status", style="white", width=12)

    for index, resource in enumerate(scan_result.resources, start=1):
        total_files = (
            len(resource.stream_files)
            + len(resource.meta_files)
            + len(resource.script_files)
        )
        extensions = ", ".join(scan_result.extensions_by_resource.get(resource.name, [])) or "-"
        status_style = STATUS_STYLE.get(resource.status, "bold white")
        table.add_row(
            str(index),
            resource.name,
            str(total_files),
            extensions,
            f"[{status_style}]{resource.status}[/{status_style}]",
        )

    if not scan_result.resources:
        table.add_row("-", "Nenhum recurso agrupado", "0", "-", "[bold red]Sem stream[/bold red]")

    console.print(table)


def show_summary_panel(
    total_files: int,
    total_groups: int,
    total_unclassified: int,
    preview_mode: bool,
    accent_color: str,
) -> None:
    """Exibe o resumo do que foi identificado.

    Args:
        total_files: Total de arquivos analisados.
        total_groups: Total de recursos agrupados.
        total_unclassified: Total de arquivos não classificados.
        preview_mode: Indica se o fluxo está em modo preview.
        accent_color: Cor principal do tema.
    """
    mode_label = "Preview Mode" if preview_mode else "Execução Real"
    content = Text.from_markup(
        "\n".join(
            [
                f"[bold]Modo:[/bold] {mode_label}",
                f"[bold green]Total de arquivos:[/bold green] {total_files}",
                f"[bold cyan]Recursos agrupados:[/bold cyan] {total_groups}",
                f"[bold red]Não classificados:[/bold red] {total_unclassified}",
            ]
        )
    )
    console.print(
        Panel(
            content,
            title="Resumo da análise",
            border_style=accent_color,
            expand=False,
        )
    )


def print_preview_tree(preview_tree_obj: Tree) -> None:
    """Renderiza a árvore do modo preview.

    Args:
        preview_tree_obj: Estrutura de diretórios prevista.
    """
    console.print(
        Panel(
            preview_tree_obj,
            title="Árvore prevista de diretórios",
            border_style="bright_cyan",
            expand=True,
        )
    )


def show_success_panel(
    title: str,
    message: str,
    stats: Mapping[str, str],
    accent_color: str,
) -> None:
    """Exibe painel de sucesso com estatísticas.

    Args:
        title: Título do painel.
        message: Mensagem principal.
        stats: Estatísticas adicionais para exibição.
        accent_color: Cor principal do tema.
    """
    lines = [f"[bold green]{message}[/bold green]"]
    for label, value in stats.items():
        lines.append(f"[bold]{label}:[/bold] {value}")

    console.print(
        Panel(
            Text.from_markup("\n".join(lines)),
            title=title,
            border_style=accent_color,
            expand=False,
        )
    )


def show_error(message: str) -> None:
    """Exibe painel padronizado de erro amigável.

    Args:
        message: Mensagem de erro para o usuário.
    """
    console.print(
        Panel(
            Text(message, style="bold white"),
            title="ERROR",
            title_align="left",
            border_style="bold red",
            expand=False,
        )
    )


def show_info(message: str) -> None:
    """Exibe mensagem informativa simples.

    Args:
        message: Mensagem a ser mostrada.
    """
    console.print(
        Panel(
            Text(message, style="white"),
            title="INFO",
            border_style="bright_cyan",
            expand=False,
        )
    )


def print_runtime_log(level: str, message: str) -> None:
    """Mostra logs operacionais durante o processamento.

    Args:
        level: Nível textual do log.
        message: Conteúdo do log.
    """
    style = LOG_STYLE.get(level, "bold white")
    console.print(f"[{style}][{level}][/{style}] {message}")


def show_settings_saved(config: Config) -> None:
    """Confirma o salvamento das configurações.

    Args:
        config: Configuração persistida.
    """
    console.print(
        Panel(
            Text.from_markup(
                "\n".join(
                    [
                        "[bold green]Configurações salvas com sucesso.[/bold green]",
                        f"[bold]Modo:[/bold] {config.operation_mode}",
                        f"[bold]Duplicatas:[/bold] {config.duplicate_handling}",
                        f"[bold]Subpastas:[/bold] {'Sim' if config.include_subfolders else 'Não'}",
                        f"[bold]Relatório automático:[/bold] {'Sim' if config.auto_generate_report else 'Não'}",
                        f"[bold]Tema:[/bold] {config.theme_name}",
                    ]
                )
            ),
            title="Configurações",
            border_style=config.accent_color,
            expand=False,
        )
    )


def show_last_report_missing() -> None:
    """Informa quando não há relatório disponível para leitura."""
    console.print(
        Panel(
            "Nenhum relatório anterior foi encontrado.",
            title="Relatórios",
            border_style="yellow",
            expand=False,
        )
    )


def print_report_content(content: str) -> None:
    """Renderiza o conteúdo textual do relatório.

    Args:
        content: Texto do relatório.
    """
    console.print(
        Panel(
            content,
            title="Relatório",
            border_style="magenta",
            expand=True,
        )
    )
