"""Entradas interativas com Questionary."""

from __future__ import annotations

from pathlib import Path

import questionary
from prompt_toolkit.styles import Style

from ui.display import show_error
from utils.helpers import Config, ensure_directory_path, validate_source_directory


QUESTIONARY_THEME_COLORS: dict[str, str] = {
    "Cyan": "#00e5ff",
    "Verde": "#00ff87",
    "Magenta": "#ff5fd7",
}


def build_questionary_style(config: Config) -> Style:
    """Cria o estilo do Questionary baseado no tema escolhido.

    Args:
        config: Configuração ativa.

    Returns:
        Style: Estilo compatível com prompt_toolkit.
    """
    accent = QUESTIONARY_THEME_COLORS.get(config.theme_name, "#00e5ff")
    return Style(
        [
            ("qmark", f"fg:{accent}"),
            ("question", "bold fg:white"),
            ("answer", f"fg:{accent} bold"),
            ("pointer", f"fg:{accent} bold"),
            ("highlighted", f"fg:{accent} bold"),
            ("selected", f"fg:{accent}"),
            ("instruction", "fg:#888888"),
        ]
    )


def ask_main_menu(config: Config) -> str | None:
    """Exibe o menu principal.

    Args:
        config: Configuração atual.

    Returns:
        str | None: Opção escolhida ou ``None`` se cancelado.
    """
    return questionary.select(
        "Selecione uma ação",
        choices=[
            "Organizar Mapas",
            "Pré-visualizar Preview Mode",
            "Configurações",
            "Ver último relatório",
            "Sair",
        ],
        qmark=">",
        instruction="Use as setas e pressione Enter.",
        style=build_questionary_style(config),
    ).ask()


def ask_source_path() -> Path | None:
    """Solicita a pasta de origem ao usuário.

    Returns:
        Path | None: Caminho válido ou ``None`` se cancelado.
    """

    def validator(text: str) -> bool | str:
        try:
            validate_source_directory(Path(text).expanduser())
        except (FileNotFoundError, NotADirectoryError) as exc:
            return str(exc)
        return True

    answer = questionary.path(
        "Pasta de origem",
        only_directories=True,
        validate=validator,
        qmark=">",
    ).ask()

    if answer is None:
        return None

    try:
        return validate_source_directory(Path(answer).expanduser())
    except (FileNotFoundError, NotADirectoryError) as exc:
        show_error(str(exc))
        return None


def ask_destination_path(create_if_missing: bool = True) -> Path | None:
    """Solicita a pasta de destino ao usuário.

    Args:
        create_if_missing: Se verdadeiro, cria a pasta caso não exista.

    Returns:
        Path | None: Caminho válido ou ``None`` se cancelado.
    """

    def validator(text: str) -> bool | str:
        if not text.strip():
            return "Informe uma pasta de destino válida."
        return True

    answer = questionary.path(
        "Pasta de destino",
        only_directories=True,
        validate=validator,
        qmark=">",
    ).ask()

    if answer is None:
        return None

    try:
        return ensure_directory_path(
            path=Path(answer).expanduser(),
            create_if_missing=create_if_missing,
        )
    except (PermissionError, OSError, ValueError) as exc:
        show_error(str(exc))
        return None


def ask_confirmation(title: str, default: bool, instruction: str = "") -> bool:
    """Exibe um prompt de confirmação simples.

    Args:
        title: Texto principal do prompt.
        default: Valor padrão do prompt.
        instruction: Texto auxiliar opcional.

    Returns:
        bool: Resultado da confirmação.
    """
    result = questionary.confirm(
        title,
        default=default,
        instruction=instruction,
        qmark=">",
    ).ask()
    return bool(result)


def ask_settings(config: Config) -> Config | None:
    """Solicita todas as configurações da aplicação em sequência.

    Args:
        config: Configuração atual.

    Returns:
        Config | None: Configuração atualizada ou ``None`` em cancelamento.
    """
    style = build_questionary_style(config)

    operation_mode = questionary.select(
        "Modo de operação",
        choices=["Copiar", "Mover"],
        default=config.operation_mode,
        style=style,
        qmark=">",
    ).ask()
    if operation_mode is None:
        return None

    duplicate_handling = questionary.select(
        "Lidar com duplicatas",
        choices=["Pular", "Sobrescrever", "Renomear com sufixo"],
        default=config.duplicate_handling,
        style=style,
        qmark=">",
    ).ask()
    if duplicate_handling is None:
        return None

    include_subfolders = questionary.confirm(
        "Incluir subpastas na varredura",
        default=config.include_subfolders,
        style=style,
        qmark=">",
    ).ask()
    if include_subfolders is None:
        return None

    auto_generate_report = questionary.confirm(
        "Gerar relatório automático",
        default=config.auto_generate_report,
        style=style,
        qmark=">",
    ).ask()
    if auto_generate_report is None:
        return None

    theme_name = questionary.select(
        "Tema de cores",
        choices=["Cyan", "Verde", "Magenta"],
        default=config.theme_name,
        style=style,
        qmark=">",
    ).ask()
    if theme_name is None:
        return None

    return Config(
        operation_mode=operation_mode,
        duplicate_handling=duplicate_handling,
        include_subfolders=bool(include_subfolders),
        auto_generate_report=bool(auto_generate_report),
        theme_name=theme_name,
        last_report_path=config.last_report_path,
    )
